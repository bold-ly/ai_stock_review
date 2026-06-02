"""
热点题材板块服务
提供获取同花顺全量概念板块数据的方法
"""
import sys
import os
import logging
import time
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

        参数:
            page: 页码（忽略，始终返回全部）
            page_size: 每页条数
            save_to_db: 是否存入 concept_board_daily 表

        返回:
            {items: [...], total: int, tradeDate: str}
        """
        try:
            from stock_ai_system.eastmoney_api import fetch_board_multi_day

            result = fetch_board_multi_day()
            items = result.get("items", [])

            # 填充涨停家数（从 DB 涨停股 + 概念映射聚合）
            if items and self.db_manager:
                try:
                    board_counts = self.db_manager.get_limit_up_count_by_board()
                    if board_counts:
                        for item in items:
                            name = item.get("sectorName", "")
                            if name in board_counts:
                                item["limitUpCount"] = board_counts[name]
                except Exception as e:
                    logger.warning(f"填充涨停家数失败: {e}")

            # 存入新表（UPSERT，不会覆盖已有的 leader_json / laggard_json）
            trade_date = datetime.now().date()
            if save_to_db and self.db_manager and items:
                self.db_manager.save_concept_board_daily(
                    items=items,
                    trade_date=trade_date,
                )

            # 返回前从 DB 合并已有的富化数据（领涨Top4/领跌Bottom4）
            if items and self.db_manager:
                try:
                    db_rows = self.db_manager.get_concept_board_daily(
                        trade_date=trade_date, window="今日", limit=len(items),
                    )
                    db_map = {r["sectorCode"]: r for r in db_rows}
                    for item in items:
                        code = item.get("sectorCode", "")
                        if code in db_map:
                            db_item = db_map[code]
                            item["leaderStocks"] = db_item.get("leaderStocks", [])
                            item["laggardStocks"] = db_item.get("laggardStocks", [])
                except Exception as e:
                    logger.warning(f"合并已有富化数据失败: {e}")

            # 后台异步拉取成分股 → 提取领涨/领跌股 → 更新 DB（填补首次空白）
            if items:
                board_list = [{"sectorCode": i["sectorCode"], "sectorName": i.get("sectorName", "")} for i in items]
                self.enrich_leader_laggard_async(board_list, trade_date)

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

    def enrich_leader_laggard_async(self, boards: list, trade_date) -> None:
        """
        后台异步任务：拉取所有板块成分股，提取领涨Top4 + 领跌Bottom4，写入 DB

        参数:
            boards: [{sectorCode, sectorName}, ...]
            trade_date: 交易日
        """
        import threading
        from concurrent.futures import ThreadPoolExecutor, as_completed

        def _run():
            logger.info(f"后台任务启动：拉取 {len(boards)} 个板块成分股...")
            start = time.time()

            def _fetch_one(b):
                try:
                    stocks = self.get_board_stocks(b["sectorCode"])
                    items = stocks.get("items", [])
                    # 按涨跌幅降序
                    sorted_items = sorted(items, key=lambda x: x.get("changePct", 0), reverse=True)
                    leaders = sorted_items[:4]
                    laggards = sorted_items[-4:] if len(sorted_items) >= 4 else []
                    # 反序（跌幅最大在前）
                    laggards = list(reversed(laggards))
                    return {
                        "code": b["sectorCode"],
                        "leaderStocks": [
                            {"name": s["name"], "code": s["code"], "changePct": s["changePct"]}
                            for s in leaders
                        ],
                        "laggardStocks": [
                            {"name": s["name"], "code": s["code"], "changePct": s["changePct"]}
                            for s in laggards
                        ],
                    }
                except Exception as e:
                    logger.debug(f"成分股拉取失败 {b['sectorCode']}: {e}")
                    return None

            results = {}
            with ThreadPoolExecutor(max_workers=10) as pool:
                futures = {pool.submit(_fetch_one, b): b["sectorCode"] for b in boards}
                for future in as_completed(futures):
                    try:
                        r = future.result()
                        if r and isinstance(r, dict):
                            results[r["code"]] = r
                    except Exception:
                        pass

            if not results:
                logger.warning("后台任务：无成分股数据")
                return

            # 批量更新 DB
            if self.db_manager:
                conn = self.db_manager.get_connection()
                if conn:
                    try:
                        cursor = conn.cursor()
                        import json
                        for code, data in results.items():
                            cursor.execute(
                                "UPDATE concept_board_daily SET leader_json=%s, laggard_json=%s "
                                "WHERE trade_date=%s AND sector_code=%s",
                                (
                                    json.dumps(data["leaderStocks"], ensure_ascii=False),
                                    json.dumps(data["laggardStocks"], ensure_ascii=False),
                                    trade_date,
                                    code,
                                ),
                            )
                        conn.commit()
                        cursor.close()
                    except Exception as e:
                        logger.warning(f"后台任务 DB 更新失败: {e}")
                    finally:
                        conn.close()

            elapsed = time.time() - start
            logger.info(f"后台任务完成：{len(results)}/{len(boards)} 个板块，耗时 {elapsed:.1f}s")

        t = threading.Thread(target=_run, daemon=True)
        t.start()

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
