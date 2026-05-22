"""
核心龙头服务
提供核心龙头识别与缓存功能
"""
import sys
import os
import logging
from datetime import datetime, date
from typing import Optional, Dict, Any, List

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.get_core_leader import get_core_leaders

logger = logging.getLogger(__name__)


class CoreLeaderService:
    """核心龙头服务"""

    def __init__(self):
        try:
            from stock_ai_system.db_manager import DatabaseManager
            self.db_manager = DatabaseManager()
        except Exception:
            self.db_manager = None
            logger.warning("DatabaseManager 不可用")

    def get_analysis(self, retry_count: int = 3, trade_date: str = None) -> Optional[Dict[str, Any]]:
        """
        获取核心龙头分析数据

        参数:
            retry_count: 重试次数
            trade_date: 查询日期 (YYYY-MM-DD)，不指定则实时获取

        返回:
            dict: 龙头分析数据
        """
        # 指定日期 → 从数据库查询
        if trade_date:
            return self._get_by_date(trade_date)

        # 当日 → 实时拉取
        return self._do_fetch(retry_count)

    def _get_by_date(self, trade_date: str) -> Optional[Dict[str, Any]]:
        """从数据库获取历史龙头数据"""
        if not self.db_manager:
            return None
        try:
            target_date = datetime.strptime(trade_date, "%Y-%m-%d").date()
            result = self.db_manager.get_core_leader(trade_date=target_date)
            if result:
                result["from_cache"] = True
            return result
        except Exception as e:
            logger.warning(f"从数据库获取核心龙头失败: {e}")
            return None

    def _do_fetch(self, retry_count: int = 3) -> Optional[Dict[str, Any]]:
        """实时获取龙头数据并入库"""
        logger.info("开始获取核心龙头数据...")
        data = get_core_leaders(retry_count)

        if not data or not data.get("leaders"):
            logger.warning("未获取到核心龙头数据")
            # 尝试从数据库获取今日已有数据
            if self.db_manager:
                today = date.today()
                cached = self.db_manager.get_core_leader(trade_date=today)
                if cached:
                    cached["from_cache"] = True
                    return cached
            return None

        # 入库
        if self.db_manager:
            try:
                self.db_manager.save_core_leader(data)
                logger.info(f"核心龙头数据已入库: {len(data.get('leaders', []))} 只")
            except Exception as e:
                logger.warning(f"保存核心龙头数据失败: {e}")

        data["from_cache"] = False
        return data
