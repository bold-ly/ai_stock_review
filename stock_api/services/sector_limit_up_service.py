"""
板块涨停聚合分析服务
提供涨幅分析页面所需的板块级涨停统计数据
"""
import sys
import os
import asyncio
import logging
from datetime import datetime, date, timedelta
from typing import Dict, List, Any, Optional, Tuple
from collections import defaultdict

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)


class SectorLimitUpService:
    """板块涨停聚合分析服务"""

    # 类级别指纹缓存与单飞锁（跨请求/定时任务共享，避免并发重复聚合）
    _last_fingerprint: Dict[date, Tuple[int, int, float]] = {}
    _build_locks: Dict[date, asyncio.Lock] = {}

    @classmethod
    def _get_build_lock(cls, target_date: date) -> asyncio.Lock:
        lock = cls._build_locks.get(target_date)
        if lock is None:
            lock = asyncio.Lock()
            cls._build_locks[target_date] = lock
        return lock

    @staticmethod
    def _get_concept_map_mtime() -> float:
        """获取概念映射缓存文件的最后修改时间"""
        try:
            from stock_ai_system.concept_map_cache import CACHE_FILE
            return os.path.getmtime(CACHE_FILE) if os.path.exists(CACHE_FILE) else 0.0
        except Exception:
            return 0.0

    async def _compute_fingerprint(self, target_date: date) -> Tuple[int, int, float]:
        """
        计算影响板块涨停聚合结果的轻量数据指纹：
        (涨停股数量, 涨停股代码集合哈希, concept_map 文件 mtime)
        """
        limit_up_stocks = await self.db_manager.get_limit_up_stocks(trade_date=target_date)
        zt_codes = frozenset(
            str(s.get("code", "")).strip()
            for s in (limit_up_stocks or [])
            if str(s.get("code", "")).strip()
        )
        return (len(zt_codes), hash(zt_codes), self._get_concept_map_mtime())

    @staticmethod
    def _get_trading_days_ending(end: date, count: int) -> List[str]:
        """获取截止 end（含）往前 count 个交易日（排除周末）"""
        dates: List[str] = []
        current = end
        guard = 0
        max_guard = max(count * 3, 90)
        while len(dates) < count and guard < max_guard:
            if current.weekday() < 5:
                dates.append(current.strftime("%Y-%m-%d"))
            current -= timedelta(days=1)
            guard += 1
        dates.reverse()
        return dates

    @property
    def db_manager(self):
        return get_async_db()

    # ================================================================
    #  定时任务核心：聚合板块涨停数据并入库
    # ================================================================

    async def build_analysis(self, target_date: date = None) -> Dict[str, Any]:
        """
        聚合当日板块涨停统计数据：
        1. 读取 concept_board_daily（板块行情）
        2. 读取 limit_up_stocks（涨停个股）
        3. 加载 concept_map 反转（概念→股票列表）
        4. 拉取全市场行情快照（changePct + amount）
        5. 交叉计算，存入 sector_limit_up_analysis
        """
        if target_date is None:
            target_date = date.today()

        logger.info(f"[SectorLimitUp] 开始聚合 {target_date} 板块涨停数据...")

        # 1. 读板块行情
        board_items = await self.db_manager.get_concept_board_daily(
            trade_date=target_date, limit=500
        )
        if not board_items:
            logger.warning(f"[SectorLimitUp] concept_board_daily 无 {target_date} 数据，跳过")
            return {"success": False, "message": "板块行情数据为空"}

        # 2. 读涨停个股
        limit_up_stocks = await self.db_manager.get_limit_up_stocks(
            trade_date=target_date
        )
        if not limit_up_stocks:
            logger.warning(f"[SectorLimitUp] limit_up_stocks 无 {target_date} 数据")

        # 3. 加载 concept_map 并反转
        concept_map = self._load_concept_map()
        reversed_map = self._reverse_concept_map(concept_map)
        logger.info(f"[SectorLimitUp] 概念映射: {len(concept_map)} 只股票, "
                    f"{len(reversed_map)} 个板块")

        # 4. 拉取全市场行情快照（获取每只股票的 changePct + amount）
        all_stocks_snapshot = await self._fetch_all_stocks_snapshot_cached()
        logger.info(f"[SectorLimitUp] 全市场快照: {len(all_stocks_snapshot)} 只股票")

        # 5. 构建涨停股 code -> record 快速查找
        zt_lookup = {}
        if limit_up_stocks:
            for s in limit_up_stocks:
                code = str(s.get("code", "")).strip()
                if code and len(code) == 6:
                    zt_lookup[code] = s

        # 6. 对每个板块：交叉计算
        # 注意: get_concept_board_daily 返回 camelCase 键名
        result_items = []
        for board in board_items:
            sector_name = board.get("sectorName", "")
            sector_code = board.get("sectorCode", "")

            # 从反转映射取板块成分股代码
            sector_stock_codes = reversed_map.get(sector_name, [])

            # stock_count: 优先用反转映射，fallback up+down
            stock_count = len(sector_stock_codes) if sector_stock_codes else (
                board.get("upCount", 0) + board.get("downCount", 0)
            )

            # --- 涨停股聚合 ---
            limit_up_count = 0
            for code in sector_stock_codes:
                if code in zt_lookup:
                    limit_up_count += 1

            # --- 全市场快照聚合（板块全部成分股） ---
            sector_changes = []   # 全部成分股的涨跌幅
            sector_amounts = []   # 全部成分股的成交额(元)
            for code in sector_stock_codes:
                snap = all_stocks_snapshot.get(code)
                if snap:
                    sector_changes.append(snap.get("changePct", 0))
                    sector_amounts.append(snap.get("amount", 0))

            if sector_changes:
                max_increase = round(max(sector_changes), 2)
                min_increase = round(min(sector_changes), 2)
            else:
                max_increase = 0
                min_increase = 0

            total_volume = round(sum(sector_amounts) / 1e8, 2)  # 元 → 亿元

            # win_rate: 全市场快照中 涨幅>0 的成分股 / 总成分股
            up_from_snapshot = sum(1 for chg in sector_changes if chg > 0)
            if stock_count > 0:
                win_rate = round(up_from_snapshot / stock_count * 100, 2)
                win_rate = max(0.0, min(100.0, win_rate))
            else:
                win_rate = 0

            result_items.append({
                "sector_code": sector_code,
                "sector_name": sector_name,
                "change_pct": round(float(board.get("changePct", 0)), 2),
                "up_count": up_from_snapshot,
                "down_count": stock_count - up_from_snapshot,
                "stock_count": stock_count,
                "leader_stock": board.get("leaderStock", ""),
                "leader_code": board.get("leaderCode", ""),
                "leader_change": round(float(board.get("leaderChange", 0)), 2),
                "turnover": 0,  # concept_board_daily 无此字段，暂留
                "main_net_flow": round(float(board.get("netMoneyFlow", 0)), 2),
                "limit_up_count": limit_up_count,
                "max_increase": max_increase,
                "min_increase": min_increase,
                "total_volume": total_volume,
                "win_rate": win_rate,
            })

        # 6. 入库
        if result_items:
            saved = await self.db_manager.save_sector_limit_up_analysis(
                items=result_items, trade_date=target_date
            )
            if saved:
                zt_codes = frozenset(zt_lookup.keys())
                self._last_fingerprint[target_date] = (
                    len(zt_codes),
                    hash(zt_codes),
                    self._get_concept_map_mtime(),
                )

        logger.info(f"[SectorLimitUp] 聚合完成: {len(result_items)} 个板块 "
                    f"(有涨停: {sum(1 for i in result_items if i['limit_up_count'] > 0)})")
        return {"success": True, "count": len(result_items)}

    # ================================================================
    #  API 1: 统计表
    # ================================================================

    async def get_sector_stats(
        self, trade_date: str = None, order_by: str = "limit_up_count"
    ) -> Dict[str, Any]:
        """获取板块涨停统计表数据"""
        if trade_date:
            try:
                target_date = datetime.strptime(trade_date, "%Y-%m-%d").date()
            except ValueError:
                return {"items": [], "total": 0, "tradeDate": trade_date, "source": "error"}
        else:
            target_date = date.today()

        # 读缓存表
        items = await self.db_manager.get_sector_limit_up_analysis(
            trade_date=target_date, order_by=order_by, limit=200
        )

        # 轻量一致性校验：当日数据若缓存缺失，或 limit_up_stocks / concept_map 已更新，触发单飞重算
        is_today = (target_date == date.today())
        need_rebuild = not items
        if items and is_today:
            current_fp = await self._compute_fingerprint(target_date)
            if self._last_fingerprint.get(target_date) != current_fp:
                need_rebuild = True
                logger.info(
                    f"[SectorLimitUp] 检测到 {target_date} 涨停池或概念映射已变更，触发一致性重算..."
                )

        if not need_rebuild:
            source = "database"
        else:
            lock = self._get_build_lock(target_date)
            async with lock:
                # 双重检查：若并发等待期间已有其他协程完成重算，直接读库
                recheck_fp = await self._compute_fingerprint(target_date) if is_today else None
                if items and is_today and self._last_fingerprint.get(target_date) == recheck_fp:
                    items = await self.db_manager.get_sector_limit_up_analysis(
                        trade_date=target_date, order_by=order_by, limit=200
                    )
                    source = "database"
                else:
                    logger.info(f"[SectorLimitUp] {target_date} 开始实时构建聚合数据...")
                    build_result = await self.build_analysis(target_date=target_date)
                    if build_result.get("success"):
                        items = await self.db_manager.get_sector_limit_up_analysis(
                            trade_date=target_date, order_by=order_by, limit=200
                        )
                        source = "实时计算"
                    else:
                        # 真实性兜底：若上游板块行情/快照暂不可用，保留已有真实 DB 数据，不伪造也不覆盖为空
                        source = "database" if items else "empty"

        # 只返回有涨停股的板块
        filtered = [i for i in items if i["limit_up_count"] > 0]
        effective_date = target_date
        is_fallback = False

        # 若目标日期（如盘前/非交易日）暂无有效涨停统计，回退到最近一个有数据的历史交易日
        if not filtered:
            fallback_date = await self._find_latest_valid_trade_date(target_date)
            if fallback_date:
                fallback_items = await self.db_manager.get_sector_limit_up_analysis(
                    trade_date=fallback_date, order_by=order_by, limit=200
                )
                fallback_filtered = [i for i in fallback_items if i["limit_up_count"] > 0]
                if fallback_filtered:
                    filtered = fallback_filtered
                    effective_date = fallback_date
                    is_fallback = True
                    source = "database_fallback"

        return {
            "items": filtered,
            "total": len(filtered),
            "tradeDate": effective_date.strftime("%Y-%m-%d"),
            "requestedDate": target_date.strftime("%Y-%m-%d"),
            "isFallback": is_fallback,
            "source": source,
        }

    async def _find_latest_valid_trade_date(self, before_date: date) -> Optional[date]:
        """查找指定日期之前最近一个存在有效板块涨停统计的交易日。"""
        pool = getattr(self.db_manager, "pool", None)
        if not pool:
            return None
        try:
            async with pool.acquire() as conn:
                async with conn.cursor() as cur:
                    await cur.execute(
                        "SELECT MAX(trade_date) FROM sector_limit_up_analysis "
                        "WHERE trade_date < %s AND limit_up_count > 0",
                        (before_date,),
                    )
                    row = await cur.fetchone()
            val = row[0] if row else None
            if isinstance(val, datetime):
                return val.date()
            if isinstance(val, date):
                return val
            if isinstance(val, str) and val:
                return datetime.strptime(val[:10], "%Y-%m-%d").date()
        except Exception as e:
            logger.warning(f"[SectorLimitUp] 查询最近有效交易日失败: {e}")
        return None

    # ================================================================
    #  API 2: 弹窗 — 某板块下的涨停个股详情
    # ================================================================

    async def get_sector_stocks(
        self, trade_date: str, sector_name: str
    ) -> List[Dict[str, Any]]:
        """获取某板块下的涨停个股详情（max/min取自板块全成分股）"""
        try:
            target_date = datetime.strptime(trade_date, "%Y-%m-%d").date()
        except ValueError:
            return []

        # 1. 从 concept_map 反查板块→股票代码
        concept_map = self._load_concept_map()
        reversed_map = self._reverse_concept_map(concept_map)
        sector_codes = reversed_map.get(sector_name, [])

        if not sector_codes:
            return []

        # 2. 读涨停池
        limit_up_stocks = await self.db_manager.get_limit_up_stocks(
            trade_date=target_date
        )
        if not limit_up_stocks:
            return []

        # 3. 读板块聚合数据，取 max/min（板块全成分股范围）
        sector_rows = await self.db_manager.get_sector_limit_up_analysis(
            trade_date=target_date, limit=500
        )
        sector_stats = {}
        for row in sector_rows:
            if row["sector_name"] == sector_name:
                sector_stats = row
                break
        sector_max = sector_stats.get("max_increase", 0)
        sector_min = sector_stats.get("min_increase", 0)

        # 4. 取交集
        zt_set = {
            str(s.get("code", "")).strip(): s
            for s in limit_up_stocks
        }

        result = []
        for code in sector_codes:
            if code in zt_set:
                s = zt_set[code]
                result.append({
                    "code": code,
                    "name": str(s.get("name", "")),
                    "sector": sector_name,
                    "increase": f"{float(s.get('change_pct', 0)):+.2f}%",
                    "maxIncrease": f"{sector_max:+.2f}%",
                    "minIncrease": f"{sector_min:+.2f}%",
                    "volume": f"{float(s.get('amount', 0) or 0) / 1e8:.1f}亿",
                })

        return result

    # ================================================================
    #  API 3: 曲线图
    # ================================================================

    async def get_sector_curve(
        self, end_date: str = None, days: int = 15, keyword: str = ""
    ) -> Dict[str, Any]:
        """获取板块涨停数曲线图数据"""
        if end_date:
            try:
                end = datetime.strptime(end_date, "%Y-%m-%d").date()
            except ValueError:
                end = date.today()
        else:
            end = date.today()

        # 以截止日为基准，取最近 N 个交易日（非自然日）
        all_dates = self._get_trading_days_ending(end, days)
        if not all_dates:
            return {"dates": [], "series": []}

        start = datetime.strptime(all_dates[0], "%Y-%m-%d").date()

        # 读曲线数据
        rows = await self.db_manager.get_sector_limit_up_curve_data(
            start_date=start, end_date=end
        )
        if not rows:
            # 尝试对范围内的最近一天做实时构建
            logger.info(f"[SectorLimitUp] 曲线数据为空，尝试构建今日...")
            await self.build_analysis(target_date=end)
            rows = await self.db_manager.get_sector_limit_up_curve_data(
                start_date=start, end_date=end
            )

        # 按日期→板块→涨停数（无数据日期默认 0）
        date_sector_data: Dict[str, Dict[str, int]] = {
            d: defaultdict(int) for d in all_dates
        }
        sector_total = defaultdict(int)
        daily_top: Dict[str, tuple] = {}

        for row in rows or []:
            d = row["trade_date"]
            if d not in date_sector_data:
                continue
            sn = row["sector_name"]
            cnt = row["limit_up_count"]
            sector_total[sn] += cnt
            date_sector_data[d][sn] = cnt
            if d not in daily_top:
                daily_top[d] = (sn, cnt)
            else:
                _, prev_max = daily_top[d]
                if cnt > prev_max:
                    daily_top[d] = (sn, cnt)

        if not any(any(v > 0 for v in sectors.values()) for sectors in date_sector_data.values()):
            return {"dates": [d[-5:] for d in all_dates], "series": []}

        # 找出累计涨停数 Top 5 (当无关键字时)
        top_sectors = sorted(sector_total.items(), key=lambda x: x[1], reverse=True)
        top5 = [s[0] for s in top_sectors[:5]]

        series_names = []
        if keyword:
            keyword_lower = keyword.strip().lower()
            # 找到所有匹配的板块
            matched_sectors = [sn for sn in sector_total if keyword_lower in sn.lower()]
            if not matched_sectors:
                # 即使没找到，也返回该搜索词的一条空曲线，以便前端真实展示 0 涨停
                series_names = [keyword]
            else:
                # 最多展示匹配的前5个板块（按累计涨停数排序）
                matched_sectors.sort(key=lambda x: sector_total[x], reverse=True)
                series_names = matched_sectors[:5]
        else:
            series_names = top5

        series = []
        for sn in series_names:
            data = []
            for d in all_dates:
                cnt = date_sector_data[d].get(sn, 0)
                label = daily_top.get(d, (sn, 0))[0] if cnt > 0 else sn
                data.append({
                    "value": cnt,
                    "label": label if cnt > 0 else sn,
                })
            series.append({
                "name": sn,
                "data": data,
            })

        return {
            "dates": [d[-5:] for d in all_dates],  # "06-18" 格式
            "series": series,
        }

    # ================================================================
    #  工具方法
    # ================================================================

    def _load_concept_map(self) -> Dict[str, List[str]]:
        """加载概念映射 {code -> [concept_name, ...]}"""
        try:
            from stock_ai_system.concept_map_cache import load_concept_map
            return load_concept_map() or {}
        except Exception as e:
            logger.warning(f"加载概念映射失败: {e}")
            return {}

    def _reverse_concept_map(
        self, concept_map: Dict[str, List[str]]
    ) -> Dict[str, List[str]]:
        """反转概念映射: {code -> [concepts]} → {concept -> [codes]}"""
        reversed_map = defaultdict(list)
        for code, concepts in concept_map.items():
            for concept in concepts:
                reversed_map[concept].append(code)
        return dict(reversed_map)

    async def _fetch_all_stocks_snapshot_cached(self) -> Dict[str, dict]:
        """拉取全市场行情快照（共享日缓存，多任务复用）"""
        try:
            from stock_ai_system.eastmoney_api import fetch_all_stocks_snapshot_cached
            return await fetch_all_stocks_snapshot_cached()
        except Exception as e:
            logger.warning(f"拉取全市场快照失败: {e}")
            return {}
