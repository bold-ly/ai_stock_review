import httpx
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class VipService:
    """
    VIP 会员业务逻辑服务层
    处理会员等级计算、节假日提权等核心业务规则
    """
    _TODAY_IS_TRADING_DAY = True
    _LAST_CHECK_DATE = None
    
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
