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
        获取热点题材板块数据（优先读分析数据，fallback 到实时快照）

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

            # 优先读分析数据
            result = self.db_manager.get_hot_sectors(
                trade_date=target_date,
                limit=limit
            )
            # 分析数据为空则尝试读实时快照
            if not result:
                result = self.db_manager.get_concept_board_snapshot(
                    trade_date=target_date,
                    limit=limit
                )
            return result
        except Exception as e:
            logger.warning(f"获取热点板块数据失败: {e}")
            return None

    def get_concept_board_realtime(
        self,
        sort_field: str = "f3",
        page: int = 1,
        page_size: int = 200,
        save_to_db: bool = True,
    ) -> Dict[str, Any]:
        """
        获取概念板块实时行情（直接从东方财富API）

        参数:
            sort_field: 排序字段，默认 f3（涨跌幅）
            page: 页码
            page_size: 每页条数
            save_to_db: 是否同时存入数据库

        返回:
            {items: [...], total: int, tradeDate: str}
        """
        try:
            from stock_ai_system.eastmoney_api import fetch_concept_board_snapshot

            result = fetch_concept_board_snapshot(
                sort_field=sort_field,
                page=page,
                page_size=page_size,
            )

            items = result.get("items", [])

            # 按涨跌幅降序排列，生成排名
            items.sort(key=lambda x: x.get("changePct", 0), reverse=True)

            # 存入数据库
            if save_to_db and self.db_manager and items:
                trade_date = datetime.now().date()
                self.db_manager.save_concept_board_snapshot(
                    items=items,
                    trade_date=trade_date,
                )

            return {
                "items": items,
                "total": result.get("total", len(items)),
                "tradeDate": datetime.now().strftime("%Y-%m-%d"),
            }
        except Exception as e:
            logger.error(f"获取概念板块实时行情失败: {e}")
            return {"items": [], "total": 0, "tradeDate": ""}

    def get_concept_board_history(
        self, trade_date: str = None, limit: int = 200
    ) -> Dict[str, Any]:
        """
        从数据库获取概念板块历史快照

        参数:
            trade_date: 日期 (YYYY-MM-DD)，不指定则用今日
            limit: 返回数量

        返回:
            {items: [...], total: int, tradeDate: str}
        """
        if not self.db_manager:
            return {"items": [], "total": 0, "tradeDate": ""}

        try:
            if trade_date:
                target_date = datetime.strptime(trade_date, "%Y-%m-%d").date()
            else:
                target_date = datetime.now().date()

            items = self.db_manager.get_concept_board_snapshot(
                trade_date=target_date,
                limit=limit,
            )

            return {
                "items": items,
                "total": len(items),
                "tradeDate": str(target_date),
            }
        except Exception as e:
            logger.warning(f"获取概念板块历史数据失败: {e}")
            return {"items": [], "total": 0, "tradeDate": ""}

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
        """获取数据库中有数据的日期列表（含分析数据和实时快照）"""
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
