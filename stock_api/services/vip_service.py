import asyncio
import inspect
import httpx
import logging
import time
from datetime import datetime
from typing import Any, Dict, Optional
from core.utc_time import parse_utc_datetime

logger = logging.getLogger(__name__)

_GIFT_QUOTA_CACHE: Dict[str, Any] = {"ts": 0.0, "val": None}
DEFAULT_GIFT_VIP3_DAILY_QUOTA = 20


class VipService:
    """
    VIP 会员业务逻辑服务层
    处理会员等级计算、节假日提权与付费/赠送配额区分等核心业务规则
    """
    _TODAY_IS_TRADING_DAY = True
    _LAST_CHECK_DATE = None

    _parse_utc_dt = staticmethod(parse_utc_datetime)

    @classmethod
    def invalidate_gift_quota_cache(cls) -> None:
        _GIFT_QUOTA_CACHE["ts"] = 0.0
        _GIFT_QUOTA_CACHE["val"] = None

    @classmethod
    async def get_gift_vip3_daily_quota(cls) -> int:
        """读取后台配置的试用/推荐获赠 VIP3 每日 AI 配额（10 秒轻量缓存）。"""
        now_m = time.monotonic()
        if _GIFT_QUOTA_CACHE["val"] is not None and (now_m - _GIFT_QUOTA_CACHE["ts"]) < 10.0:
            return int(_GIFT_QUOTA_CACHE["val"])
        quota = DEFAULT_GIFT_VIP3_DAILY_QUOTA
        try:
            from stock_ai_system.db_manager_async import get_async_db
            db = get_async_db()
            get_cfg = getattr(db, "get_referral_config", None)
            if inspect.iscoroutinefunction(get_cfg):
                async with asyncio.timeout(3.0):
                    cfg = await get_cfg()
                if isinstance(cfg, dict) and cfg.get("gift_vip3_daily_quota") is not None:
                    quota = max(0, int(cfg["gift_vip3_daily_quota"]))
        except Exception:
            pass
        _GIFT_QUOTA_CACHE["ts"] = now_m
        _GIFT_QUOTA_CACHE["val"] = quota
        return quota

    @classmethod
    def is_paid_vip_user(cls, user: Optional[dict]) -> bool:
        """判断用户当前是否具备有效付费/卡密 VIP3+（或管理员）权限。"""
        if not isinstance(user, dict):
            return False
        if bool(user.get("is_admin")) or user.get("role") == "admin":
            return True
        now = datetime.utcnow()
        raw_vip = int(user.get("original_vip_level", user.get("vip_level", 0)) or 0)
        vip_exp = cls._parse_utc_dt(user.get("vip_expire_at"))
        if raw_vip >= 4 and (vip_exp is None or vip_exp > now):
            return True
        paid_exp = cls._parse_utc_dt(user.get("paid_vip_expire_at"))
        return bool(raw_vip >= 3 and paid_exp is not None and paid_exp > now)

    @classmethod
    async def resolve_ai_daily_quota(
        cls,
        user: Optional[dict],
        effective_vip: int,
        vip_quotas: Dict[int, int],
    ) -> int:
        """
        根据真实付费基线计算每日 AI 配额：
        - 管理员/SVIP4/有效期内付费 VIP3 -> vip_quotas[3]（默认 100）
        - 非付费 VIP3（新人试用/推荐获赠/休市日体验）-> gift_vip3_daily_quota（默认 20，不低于已购 VIP1/2 配额）
        """
        if effective_vip != 3 or cls.is_paid_vip_user(user):
            return int(vip_quotas.get(effective_vip, vip_quotas.get(0, 5)))

        now = datetime.utcnow()
        raw_vip = int((user or {}).get("original_vip_level", (user or {}).get("vip_level", 0)) or 0)
        paid_exp = cls._parse_utc_dt((user or {}).get("paid_vip_expire_at"))
        base_paid_vip = raw_vip if (raw_vip in (1, 2) and paid_exp is not None and paid_exp > now) else 0
        gift_quota = await cls.get_gift_vip3_daily_quota()
        return max(int(vip_quotas.get(base_paid_vip, 0)), gift_quota)
    
    @classmethod
    async def is_trading_day_cached(cls) -> bool:
        """调用外部API判断交易日（业务逻辑）"""
        today_str = datetime.now().strftime("%Y-%m-%d")
        if cls._LAST_CHECK_DATE != today_str:
            try:
                url = f"http://timor.tech/api/holiday/info/{today_str}"
                async with httpx.AsyncClient() as client:
                    resp = await client.get(url, timeout=3.0)
                    data = resp.json()
                    cls._TODAY_IS_TRADING_DAY = (data.get("type", {}).get("type", 0) == 0)
            except Exception as e:
                logger.warning(f"获取节假日API失败: {e}，默认按工作日判断")
                cls._TODAY_IS_TRADING_DAY = datetime.now().weekday() < 5
            cls._LAST_CHECK_DATE = today_str
            
        return cls._TODAY_IS_TRADING_DAY

    @classmethod
    async def calculate_effective_vip_level(cls, current_user: dict) -> int:
        """纯业务计算逻辑：计算用户的最终有效VIP等级"""
        # 1. 超级管理员特权：全局豁免，直接赋予最高虚拟等级（如 99）
        if current_user.get("is_admin"):
            return 99
            
        # 2. 从 auth_service 获取的 current_user 已经包含了试用期提权
        # 且已在 _build_user_response 内部处理了过期降级逻辑，因此直接复用即可
        base_level = current_user.get("vip_level", 0)
            
        # 3. 休市日提权业务规则
        if not await cls.is_trading_day_cached():
            return max(base_level, 3) 
            
        return base_level
