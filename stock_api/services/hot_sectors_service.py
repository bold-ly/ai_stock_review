"""
热点题材板块服务
提供获取同花顺全量概念板块数据的方法
"""
import sys
import os
import logging
from datetime import datetime, date
from typing import Optional, List, Dict, Any

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.db_manager import DatabaseManager

logger = logging.getLogger(__name__)


class HotSectorsService:
    """热点题材板块服务"""

    def __init__(self):
        try:
            self.db_manager = DatabaseManager()
        except Exception:
            self.db_manager = None
            logger.warning("DatabaseManager 不可用")

    def get_sectors(self, trade_date: str = None, limit: int = 50) -> Optional[List[Dict[str, Any]]]:
        """
        获取热点题材板块数据

        参数:
            trade_date: 日期 (YYYY-MM-DD)，不指定则用今日
            limit: 返回数量

        返回:
            list: 板块数据列表
        """
        if not self.db_manager:
            return None

        try:
            if trade_date:
                target_date = datetime.strptime(trade_date, "%Y-%m-%d").date()
            else:
                target_date = datetime.now().date()

            return self.db_manager.get_hot_sectors(
                trade_date=target_date,
                limit=limit
            )
        except Exception as e:
            logger.warning(f"获取热点板块数据失败: {e}")
            return None

    def trigger_analysis(self) -> bool:
        """
        触发全量分析（同步，耗时较长）

        返回:
            bool: 是否成功
        """
        try:
            from stock_ai_system.get_hot_sectors import analyze_hot_sectors
            result = analyze_hot_sectors()
            return result is not None and len(result) > 0
        except Exception as e:
            logger.error(f"热点板块分析失败: {e}")
            return False

    def get_available_dates(self, limit: int = 60) -> List[str]:
        """获取数据库中有数据的日期列表"""
        if not self.db_manager:
            return []
        try:
            conn = self.db_manager.get_connection()
            cursor = conn.cursor()
            cursor.execute(
                "SELECT DISTINCT trade_date FROM hot_sectors ORDER BY trade_date DESC LIMIT %s",
                (limit,),
            )
            dates = [str(row[0]) for row in cursor.fetchall()]
            cursor.close()
            conn.close()
            return dates
        except Exception as e:
            logger.warning(f"获取可用日期失败: {e}")
            return []
