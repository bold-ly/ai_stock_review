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

    def __init__(self):
        self._trigger_task = None

    @property
    def db_manager(self):
        return get_async_db()

    async def get_sectors(self, trade_date: str = None, limit: int = 50) -> Optional[List[Dict[str, Any]]]:
        """
        获取热点题材板块数据（多源fallback，统一返回camelCase格式）

        读取优先级: hot_sectors 表 → concept_board_snapshot → concept_board_daily

        参数:
            trade_date: 日期 (YYYY-MM-DD)，不指定则用今日
            limit: 返回数量

        返回:
            list: 板块数据列表 (camelCase: sectorName, changePct, limitUpCount, leaderStock, strength, ...)
        """
        if not self.db_manager:
            return None

        try:
            if trade_date:
                target_date = datetime.strptime(trade_date, "%Y-%m-%d").date()
            else:
                target_date = datetime.now().date()

            result = None

            # 1. 优先读 concept_board_daily（调度器每3分钟写入的最新数据）
            result = await self.db_manager.get_concept_board_daily(
                trade_date=target_date, limit=limit
            )
            if result:
                # 补充领涨/领跌股信息
                leader_map = await self.db_manager.get_board_leader_stocks(trade_date=target_date)
                if leader_map:
                    for item in result:
                        code = item.get("sectorCode", "")
                        stocks = leader_map.get(code, {})
                        if "leaderStocks" in stocks and stocks["leaderStocks"]:
                            item["leaderStocks"] = stocks.get("leaderStocks", [])
                            item["laggardStocks"] = stocks.get("laggardStocks", [])
                            item["leaderStock"] = stocks["leaderStocks"][0]["name"]
                            item["leaderCode"] = stocks["leaderStocks"][0]["code"]
                            item["leaderChange"] = stocks["leaderStocks"][0]["changePct"]

                # get_concept_board_daily 不包含 strength，需计算
                self._enrich_strength(result)
                # 补充动态重算涨停家数
                await self._enrich_limit_up_counts(result)

            # 2. fallback: 概念板块快照 (hot_sectors 表，旧版缓存)
            if not result:
                result = await self.db_manager.get_concept_board_snapshot(
                    trade_date=target_date, limit=limit
                )
                if result:
                    # 补充领涨/领跌股信息
                    leader_map = await self.db_manager.get_board_leader_stocks(trade_date=target_date)
                    if leader_map:
                        for item in result:
                            code = item.get("sectorCode", "")
                            stocks = leader_map.get(code, {})
                            item["leaderStocks"] = stocks.get("leaderStocks", [])
                            item["laggardStocks"] = stocks.get("laggardStocks", [])
                            if item["leaderStocks"]:
                                item["leaderStock"] = item["leaderStocks"][0]["name"]
                                item["leaderCode"] = item["leaderStocks"][0]["code"]
                                item["leaderChange"] = item["leaderStocks"][0]["changePct"]

                    # 补充动态重算涨停家数
                    await self._enrich_limit_up_counts(result)

            # 3. fallback: 旧分析数据 (hot_sectors 表，同花顺数据源)
            if not result:
                raw = await self.db_manager.get_hot_sectors(
                    trade_date=target_date, limit=limit
                )
                if raw:
                    result = self._normalize_from_hot_sectors(raw)

                    # Fetch limit-up stocks mapping
                    leader_map = await self.db_manager.get_board_leader_stocks(trade_date=target_date)
                    if leader_map:
                        for item in result:
                            code = item.get("sectorCode", "")
                            stocks = leader_map.get(code, {})
                            item["leaderStocks"] = stocks.get("leaderStocks", [])
                            item["laggardStocks"] = stocks.get("laggardStocks", [])

            return result
        except Exception as e:
            logger.warning(f"获取热点板块数据失败: {e}")
            return None

    @staticmethod
    def _normalize_from_hot_sectors(rows: list) -> list:
        """将 hot_sectors 表的 snake_case 格式转为 camelCase"""
        result = []
        for row in rows:
            result.append({
                "sectorCode": str(row.get("concept_code", "")),
                "sectorName": str(row.get("sector_name", "")),
                "changePct": float(row.get("avg_change", 0)),
                "upCount": int(row.get("up_count", 0)),
                "downCount": int(row.get("down_count", 0)),
                "stockCount": int(row.get("stock_count", 0)),
                "limitUpCount": int(row.get("limit_up_count", 0)),
                "leaderStock": str(row.get("leader_stock", "")),
                "leaderCode": str(row.get("leader_code", "")),
                "leaderChange": float(row.get("leader_change", 0)),
                "strength": str(row.get("strength", "轮动")),
                "turnover": float(row.get("turnover", 0)),
                "netMoneyFlow": float(row.get("net_money_flow", 0)),
                "mainInflow": float(row.get("main_inflow") or 0),
                "mainOutflow": float(row.get("main_outflow") or 0),
                "rank": int(row.get("rank", 0)),
                "tradeDate": str(row.get("trade_date", "")),
            })
        return result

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

                # 聚合涨停家数 + 强度标签
                await self._enrich_limit_up_counts(items)
                self._enrich_strength(items)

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

                # 聚合涨停家数 + 强度标签
                await self._enrich_limit_up_counts(items)
                self._enrich_strength(items)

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

    async def get_sectors_trend(
        self, trade_date: str = None, days: int = 10
    ) -> Dict[str, Any]:
        """
        获取概念板块历史趋势数据（折线图使用）
        返回过去的几天的数据字典： { "YYYY-MM-DD": [ {sectorName, netMoneyFlow, rank}, ... ] }
        """
        if not self.db_manager:
            return {}
        try:
            if trade_date:
                target_date = datetime.strptime(trade_date, "%Y-%m-%d").date()
            else:
                target_date = datetime.now().date()
            
            result = await self.db_manager.get_concept_board_trend(target_date, days)
            return result
        except Exception as e:
            logger.warning(f"获取概念板块趋势数据失败: {e}")
            return {}

    async def get_board_stocks(self, board_code: str) -> Dict[str, Any]:
        """
        获取指定概念板块的成分股列表（含实时行情，按涨跌幅降序）
        内存缓存 300s，避免同一板块展开时重复调API

        参数:
            board_code: 板块代码，如 BK0890

        返回:
            {items: [{code, name, latestPrice, changePct, turnoverRate,
                      circulatingMarketCap, totalMarketCap, industry, region}, ...],
             total: int, boardName: str}
        """
        from core.cache_utils import dashboard_cache

        cache_key = f"board_stocks:{board_code}"
        cached = dashboard_cache.get(cache_key)
        if cached:
            logger.info(f"板块成分股命中缓存: {board_code} ({len(cached.get('items', []))} 只)")
            return cached

        try:
            from stock_ai_system.eastmoney_api import fetch_board_constituent_stocks
            result = await fetch_board_constituent_stocks(board_code)
            if result and result.get("items"):
                dashboard_cache.set(cache_key, result, ttl_seconds=300)
                logger.info(f"板块成分股缓存写入: {board_code} ({len(result['items'])} 只)")
            return result
        except Exception as e:
            logger.error(f"获取板块成分股失败 ({board_code}): {e}")
            return {"items": [], "total": 0, "boardName": ""}

    async def trigger_analysis(self) -> bool:
        """
        触发全量分析（异步，基于东方财富API，约10-20秒）

        返回:
            bool: 是否成功
        """
        import asyncio
        if self._trigger_task is not None and not self._trigger_task.done():
            logger.info("已存在正在执行的热点板块分析任务，等待共享结果...")
            return await self._trigger_task

        async def _do_trigger():
            try:
                result = await self.get_concept_board_realtime(save_to_db=True)
                items = result.get("items", [])
                logger.info(f"热点板块分析完成: {len(items)} 个板块")
                return len(items) > 0
            except Exception as e:
                logger.error(f"热点板块分析失败: {e}")
                return False

        self._trigger_task = asyncio.create_task(_do_trigger())
        return await self._trigger_task

    async def get_available_dates(self, limit: int = 60) -> List[str]:
        """获取数据库中有数据的日期列表（含分析数据和实时快照）"""
        if not self.db_manager:
            return []
        try:
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(
                        """
                        SELECT trade_date FROM (
                            SELECT DISTINCT trade_date FROM hot_sectors
                            UNION
                            SELECT DISTINCT trade_date FROM concept_board_daily
                        ) AS all_dates
                        ORDER BY trade_date DESC LIMIT %s
                        """,
                        (limit,),
                    )
                    rows = await cursor.fetchall()
                    dates = [str(row['trade_date']) for row in rows]
                    return dates
        except Exception as e:
            logger.warning(f"获取可用日期失败: {e}")
            return []

    # ── 涨停家数聚合 ──────────────────────────────────────────

    async def _enrich_limit_up_counts(self, items: list) -> None:
        """
        通过涨停池+概念映射计算每个板块的真实涨停家数，直接修改 items

        数据源优先级:
            1. limit_up_stocks 表 (DB缓存，调度器每5分钟刷新)
            2. get_ztgc_today() (AKShare实时拉取，兜底)
        """
        if not items:
            return

        try:
            from stock_ai_system.get_zt_data import get_ztgc_today
            from stock_ai_system.concept_map_cache import load_concept_map, build_concept_map_via_eastmoney
            from collections import defaultdict

            # 1. 获取涨停股票代码列表（DB优先）
            zt_codes = []
            today = datetime.now().date()
            try:
                db_stocks = await self.db_manager.get_limit_up_stocks(trade_date=today)
                if db_stocks:
                    zt_codes = [str(s.get("code", "")).strip() for s in db_stocks if s.get("code")]
                    logger.info(f"涨停家数聚合: 从 DB 获取 {len(zt_codes)} 只涨停股")
            except Exception as e:
                logger.warning(f"从 DB 获取涨停股失败: {e}")

            # 2. DB 为空时回退到 AKShare
            if not zt_codes:
                import asyncio as _asyncio
                zt_stocks = await _asyncio.to_thread(get_ztgc_today)
                if not zt_stocks:
                    logger.info("涨停池为空（非交易时间或API异常），涨停家数均为 0")
                    for item in items:
                        item["limitUpCount"] = 0
                    return
                zt_codes = [str(s.get("代码", "")).strip() for s in zt_stocks if s.get("代码")]
                logger.info(f"涨停家数聚合: 从 AKShare 获取 {len(zt_codes)} 只涨停股")

            if not zt_codes:
                for item in items:
                    item["limitUpCount"] = 0
                return

            # 3. 加载概念映射 {code: [概念名, ...]}
            concept_map = load_concept_map()
            if not concept_map:
                logger.warning("概念映射为空或已过期，触发后台重建...")
                concept_map = await build_concept_map_via_eastmoney()
                if not concept_map:
                    logger.warning("重建概念映射失败，涨停家数均为 0")
                    for item in items:
                        item["limitUpCount"] = 0
                    return

            # 4. 构建板块名→代码查找表
            name_to_code = {}
            for item in items:
                name = item.get("sectorName", "")
                code = item.get("sectorCode", "")
                if name and code:
                    name_to_code[name] = code

            # 5. 遍历涨停股代码，按板块聚合计数
            board_count = defaultdict(int)
            matched = 0
            for stock_code in zt_codes:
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

            # 6. 注入到每个 item
            for item in items:
                code = item.get("sectorCode", "")
                item["limitUpCount"] = board_count.get(code, 0)

            total_zt = len(zt_codes)
            board_with_zt = sum(1 for c in board_count.values() if c > 0)
            logger.info(
                f"涨停家数聚合完成: {total_zt} 只涨停股, "
                f"{matched} 只匹配到板块, {board_with_zt} 个板块有涨停"
            )

        except Exception as e:
            logger.error(f"计算板块涨停家数失败: {e}")
            for item in items:
                item["limitUpCount"] = 0

    # ── 强度标签计算 ──────────────────────────────────────────

    @staticmethod
    def calculate_strength(change_pct: float, up_count: int, down_count: int) -> str:
        """根据涨跌幅和上涨占比计算板块强度标签"""
        stock_count = up_count + down_count
        up_ratio = up_count / stock_count if stock_count > 0 else 0
        if change_pct >= 5 and up_ratio >= 0.8:
            return "极强"
        elif change_pct >= 4 and up_ratio >= 0.7:
            return "强势"
        elif change_pct >= 3 and up_ratio >= 0.6:
            return "较强"
        elif change_pct >= 2 and up_ratio >= 0.5:
            return "关注"
        else:
            return "轮动"

    def _enrich_strength(self, items: list) -> None:
        """为每个板块计算并注入 strength 字段"""
        for item in items:
            item["strength"] = self.calculate_strength(
                change_pct=float(item.get("changePct", 0)),
                up_count=int(item.get("upCount", 0)),
                down_count=int(item.get("downCount", 0)),
            )
