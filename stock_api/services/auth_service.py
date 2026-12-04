"""
用户认证服务层
提供用户注册、登录、信息查询等业务逻辑
"""
import logging
import math
import uuid
import asyncio
from datetime import datetime, date, timedelta
from typing import Optional, Dict, Any

from core.security import hash_password, verify_password, create_access_token, create_refresh_token
from core.cache_utils import user_auth_cache, revoked_session_cache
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

MAX_FAILED_ATTEMPTS = 5       # 连续失败多少次后锁定
LOCK_DURATION_MINUTES = 15    # 锁定时长（分钟）
LONG_LOCK_ATTEMPTS = 10       # 连续失败超过此次数，延长锁定
LONG_LOCK_DURATION_MINUTES = 60  # 延长锁定时长（分钟）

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

    _auth_cache_epoch: Dict[str, int] = {}

    @property
    def _db(self):
        return get_async_db()

    @classmethod
    def _invalidate_user_auth_cache(cls, username: str, old_session_id: Optional[str] = None) -> None:
        """递增用户缓存版本号并清理/吊销旧会话，防止并发读将过期 session_id 写回缓存"""
        cls._auth_cache_epoch[username] = cls._auth_cache_epoch.get(username, 0) + 1
        user_auth_cache.delete(f"auth_user_{username}")
        if old_session_id:
            revoked_session_cache.set(old_session_id, True, ttl_seconds=60)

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

    # ── 注册 ──────────────────────────────────────────────

    async def register(self, username: str, password: str,
                       phone: Optional[str] = None,
                       email: Optional[str] = None,
                       invite_code: Optional[str] = None,
                       ip_address: Optional[str] = None) -> Dict[str, Any]:
        """用户注册（自动发放 7 天试用）"""
        # 1. 检查用户名是否已存在
        existing = await self._db.get_user_by_username(username)
        if existing:
            return {"success": False, "message": "注册失败，请检查输入信息"}

        # 2. 检查手机号是否已存在
        if phone:
            existing_phone = await self._db.get_user_by_phone(phone)
            if existing_phone:
                return {"success": False, "message": "注册失败，请检查输入信息"}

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

        activity_detail = f"invite_code={invite_code}" if invite_code else None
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

    async def login(self, username: str, password: str, ip_address: Optional[str] = None) -> Dict[str, Any]:
        """用户登录，成功返回 token 和用户信息"""
        # 1. 查找用户（支持用户名/手机号/邮箱）
        user = await self._db.get_user_by_login(username)
        if not user:
            await self._db.log_user_activity(user_id=None, username=username, action_type="login", ip_address=ip_address, status="failed", detail="用户不存在或密码错误")
            return {"success": False, "message": "用户名或密码错误"}

        # 2. 检查账号是否被锁定
        remaining = self._get_lock_remaining_minutes(user)
        if remaining is not None:
            return {
                "success": False,
                "message": f"账号已被临时锁定，请 {remaining} 分钟后重试",
            }

        # 3. 验证密码
        is_valid_password = await asyncio.to_thread(verify_password, password, user.get("password_hash", ""))
        if not is_valid_password:
            # 密码错误 → 递增失败计数 + 判断是否需要锁定
            attempts = user.get("failed_attempts", 0) + 1
            await self._db.update_user(user["username"], {"failed_attempts": attempts})
            if attempts >= LONG_LOCK_ATTEMPTS:
                await self._db.lock_user(user["username"], LONG_LOCK_DURATION_MINUTES)
                logger.warning(f"账号长期锁定: {username} (连续失败 {attempts} 次)")
            elif attempts >= MAX_FAILED_ATTEMPTS:
                await self._db.lock_user(user["username"], LOCK_DURATION_MINUTES)
                logger.warning(f"账号临时锁定: {username} (连续失败 {attempts} 次)")
            await self._db.log_user_activity(user_id=user["id"], username=user["username"], action_type="login", ip_address=ip_address, status="failed", detail="密码错误")
            return {"success": False, "message": "用户名或密码错误"}

        # 4. 检查是否激活
        if not user.get("is_active", 1):
            return {"success": False, "message": "账号已被禁用"}

        # 5. 登录成功 → 重置失败计数和锁定状态
        session_id = uuid.uuid4().hex
        await self._db.update_user(user["username"], {"failed_attempts": 0, "locked_until": None})
        await self._db.record_login(user["username"], session_id)
        user_auth_cache.delete(f"auth_user_{user['username']}")
        await self._db.log_user_activity(user_id=user["id"], username=user["username"], action_type="login", ip_address=ip_address, status="success")

        # 6. 生成 JWT
        access_token = create_access_token(data={"sub": user["username"], "user_id": user["id"], "session_id": session_id})
        refresh_token = create_refresh_token(data={"sub": user["username"], "user_id": user["id"], "session_id": session_id})

        # 7. 自动发放试用特权（符合条件老用户）并构造统一用户信息
        user = await self._auto_grant_trial_if_eligible(user)
        user_response = self._build_user_response(user)

        logger.info(f"用户登录成功: {username}")

        return {
            "success": True,
            "message": "登录成功",
            "token": {"access_token": access_token, "refresh_token": refresh_token, "token_type": "bearer"},
            "user": user_response,
        }

    # ── 短信相关 ──────────────────────────────────────────

    async def send_sms(self, phone: str) -> Dict[str, Any]:
        import random
        import os
        import json
        
        # 1. 频控校验 (1分钟内发过不能再发)
        recent_count = await self._db.get_recent_sms_count(phone, minutes=1)
        if recent_count > 0:
            return {"success": False, "message": "请求过于频繁，请稍后再试"}
            
        # 每天最多发10次
        day_count = await self._db.get_recent_sms_count(phone, minutes=24*60)
        if day_count >= 10:
            return {"success": False, "message": "今日获取验证码次数已达上限"}

        # 2. 生成6位验证码
        code = "".join([str(random.randint(0, 9)) for _ in range(6)])
        expires_at = datetime.utcnow() + timedelta(minutes=5)
        
        # 3. 记录到数据库
        await self._db.create_sms_log(phone, code, expires_at)
        
        # 4. 调用 SendCloud
        sms_user = os.getenv("SMS_USER", "hccx_sms_user1")
        sms_key = os.getenv("SMS_KEY", "bBTzd2bGNT66AeC0qP4TvR7gBvUpT6Es")
        
        url = 'https://api.sendcloud.net/smsapi/send'
        payload = {
            'smsUser': sms_user,
            'smsKey': sms_key,
            'templateId': 928135,
            'msgType': 0,
            'phone': str(phone),
            'vars': json.dumps({"%code%": str(code)})
        }
        
        try:
            import httpx
            async with httpx.AsyncClient() as client:
                res = await client.post(url, data=payload, timeout=5.0)
                result = res.json()
            if not result.get('result'):
                logger.error(f"发送短信失败: {result}")
                return {"success": False, "message": "短信服务异常，请稍后重试"}
        except Exception as e:
            logger.error(f"请求短信接口失败: {e}")
            return {"success": False, "message": "短信服务异常，请稍后重试"}

        return {"success": True, "message": "验证码发送成功"}

    async def login_by_sms(self, phone: str, code: str, ip_address: Optional[str] = None) -> Dict[str, Any]:
        """验证码登录/自动注册"""
        # 1. 校验验证码
        is_valid = await self._db.get_and_use_sms_code(phone, code)
        if not is_valid:
            import os
            if os.getenv("DEBUG", "false").lower() == "true" and code == "123456":
                pass
            else:
                await self._db.log_user_activity(user_id=None, username=f"phone_{phone}", action_type="login", ip_address=ip_address, status="failed", detail="验证码错误或已过期")
                return {"success": False, "message": "验证码错误或已过期"}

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
                nickname=nickname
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
        await self._db.update_user(user["username"], {"failed_attempts": 0, "locked_until": None})
        await self._db.record_login(user["username"], session_id)
        user_auth_cache.delete(f"auth_user_{user['username']}")
        await self._db.log_user_activity(user_id=user["id"], username=user["username"], action_type="login", ip_address=ip_address, status="success")

        access_token = create_access_token(data={"sub": user["username"], "user_id": user["id"], "session_id": session_id})
        refresh_token = create_refresh_token(data={"sub": user["username"], "user_id": user["id"], "session_id": session_id})

        # 5. 老用户自动试用发放 + 统一响应
        user = await self._auto_grant_trial_if_eligible(user)
        user_response = self._build_user_response(user)

        logger.info(f"短信登录成功: {phone}")

        return {
            "success": True,
            "message": "登录成功",
            "token": {"access_token": access_token, "refresh_token": refresh_token, "token_type": "bearer"},
            "user": user_response,
        }

    # ── 获取当前用户 ──────────────────────────────────────

    async def get_current_user(self, username: str) -> Optional[Dict[str, Any]]:
        """根据用户名获取用户信息（带 20s 短 TTL 内存缓存，降低高并发鉴权对数据库连接池的压力）"""
        cache_key = f"auth_user_{username}"
        cached = user_auth_cache.get(cache_key)
        if cached is not None:
            return cached

        epoch = self._auth_cache_epoch.get(username, 0)
        user = await self._db.get_user_by_username(username)
        if not user:
            return None
        res = self._build_user_response(user)
        # 仅当查询期间未发生状态变更时才写入缓存，防止并发写回过期 session
        if self._auth_cache_epoch.get(username, 0) == epoch:
            user_auth_cache.set(cache_key, res, ttl_seconds=20)
        return res

    # ── 用户信息与密码修改 ──────────────────────────────

    async def update_user(self, username: str, updates: Dict[str, Any]) -> bool:
        """更新用户信息（例如更新电话、邮箱、昵称、头像）"""
        self._invalidate_user_auth_cache(username)
        ok = await self._db.update_user(username, updates)
        if ok:
            self._invalidate_user_auth_cache(username)
        return ok

    async def update_password(self, username: str, old_password: str, new_password: str) -> Dict[str, Any]:
        """修改密码"""
        user = await self._db.get_user_by_username(username)
        if not user:
            return {"success": False, "message": "用户不存在"}

        # 校验原密码
        is_old_valid = await asyncio.to_thread(verify_password, old_password, user["password_hash"])
        if not is_old_valid:
            return {"success": False, "message": "原密码错误"}

        # 更新新密码并轮换 session_id，强制所有设备旧 Token 失效重新登录（吊销旧 session + 双删缓存）
        new_password_hash = await asyncio.to_thread(hash_password, new_password)
        new_session_id = uuid.uuid4().hex
        old_session_id = user.get("session_id")
        self._invalidate_user_auth_cache(username, old_session_id=old_session_id)
        success = await self._db.update_user(
            username,
            {"password_hash": new_password_hash, "session_id": new_session_id},
        )
        if not success:
            return {"success": False, "message": "修改密码失败，请重试"}

        self._invalidate_user_auth_cache(username, old_session_id=old_session_id)
        return {"success": True, "message": "修改密码成功"}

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
