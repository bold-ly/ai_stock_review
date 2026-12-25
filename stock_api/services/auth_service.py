"""
用户认证服务层
提供用户注册、登录、信息查询等业务逻辑
"""
import hashlib
import hmac
import inspect
import json
import logging
import secrets

import httpx
import math
import uuid
import asyncio
from datetime import UTC, datetime, date, timedelta
from typing import Optional, Dict, Any, List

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
    0: {"name": "VIP0", "user_level": "普通用户", "status": "免费体验版"},
    1: {"name": "VIP1", "user_level": "VIP1会员", "status": "进阶会员（历史套餐）"},
    2: {"name": "VIP2", "user_level": "VIP2会员", "status": "专业会员（历史套餐）"},
    3: {"name": "VIP3", "user_level": "年度会员", "status": "年度会员 · 全功能解锁"},
    4: {"name": "SVIP", "user_level": "SVIP会员", "status": "尊享会员（历史永久）"},
}

# ── 会员权益映射 ──────────────────────────────────────────

VIP_RIGHTS_MAP = {
    0: {"pages": "首页、自选、宏观、新闻词云、概念题材、连板龙头", "market": "休市日可免费体验全部 VIP3 功能"},
    1: {"pages": "基础页面 + 市场/行业/领涨/快讯/龙虎榜/涨停梯队", "market": "交易日进阶数据开放"},
    2: {"pages": "进阶页面 + 板块资金/暗盘/情绪周期/国家队/AI新闻", "market": "交易日专业数据开放"},
    3: {"pages": "全站全部功能页面（含游资龙虎榜、产业链图谱、明天炒什么等）", "market": "全功能无限制 · 高额 AI 研判配额"},
    4: {"pages": "全站全部功能页面（历史永久/SVIP）", "market": "全功能尊享"},
}

logger = logging.getLogger(__name__)

# ── 登录安全配置 ──────────────────────────────────────────


# ── 会员方案（当前单方案：99 元/年，对应 VIP3 / 365 天） ───

MEMBER_PLANS = [
    {
        "id": "vip3",
        "vipLevel": 3,
        "title": "年度会员",
        "badge": "VIP3 · 全功能解锁",
        "price": "99",
        "unit": "/年",
        "dailyPriceHint": "折合仅约 ¥0.27/天",
        "durationDays": 365,
        "subtitle": "全年解锁全站核心投研数据、游资追踪与高额 AI 研判配额",
        "features": [
            "解锁全站全部 VIP 页面（游资龙虎榜、板块轮动、情绪周期、产业链图谱等）",
            "国家队持仓与动向、暗盘资金、多题材连板晋级看板全量开放",
            "每日高额 AI 研判调用配额（以系统后台实时配置为准）",
            "AI 新闻分析、个股深度诊断与首页 AI 盘面总结全开放",
            "有效期内再次兑换同级卡密，自动顺延叠加 365 天",
        ],
        "cardFeatures": [
            "解锁全站全部 VIP 页面（游资龙虎榜、板块轮动、情绪周期、产业链图谱等）",
            "国家队持仓与动向、暗盘资金、多题材连板晋级看板全量开放",
            "每日高额 AI 研判调用配额（以系统后台实时配置为准）",
            "AI 新闻分析、个股深度诊断与首页 AI 盘面总结全开放",
            "有效期内再次兑换同级卡密，自动顺延叠加 365 天",
        ],
        "isRecommend": True,
        "isSuperValue": False,
    },
]


class AuthService:
    """用户认证服务"""

    @property
    def _db(self):
        return get_async_db()

    # ── 试用特权与通用响应封装 ──────────────────────────

    async def _auto_grant_trial_if_eligible(self, user: dict) -> dict:
        """登录时补发已核验手机号尚未领取的新人试用。"""
        if not user.get("trial_claimed") and int(user.get("vip_level") or 0) <= 1:
            user.update(await self._db.grant_new_user_trial(int(user["id"])))
        return user

    def _build_user_response(self, user: dict) -> dict:
        """统一封装返回前端的用户信息模型，包含试用期动态提权和降级决议"""
        from core.utc_time import parse_utc_datetime
        from services.vip_service import VipService
        now = datetime.now(UTC).replace(tzinfo=None)
        # 1. 原始基础会员等级
        base_vip_level = user.get("vip_level", 0)
        vip_expire_at = parse_utc_datetime(user.get("vip_expire_at"))
        if vip_expire_at and now >= vip_expire_at:
            base_vip_level = 0

        # 2. 试用权限检查与提权
        trial_vip_level = user.get("trial_vip_level", 0)
        trial_expire_at = parse_utc_datetime(user.get("trial_expire_at"))
        is_trialing = False
        effective_vip_level = base_vip_level

        if trial_expire_at and now < trial_expire_at and trial_vip_level > base_vip_level:
            effective_vip_level = trial_vip_level
            is_trialing = True

        vip_info = VIP_LEVEL_MAP.get(effective_vip_level, VIP_LEVEL_MAP.get(0, {}))
        has_paid_vip = VipService.is_paid_vip_user({**user, "original_vip_level": base_vip_level})

        return {
            "id": user["id"],
            "username": user["username"],
            "phone": user.get("phone", ""),
            "email": user.get("email", ""),
            "vip_level": effective_vip_level,           # 动态计算后的有效等级
            "original_vip_level": base_vip_level,       # 保留原始等级供前端特殊展示
            "vip_name": vip_info.get("name", "VIP0"),
            "vip_expire_at": str(user.get("vip_expire_at")) if user.get("vip_expire_at") else None,
            "paid_vip_expire_at": str(user.get("paid_vip_expire_at")) if user.get("paid_vip_expire_at") else None,
            "has_paid_vip": has_paid_vip,
            "is_trialing": is_trialing,
            "trial_expire_at": trial_expire_at.replace(tzinfo=UTC).isoformat() if trial_expire_at else None,
            "referral_code": user.get("referral_code", ""),
            "invited_by_user_id": user.get("invited_by_user_id"),
            "is_active": bool(user.get("is_active", 1)),
            "created_at": str(user.get("created_at")) if user.get("created_at") else None,
            "last_login_at": str(user.get("last_login_at")) if user.get("last_login_at") else None,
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
        """生成零依赖多主题 SVG 拼图滑块验证码（动物/海洋/航天/风景/城市/金融 + 异形轮廓）"""
        import random
        from services.slider_svg_builder import (
            CANVAS_HEIGHT,
            CANVAS_WIDTH,
            PIECE_SIZE,
            build_slider_svg_pair,
        )

        width, height, piece_size = CANVAS_WIDTH, CANVAS_HEIGHT, PIECE_SIZE
        target_x = random.randint(92, width - piece_size - 16)
        target_y = random.randint(24, height - piece_size - 24)
        slider_id = uuid.uuid4().hex
        slider_challenge_cache.set(
            f"sl_{slider_id}",
            {"target_x": target_x, "target_y": target_y},
            ttl_seconds=180,
        )

        bg_image, piece_image, scene_name, shape_name = build_slider_svg_pair(target_x, target_y)
        return {
            "slider_id": slider_id,
            "bg_image": bg_image,
            "piece_image": piece_image,
            "scene": scene_name,
            "shape": shape_name,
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
                       slider_pass_token: Optional[str] = None,
                       agreed_terms: bool = False,
                       ip_address: Optional[str] = None,
                       invite_source: str = "manual") -> Dict[str, Any]:
        """用户注册（强制协议勾选与短信核验，校验推荐码并写入待激活推荐关系）"""
        if not agreed_terms:
            return {"success": False, "message": "请先阅读并同意《用户服务协议》与《隐私政策》"}
        if not phone or not sms_code:
            return {"success": False, "message": "请填写手机号并完成短信验证码核验"}

        from services.referral_service import referral_service
        if referral_service.is_virtual_phone(phone):
            return {"success": False, "message": "暂不支持虚拟运营商号段，请使用常用实名手机号"}

        if not self.consume_slider_pass_token(slider_pass_token):
            return {"success": False, "message": "滑块验证已失效，请重新完成拼图验证"}

        prechecked_inviter = None
        clean_invite_code = None
        if invite_code and str(invite_code).strip():
            precheck = await referral_service.precheck_manual_invite(invite_code, phone)
            if not precheck.get("success") and invite_source != "auto":
                return {"success": False, "message": precheck.get("message") or "推荐码无效或暂不可用"}
            prechecked_inviter = precheck.get("inviter")
            clean_invite_code = precheck.get("referral_code")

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
            phone_verified=True,
        )

        if not user_id:
            return {"success": False, "message": "注册失败，请稍后重试"}

        # 新用户按手机号终身台账发放 7 天试用
        await self._db.grant_new_user_trial(user_id)

        # 若携带有效推荐码，写入待激活推荐关系（首次登录成功时发奖）
        if prechecked_inviter and clean_invite_code and inspect.iscoroutinefunction(
            getattr(self._db, "create_pending_referral_tx", None)
        ):
            await referral_service.bind_pending_on_register(
                inviter_user_id=int(prechecked_inviter["id"]),
                invitee_user_id=int(user_id),
                referral_code=clean_invite_code,
                ip_address=ip_address,
            )

        activity_detail = "agreed_terms=true" + (f",invite_code={clean_invite_code}" if clean_invite_code else "")
        await self._db.log_user_activity(
            user_id=user_id,
            username=username,
            action_type="register",
            ip_address=ip_address,
            status="success",
            detail=activity_detail,
        )
        logger.info(
            f"新用户注册成功: {username} (id={user_id})"
            + (f", invite_code={clean_invite_code}" if clean_invite_code else "")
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

        # 7. 首次登录激活推荐奖励 + 自动发放试用特权 + 构造统一用户信息
        if inspect.iscoroutinefunction(getattr(self._db, "activate_referral_reward_tx", None)):
            from services.referral_service import referral_service
            act_res = await referral_service.activate_on_first_login(user, ip_address)
            if act_res.get("success"):
                refreshed = await self._db.get_user_by_username(user["username"])
                if refreshed:
                    user = refreshed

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
        invite_code: Optional[str] = None,
        invite_source: str = "manual",
        agreed_terms: bool = False,
    ) -> Dict[str, Any]:
        """验证码登录/自动注册（强制滑块验证，支持新用户自动注册推荐奖励）"""
        if not agreed_terms:
            return {"success": False, "message": "请先阅读并同意《用户服务协议》与《隐私政策》"}

        if not self.consume_slider_pass_token(slider_pass_token):
            return {"success": False, "message": "滑块验证已失效，请重新完成拼图验证"}

        from services.referral_service import referral_service
        if referral_service.is_virtual_phone(phone):
            return {"success": False, "message": "暂不支持虚拟运营商号段，请使用常用实名手机号"}

        # 1. 校验验证码
        error = await self._sms_error(phone, code, "login")
        if error:
            return {"success": False, "message": error}

        # 2. 查找用户
        user = await self._db.get_user_by_phone(phone)
        pending_created = False

        if not user:
            resolved_inviter = None
            clean_invite_code = None
            if invite_code and str(invite_code).strip():
                if invite_source == "manual":
                    precheck = await referral_service.precheck_manual_invite(invite_code, phone)
                    if not precheck.get("success"):
                        return {"success": False, "message": precheck.get("message") or "推荐码无效或暂不可用"}
                    resolved_inviter = precheck.get("inviter")
                    clean_invite_code = precheck.get("referral_code")
                else:
                    resolved_inviter = await referral_service.resolve_auto_invite(invite_code)
                    if resolved_inviter:
                        clean_invite_code = str(invite_code).strip().upper()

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
                phone_verified=True,
            )
            if not user_id:
                return {"success": False, "message": "注册失败，请稍后重试"}

            # 按手机号台账发放基础 7 天试用
            await self._db.grant_new_user_trial(user_id)

            # 先保存待激活关系。登录状态写入失败时，可在下一次成功登录后发奖。
            if resolved_inviter and clean_invite_code and inspect.iscoroutinefunction(
                getattr(self._db, "create_pending_referral_tx", None)
            ):
                pending = await referral_service.bind_pending_on_register(
                    inviter_user_id=int(resolved_inviter["id"]),
                    invitee_user_id=int(user_id),
                    referral_code=clean_invite_code,
                    ip_address=ip_address,
                    bind_source="sms",
                )
                pending_created = pending.get("success", False)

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
        if not await self._db.record_login(user["username"], session_id, user["password_hash"], verified_phone=phone):
            return {"success": False, "message": "登录状态保存失败，请重试", "unavailable": True}
        await self._db.log_user_activity(user_id=user["id"], username=user["username"], action_type="login", ip_address=ip_address, status="success")

        access_token = create_access_token(data={"sub": user["username"], "user_id": user["id"], "session_id": session_id})
        refresh_token = create_refresh_token(data={"sub": user["username"], "user_id": user["id"], "session_id": session_id})

        # 5. 仅在成功持久化会话后处理待激活奖励，新注册与登录重试均走同一事务。
        if (pending_created or user.get("invited_by_user_id")) and inspect.iscoroutinefunction(
            getattr(self._db, "activate_referral_reward_tx", None)
        ):
            act_res = await referral_service.activate_on_first_login(user, ip_address)
            if act_res.get("success"):
                refreshed = await self._db.get_user_by_phone(phone)
                if refreshed:
                    user = refreshed

        # 6. 老用户自动试用发放 + 统一响应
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

    async def save_user_avatar(
        self,
        user_id: int,
        username: str,
        avatar_key: str,
        content_type: str,
        image_data: bytes,
        avatar_url: str,
    ) -> bool:
        return await self._db.save_user_avatar(
            user_id=int(user_id),
            username=username,
            avatar_key=avatar_key,
            content_type=content_type,
            image_data=image_data,
            avatar_url=avatar_url,
        )

    async def get_user_avatar_by_key(self, avatar_key: str) -> Optional[Dict[str, Any]]:
        return await self._db.get_user_avatar_by_key(avatar_key)

    async def update_password(
        self,
        username: str,
        old_password: str,
        new_password: str,
        ip_address: Optional[str] = None,
    ) -> Dict[str, Any]:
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

        await self._db.log_user_activity(
            user_id=user["id"],
            username=username,
            action_type="password_update",
            ip_address=ip_address,
            status="success",
        )
        return {"success": True, "message": "修改密码成功"}

    @staticmethod
    def _mask_ip(raw_ip: str) -> str:
        ip = str(raw_ip or "").strip()
        if not ip:
            return "--"
        if "." in ip:
            parts = ip.split(".")
            if len(parts) == 4:
                return f"{parts[0]}.{parts[1]}.*.*"
        if ":" in ip:
            parts = [p for p in ip.split(":") if p]
            if len(parts) >= 2:
                return f"{parts[0]}:{parts[1]}:*"
        return ip

    async def get_user_security_logs(self, user_id: int, limit: int = 12) -> List[Dict[str, Any]]:
        """获取当前登录用户的近期安全操作日志（脱敏 IP，严格用户隔离）"""
        rows = await self._db.get_user_security_logs(int(user_id), limit=limit)
        action_labels = {
            "login": "账号登录",
            "logout": "退出登录",
            "register": "账号注册",
            "bind_phone": "换绑手机号",
            "password_reset": "短信重置密码",
            "password_update": "修改登录密码",
        }
        return [
            {
                "id": row.get("id"),
                "action_type": row.get("action_type", ""),
                "action_label": action_labels.get(row.get("action_type", ""), row.get("action_type") or "安全操作"),
                "ip_masked": self._mask_ip(row.get("ip_address", "")),
                "status": row.get("status", ""),
                "created_at": row.get("created_at", ""),
            }
            for row in rows
        ]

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

        ok = await self._db.update_user(
            username, {"phone": phone, "phone_verified_at": datetime.now(UTC).replace(tzinfo=None)},
        )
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

        # 动态读取当日 AI 配额与已用次数 + 休市日提权状态
        is_admin = bool(user_resp.get("is_admin")) or user_resp.get("role") == "admin"

        is_trialing = bool(user_resp.get("is_trialing"))
        if is_admin:
            display_vip_name = "管理员"
            display_user_level = "超级管理员"
            display_status_text = "全功能永久开放"
            validity = "永久"
            rights = {"pages": "全站全部功能页面（管理员权限）", "market": "全功能无限制 · AI 调用不限次数"}
        else:
            display_vip_name = user_resp["vip_name"]
            display_user_level = vip_info.get("user_level", "")
            display_status_text = vip_info.get("status", "")
            if is_trialing and user_resp.get("trial_expire_at"):
                validity = str(user_resp["trial_expire_at"])[:10]
            elif user_resp.get("vip_expire_at"):
                validity = str(user_resp["vip_expire_at"])[:10]
            elif vip_level > 0:
                validity = "永久"
            else:
                validity = "未开通"

        register_time = str(user_resp["created_at"])[:10] if user_resp.get("created_at") else ""

        is_trading_day = True
        effective_vip = 99 if is_admin else vip_level
        vip_quotas = {0: 5, 1: 20, 2: 50, 3: 100}
        ai_used = 0
        ai_limit = None
        gift_vip3_limit = 20
        is_paid_vip = is_admin
        try:
            from services.vip_service import VipService
            from services.ai_token_budget import get_effective_ai_runtime_config
            from stock_ai_system.trading_utils import shanghai_now

            is_trading_day = await VipService.is_trading_day_cached()
            effective_vip = await VipService.calculate_effective_vip_level(user_resp)
            runtime_cfg = await get_effective_ai_runtime_config(fail_closed=False)
            if isinstance(runtime_cfg, dict) and isinstance(runtime_cfg.get("vip_quotas"), dict):
                vip_quotas = {k: int(runtime_cfg["vip_quotas"].get(k, vip_quotas[k])) for k in (0, 1, 2, 3)}
            gift_vip3_limit = await VipService.get_gift_vip3_daily_quota()
            is_paid_vip = VipService.is_paid_vip_user(user_resp)
            if not is_admin:
                ai_limit = await VipService.resolve_ai_daily_quota(user_resp, effective_vip, vip_quotas)
            today_str = shanghai_now().strftime("%Y-%m-%d")
            ai_used = await self._db.get_user_ai_daily_used(int(user_resp["id"]), today_str, scope="global")
        except Exception as exc:
            logger.warning(f"获取会员 AI 配额信息失败: {type(exc).__name__}")
            if not is_admin:
                ai_limit = int(vip_quotas.get(effective_vip, vip_quotas[0]))

        is_holiday_boost = (not is_admin) and (not is_trading_day) and vip_level < 3

        return {
            "success": True,
            "data": {
                "phone": phone or "未绑定",
                "is_admin": is_admin,
                "vip_level": vip_level,
                "effective_vip_level": effective_vip,
                "is_paid_vip": is_paid_vip,
                "is_holiday_boost": is_holiday_boost,
                "is_trading_day": is_trading_day,
                "original_vip_level": user_resp.get("original_vip_level", 0),
                "vip_name": display_vip_name,
                "status_text": display_status_text,
                "user_level": display_user_level,
                "validity": validity,
                "email": user_resp["email"] or "未绑定",
                "register_time": register_time,
                "current_rights": rights,
                "is_trialing": False if is_admin else is_trialing,
                "trial_expire_at": None if is_admin else user_resp.get("trial_expire_at"),
                "referral_code": user_resp.get("referral_code", ""),
                "gift_vip3_limit": int(gift_vip3_limit),
                "ai_quota": {
                    "used": ai_used,
                    "limit": ai_limit,
                    "unlimited": is_admin,
                    "vip0_limit": int(vip_quotas[0]),
                    "vip3_limit": int(vip_quotas[3]),
                },
            },
        }

    async def get_member_redemptions(self, user_id: int, limit: int = 20) -> Dict[str, Any]:
        """按登录用户隔离返回脱敏后的卡密兑换记录"""
        rows = await self._db.get_user_cdk_redemptions(user_id=user_id, limit=limit)
        items = []
        for row in rows:
            raw_code = str(row.get("cdk_code") or "")
            if len(raw_code) > 8:
                masked = f"{raw_code[:4]}****{raw_code[-4:]}"
            elif len(raw_code) > 4:
                masked = f"{raw_code[:2]}****{raw_code[-2:]}"
            else:
                masked = "****"
            lv = int(row.get("vip_level") or 0)
            used_at = str(row.get("used_at") or "")[:19].replace("T", " ")
            items.append({
                "masked_code": masked,
                "vip_level": lv,
                "vip_name": VIP_LEVEL_MAP.get(lv, {}).get("name", f"VIP{lv}"),
                "duration_days": int(row.get("duration_days") or 0),
                "used_at": used_at,
            })
        return {"success": True, "data": items}

    # ── 获取会员方案 ──────────────────────────────────────

    async def get_member_plans(self) -> Dict[str, Any]:
        """获取会员方案列表"""
        return {"success": True, "data": MEMBER_PLANS}

    # ── 卡密核销 ──────────────────────────────────────────

    async def redeem_cdk(self, username: str, code: str) -> Dict[str, Any]:
        """用户核销卡密（含输入规范化、原子防并发与防降级校验）"""
        clean_code = (code or "").strip().upper()
        if not clean_code:
            return {"success": False, "message": "请输入有效的卡密"}

        cdk = await self._db.get_cdk_by_code(clean_code)
        if not cdk:
            return {"success": False, "message": "无效的卡密"}
        if cdk.get("is_used"):
            return {"success": False, "message": "该卡密已被使用"}

        user = await self._db.get_user_by_username(username)
        if not user:
            return {"success": False, "message": "用户不存在"}

        current_expire = user.get("vip_expire_at")
        tx_result = await self._db.redeem_cdk_transaction(user["id"], username, cdk, current_expire)

        if tx_result is True or (isinstance(tx_result, dict) and tx_result.get("success")):
            logger.info(f"用户 {username} 核销卡密成功，增加天数 {cdk['duration_days']}")
            return {"success": True, "message": f"兑换成功，成功激活 VIP{cdk['vip_level']}"}
        if isinstance(tx_result, dict) and tx_result.get("reason") == "downgrade":
            curr_lv = tx_result.get("current_level", 0)
            return {
                "success": False,
                "message": f"当前已是更高等级 VIP{curr_lv}，为避免降级暂不可兑换 VIP{cdk['vip_level']} 卡密",
            }
        if isinstance(tx_result, dict) and tx_result.get("reason") == "used":
            return {"success": False, "message": "该卡密已被使用"}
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

    # ── 用户个性化偏好持久化（按 user_id 严格隔离） ──────────────────────

    @staticmethod
    def _normalize_preferences(raw: Optional[Dict[str, Any]], has_record: bool) -> Dict[str, Any]:
        data = raw if isinstance(raw, dict) else {}
        favs = data.get("favorite_menus")
        clean_favs: List[str] = []
        seen_paths = set()
        if isinstance(favs, list):
            for p in favs:
                path = str(p or "").strip()
                if path and path.startswith("/") and len(path) <= 80 and path not in seen_paths:
                    seen_paths.add(path)
                    clean_favs.append(path)
                    if len(clean_favs) >= 12:
                        break

        recent = data.get("recent_stocks")
        clean_recent: List[Dict[str, str]] = []
        seen_codes = set()
        if isinstance(recent, list):
            for item in recent:
                if not isinstance(item, dict):
                    continue
                code = str(item.get("code") or "").strip()
                if len(code) == 6 and code.isdigit() and code not in seen_codes:
                    seen_codes.add(code)
                    clean_recent.append({
                        "code": code,
                        "name": str(item.get("name") or "").strip()[:40],
                    })
                    if len(clean_recent) >= 10:
                        break

        extra = data.get("extra") if isinstance(data.get("extra"), dict) else {}
        return {
            "has_record": has_record,
            "favorite_menus": clean_favs,
            "recent_stocks": clean_recent,
            "extra": extra,
        }

    async def get_user_preferences(self, user_id: int) -> Dict[str, Any]:
        """读取当前登录用户的个性化偏好"""
        raw = await self._db.get_user_preferences(int(user_id))
        return self._normalize_preferences(raw, has_record=(raw is not None))

    async def update_user_preferences(self, user_id: int, updates: Dict[str, Any]) -> Dict[str, Any]:
        """局部合并更新并持久化当前登录用户的个性化偏好"""
        uid = int(user_id)
        existing = await self._db.get_user_preferences(uid)
        merged: Dict[str, Any] = dict(existing) if isinstance(existing, dict) else {}

        if "favorite_menus" in updates and updates["favorite_menus"] is not None:
            merged["favorite_menus"] = list(updates["favorite_menus"])
        if "recent_stocks" in updates and updates["recent_stocks"] is not None:
            merged["recent_stocks"] = [
                item.model_dump() if hasattr(item, "model_dump") else dict(item)
                for item in updates["recent_stocks"]
            ]
        if "extra" in updates and updates["extra"] is not None:
            current_extra = merged.get("extra") if isinstance(merged.get("extra"), dict) else {}
            merged["extra"] = {**current_extra, **updates["extra"]}

        normalized = self._normalize_preferences(merged, has_record=True)
        persisted_payload = {
            "favorite_menus": normalized["favorite_menus"],
            "recent_stocks": normalized["recent_stocks"],
            "extra": normalized["extra"],
        }
        ok = await self._db.upsert_user_preferences(uid, persisted_payload)
        if not ok:
            return {"success": False, "message": "保存偏好设置失败"}
        return {"success": True, "data": normalized}
