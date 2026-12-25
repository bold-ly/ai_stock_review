"""
推荐拉新与防白嫖业务服务层

职责：
1. 推荐码预校验（最小披露，不泄露推荐人身份）。
2. 手机号 HMAC 台账计算、虚拟号段拦截、脱敏展示。
3. 注册校验、首次登录激活发奖、24 小时内补填绑定编排。
4. 个人中心邀请概览与脱敏记录查询。
"""
import logging
import math
from typing import Any, Dict, List, Optional

from core.referral_phone import VIRTUAL_CARRIER_PREFIXES, phone_ledger_hmac, verified_phone_ledger_hmac
from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)

_REASON_MESSAGES = {
    "disabled": "推荐活动暂未开启",
    "self_invite": "不能填写自己的推荐码",
    "mutual_invite": "双方不可互相推荐",
    "grace_expired": "已超过注册后补填时限",
    "already_bound": "当前账号已绑定过推荐人",
    "phone_already_rewarded": "该手机号已参与过新人推荐活动",
    "phone_verification_required": "请先通过短信验证当前手机号，再补填好友推荐码",
    "invalid_reward_ip": "暂无法确认当前网络，请稍后重试",
    "ip_limit_reached": "当前网络今日触发推荐奖励次数已达上限，请稍后再试",
    "inviter_disabled": "推荐码无效或暂不可用",
    "inviter_cooldown": "推荐码无效或暂不可用",
    "inviter_limit_reached": "推荐码无效或暂不可用",
    "inactive_user": "推荐码无效或暂不可用",
    "user_not_found": "推荐码无效或暂不可用",
}


class ReferralService:
    """推荐拉新服务"""

    @property
    def _db(self):
        return get_async_db()

    @staticmethod
    def is_virtual_phone(phone: Optional[str]) -> bool:
        cleaned = str(phone or "").strip()
        return len(cleaned) == 11 and cleaned[:3] in VIRTUAL_CARRIER_PREFIXES

    @staticmethod
    def mask_phone_or_name(phone: Optional[str], username: Optional[str]) -> str:
        raw_phone = str(phone or "").strip()
        if len(raw_phone) == 11 and raw_phone.isdigit():
            return f"{raw_phone[:3]}****{raw_phone[-4:]}"
        raw_name = str(username or "").strip()
        if len(raw_name) >= 5:
            return f"{raw_name[:2]}***{raw_name[-2:]}"
        if len(raw_name) >= 2:
            return f"{raw_name[0]}***"
        return "好友用户"

    @staticmethod
    def map_reason_message(reason: Optional[str]) -> str:
        return _REASON_MESSAGES.get(str(reason or ""), "推荐绑定未生效，请核对后重试")

    async def check_code_available(self, code: Optional[str]) -> Dict[str, Any]:
        """公开预校验推荐码是否可用（最小披露，仅返回 valid 布尔值）。"""
        clean = str(code or "").strip().upper()
        if not clean:
            return {"valid": False}
        cfg = await self._db.get_referral_config()
        if not cfg.get("enabled", True):
            return {"valid": False}
        inviter = await self._db.get_user_by_referral_code(clean)
        if not inviter or not int(inviter.get("is_active") or 0) or int(inviter.get("referral_disabled") or 0):
            return {"valid": False}
        cooldown_sec = max(0, int(cfg.get("inviter_cooldown_hours") or 0)) * 3600
        if cooldown_sec > 0 and int(inviter.get("age_seconds") or 0) < cooldown_sec:
            return {"valid": False}
        return {"valid": True}

    async def precheck_manual_invite(
        self,
        invite_code: Optional[str],
        phone: Optional[str],
    ) -> Dict[str, Any]:
        """注册前预校验手动输入的推荐码（防止错误码被静默放行）。"""
        clean = str(invite_code or "").strip().upper()
        if not clean:
            return {"success": True, "inviter": None}

        cfg = await self._db.get_referral_config()
        if not cfg.get("enabled", True):
            return {"success": False, "message": self.map_reason_message("disabled")}

        inviter = await self._db.get_user_by_referral_code(clean)
        if not inviter or not int(inviter.get("is_active") or 0) or int(inviter.get("referral_disabled") or 0):
            return {"success": False, "message": "推荐码无效或暂不可用"}

        cooldown_sec = max(0, int(cfg.get("inviter_cooldown_hours") or 0)) * 3600
        if cooldown_sec > 0 and int(inviter.get("age_seconds") or 0) < cooldown_sec:
            return {"success": False, "message": "推荐码无效或暂不可用"}

        ph = phone_ledger_hmac(phone)
        try:
            already_claimed = bool(ph and await self._db.has_phone_claimed_trial(ph))
        except Exception:
            return {"success": False, "message": "暂无法核验手机号的新人活动资格，请稍后重试"}
        if already_claimed:
            # 老手机号曾参与过活动时，仍可注册账号，但手动输码时明确提示无法再次触发推荐奖励
            return {"success": False, "message": "该手机号已参与过新人活动，暂不可叠加使用推荐码"}

        return {"success": True, "inviter": inviter, "referral_code": clean}

    async def resolve_auto_invite(self, invite_code: Optional[str]) -> Optional[Dict[str, Any]]:
        """解析 URL 自动带入的推荐码，无效时静默返回 None 不阻塞注册/登录。"""
        clean = str(invite_code or "").strip().upper()
        if not clean:
            return None
        cfg = await self._db.get_referral_config()
        if not cfg.get("enabled", True):
            return None
        inviter = await self._db.get_user_by_referral_code(clean)
        if not inviter or not int(inviter.get("is_active") or 0) or int(inviter.get("referral_disabled") or 0):
            return None
        return inviter

    async def bind_pending_on_register(
        self,
        *,
        inviter_user_id: int,
        invitee_user_id: int,
        referral_code: str,
        ip_address: Optional[str],
        bind_source: str = "register",
    ) -> Dict[str, Any]:
        return await self._db.create_pending_referral_tx(
            inviter_user_id=int(inviter_user_id),
            invitee_user_id=int(invitee_user_id),
            referral_code=referral_code,
            bind_source=bind_source,
            reward_ip=str(ip_address or ""),
        )

    async def activate_on_first_login(self, user: dict, ip_address: Optional[str]) -> Dict[str, Any]:
        """用户首次登录成功时，激活此前注册写入的 pending 推荐关系。"""
        if not user or user.get("id") is None:
            return {"success": False, "reason": "user_not_found"}
        return await self._db.activate_referral_reward_tx(
            invitee_user_id=int(user["id"]),
            reward_ip=str(ip_address or ""),
            inviter_user_id=None,
            bind_source="login",
            enforce_grace_window=False,
        )

    async def bind_manual_referral(
        self,
        *,
        current_user: dict,
        invite_code: str,
        ip_address: Optional[str],
    ) -> Dict[str, Any]:
        """已登录用户在注册后 24 小时内补填一次推荐码。"""
        clean = str(invite_code or "").strip().upper()
        if not clean:
            return {"success": False, "message": "请输入有效的推荐码"}

        cfg = await self._db.get_referral_config()
        if not cfg.get("enabled", True):
            return {"success": False, "message": self.map_reason_message("disabled")}

        inviter = await self._db.get_user_by_referral_code(clean)
        if not inviter:
            return {"success": False, "message": "推荐码无效或暂不可用"}
        if int(inviter["id"]) == int(current_user["id"]):
            return {"success": False, "message": self.map_reason_message("self_invite")}

        result = await self._db.activate_referral_reward_tx(
            invitee_user_id=int(current_user["id"]),
            reward_ip=str(ip_address or ""),
            inviter_user_id=int(inviter["id"]),
            referral_code=clean,
            bind_source="manual_bind",
            enforce_grace_window=True,
        )
        if not result.get("success"):
            return {"success": False, "message": self.map_reason_message(result.get("reason"))}

        return {
            "success": True,
            "message": f"绑定成功！已为您延长 {result['invitee_reward_days']} 天全功能体验，推荐人同步获赠 {result['inviter_reward_days']} 天",
            "data": result,
        }

    async def get_user_referral_summary(self, current_user: dict) -> Dict[str, Any]:
        """返回当前登录用户的专属推荐信息、补填资格与脱敏邀请记录。"""
        uid = int(current_user["id"])
        cfg = await self._db.get_referral_config(required=True)
        db_user = await self._db.get_user_by_id(uid)
        if not db_user:
            raise RuntimeError("推荐账号暂不可用")
        code = db_user.get("referral_code") or await self._db.ensure_user_referral_code(uid)
        if not code:
            raise RuntimeError("推荐码暂不可用")
        stats = await self._db.list_user_referral_records(uid, limit=30)

        age_seconds = int((db_user or {}).get("age_seconds") or 0)
        cooldown_sec = max(0, int(cfg.get("inviter_cooldown_hours") or 0)) * 3600
        grace_sec = max(0, int(cfg.get("bind_grace_hours") or 0)) * 3600
        max_rewards = int(cfg.get("max_rewards_per_user") or 0)
        rewarded_count = int(stats.get("rewarded_count") or 0)
        issued_count = int(stats.get("issued_count", rewarded_count) or 0)

        referral_disabled = bool((db_user or {}).get("referral_disabled"))
        inviter_ready = (not referral_disabled) and (age_seconds >= cooldown_sec)
        cooldown_remaining_hours = (
            math.ceil((cooldown_sec - age_seconds) / 3600)
            if (not referral_disabled and age_seconds < cooldown_sec)
            else 0
        )

        already_invited = (db_user or {}).get("invited_by_user_id") is not None
        within_bind_window = (
            bool(cfg.get("enabled", True))
            and (not already_invited)
            and age_seconds <= grace_sec
        )
        requires_verified_phone = within_bind_window and not verified_phone_ledger_hmac(db_user or {})
        can_bind_referral = within_bind_window and not requires_verified_phone
        bind_remaining_hours = (
            max(1, math.ceil((grace_sec - age_seconds) / 3600))
            if can_bind_referral and grace_sec > age_seconds
            else 0
        )

        masked_records: List[Dict[str, Any]] = []
        for row in stats.get("records") or []:
            created_str = str(row.get("created_at") or "")[:19].replace("T", " ")
            rewarded_str = str(row.get("rewarded_at") or "")[:19].replace("T", " ")
            masked_records.append({
                "id": int(row["id"]),
                "invitee_display": self.mask_phone_or_name(
                    row.get("invitee_phone"),
                    row.get("invitee_username"),
                ),
                "status": str(row.get("status") or ""),
                "reward_days": int(row.get("inviter_reward_days") or 0),
                "created_at": created_str,
                "rewarded_at": rewarded_str or None,
            })

        return {
            "enabled": bool(cfg.get("enabled", True)),
            "referral_code": code,
            "inviter_reward_days": int(cfg.get("inviter_reward_days") or 7),
            "invitee_reward_days": int(cfg.get("invitee_reward_days") or 3),
            "max_rewards_per_user": max_rewards,
            "remaining_reward_slots": max(0, max_rewards - issued_count) if max_rewards > 0 else None,
            "rewarded_count": rewarded_count,
            "total_reward_days": int(stats.get("total_reward_days") or 0),
            "referral_disabled": referral_disabled,
            "inviter_ready": inviter_ready,
            "cooldown_remaining_hours": cooldown_remaining_hours,
            "already_invited": already_invited,
            "bind_status": db_user.get("referral_bind_status"),
            "can_bind_referral": can_bind_referral,
            "bind_requires_verified_phone": requires_verified_phone,
            "bind_remaining_hours": bind_remaining_hours,
            "records": masked_records,
        }


referral_service = ReferralService()
