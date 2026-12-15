"""
用户认证服务层
提供用户注册、登录、信息查询等业务逻辑
"""
import logging
import hashlib
import hmac
import json
import secrets

import httpx
import math
import uuid
import asyncio
from datetime import datetime, date, timedelta
from typing import Optional, Dict, Any

from core.config import settings
from core.security import hash_password, verify_password, create_access_token, create_refresh_token
from core.cache_utils import (
    captcha_cache,
    login_fail_cache,
    slider_challenge_cache,
    slider_pass_cache,
)
from stock_ai_system.db_manager_async import get_async_db
# ── 会员等级映射 ──────────────────────────────────────────

VIP_LEVEL_MAP = {
    0: {"name": "VIP0", "user_level": "普通用户", "status": "您还不是会员"},
    1: {"name": "VIP1", "user_level": "VIP1会员", "status": "月度会员·基础版"},
    2: {"name": "VIP2", "user_level": "VIP2会员", "status": "季度会员·进阶版"},
    3: {"name": "VIP3", "user_level": "VIP3会员", "status": "年度会员·专业版"},
    4: {"name": "SVIP", "user_level": "SVIP会员", "status": "永久会员·终身权益"},
}

# ── 会员权益映射 ──────────────────────────────────────────

VIP_RIGHTS_MAP = {
    0: {"pages": "首页、新闻、数据看板", "market": "延迟15分钟"},
    1: {"pages": "首页、新闻、数据看板、涨停复盘", "market": "延迟10分钟"},
    2: {"pages": "首页、新闻、题材、情绪、热点、数据看板、涨停复盘", "market": "延迟5分钟"},
    3: {"pages": "首页、新闻、题材、情绪、热点、数据看板、涨停复盘、游资龙虎榜、板块轮动", "market": "实时无延迟"},
    4: {"pages": "全部页面无限制", "market": "极速版无延迟"},
}

logger = logging.getLogger(__name__)

# ── 登录安全配置 ──────────────────────────────────────────


# ── 会员方案 ──────────────────────────────────────────────

MEMBER_PLANS = [
    {
        "id": "vip1", "title": "VIP 1", "price": "30", "unit": "/月",
        "subtitle": "月度会员·基础版",
        "features": ["可查看页面新增: 首页、新闻、数据看板、涨停复盘", "实时行情推送: 延迟10分钟", "在线客服支持: 及时处理问题"],
        "cardFeatures": ["可查看页面：首页、新闻、数据看板、涨停复盘", "实时行情推送", "在线客服支持"],
        "isRecommend": False, "isSuperValue": False,
    },
    {
        "id": "vip2", "title": "VIP 2", "price": "78", "unit": "/季",
        "subtitle": "季度会员·进阶版",
        "features": ["可查看页面新增: 首页、新闻、题材、情绪、热点、数据看板、涨停复盘", "实时行情推送: 延迟5分钟", "在线客服支持: 优先处理"],
        "cardFeatures": ["可查看页面：首页、新闻、题材、情绪、热点、数据看板、涨停复盘", "实时行情推送", "在线客服支持"],
        "isRecommend": False, "isSuperValue": False,
    },
    {
        "id": "vip3", "title": "VIP 3", "price": "288", "unit": "/年",
        "subtitle": "年度会员·专业版",
        "features": ["可查看页面新增: 全部页面", "实时行情推送: 实时无延迟", "在线客服支持: 专属客服1对1"],
        "cardFeatures": ["可查看页面：全部页面", "实时行情推送", "在线客服支持"],
        "isRecommend": True, "isSuperValue": False,
    },
    {
        "id": "svip", "title": "SVIP", "price": "1188", "unit": "/月",
        "subtitle": "永久会员·终身权益",
        "features": ["可查看所有页面无限制", "实时行情推送: 极速版无延迟", "在线客服支持: 专家级专属服务"],
        "cardFeatures": ["可查看页面：全部页面", "实时行情推送", "在线客服支持"],
        "isRecommend": False, "isSuperValue": True,
    },
]


class AuthService:
    """用户认证服务"""

    @property
    def _db(self):
        return get_async_db()

    # ── 试用特权与通用响应封装 ──────────────────────────

    async def _auto_grant_trial_if_eligible(self, user: dict) -> dict:
        """检查并自动发放 7 天 SVIP 全功能试用特权（针对 VIP0/VIP1 且未领取过试用的用户）"""
        if user.get("trial_claimed", 0) == 0 and user.get("vip_level", 0) <= 1:
            trial_expire = datetime.utcnow() + timedelta(days=7)
            trial_updates = {
                "trial_vip_level": 3,
                "trial_expire_at": trial_expire.strftime("%Y-%m-%d %H:%M:%S"),
                "trial_claimed": 1
            }
            await self._db.update_user(user["username"], trial_updates)
            user.update(trial_updates)
            logger.info(f"已为用户 {user['username']} 自动发放 7 天 SVIP 试用特权")
        return user

    def _build_user_response(self, user: dict) -> dict:
        """统一封装返回前端的用户信息模型，包含试用期动态提权和降级决议"""
        now = datetime.utcnow()
        # 1. 原始基础会员等级
        base_vip_level = user.get("vip_level", 0)
        vip_expire_at = user.get("vip_expire_at")
        if vip_expire_at:
            if isinstance(vip_expire_at, str):
                try:
                    vip_expire_at = datetime.fromisoformat(vip_expire_at[:19])
                except Exception:
                    pass
            if isinstance(vip_expire_at, datetime) and now >= vip_expire_at:
                base_vip_level = 0

        # 2. 试用权限检查与提权
        trial_vip_level = user.get("trial_vip_level", 0)
        trial_expire_at = user.get("trial_expire_at")
        is_trialing = False
        effective_vip_level = base_vip_level

        if trial_expire_at:
            if isinstance(trial_expire_at, str):
                try:
                    trial_expire_at = datetime.fromisoformat(trial_expire_at[:19])
                except Exception:
                    pass
            if isinstance(trial_expire_at, datetime) and now < trial_expire_at and trial_vip_level > base_vip_level:
                effective_vip_level = trial_vip_level
                is_trialing = True

        vip_info = VIP_LEVEL_MAP.get(effective_vip_level, VIP_LEVEL_MAP.get(0, {}))

        return {
            "id": user["id"],
            "username": user["username"],
            "phone": user.get("phone", ""),
            "email": user.get("email", ""),
            "vip_level": effective_vip_level,           # 动态计算后的有效等级
            "original_vip_level": base_vip_level,       # 保留原始等级供前端特殊展示
            "vip_name": vip_info.get("name", "VIP0"),
            "vip_expire_at": str(user.get("vip_expire_at")) if user.get("vip_expire_at") else None,
            "is_trialing": is_trialing,
            "trial_expire_at": str(user.get("trial_expire_at")) if user.get("trial_expire_at") else None,
            "is_active": bool(user.get("is_active", 1)),
            "created_at": str(user.get("created_at")) if user.get("created_at") else None,
            "is_admin": bool(user.get("is_admin", 0)),
            "role": user.get("role", "user"),
            "nickname": user.get("nickname", ""),
            "avatar": user.get("avatar", ""),
            "ai_quota_used": user.get("ai_quota_used", 0),
            "ai_quota_date": str(user.get("ai_quota_date")) if user.get("ai_quota_date") else None,
            "session_id": user.get("session_id"),
        }

    @classmethod
    def generate_captcha(cls) -> Dict[str, str]:
        """生成零依赖 SVG 图形验证码（3分钟有效，一次性核销）"""
        import base64
        import random

        alphabet = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
        code = "".join(random.choices(alphabet, k=4))
        captcha_id = uuid.uuid4().hex
        captcha_cache.set(f"cap_{captcha_id}", code.upper(), ttl_seconds=180)

        colors = ["#3b82f6", "#10b981", "#f59e0b", "#ec4899", "#8b5cf6"]
        chars_svg = []
        for idx, ch in enumerate(code):
            x = 16 + idx * 24 + random.randint(-2, 2)
            y = 26 + random.randint(-3, 3)
            rot = random.randint(-18, 18)
            color = random.choice(colors)
            chars_svg.append(
                f'<text x="{x}" y="{y}" font-size="22" font-family="monospace" '
                f'font-weight="bold" fill="{color}" transform="rotate({rot} {x} {y})">{ch}</text>'
            )
        lines_svg = []
        for _ in range(4):
            x1, y1 = random.randint(0, 120), random.randint(0, 38)
            x2, y2 = random.randint(0, 120), random.randint(0, 38)
            color = random.choice(colors)
            lines_svg.append(
                f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1" opacity="0.45"/>'
            )
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" width="120" height="38" viewBox="0 0 120 38">'
            '<rect width="120" height="38" rx="6" fill="#0f172a"/>'
            + "".join(lines_svg)
            + "".join(chars_svg)
            + "</svg>"
        )
        b64 = base64.b64encode(svg.encode("utf-8")).decode("ascii")
        return {
            "captcha_id": captcha_id,
            "image": f"data:image/svg+xml;base64,{b64}",
            "expires_in": 180,
        }

    @classmethod
    def verify_captcha(cls, captcha_id: Optional[str], captcha_code: Optional[str]) -> bool:
        """一次性校验图形验证码（校验即销毁，防止重放）"""
        if not captcha_id or not captcha_code:
            return False
        key = f"cap_{captcha_id.strip()}"
        expected = captcha_cache.get(key)
        captcha_cache.delete(key)
        if not expected:
            return False
        return str(captcha_code).strip().upper() == str(expected).upper()

    @classmethod
    def generate_slider_captcha(cls) -> Dict[str, Any]:
        """生成零依赖 SVG 拼图滑块验证码（金融K线纹理背景 + 随机缺口）"""
        import base64
        import random

        width, height, piece_size = 320, 160, 48
        target_x = random.randint(92, width - piece_size - 16)
        target_y = random.randint(24, height - piece_size - 24)
        slider_id = uuid.uuid4().hex
        slider_challenge_cache.set(
            f"sl_{slider_id}",
            {"target_x": target_x, "target_y": target_y},
            ttl_seconds=180,
        )

        # 生成金融风几何/K线纹理，同时嵌入主图与滑块拼图以保持纹理连续
        bars = []
        for idx in range(18):
            bx = 12 + idx * 17
            bh = random.randint(18, 86)
            by = random.randint(20, height - bh - 12)
            fill = "#38bdf8" if idx % 2 == 0 else "#34d399"
            bars.append(
                f'<rect x="{bx}" y="{by}" width="6" height="{bh}" rx="2" fill="{fill}" opacity="0.28"/>'
                f'<line x1="{bx+3}" y1="{max(8, by-10)}" x2="{bx+3}" y2="{min(height-8, by+bh+10)}" '
                f'stroke="{fill}" stroke-width="1.5" opacity="0.35"/>'
            )
        grid = (
            '<line x1="0" y1="40" x2="320" y2="40" stroke="#334155" stroke-dasharray="4 4"/>'
            '<line x1="0" y1="80" x2="320" y2="80" stroke="#334155" stroke-dasharray="4 4"/>'
            '<line x1="0" y1="120" x2="320" y2="120" stroke="#334155" stroke-dasharray="4 4"/>'
        )
        scene_body = (
            '<defs><linearGradient id="bgGrad" x1="0" y1="0" x2="1" y2="1">'
            '<stop offset="0%" stop-color="#0f172a"/><stop offset="100%" stop-color="#1e293b"/>'
            '</linearGradient></defs>'
            '<rect width="320" height="160" fill="url(#bgGrad)"/>'
            + grid
            + "".join(bars)
        )
        bg_svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
            + scene_body
            + f'<rect x="{target_x}" y="{target_y}" width="{piece_size}" height="{piece_size}" rx="8" '
            'fill="#020617" fill-opacity="0.72" stroke="#60a5fa" stroke-width="2" stroke-dasharray="4 2"/>'
            "</svg>"
        )
        piece_svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{piece_size}" height="{piece_size}" '
            f'viewBox="{target_x} {target_y} {piece_size} {piece_size}">'
            + scene_body
            + f'<rect x="{target_x + 1}" y="{target_y + 1}" width="{piece_size - 2}" height="{piece_size - 2}" rx="7" '
            'fill="none" stroke="#93c5fd" stroke-width="2"/>'
            "</svg>"
        )
        return {
            "slider_id": slider_id,
            "bg_image": "data:image/svg+xml;base64," + base64.b64encode(bg_svg.encode("utf-8")).decode("ascii"),
            "piece_image": "data:image/svg+xml;base64," + base64.b64encode(piece_svg.encode("utf-8")).decode("ascii"),
            "y": target_y,
            "width": width,
            "height": height,
            "piece_size": piece_size,
            "expires_in": 180,
        }

    @classmethod
    def verify_slider_captcha(
        cls,
        slider_id: Optional[str],
        x: float,
        duration_ms: int,
        track: Optional[list] = None,
    ) -> Dict[str, Any]:
        """校验滑块位置与拖动轨迹/耗时，通过后签发一次性 pass_token"""
        if not slider_id:
            return {"success": False, "message": "滑块参数缺失，请重试"}
        key = f"sl_{slider_id.strip()}"
        challenge = slider_challenge_cache.get(key)
        slider_challenge_cache.delete(key)
        if not challenge:
            return {"success": False, "message": "滑块已过期，请刷新重试"}

        if duration_ms < 120 or duration_ms > 60000:
            return {"success": False, "message": "拖动速度异常，请重试"}

        if track is not None:
            if not isinstance(track, list) or len(track) < 3:
                return {"success": False, "message": "拖动轨迹无效，请重试"}
            try:
                last_x = float(track[-1].get("x", 0))
            except Exception:
                return {"success": False, "message": "拖动轨迹格式异常"}
            if last_x < 20:
                return {"success": False, "message": "拖动距离不足，请重试"}

        target_x = float(challenge["target_x"])
        if abs(float(x) - target_x) > 6.0:
            return {"success": False, "message": "拼图未对齐，请重新拖动"}

        pass_token = uuid.uuid4().hex
        slider_pass_cache.set(f"sp_{pass_token}", True, ttl_seconds=120)
        return {"success": True, "pass_token": pass_token, "expires_in": 120}

    @classmethod
    def consume_slider_pass_token(cls, pass_token: Optional[str]) -> bool:
        """一次性核销滑块通过凭证"""
        if not pass_token:
            return False
        key = f"sp_{pass_token.strip()}"
        valid = bool(slider_pass_cache.get(key))
        slider_pass_cache.delete(key)
        return valid

    @staticmethod
    def _sms_digest(phone: str, purpose: str, recipient: str, code: str) -> str:
        message = json.dumps(["sms", phone, purpose, recipient, code], ensure_ascii=False)
        return hmac.new(settings.SECRET_KEY.encode(), message.encode(), "sha256").hexdigest()

    async def _sms_error(self, phone: str, code: str, purpose: str, recipient: str = "") -> Optional[str]:
        status = await self._db.get_and_use_sms_code(
            phone, purpose, recipient, self._sms_digest(phone, purpose, recipient, code),
        )
        return {
            "ok": None,
            "locked": "验证码错误次数过多，请 15 分钟后再试",
            "unavailable": "短信验证暂不可用，请稍后重试",
            "invalid": "短信验证码错误或已过期",
        }[status]

    # ── 注册 ──────────────────────────────────────────────

    async def register(self, username: str, password: str,
                       phone: Optional[str] = None,
                       sms_code: Optional[str] = None,
                       email: Optional[str] = None,
                       invite_code: Optional[str] = None,
                       agreed_terms: bool = False,
                       ip_address: Optional[str] = None) -> Dict[str, Any]:
        """用户注册（强制协议勾选与短信核验，自动发放 7 天试用）"""
        if not agreed_terms:
            return {"success": False, "message": "请先阅读并同意《用户服务协议》与《隐私政策》"}
        if not phone or not sms_code:
            return {"success": False, "message": "请填写手机号并完成短信验证码核验"}

        error = await self._sms_error(phone, sms_code, "register")
        if error:
            return {"success": False, "message": error}

        # 1. 检查用户名是否已存在
        existing = await self._db.get_user_by_username(username)
        if existing:
            return {"success": False, "message": "注册失败，请检查输入信息"}

        # 2. 检查手机号是否已存在
        existing_phone = await self._db.get_user_by_phone(phone)
        if existing_phone:
            return {"success": False, "message": "该手机号已注册，请直接登录或找回密码"}

        # 3. 检查邮箱是否已存在
        if email:
            existing_email = await self._db.get_user_by_email(email)
            if existing_email:
                return {"success": False, "message": "注册失败，请检查输入信息"}

        # 4. 密码哈希
        password_hash = await asyncio.to_thread(hash_password, password)

        # 5. 入库
        user_id = await self._db.create_user(
            username=username,
            password_hash=password_hash,
            phone=phone or "",
            email=email or "",
            terms_version=settings.AUTH_TERMS_VERSION,
        )

        if not user_id:
            return {"success": False, "message": "注册失败，请稍后重试"}

        # 新用户自动发放 7 天试用
        trial_expire = datetime.utcnow() + timedelta(days=7)
        trial_updates = {
            "trial_vip_level": 3,
            "trial_expire_at": trial_expire.strftime("%Y-%m-%d %H:%M:%S"),
            "trial_claimed": 1
        }
        await self._db.update_user(username, trial_updates)

        activity_detail = "agreed_terms=true" + (f",invite_code={invite_code}" if invite_code else "")
        await self._db.log_user_activity(
            user_id=user_id,
            username=username,
            action_type="register",
            ip_address=ip_address,
            status="success",
            detail=activity_detail,
        )
        logger.info(
            f"新用户注册成功并已激活 7 天试用: {username} (id={user_id})"
            + (f", invite_code={invite_code}" if invite_code else "")
        )

        return {
            "success": True,
            "message": "注册成功",
            "user_id": user_id,
        }

    # ── 密码登录 ──────────────────────────────────────────

    @staticmethod
    def _get_lock_remaining_minutes(user: dict) -> Optional[int]:
        """校验账号是否处于锁定期（统一按 UTC 比对），返回剩余锁定分钟数（至少 1 分钟）"""
        locked_until = user.get("locked_until")
        if not locked_until:
            return None
        now = datetime.utcnow()
        if isinstance(locked_until, str):
            locked_until = datetime.fromisoformat(locked_until)
        if locked_until > now:
            return max(1, math.ceil((locked_until - now).total_seconds() / 60))
        return None

    async def login(
        self,
        username: str,
        password: str,
        ip_address: Optional[str] = None,
        captcha_id: Optional[str] = None,
        captcha_code: Optional[str] = None,
        slider_pass_token: Optional[str] = None,
        agreed_terms: bool = True,
    ) -> Dict[str, Any]:
        """用户登录（支持滑块验证一次性凭证；无滑块凭证且连续失败>=2次要求图形验证码）"""
        if not agreed_terms:
            return {"success": False, "message": "请先阅读并同意《用户服务协议》与《隐私政策》"}

        slider_ok = False
        if slider_pass_token is not None:
            if not self.consume_slider_pass_token(slider_pass_token):
                return {"success": False, "message": "滑块验证已失效，请重新完成拼图验证"}
            slider_ok = True

        fail_key = f"lf_{ip_address or 'local'}_{username}"
        fail_count = int(login_fail_cache.get(fail_key) or 0)
        user = await self._db.get_user_by_login(username)
        account_fails = (user.get("failed_attempts") or 0) if user else 0
        if not slider_ok and max(fail_count, account_fails) >= 2 and not self.verify_captcha(captcha_id, captcha_code):
            return {"success": False, "message": "请输入正确的图形验证码", "require_captcha": True}
        if not user:
            next_fail = fail_count + 1
            login_fail_cache.set(fail_key, next_fail, ttl_seconds=900)
            await self._db.log_user_activity(user_id=None, username=username, action_type="login", ip_address=ip_address, status="failed", detail="用户不存在或密码错误")
            return {"success": False, "message": "用户名或密码错误", "require_captcha": next_fail >= 2}

        # 2. 检查账号是否被锁定
        remaining = self._get_lock_remaining_minutes(user)
        if remaining is not None:
            return {
                "success": False,
                "message": f"账号已被临时锁定，请 {remaining} 分钟后重试",
                "require_captcha": fail_count >= 2,
            }

        # 3. 验证密码
        is_valid_password = await asyncio.to_thread(verify_password, password, user.get("password_hash", ""))
        if not is_valid_password:
            next_fail = fail_count + 1
            login_fail_cache.set(fail_key, next_fail, ttl_seconds=900)
            await self._db.record_password_failure(user["username"], user["password_hash"])
            await self._db.log_user_activity(user_id=user["id"], username=user["username"], action_type="login", ip_address=ip_address, status="failed", detail="密码错误")
            return {"success": False, "message": "用户名或密码错误", "require_captcha": max(next_fail, account_fails + 1) >= 2}

        # 4. 检查是否激活
        if not user.get("is_active", 1):
            return {"success": False, "message": "账号已被禁用"}

        # 5. 登录成功 → 重置失败计数和锁定状态
        login_fail_cache.delete(fail_key)
        session_id = uuid.uuid4().hex
        if not await self._db.record_login(user["username"], session_id, user["password_hash"]):
            return {"success": False, "message": "登录状态保存失败，请重试", "unavailable": True}
        await self._db.log_user_activity(user_id=user["id"], username=user["username"], action_type="login", ip_address=ip_address, status="success")

        # 6. 生成 JWT
        access_token = create_access_token(data={"sub": user["username"], "user_id": user["id"], "session_id": session_id})
        refresh_token = create_refresh_token(data={"sub": user["username"], "user_id": user["id"], "session_id": session_id})

        # 7. 自动发放试用特权（符合条件老用户）并构造统一用户信息
        user = await self._auto_grant_trial_if_eligible(user)
        user_response = self.public_user(self._build_user_response(user))

        logger.info("用户登录成功 user_id=%s", user["id"])

        return {
            "success": True,
            "message": "登录成功",
            "token": {"access_token": access_token, "refresh_token": refresh_token, "token_type": "bearer"},
            "user": user_response,
        }

    # ── 短信相关 ──────────────────────────────────────────

    async def send_sms(
        self,
        phone: str,
        purpose: str = "login",
        captcha_id: Optional[str] = None,
        captcha_code: Optional[str] = None,
        current_username: Optional[str] = None,
    ) -> Dict[str, Any]:
        # 0. 图形验证码强制校验（防恶意刷短信）
        if not self.verify_captcha(captcha_id, captcha_code):
            return {"success": False, "message": "请先输入正确的图形验证码"}

        if purpose == "bind_phone" and not current_username:
            return {"success": False, "message": "请登录后再绑定手机号"}

        existing_phone = await self._db.get_user_by_phone(phone)
        if purpose == "register" and existing_phone:
            return {"success": False, "message": "该手机号已注册，请直接登录"}
        if purpose == "reset_password" and not existing_phone:
            return {"success": False, "message": "该手机号尚未注册"}
        if purpose == "bind_phone" and existing_phone and existing_phone.get("username") != current_username:
            return {"success": False, "message": "该手机号已被其他账号绑定"}

        sms_user = settings.SMS_USER.strip()
        sms_key = settings.SMS_KEY.strip()
        sms_template = settings.SMS_TEMPLATE_ID.strip()
        if not (sms_user and sms_key and sms_template.isascii() and sms_template.isdigit() and int(sms_template) > 0):
            logger.error("SendCloud 配置不完整或模板 ID 无效")
            return {"success": False, "message": "短信服务未配置，请联系管理员"}

        recipient = current_username if purpose == "bind_phone" else ""
        code = f"{secrets.randbelow(1_000_000):06d}"
        digest = self._sms_digest(phone, purpose, recipient, code)
        status, challenge_id = await self._db.reserve_sms_challenge(phone, purpose, recipient, digest)
        if status != "ok":
            return {"success": False, "message": {
                "cooldown": "请求过于频繁，请稍后再试",
                "quota": "过去 24 小时获取验证码次数已达上限",
                "unavailable": "短信服务暂不可用，请稍后重试",
            }[status]}

        params = {
            "smsUser": sms_user,
            "templateId": str(int(sms_template)),
            "msgType": "0",
            "phone": str(phone),
            "vars": json.dumps({"%code%": str(code)}),
        }
        param_str = "&".join(f"{k}={params[k]}" for k in sorted(params.keys()))
        sign_str = f"{sms_key}&{param_str}&{sms_key}"
        params["signature"] = hashlib.md5(sign_str.encode("utf-8")).hexdigest()

        url = "https://api.sendcloud.net/smsapi/send"
        delivered = False
        try:
            async with asyncio.timeout(6):
                async with httpx.AsyncClient(trust_env=False) as client:
                    response = await client.post(url, data=params, timeout=5.0)
                    response.raise_for_status()
                    delivered = response.json().get("result") is True
            if not delivered:
                logger.warning("SendCloud 未接受验证码发送请求")
        except Exception as exc:
            logger.warning("SendCloud 请求失败 type=%s", type(exc).__name__)

        saved = await self._db.finish_sms_challenge(challenge_id, delivered)
        if not (saved and delivered):
            return {"success": False, "message": "短信服务异常，请稍后重试"}
        return {"success": True, "message": "验证码发送成功"}

    async def login_by_sms(
        self,
        phone: str,
        code: str,
        ip_address: Optional[str] = None,
        slider_pass_token: Optional[str] = None,
        agreed_terms: bool = False,
    ) -> Dict[str, Any]:
        """验证码登录/自动注册"""
        if not agreed_terms:
            return {"success": False, "message": "请先阅读并同意《用户服务协议》与《隐私政策》"}

        if slider_pass_token is not None and not self.consume_slider_pass_token(slider_pass_token):
            return {"success": False, "message": "滑块验证已失效，请重新完成拼图验证"}


        # 1. 校验验证码
        error = await self._sms_error(phone, code, "login")
        if error:
            return {"success": False, "message": error}

        # 2. 查找用户
        user = await self._db.get_user_by_phone(phone)
        
        if not user:
            # 自动注册
            username = f"user_{phone}"
            nickname = f"用户_{phone[-4:]}"
            random_pwd = str(uuid.uuid4())
            pwd_hash = await asyncio.to_thread(hash_password, random_pwd)
            
            user_id = await self._db.create_user(
                username=username, 
                password_hash=pwd_hash, 
                phone=phone,
                nickname=nickname,
                terms_version=settings.AUTH_TERMS_VERSION,
            )
            if not user_id:
                return {"success": False, "message": "注册失败，请稍后重试"}
            
            # 新用户自动发放 7 天试用
            trial_expire = datetime.utcnow() + timedelta(days=7)
            trial_updates = {
                "trial_vip_level": 3,
                "trial_expire_at": trial_expire.strftime("%Y-%m-%d %H:%M:%S"),
                "trial_claimed": 1
            }
            await self._db.update_user(username, trial_updates)

            await self._db.log_user_activity(user_id=user_id, username=username, action_type="register", ip_address=ip_address, status="success")
            user = await self._db.get_user_by_phone(phone)
            if not user:
                return {"success": False, "message": "账号暂不可用，请稍后重试", "unavailable": True}

        # 3. 检查账号是否激活/被锁定
        if not user.get("is_active", 1):
            return {"success": False, "message": "账号已被禁用"}
            
        remaining = self._get_lock_remaining_minutes(user)
        if remaining is not None:
            return {
                "success": False,
                "message": f"账号已被临时锁定，请 {remaining} 分钟后重试",
            }

        # 4. 登录成功
        session_id = uuid.uuid4().hex
        if not await self._db.record_login(user["username"], session_id, user["password_hash"]):
            return {"success": False, "message": "登录状态保存失败，请重试", "unavailable": True}
        await self._db.log_user_activity(user_id=user["id"], username=user["username"], action_type="login", ip_address=ip_address, status="success")

        access_token = create_access_token(data={"sub": user["username"], "user_id": user["id"], "session_id": session_id})
        refresh_token = create_refresh_token(data={"sub": user["username"], "user_id": user["id"], "session_id": session_id})

        # 5. 老用户自动试用发放 + 统一响应
        user = await self._auto_grant_trial_if_eligible(user)
        user_response = self.public_user(self._build_user_response(user))

        logger.info("短信登录成功 user_id=%s", user["id"])

        return {
            "success": True,
            "message": "登录成功",
            "token": {"access_token": access_token, "refresh_token": refresh_token, "token_type": "bearer"},
            "user": user_response,
        }

    # ── 获取当前用户 ──────────────────────────────────────

    @staticmethod
    def public_user(user: Optional[dict]) -> Optional[dict]:
        return {key: value for key, value in user.items() if key != "session_id"} if user else None

    async def get_current_user(self, username: str) -> Optional[Dict[str, Any]]:
        """跨 Worker 实时读取会话与权限，结果仅在当前请求内复用。"""
        user = await self._db.get_user_by_username(username)
        return self._build_user_response(user) if user else None

    async def update_user(self, username: str, updates: Dict[str, Any]) -> bool:
        return await self._db.update_user(username, updates)

    async def update_password(self, username: str, old_password: str, new_password: str) -> Dict[str, Any]:
        """修改密码"""
        user = await self._db.get_user_by_username(username)
        if not user:
            return {"success": False, "message": "用户不存在"}

        # 校验原密码
        is_old_valid = await asyncio.to_thread(verify_password, old_password, user["password_hash"])
        if not is_old_valid:
            return {"success": False, "message": "原密码错误"}

        # 更新密码时同步轮换数据库会话。
        new_password_hash = await asyncio.to_thread(hash_password, new_password)
        new_session_id = uuid.uuid4().hex
        success = await self._db.update_user(
            username,
            {"password_hash": new_password_hash, "session_id": new_session_id},
        )
        if not success:
            return {"success": False, "message": "修改密码失败，请重试"}

        return {"success": True, "message": "修改密码成功"}

    async def reset_password(
        self,
        phone: str,
        sms_code: str,
        new_password: str,
        ip_address: Optional[str] = None,
    ) -> Dict[str, Any]:
        """通过短信验证码自助重置密码，并吊销旧会话"""
        error = await self._sms_error(phone, sms_code, "reset_password")
        if error:
            return {"success": False, "message": error}

        user = await self._db.get_user_by_phone(phone)
        if not user:
            return {"success": False, "message": "该手机号尚未注册"}

        new_hash = await asyncio.to_thread(hash_password, new_password)
        ok = await self._db.update_user(
            user["username"],
            {
                "password_hash": new_hash,
                "failed_attempts": 0,
                "locked_until": None,
                "session_id": "",
            },
        )
        if not ok:
            return {"success": False, "message": "重置密码失败，请稍后重试"}

        await self._db.log_user_activity(
            user_id=user["id"],
            username=user["username"],
            action_type="password_reset",
            ip_address=ip_address,
            status="success",
        )
        return {"success": True, "message": "密码重置成功，请使用新密码登录"}

    async def bind_phone(
        self,
        username: str,
        phone: str,
        sms_code: str,
        ip_address: Optional[str] = None,
    ) -> Dict[str, Any]:
        """换绑/绑定手机号（强制短信核验）"""
        error = await self._sms_error(phone, sms_code, "bind_phone", username)
        if error:
            return {"success": False, "message": error}

        existing_phone = await self._db.get_user_by_phone(phone)
        if existing_phone and existing_phone.get("username") != username:
            return {"success": False, "message": "该手机号已被其他账号绑定"}

        ok = await self._db.update_user(username, {"phone": phone})
        if not ok:
            return {"success": False, "message": "绑定手机号失败，请稍后重试"}

        user = await self._db.get_user_by_username(username)
        await self._db.log_user_activity(
            user_id=user["id"] if user else None,
            username=username,
            action_type="bind_phone",
            ip_address=ip_address,
            status="success",
        )
        return {"success": True, "message": "手机号绑定成功", "phone": phone}

    async def logout(
        self,
        username: str,
        session_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """服务端主动登出：清空并吊销当前 session_id"""
        if not session_id or not await self._db.revoke_user_session(username, session_id):
            return {"success": False, "message": "会话注销未完成，请重试"}
        await self._db.log_user_activity(
            user_id=user_id,
            username=username,
            action_type="logout",
            ip_address=ip_address,
            status="success",
        )
        return {"success": True, "message": "已安全退出登录"}

    # ── 获取会员中心信息 ──────────────────────────────────

    async def get_member_info(self, username: str) -> Dict[str, Any]:
        """获取用户会员信息及权益（复用 _build_user_response）"""
        user = await self._db.get_user_by_username(username)
        if not user:
            return {"success": False, "message": "用户不存在"}

        user_resp = self._build_user_response(user)
        vip_level = user_resp["vip_level"]
        vip_info = VIP_LEVEL_MAP.get(vip_level, VIP_LEVEL_MAP.get(0, {}))
        rights = VIP_RIGHTS_MAP.get(vip_level, VIP_RIGHTS_MAP.get(0, []))

        # 格式化手机号脱敏
        phone = user_resp["phone"] or ""
        if len(phone) == 11:
            phone = phone[:3] + "****" + phone[7:]

        validity = "永久"
        if user_resp.get("is_trialing") and user_resp.get("trial_expire_at"):
            validity = str(user_resp["trial_expire_at"])[:10]
        elif user_resp.get("vip_expire_at"):
            validity = str(user_resp["vip_expire_at"])[:10]

        register_time = str(user_resp["created_at"])[:10] if user_resp.get("created_at") else ""

        return {
            "success": True,
            "data": {
                "phone": phone or "未绑定",
                "vip_level": vip_level,
                "original_vip_level": user_resp.get("original_vip_level", 0),
                "vip_name": user_resp["vip_name"],
                "status_text": vip_info.get("status", ""),
                "user_level": vip_info.get("user_level", ""),
                "validity": validity,
                "email": user_resp["email"] or "未绑定",
                "register_time": register_time,
                "current_rights": rights,
                "is_trialing": user_resp.get("is_trialing", False),
                "trial_expire_at": user_resp.get("trial_expire_at")
            },
        }

    # ── 获取会员方案 ──────────────────────────────────────

    async def get_member_plans(self) -> Dict[str, Any]:
        """获取会员方案列表"""
        return {"success": True, "data": MEMBER_PLANS}

    # ── 卡密核销 ──────────────────────────────────────────

    async def redeem_cdk(self, username: str, code: str) -> Dict[str, Any]:
        """用户核销卡密"""
        cdk = await self._db.get_cdk_by_code(code)
        if not cdk:
            return {"success": False, "message": "无效的卡密"}
        if cdk.get("is_used"):
            return {"success": False, "message": "该卡密已被使用"}
        
        user = await self._db.get_user_by_username(username)
        if not user:
            return {"success": False, "message": "用户不存在"}
            
        current_expire = user.get("vip_expire_at")
        success = await self._db.redeem_cdk_transaction(user["id"], username, cdk, current_expire)
        
        if success:
            logger.info(f"用户 {username} 核销卡密 {code} 成功，增加天数 {cdk['duration_days']}")
            return {"success": True, "message": f"兑换成功，成功激活 VIP{cdk['vip_level']}"}
        else:
            return {"success": False, "message": "核销失败，请重试或联系客服"}

    async def generate_cdks(self, count: int, vip_level: int, duration_days: int) -> Dict[str, Any]:
        """后台生成卡密（应在路由层加管理员权限拦截）"""
        generated_codes = []
        for _ in range(count):
            code = uuid.uuid4().hex[:16].upper()
            await self._db.create_cdk(code, vip_level, duration_days)
            generated_codes.append(code)
            
        logger.info(f"批量生成了 {count} 个 VIP{vip_level} 卡密")
        return {"success": True, "data": generated_codes}
