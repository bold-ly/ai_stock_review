"""
北向资金净流入服务
"""
import sys
import os
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)


class NorthFlowService:
    """北向资金净流入服务"""

    @property
    def db_manager(self):
        return get_async_db()

    async def get_flow_data(self, days: int = 30) -> Optional[List[Dict[str, Any]]]:
        """获取最近N天的北向资金数据"""
        if not self.db_manager:
            return None
        try:
            return await self.db_manager.get_north_flow_data(days=days)
        except Exception as e:
            logger.warning(f"获取北向资金数据失败: {e}")
            return None

    def trigger_analysis(self) -> bool:
        """触发北向资金数据抓取"""
        try:
            from stock_ai_system.get_north_flow import analyze_north_flow
            result = analyze_north_flow(days=30)
            return result is not None and len(result) > 0
        except Exception as e:
            logger.error(f"北向资金分析失败: {e}")
            return False

    async def get_today_flow(self) -> Optional[Dict[str, Any]]:
        """获取最新一天北向资金数据"""
        data = await self.get_flow_data(days=1)
        if data and len(data) > 0:
            return data[-1]
        return None
