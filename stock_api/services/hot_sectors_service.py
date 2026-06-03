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
        page: int = 1,
        page_size: int = 500,
        save_to_db: bool = True,
    ) -> Dict[str, Any]:
        """
        获取概念板块多日行情（今日/5日/10日涨跌幅+资金流，合并3次API调用）
        并发拉取所有板块成分股，提取领涨股(前4)和领跌股(后4)

        参数:
            page: 页码（忽略，始终返回全部）
            page_size: 每页条数
            save_to_db: 是否存入 concept_board_daily 表

        返回:
            {items: [...], total: int, tradeDate: str}
        """
        try:
            from stock_ai_system.eastmoney_api import fetch_board_multi_day, fetch_all_boards_leader_laggard

            result = fetch_board_multi_day()
            items = result.get("items", [])

            # 并发拉取所有板块成分股，提取领涨/领跌股前四后四
            if items:
                logger.info(f"开始拉取 {len(items)} 个板块的成分股领涨/领跌数据...")
                leader_laggard_map = fetch_all_boards_leader_laggard(items, max_workers=10)

                # 合并到每个 item
                for item in items:
                    code = item.get("sectorCode", "")
                    stocks = leader_laggard_map.get(code, {})
                    item["leaderStocks"] = stocks.get("leaderStocks", [])
                    item["laggardStocks"] = stocks.get("laggardStocks", [])

                    # 向后兼容：同步更新单字段
                    if item["leaderStocks"]:
                        item["leaderStock"] = item["leaderStocks"][0]["name"]
                        item["leaderCode"] = item["leaderStocks"][0]["code"]
                        item["leaderChange"] = item["leaderStocks"][0]["changePct"]
                    if item["laggardStocks"]:
                        item["laggardStock"] = item["laggardStocks"][0]["name"]
                        item["laggardCode"] = item["laggardStocks"][0]["code"]
                        item["laggardChange"] = item["laggardStocks"][0]["changePct"]

                # 存入新表
                trade_date = datetime.now().date()
                if save_to_db and self.db_manager:
                    self.db_manager.save_concept_board_daily(
                        items=items,
                        trade_date=trade_date,
                    )
                    self.db_manager.save_board_leader_stocks_batch(
                        leader_laggard_map, trade_date
                    )

            return {
                "items": items,
                "total": result.get("total", len(items)),
                "tradeDate": datetime.now().strftime("%Y-%m-%d"),
            }
        except Exception as e:
            logger.error(f"获取概念板块多日行情失败: {e}")
            return {"items": [], "total": 0, "tradeDate": ""}

    def get_concept_board_history(
        self, trade_date: str = None, window: str = "今日", limit: int = 500
    ) -> Dict[str, Any]:
        """
        从 concept_board_daily 表获取概念板块历史快照
        同时从 board_leader_stocks 读取领涨/领跌股前四后四

        参数:
            trade_date: 日期 (YYYY-MM-DD)，不指定则用今日
            window: "今日" / "5日" / "10日"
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

            items = self.db_manager.get_concept_board_daily(
                trade_date=target_date,
                window=window,
                limit=limit,
            )

            # 读取领涨/领跌股前四后四
            if items:
                leader_map = self.db_manager.get_board_leader_stocks(
                    trade_date=target_date
                )
                for item in items:
                    code = item.get("sectorCode", "")
                    stocks = leader_map.get(code, {})
                    item["leaderStocks"] = stocks.get("leaderStocks", [])
                    item["laggardStocks"] = stocks.get("laggardStocks", [])

            return {
                "items": items,
                "total": len(items),
                "tradeDate": str(target_date),
                "window": window,
            }
        except Exception as e:
            logger.warning(f"获取概念板块历史数据失败: {e}")
            return {"items": [], "total": 0, "tradeDate": ""}

    def get_board_stocks(self, board_code: str) -> Dict[str, Any]:
        """
        获取指定概念板块的成分股列表（含实时行情，按涨跌幅降序）

        参数:
            board_code: 板块代码，如 BK0890

        返回:
            {items: [{code, name, latestPrice, changePct, turnoverRate,
                      circulatingMarketCap, totalMarketCap, industry, region}, ...],
             total: int, boardName: str}
        """
        try:
            from stock_ai_system.eastmoney_api import fetch_board_constituent_stocks
            return fetch_board_constituent_stocks(board_code)
        except Exception as e:
            logger.error(f"获取板块成分股失败 ({board_code}): {e}")
            return {"items": [], "total": 0, "boardName": ""}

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
