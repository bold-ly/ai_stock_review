"""
题材搜索服务
提供关键词搜索相关股票、概念板块补全等功能
"""
import asyncio
import sys
import os
import time
import logging
from hashlib import sha256
from datetime import date, timedelta
from typing import Dict, List, Any, Optional
from collections import OrderedDict, defaultdict

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)


class ThemeSearchService:
    """题材搜索服务"""

    # 概念板块列表内存缓存 (当日有效)
    _concept_boards_cache: Optional[List[Dict]] = None
    _concept_cache_date: Optional[date] = None
    _concept_fetch_task = None
    # KPL详情内存TTL缓存 {kw_lower: (data, timestamp)}
    _kpl_detail_cache: Dict[str, tuple] = {}
    _KPL_CACHE_TTL = 300

    def __init__(self):
        self._search_tasks = {}
        self._profile_slots = asyncio.Semaphore(8)
        self._profiles = OrderedDict()

    @property
    def db_manager(self):
        return get_async_db()

    # ── 概念板块列表缓存 ──────────────────────────────────────

    async def _get_concept_boards(self) -> List[Dict]:
        """获取全部概念板块列表（内存缓存，当日有效）"""
        today = date.today()
        if (self._concept_boards_cache is not None
                and self._concept_cache_date == today):
            return self._concept_boards_cache

        if self._concept_fetch_task is not None and not self._concept_fetch_task.done():
            logger.info("等待共享获取概念板块列表任务...")
            return await asyncio.shield(self._concept_fetch_task)

        async def _do_fetch():
            from stock_ai_system.eastmoney_api import fetch_concept_board_snapshot
            try:
                result = await asyncio.wait_for(
                    fetch_concept_board_snapshot(sort_field="f3", page_size=500),
                    timeout=12.0,
                )
                items = result.get("items", []) if result else []
                if items:
                    self._concept_boards_cache = items
                    self._concept_cache_date = today
                    logger.info(f"概念板块列表已缓存: {len(items)} 个")
                    return items
            except asyncio.TimeoutError:
                logger.warning("获取概念板块列表超时(12s)，降级使用历史缓存")
            except Exception as e:
                logger.warning(f"获取概念板块列表失败: {e}")
            return self._concept_boards_cache or []

        self._concept_fetch_task = asyncio.create_task(_do_fetch())
        return await asyncio.shield(self._concept_fetch_task)

    # ── 关键词匹配 ────────────────────────────────────────────

    def _match_boards(self, keyword: str, boards: List[Dict]) -> List[Dict]:
        """模糊匹配关键词到概念板块（精确匹配优先），返回匹配的板块列表"""
        kw = keyword.strip().lower()
        if not kw:
            return []
        exact, contains = [], []
        for b in boards:
            name = b.get("sectorName", "").strip().lower()
            if not name:
                continue
            if kw == name:
                exact.append(b)
            elif kw in name:
                contains.append(b)
        return exact or contains

    def _match_multi_keywords(self, keyword_str: str, boards: List[Dict]) -> List[Dict]:
        """支持逗号分隔多关键词，取并集去重"""
        keywords = [k.strip() for k in keyword_str.split(",") if k.strip()]
        if not keywords:
            return []
        seen = set()
        result = []
        for kw in keywords:
            for b in self._match_boards(kw, boards):
                code = b.get("sectorCode", "")
                if code not in seen:
                    seen.add(code)
                    result.append(b)
        return result

    # ── 核心搜索 ──────────────────────────────────────────────

    async def search_theme_stocks(
        self,
        keyword: str,
        page: int = 1,
        page_size: int = 50,
    ) -> Dict[str, Any]:
        """
        根据关键词搜索题材相关股票

        参数:
            keyword: 搜索关键词，支持逗号分隔多关键词
            page: 页码
            page_size: 每页条数

        返回:
            {items: [...], total: int, keyword: str, cachedAt: str}
        """
        today = date.today()
        normalized = ",".join(sorted({
            part.strip().casefold() for part in keyword.replace("，", ",").split(",")
            if part.strip()
        }))
        if not normalized:
            return {
                "items": [], "total": 0, "keyword": keyword, "cachedAt": "",
                "source": "东方财富", "fromCache": False, "partial": False,
            }
        # 隔离旧缓存（v3 含基础行情指标，不再拉取公司简介）。
        cache_key = "theme:v3:" + sha256(normalized.encode("utf-8")).hexdigest()
        task_key = (today, cache_key)
        task = self._search_tasks.get(task_key)
        shared = task is not None
        if task is None:
            task = asyncio.create_task(self._load_search_items(normalized, cache_key, today))
            self._search_tasks[task_key] = task
            task.add_done_callback(lambda _: self._search_tasks.pop(task_key, None))

        items, from_cache, partial = await asyncio.shield(task)
        paged = self._paginate(items, page, page_size)
        return {
            "items": paged, "total": len(items), "keyword": keyword,
            "source": "东方财富", "cachedAt": "", "fromCache": from_cache,
            "sharedRequest": shared, "partial": partial,
        }

    async def _with_company_profiles(self, rows: List[Dict]) -> List[Dict]:
        from stock_ai_system.eastmoney_api import fetch_stock_profile

        profiles = {}

        async def load(code):
            # 现有 F10 请求只支持沪深市场。
            if not code.startswith(("0", "3", "6")):
                return
            async with self._profile_slots:
                cached = self._profiles.get(code)
                if cached and time.monotonic() - cached[1] < 3600:
                    profiles[code] = cached[0]
                    self._profiles.move_to_end(code)
                    return
                profile = await fetch_stock_profile(code)
                description = (profile.get("mainBusiness") or "").strip()
                if description and description not in ("-", "--"):
                    profiles[code] = description
                    self._profiles[code] = (description, time.monotonic())
                    self._profiles.move_to_end(code)
                    if len(self._profiles) > 2048:
                        self._profiles.popitem(last=False)

        if rows:
            try:
                await asyncio.wait_for(asyncio.gather(
                    *(load(row["stockCode"]) for row in rows), return_exceptions=True
                ), timeout=4.0)
            except asyncio.TimeoutError:
                logger.info("题材搜索：部分公司简介未在时限内返回")
        return [{**row, "companyProfile": profiles.get(row["stockCode"], "")} for row in rows]

    async def _load_search_items(self, keyword: str, cache_key: str, today: date):
        if self.db_manager:
            try:
                cached = await self.db_manager.get_theme_search_cache(cache_key, today)
                if cached:
                    return cached, True, False
            except Exception:
                logger.warning("读取题材搜索缓存失败", exc_info=True)

        # 1. 匹配概念板块
        boards = await self._get_concept_boards()
        matched_boards = self._match_multi_keywords(keyword, boards)
        if not matched_boards:
            return [], False, not boards

        logger.info(f"关键词'{keyword}'匹配到 {len(matched_boards)} 个概念板块")

        # 2. 并发获取成分股并合并去重
        from stock_ai_system.eastmoney_api import fetch_board_constituent_stocks

        board_codes = [b["sectorCode"] for b in matched_boards]
        board_name_map = {b["sectorCode"]: b["sectorName"] for b in matched_boards}

        # 并发获取每个板块的成分股（带硬超时熔断）
        sem = asyncio.Semaphore(5)

        async def _fetch_board_stocks(bc: str):
            async with sem:
                try:
                    data = await asyncio.wait_for(
                        fetch_board_constituent_stocks(bc), timeout=10.0
                    )
                    return bc, data
                except asyncio.TimeoutError:
                    logger.warning(f"获取板块成分股超时(10s): {bc}")
                    return bc, None
                except Exception as e:
                    logger.warning(f"获取板块成分股失败({bc}): {e}")
                    return bc, None

        tasks = [_fetch_board_stocks(bc) for bc in board_codes]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        # 合并去重 (按code去重，保留首次出现)
        stock_map: Dict[str, Dict] = {}
        stock_board_map: Dict[str, List[str]] = defaultdict(list)  # code → [board_name]

        complete = True
        for item in results:
            if isinstance(item, Exception):
                complete = False
                continue
            bc, data = item
            if not data or not data.get("items"):
                complete = False
                continue
            complete &= len(data["items"]) >= data.get("total", 0)
            board_name = board_name_map[bc]
            for s in data.get("items", []):
                code = s.get("code", "")
                if not code:
                    continue
                if code not in stock_map:
                    float_mv = float(s.get("circulatingMarketCap") or 0)
                    total_mv = float(s.get("totalMarketCap") or 0)
                    stock_map[code] = {
                        "stockCode": code,
                        "stockName": s.get("name", ""),
                        "latestPrice": round(float(s.get("latestPrice") or 0), 2),
                        "changePct": round(float(s.get("changePct") or 0), 2),
                        "turnoverRate": round(float(s.get("turnoverRate") or 0), 2),
                        "floatMarketCap": round(float_mv / 1e8, 2) if float_mv > 0 else 0,
                        "totalMarketCap": round(total_mv / 1e8, 2) if total_mv > 0 else 0,
                        "industry": (s.get("industry") or "").strip() or "—",
                    }
                stock_board_map[code].append(board_name)

        stock_codes = list(stock_map.keys())
        logger.info(f"合并去重后 {len(stock_codes)} 只股票")

        if not stock_codes:
            return [], False, not complete

        # 3. 批量查询涨停记录 (近365天，匹配“近一年未涨停”语义)
        limit_info_map = None
        if self.db_manager:
            try:
                limit_info_map = await self._batch_get_limit_info(
                    stock_codes, today - timedelta(days=365), today)
            except Exception:
                logger.warning("批量查询涨停记录失败", exc_info=True)

        items = []
        for code in stock_codes:
            lim = (limit_info_map or {}).get(code, {})
            limit_info = self._format_limit_info(lim.get("limit_stat", ""), lim.get("board_count", 0))
            raw_time = str(lim.get("last_limit_time", "") or "").strip()
            formatted_time = self._format_limit_time(raw_time)
            raw_date = str(lim.get("last_limit_date", "") or "").strip()
            last_limit_display = " ".join(filter(None, (raw_date, formatted_time)))
            items.append({
                "lastLimitTime": last_limit_display or ("暂无记录" if limit_info_map is not None else ""),
                "lastLimitDate": raw_date,
                "_sortTime": formatted_time,
                "stockCode": code,
                "stockName": stock_map[code]["stockName"],
                "latestPrice": stock_map[code]["latestPrice"],
                "changePct": stock_map[code]["changePct"],
                "turnoverRate": stock_map[code]["turnoverRate"],
                "floatMarketCap": stock_map[code]["floatMarketCap"],
                "totalMarketCap": stock_map[code]["totalMarketCap"],
                "industry": stock_map[code]["industry"],
                "theme": "、".join(stock_board_map[code]),
                "limitInfo": limit_info,
            })

        # 按有涨停优先 + 最近涨停日期/时间降序
        items.sort(key=lambda x: (
            1 if x["lastLimitDate"] or x["_sortTime"] else 0,
            x["lastLimitDate"],
            x["_sortTime"],
        ), reverse=True)
        for it in items:
            it.pop("_sortTime", None)

        if complete and limit_info_map is not None and self.db_manager:
            try:
                await self.db_manager.save_theme_search_cache(cache_key, today, items, len(items))
            except Exception:
                logger.warning("写入题材搜索缓存失败", exc_info=True)
        return items, False, not complete or limit_info_map is None

    # ── 批量查询涨停记录 ──────────────────────────────────────

    async def _batch_get_limit_info(
        self, codes: List[str], start_date: date, end_date: date
    ) -> Dict[str, Dict]:
        """批量查询多只股票在日期范围内的最近涨停记录"""
        if not self.db_manager or not codes:
            return {}
        try:
            import asyncmy
            placeholders = ",".join(["%s"] * len(codes))
            sql = (
                f"SELECT code, trade_date, first_limit_time AS last_limit_time, board_count, "
                f"limit_stat "
                f"FROM limit_up_stocks "
                f"WHERE code IN ({placeholders}) "
                f"AND trade_date >= %s AND trade_date <= %s "
                "ORDER BY trade_date DESC, LPAD(REPLACE(first_limit_time, ':', ''), 6, '0') DESC"
            )
            params = list(codes) + [start_date, end_date]
            async with self.db_manager.pool.acquire() as conn:
                async with conn.cursor(asyncmy.cursors.DictCursor) as cursor:
                    await cursor.execute(sql, params)
                    rows = await cursor.fetchall()
            result = {}
            for row in rows:
                code = row.get("code", "")
                if code and code not in result:
                    td = row.get("trade_date")
                    td_str = td.strftime("%Y-%m-%d") if hasattr(td, "strftime") else str(td or "")[:10]
                    result[code] = {
                        "last_limit_date": td_str,
                        "last_limit_time": str(row.get("last_limit_time", "") or ""),
                        "board_count": int(row.get("board_count", 0) or 0),
                        "limit_stat": str(row.get("limit_stat", "") or ""),
                    }
            return result
        except Exception as e:
            logger.warning(f"批量查涨停记录失败: {e}")
            raise

    # ── 文本组合生成 ──────────────────────────────────────────

    @staticmethod
    def _format_limit_time(time_str: str) -> str:
        """统一格式化涨停时间：092500 / 92503 / 09:25:00 → 09:25:00"""
        if not time_str or time_str in ("-", "--", ""):
            return ""
        t = time_str.strip().replace(":", "")
        if len(t) == 5:
            t = "0" + t
        if len(t) == 6 and t.isdigit():
            return f"{t[:2]}:{t[2:4]}:{t[4:]}"
        return time_str

    @staticmethod
    def _format_limit_info(limit_stat: str, board_count: int) -> str:
        """涨停信息格式化"""
        if board_count > 1:
            return f"{board_count}连板"
        if limit_stat and limit_stat != "-":
            import re
            m = re.match(r'(\d+)月(\d+)日', limit_stat)
            if m:
                return f"{m.group(2)}天{m.group(1)}板"
            return limit_stat
        if board_count == 1:
            return "首板"
        return "-"

    # ── 分页 ─────────────────────────────────────────────────

    @staticmethod
    def _paginate(items: List[Dict], page: int, page_size: int) -> List[Dict]:
        start = (page - 1) * page_size
        return items[start:start + page_size]

    # ── 概念补全 ──────────────────────────────────────────────

    async def get_concept_suggest(self, keyword: str, limit: int = 10) -> List[str]:
        """根据输入片段返回匹配的概念板块名称列表"""
        if not keyword or not keyword.strip():
            return []
        boards = await self._get_concept_boards()
        kw = keyword.strip().lower()
        matched = []
        for b in boards:
            name = b.get("sectorName", "").strip()
            if kw in name.lower():
                matched.append(name)
            if len(matched) >= limit:
                break
        return matched

    # ── KPL题材库详情 ─────────────────────────────────────────

    async def get_kpl_theme_detail(self, keyword: str) -> Dict[str, Any]:
        """
        获取KPL题材库弹窗详情（带 5 分钟内存 TTL 缓存）

        参数:
            keyword: 题材关键词

        返回:
            {title, source, sectorCode, stockGroups}
        """
        if not keyword or not keyword.strip():
            return {}
        keyword = keyword.strip()
        cache_key = keyword.lower()
        now_ts = time.time()
        cached_entry = self._kpl_detail_cache.get(cache_key)
        if cached_entry is not None:
            cached_data, ts = cached_entry
            if now_ts - ts < self._KPL_CACHE_TTL:
                return cached_data

        # 1. 匹配概念板块
        boards = await self._get_concept_boards()
        matched = self._match_boards(keyword, boards)
        if len(matched) != 1:
            logger.info("概念板详情：关键词 %s 匹配 %d 个板块", keyword, len(matched))
            return {}

        # 仅打开能唯一定位的概念板。
        board = matched[0]
        sector_code = board.get("sectorCode", "")
        sector_name = board.get("sectorName", keyword)
        logger.info(f"KPL详情: '{keyword}' → {sector_name} ({sector_code})")

        # 2. 获取成分股（带硬超时）
        from stock_ai_system.eastmoney_api import fetch_board_constituent_stocks
        try:
            stocks_result = await asyncio.wait_for(
                fetch_board_constituent_stocks(sector_code),
                timeout=10.0,
            )
        except asyncio.TimeoutError:
            logger.warning(f"KPL详情获取成分股超时(10s): {sector_code}")
            stocks_result = {}
        except Exception as e:
            logger.warning(f"KPL详情获取成分股失败({sector_code}): {e}")
            stocks_result = {}

        stocks = (stocks_result or {}).get("items", [])
        groups = defaultdict(list)
        for stock in stocks:
            code = stock.get("code")
            if not code:
                continue
            industry = (stock.get("industry") or "").strip()
            groups[industry if industry and industry != "-" else "行业未提供"].append({
                "stockCode": code,
                "stockName": stock.get("name", ""),
            })

        detail_result = {
            "title": sector_name,
            "source": "东方财富",
            "sectorCode": sector_code,
            "partial": not stocks or len(stocks) < (stocks_result or {}).get("total", 0),
            "stockGroups": [
                {"groupName": name, "count": len(items), "stocks": items}
                for name, items in groups.items()
            ],
        }
        if groups and not detail_result["partial"]:
            self._kpl_detail_cache[cache_key] = (detail_result, time.time())
        return detail_result
