"""
热点题材板块服务
提供获取同花顺全量概念板块数据的方法
"""
import sys
import os
import logging
import asyncmy
from datetime import datetime, date
from typing import Optional, List, Dict, Any

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)


class HotSectorsService:
    """热点题材板块服务"""

    @property
    def db_manager(self):
        return get_async_db()

    async def get_sectors(self, trade_date: str = None, limit: int = 50) -> Optional[List[Dict[str, Any]]]:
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
            result = await self.db_manager.get_hot_sectors(
                trade_date=target_date,
                limit=limit
            )
            # 分析数据为空则尝试读实时快照
            if not result:
                result = await self.db_manager.get_concept_board_snapshot(
                    trade_date=target_date,
                    limit=limit
                )
            return result
        except Exception as e:
            logger.warning(f"获取热点板块数据失败: {e}")
            return None

    async def get_concept_board_realtime(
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

            result = await fetch_board_multi_day()
            items = result.get("items", [])

            # 并发拉取所有板块成分股，提取领涨/领跌股前四后四
            if items:
                logger.info(f"开始拉取 {len(items)} 个板块的成分股领涨/领跌数据...")
                leader_laggard_map = await fetch_all_boards_leader_laggard(items, max_workers=10)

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

                # 聚合涨停家数
                self._enrich_limit_up_counts(items)

                # 存入新表
                trade_date = datetime.now().date()
                if save_to_db and self.db_manager:
                    await self.db_manager.save_concept_board_daily(
                        items=items,
                        trade_date=trade_date,
                    )
                    await self.db_manager.save_board_leader_stocks_batch(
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

    async def get_concept_board_history(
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

            items = await self.db_manager.get_concept_board_daily(
                trade_date=target_date,
                window=window,
                limit=limit,
            )

            # 读取领涨/领跌股前四后四
            if items:
                leader_map = await self.db_manager.get_board_leader_stocks(
                    trade_date=target_date
                )
                for item in items:
                    code = item.get("sectorCode", "")
                    stocks = leader_map.get(code, {})
                    item["leaderStocks"] = stocks.get("leaderStocks", [])
                    item["laggardStocks"] = stocks.get("laggardStocks", [])

                # 聚合涨停家数
                self._enrich_limit_up_counts(items)

            return {
                "items": items,
                "total": len(items),
                "tradeDate": str(target_date),
                "window": window,
                "cachedAt": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        except Exception as e:
            logger.warning(f"获取概念板块历史数据失败: {e}")
            return {"items": [], "total": 0, "tradeDate": ""}

    async def get_board_stocks(self, board_code: str) -> Dict[str, Any]:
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
            return await fetch_board_constituent_stocks(board_code)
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

    async def get_available_dates(self, limit: int = 60) -> List[str]:
        """获取数据库中有数据的日期列表（含分析数据和实时快照）"""
        if not self.db_manager:
            return []
        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        "SELECT DISTINCT trade_date FROM hot_sectors ORDER BY trade_date DESC LIMIT %s",
                        (limit,),
                    )
                    rows = await cursor.fetchall()
                    dates = [str(row['trade_date']) for row in rows]
                    return dates
        except Exception as e:
            logger.warning(f"获取可用日期失败: {e}")
            return []

    # ── 涨停家数聚合 ──────────────────────────────────────────

    def _enrich_limit_up_counts(self, items: list) -> None:
        """
        通过涨停池+概念映射计算每个板块的真实涨停家数，直接修改 items

        数据源:
            - get_ztgc_today() → 当日涨停股票列表 (AKShare)
            - stock_concept_map.json → 股票代码→概念名称映射
        """
        if not items:
            return

        try:
            from stock_ai_system.get_zt_data import get_ztgc_today
            from stock_ai_system.concept_map_cache import load_concept_map
            from collections import defaultdict

            # 1. 获取涨停股票列表
            zt_stocks = get_ztgc_today()
            if not zt_stocks:
                logger.info("涨停池为空（非交易时间或API异常），涨停家数均为 0")
                for item in items:
                    item["limitUpCount"] = 0
                return

            # 2. 加载概念映射 {code: [概念名, ...]}
            concept_map = load_concept_map()
            if not concept_map:
                logger.warning("概念映射为空，涨停家数均为 0")
                for item in items:
                    item["limitUpCount"] = 0
                return

            # 3. 构建板块名→代码查找表
            name_to_code = {}
            for item in items:
                name = item.get("sectorName", "")
                code = item.get("sectorCode", "")
                if name and code:
                    name_to_code[name] = code

            # 4. 遍历涨停股，按板块聚合计数
            board_count = defaultdict(int)
            matched = 0
            for stock in zt_stocks:
                stock_code = str(stock.get("代码", "")).strip()
                if not stock_code:
                    continue
                concepts = concept_map.get(stock_code, [])
                stock_matched = False
                for concept_name in concepts:
                    sector_code = name_to_code.get(concept_name)
                    if sector_code:
                        board_count[sector_code] += 1
                        stock_matched = True
                if stock_matched:
                    matched += 1

            # 5. 注入到每个 item
            for item in items:
                code = item.get("sectorCode", "")
                item["limitUpCount"] = board_count.get(code, 0)

            total_zt = len(zt_stocks)
            board_with_zt = sum(1 for c in board_count.values() if c > 0)
            logger.info(
                f"涨停家数聚合完成: {total_zt} 只涨停股, "
                f"{matched} 只匹配到板块, {board_with_zt} 个板块有涨停"
            )

        except Exception as e:
            logger.error(f"计算板块涨停家数失败: {e}")
            for item in items:
                item["limitUpCount"] = 0
