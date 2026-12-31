"""
题材成分股工作台服务
- 复用东方财富单板块按需快照（单次无盲重试）
- 复用 MemoryTTLCache、SingleflightGroup、CollectorGuard 与 RateLimitError
- 复用本地 limit_up_stocks 表补充真实单股涨停标记
- 复用本地 stock_kline_daily 表批量读取迷你日 K 线（零外部请求）
"""
from __future__ import annotations

import asyncio
from collections import OrderedDict, defaultdict
from datetime import datetime
import logging
import math
import re
import time
from typing import Any, Dict, FrozenSet, List, Optional, Tuple

from core.cache_utils import MemoryTTLCache, SingleflightGroup
from services.dark_pool_service import CollectorGuard, RateLimitError
from services.theme_search_service import ThemeSearchService
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.trading_utils import get_latest_closed_trading_day, shanghai_now

logger = logging.getLogger(__name__)

_BOARD_CODE_RE = re.compile(r"^BK\d{4,8}$")
_STOCK_CODE_RE = re.compile(r"^\d{6}$")

FRESH_TTL_SECONDS = 300
CAPPED_PARTIAL_TTL_SECONDS = 120
STALE_MAX_AGE_SECONDS = 6 * 3600
CACHE_MAX_ENTRIES = 128
LIMIT_UP_TTL_TODAY_SECONDS = 60
LIMIT_UP_TTL_HISTORY_SECONDS = 600
FETCH_CONCURRENCY = 4
FETCH_HTTP_TIMEOUT = 6.0
FETCH_TOTAL_TIMEOUT = 12.0
MAX_CONSTITUENT_PAGES = 8
MAX_MINI_KLINE_CODES = 100
DEFAULT_MINI_KLINE_DAYS = 15
DEFAULT_NEWS_DAYS = 14
DEFAULT_NEWS_LIMIT = 20
NEWS_TTL_SECONDS = 300
MAX_NEWS_KEYWORDS = 12
UNKNOWN_INDUSTRY_LABEL = "行业未提供"

_BOARD_NOISE_SUFFIX_RE = re.compile(r"_(?:含一字|不含一字)$")
_BOARD_TAIL_SUFFIX_RE = re.compile(r"(?:概念板块|概念股|概念|板块|题材)$")


def extract_theme_search_terms(board_name: Optional[str]) -> List[str]:
    """清洗概念板块名称，保留核心检索词（去除 _含一字 与 概念/板块/题材 等后缀）。"""
    raw = str(board_name or "").strip()
    if not raw:
        return []
    base = _BOARD_NOISE_SUFFIX_RE.sub("", raw).strip()
    candidates: List[str] = []
    if len(base) >= 2:
        candidates.append(base)
    stripped_tail = _BOARD_TAIL_SUFFIX_RE.sub("", base).strip()
    if len(stripped_tail) >= 2:
        candidates.append(stripped_tail)
    for stem in (base, stripped_tail):
        if stem.startswith("昨日") and len(stem) > 3:
            no_yest = stem[2:].strip()
            if len(no_yest) >= 2:
                candidates.append(no_yest)

    out: List[str] = []
    seen = set()
    for term in candidates:
        key = term.lower()
        if key not in seen:
            seen.add(key)
            out.append(term)
    return out


def _sanitize_http_url(raw: Any) -> str:
    url = str(raw or "").strip()
    if url.startswith("https://") or url.startswith("http://"):
        return url
    return ""


_TITLE_BRACKET_SPACE_RE = re.compile(r"[【】\[\]「」『』\s]+")
_LEADING_BRACKET_HEADLINE_RE = re.compile(r"^\s*[【\[]([^】\]]{6,})[】\]]")


def _normalize_news_title_key(raw: Any) -> str:
    return _TITLE_BRACKET_SPACE_RE.sub("", str(raw or "")).lower()


def _extract_news_title_keys(raw: Any) -> List[str]:
    text = str(raw or "").strip()
    if not text:
        return []
    keys: List[str] = []
    full_key = _normalize_news_title_key(text)
    if full_key:
        keys.append(full_key)
    m = _LEADING_BRACKET_HEADLINE_RE.match(text)
    if m:
        lead_key = _normalize_news_title_key(m.group(1))
        if len(lead_key) >= 6 and lead_key not in keys:
            keys.append(lead_key)
    return keys


def _summarize_news_content(raw: Any, max_len: int = 220) -> str:
    text = " ".join(str(raw or "").split())
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


class ThemeConstituentsUnavailableError(RuntimeError):
    """上游冷却或失败且无可用缓存时抛出（附脱敏 collectorStatus）。"""

    def __init__(self, message: str, collector_status: Dict[str, Any]):
        super().__init__(message)
        self.message = message
        self.collector_status = collector_status


class ThemeConstituentsMissingError(LookupError):
    """No published snapshot for the requested scope."""


class ThemeConstituentsService:
    """题材成分股与批量迷你日 K 线服务。"""

    def __init__(self) -> None:
        self._fresh_cache = MemoryTTLCache(max_entries=CACHE_MAX_ENTRIES)
        self._stale_cache: "OrderedDict[str, Tuple[Dict[str, Any], float]]" = OrderedDict()
        self._limit_up_cache = MemoryTTLCache(max_entries=8)
        self._news_cache = MemoryTTLCache(max_entries=CACHE_MAX_ENTRIES)
        self._singleflight = SingleflightGroup()
        self._guard = CollectorGuard(group="theme_constituents", base_interval_min=1)
        self._sem_by_loop: Dict[asyncio.AbstractEventLoop, asyncio.Semaphore] = {}

    @property
    def db_manager(self):
        return get_async_db()

    def _get_fetch_semaphore(self) -> asyncio.Semaphore:
        loop = asyncio.get_running_loop()
        if len(self._sem_by_loop) > 8:
            for lp in [k for k in list(self._sem_by_loop.keys()) if k.is_closed()]:
                self._sem_by_loop.pop(lp, None)
        sem = self._sem_by_loop.get(loop)
        if sem is None:
            sem = asyncio.Semaphore(FETCH_CONCURRENCY)
            self._sem_by_loop[loop] = sem
        return sem

    # ── 参数校验 ──────────────────────────────────────────────

    @staticmethod
    def validate_board_code(board_code: str) -> str:
        clean = str(board_code or "").strip().upper()
        if not _BOARD_CODE_RE.match(clean):
            raise ValueError("板块代码格式不正确，应为 BK 开头加 4~8 位数字")
        return clean

    @staticmethod
    def validate_trade_date(trade_date: Optional[str]) -> Optional[str]:
        if trade_date is None or not str(trade_date).strip():
            return None
        clean = str(trade_date).strip()[:10]
        try:
            datetime.strptime(clean, "%Y-%m-%d")
        except ValueError as exc:
            raise ValueError("trade_date 格式错误，应为 YYYY-MM-DD") from exc
        return clean

    @staticmethod
    def normalize_stock_codes(codes: List[str]) -> List[str]:
        if len(codes) > MAX_MINI_KLINE_CODES:
            raise ValueError(f"单次最多查询 {MAX_MINI_KLINE_CODES} 只股票")
        out: List[str] = []
        seen = set()
        for raw in codes:
            code = str(raw or "").strip()
            if not _STOCK_CODE_RE.match(code):
                raise ValueError("股票代码格式不正确，应为 6 位数字")
            if code not in seen:
                seen.add(code)
                out.append(code)
        return out

    # ── 缓存辅助 ──────────────────────────────────────────────

    def _put_stale(self, board_code: str, snapshot: Dict[str, Any]) -> None:
        self._stale_cache.pop(board_code, None)
        self._stale_cache[board_code] = (snapshot, time.monotonic())
        while len(self._stale_cache) > CACHE_MAX_ENTRIES:
            self._stale_cache.popitem(last=False)

    def _get_stale(self, board_code: str) -> Optional[Dict[str, Any]]:
        entry = self._stale_cache.get(board_code)
        if not entry:
            return None
        snapshot, saved_mono = entry
        if time.monotonic() - saved_mono > STALE_MAX_AGE_SECONDS:
            self._stale_cache.pop(board_code, None)
            return None
        self._stale_cache.move_to_end(board_code)
        return snapshot

    # ── 上游单板块快照抓取 ─────────────────────────────────────

    async def _fetch_board_snapshot_upstream(self, board_code: str) -> Dict[str, Any]:
        from stock_ai_system.eastmoney_api import fetch_board_constituent_stocks_once

        sem = self._get_fetch_semaphore()
        captured_at = shanghai_now()
        start_mono = time.monotonic()

        try:
            raw_result = await asyncio.wait_for(
                fetch_board_constituent_stocks_once(
                    board_code,
                    timeout=FETCH_HTTP_TIMEOUT,
                    max_pages=MAX_CONSTITUENT_PAGES,
                    sem=sem,
                ),
                timeout=FETCH_TOTAL_TIMEOUT,
            )
        except Exception as err:
            self._guard.record_failure(err)
            logger.warning(
                "[题材成分股] 板块 %s 拉取失败: %s (state=%s)",
                board_code,
                "上游限流" if isinstance(err, RateLimitError) else type(err).__name__,
                self._guard.snapshot()["state"],
            )
            raise

        cost = time.monotonic() - start_mono
        raw_items = (raw_result or {}).get("items") or []
        if not raw_items:
            err = RuntimeError("EMPTY_RESPONSE")
            self._guard.record_failure(err)
            raise err

        normalized_rows = []
        seen_codes = set()
        for s in raw_items:
            code = str(s.get("code") or "").strip()
            if not _STOCK_CODE_RE.match(code) or code in seen_codes:
                continue
            seen_codes.add(code)
            industry = str(s.get("industry") or "").strip()
            group_name = industry if industry and industry not in ("-", "--") else UNKNOWN_INDUSTRY_LABEL
            normalized_rows.append({
                "stockCode": code,
                "stockName": str(s.get("name") or "").strip(),
                "industry": group_name,
                "region": str(s.get("region") or "").strip(),
                "latestPrice": ThemeSearchService._opt_float(s.get("latestPrice")),
                "changePct": ThemeSearchService._opt_float(s.get("changePct")),
                "turnoverRate": ThemeSearchService._opt_float(s.get("turnoverRate"), allow_negative=False),
                "floatMarketCap": ThemeSearchService._opt_float(
                    s.get("circulatingMarketCap"), scale=1e8, allow_negative=False
                ),
                "totalMarketCap": ThemeSearchService._opt_float(
                    s.get("totalMarketCap"), scale=1e8, allow_negative=False
                ),
            })

        expected_total = (raw_result or {}).get("total")
        if not isinstance(expected_total, int) or isinstance(expected_total, bool):
            expected_total = None
        capped = bool((raw_result or {}).get("capped", False))
        covered = min(expected_total, MAX_CONSTITUENT_PAGES * 100) if expected_total is not None else 0
        if (
            not covered
            or len(normalized_rows) != covered
            or capped != (expected_total > covered)
        ):
            err = RuntimeError("INCOMPLETE_SNAPSHOT")
            self._guard.record_failure(err)
            logger.warning(
                "[题材成分股] 拒绝发布板块 %s，实际 %d / 预期 %s (capped=%s)",
                board_code, len(normalized_rows), expected_total, capped,
            )
            raise err

        snapshot = {
            "boardCode": board_code,
            "boardName": str((raw_result or {}).get("boardName") or "").strip(),
            "source": "东方财富",
            "cachedAt": captured_at.strftime("%Y-%m-%d %H:%M:%S"),
            "snapshotTradeDate": get_latest_closed_trading_day(captured_at, 9, 25).isoformat(),
            "expectedTotal": expected_total,
            "total": len(normalized_rows),
            "partial": capped,
            "capped": capped,
            "stocks": normalized_rows,
        }
        self._guard.record_success(cost)
        await self.db_manager.save_theme_constituent_snapshot(snapshot, captured_at)
        if not capped or self._get_stale(board_code) is None:
            self._put_stale(board_code, snapshot)
        ttl = CAPPED_PARTIAL_TTL_SECONDS if capped else FRESH_TTL_SECONDS
        self._fresh_cache.set(board_code, snapshot, ttl_seconds=ttl)
        return snapshot

    def collector_status(self, now: Optional[datetime] = None) -> Dict[str, Any]:
        return self._guard.snapshot(now)

    async def collect_board_snapshot(
        self, board_code: str, *, deadline: Optional[float] = None,
    ) -> Dict[str, Any]:
        clean_code = self.validate_board_code(board_code)

        async def collect():
            # The shared task owns its deadline, even if all of its waiters leave.
            async with asyncio.timeout_at(deadline):
                status = self.collector_status()
                if status["state"] == "cooldown":
                    raise ThemeConstituentsUnavailableError("上游数据源冷却中，请稍后重试", status)
                async with self.db_manager.theme_constituent_collection_lock() as acquired:
                    if not acquired:
                        raise ThemeConstituentsUnavailableError("正在采集题材成分股，请稍后重试", status)
                    return await self._fetch_board_snapshot_upstream(clean_code)

        async with asyncio.timeout_at(deadline):
            return await self._singleflight.do(f"constituents:{clean_code}", collect)

    # ── 涨停池关联 ────────────────────────────────────────────

    async def _get_limit_up_codes(self, trade_date_str: str) -> Tuple[bool, FrozenSet[str]]:
        """返回 (limit_up_available, 涨停股票代码集合)。DB 异常或不就绪时返回 (False, frozenset())。"""
        cache_key = f"limit_up:{trade_date_str}"
        cached = self._limit_up_cache.get(cache_key)
        if cached is not None:
            return cached

        db = self.db_manager
        if db is None:
            return False, frozenset()

        target_date = datetime.strptime(trade_date_str, "%Y-%m-%d").date()
        try:
            rows = await db.get_limit_up_stocks(trade_date=target_date)
        except Exception as exc:
            logger.warning("[题材成分股] 查询涨停池失败 (%s): %s", trade_date_str, type(exc).__name__)
            return False, frozenset()

        if not rows:
            return False, frozenset()

        code_set = frozenset(
            str(r.get("code") or "").strip()
            for r in rows
            if _STOCK_CODE_RE.match(str(r.get("code") or "").strip())
        )
        available = len(code_set) > 0
        today_str = shanghai_now().strftime("%Y-%m-%d")
        ttl = LIMIT_UP_TTL_TODAY_SECONDS if trade_date_str == today_str else LIMIT_UP_TTL_HISTORY_SECONDS
        if available:
            self._limit_up_cache.set(cache_key, (available, code_set), ttl_seconds=ttl)
        return available, code_set

    async def get_board_limit_up_counts(self, board_codes: List[str], trade_date: str) -> Dict[str, int]:
        available, codes = await self._get_limit_up_codes(trade_date)
        if not available:
            return {}
        members = await self.db_manager.get_theme_constituent_members(board_codes, trade_date)
        return {board: len(codes.intersection(stock_codes)) for board, stock_codes in members.items()}

    # ── 行业分组组装 ──────────────────────────────────────────

    @staticmethod
    def _assemble_payload(
        snapshot: Dict[str, Any],
        *,
        from_cache: bool,
        degraded: bool,
        notice: Optional[str],
        collector_status: Dict[str, Any],
        limit_up_trade_date: str,
        limit_up_available: bool,
        limit_up_codes: FrozenSet[str],
    ) -> Dict[str, Any]:
        enriched_stocks: List[Dict[str, Any]] = []
        groups_map: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        total_limit_up = 0

        for base in snapshot.get("stocks") or []:
            code = base["stockCode"]
            is_limit_up: Optional[bool] = (code in limit_up_codes) if limit_up_available else None
            if is_limit_up:
                total_limit_up += 1
            item = {**base, "isLimitUp": is_limit_up}
            enriched_stocks.append(item)
            groups_map[item["industry"]].append(item)

        stock_groups = []
        for group_name, items in sorted(
            groups_map.items(),
            key=lambda kv: (kv[0] == UNKNOWN_INDUSTRY_LABEL, -len(kv[1]), kv[0]),
        ):
            up_count = 0
            down_count = 0
            grp_limit_up = 0
            valid_pcts = []
            for st in items:
                pct = st.get("changePct")
                if isinstance(pct, (int, float)) and math.isfinite(pct):
                    valid_pcts.append(pct)
                    if pct > 0:
                        up_count += 1
                    elif pct < 0:
                        down_count += 1
                if st.get("isLimitUp"):
                    grp_limit_up += 1
            avg_pct = round(sum(valid_pcts) / len(valid_pcts), 2) if valid_pcts else None
            stock_groups.append({
                "groupName": group_name,
                "count": len(items),
                "upCount": up_count,
                "downCount": down_count,
                "limitUpCount": grp_limit_up if limit_up_available else None,
                "avgChangePct": avg_pct,
                "stocks": items,
            })

        return {
            "boardCode": snapshot["boardCode"],
            "boardName": snapshot.get("boardName", ""),
            "source": snapshot.get("source", "东方财富"),
            "cachedAt": snapshot.get("cachedAt", ""),
            "snapshotTradeDate": snapshot.get("snapshotTradeDate"),
            "fromCache": from_cache,
            "degraded": degraded,
            "notice": notice,
            "collectorStatus": collector_status,
            "expectedTotal": snapshot.get("expectedTotal"),
            "total": len(enriched_stocks),
            "partial": bool(snapshot.get("partial", False)),
            "limitUpTradeDate": limit_up_trade_date,
            "limitUpAvailable": limit_up_available,
            "limitUpCount": total_limit_up if limit_up_available and not snapshot.get("partial") else None,
            "stocks": enriched_stocks,
            "stockGroups": stock_groups,
        }

    # ── 对外业务入口 ──────────────────────────────────────────

    async def get_constituents(
        self,
        board_code: str,
        trade_date: Optional[str] = None,
    ) -> Dict[str, Any]:
        """User read path. It never visits the source or publishes a snapshot."""
        clean_code = self.validate_board_code(board_code)
        eff_date = self.validate_trade_date(trade_date) or shanghai_now().date().isoformat()
        snapshot = await self.db_manager.get_theme_constituent_snapshot(clean_code, eff_date)
        if not snapshot:
            raise ThemeConstituentsMissingError()

        captured_at = datetime.fromisoformat(snapshot["cachedAt"])
        ttl = CAPPED_PARTIAL_TTL_SECONDS if snapshot["partial"] else FRESH_TTL_SECONDS
        date_mismatch = snapshot["snapshotTradeDate"] != eff_date
        degraded = date_mismatch or (shanghai_now() - captured_at).total_seconds() >= ttl
        notice = (
            f"暂无 {eff_date} 的成分快照，展示 {snapshot['snapshotTradeDate']} 样本，涨停状态暂无法核验"
            if date_mismatch else
            f"展示最近已发布的成分快照（{snapshot['cachedAt']}）" if degraded else None
        )
        return await self._snapshot_response(snapshot, eff_date, from_cache=True, degraded=degraded, notice=notice)

    async def refresh_constituents(
        self,
        board_code: str,
        trade_date: Optional[str] = None,
        *,
        force_refresh: bool = False,
    ) -> Dict[str, Any]:
        """Controlled collection entry point used by the administrator endpoint."""
        clean_code = self.validate_board_code(board_code)
        eff_date = self.validate_trade_date(trade_date) or shanghai_now().strftime("%Y-%m-%d")

        from_cache = False
        degraded = False
        notice: Optional[str] = None
        snapshot = None if force_refresh else self._fresh_cache.get(clean_code)

        if snapshot is not None:
            from_cache = True
        elif self._guard.is_cooling_down():
            status = self._guard.snapshot()
            stale = self._get_stale(clean_code) or await self.db_manager.get_theme_constituent_snapshot(clean_code, eff_date)
            if stale is None:
                until = status.get("cooldownUntil") or "稍后"
                raise ThemeConstituentsUnavailableError(
                    f"上游数据源限流或异常冷却中，预计 {until} 后恢复",
                    collector_status=status,
                )
            snapshot = stale
            from_cache = True
            degraded = True
            until = status.get("cooldownUntil") or "稍后"
            notice = f"上游冷却中，暂展示缓存快照（{stale.get('cachedAt') or '--'}），预计 {until} 后恢复"
        else:
            try:
                snapshot = await self.collect_board_snapshot(clean_code)
            except Exception as err:
                status = self._guard.snapshot()
                stale = self._get_stale(clean_code) or await self.db_manager.get_theme_constituent_snapshot(clean_code, eff_date)
                if stale is None:
                    if isinstance(err, RateLimitError):
                        msg = "上游接口限流，暂时无法获取该题材成分股，请稍后重试"
                    else:
                        msg = "上游接口暂不可用，暂时无法获取该题材成分股，请稍后重试"
                    raise ThemeConstituentsUnavailableError(msg, collector_status=status) from err
                snapshot = stale
                from_cache = True
                degraded = True
                reason = "上游限流" if isinstance(err, RateLimitError) else "上游请求失败"
                notice = f"{reason}，暂展示历史缓存快照（{stale.get('cachedAt') or '--'}）"

        return await self._snapshot_response(
            snapshot, eff_date, from_cache=from_cache, degraded=degraded, notice=notice,
        )

    async def _snapshot_response(
        self, snapshot: dict, eff_date: str, *, from_cache: bool, degraded: bool, notice: Optional[str],
    ) -> dict:
        limit_up_available, limit_up_codes = False, frozenset()
        if snapshot.get("snapshotTradeDate") == eff_date:
            limit_up_available, limit_up_codes = await self._get_limit_up_codes(eff_date)
        return self._assemble_payload(
            snapshot,
            from_cache=from_cache,
            degraded=degraded,
            notice=notice,
            collector_status=self._guard.snapshot(),
            limit_up_trade_date=eff_date,
            limit_up_available=limit_up_available,
            limit_up_codes=limit_up_codes,
        )

    async def get_mini_klines(
        self,
        codes: List[str],
        days: int = DEFAULT_MINI_KLINE_DAYS,
    ) -> Dict[str, Any]:
        clean_codes = self.normalize_stock_codes(codes)
        limit_days = int(days or DEFAULT_MINI_KLINE_DAYS)
        if limit_days < 5 or limit_days > 30:
            raise ValueError("days 参数须在 5~30 之间")

        if not clean_codes:
            return {
                "days": limit_days,
                "latestDate": None,
                "coverage": {"requested": 0, "hit": 0},
                "items": {},
            }

        db = self.db_manager
        if db is None:
            raise RuntimeError("数据库未初始化")

        grouped = await db.get_stock_kline_daily_batch(clean_codes, days=limit_days)
        items: Dict[str, List[Dict[str, Any]]] = {}
        latest_date: Optional[str] = None
        for code in clean_codes:
            bars = grouped.get(code) or []
            if bars:
                items[code] = bars
                bar_last = bars[-1].get("date")
                if bar_last and (latest_date is None or bar_last > latest_date):
                    latest_date = bar_last

        return {
            "days": limit_days,
            "latestDate": latest_date,
            "coverage": {"requested": len(clean_codes), "hit": len(items)},
            "items": items,
        }

    @staticmethod
    def _format_news_item(
        row: Dict[str, Any],
        *,
        match_type: str,
        match_label: str,
        matched_keywords: List[str],
    ) -> Dict[str, Any]:
        stocks_raw = row.get("stocks_json")
        stocks = stocks_raw if isinstance(stocks_raw, list) else []
        return {
            "source": str(row.get("source") or ""),
            "channel": str(row.get("channel") or ""),
            "contentType": str(row.get("content_type") or ""),
            "title": str(row.get("title") or "").strip(),
            "titleHash": str(row.get("title_hash") or ""),
            "summary": _summarize_news_content(row.get("content")),
            "url": _sanitize_http_url(row.get("url")),
            "publishTime": str(row.get("publish_time") or ""),
            "tradeDate": str(row.get("trade_date") or ""),
            "sentiment": str(row.get("sentiment") or "neutral"),
            "sentimentScore": row.get("sentiment_score"),
            "matchType": match_type,
            "matchLabel": match_label,
            "matchedKeywords": matched_keywords,
            "stocks": stocks[:8],
        }

    @staticmethod
    def _select_core_news_stocks(
        stocks: List[Dict[str, Any]],
        limit_up_codes: FrozenSet[str],
        limit_count: int = 6,
    ) -> List[Tuple[str, str]]:
        ranked: List[Tuple[int, float, str, str]] = []
        seen = set()
        for raw in stocks or []:
            code = str(raw.get("stockCode") or "").strip()
            name = str(raw.get("stockName") or "").strip()
            if not _STOCK_CODE_RE.match(code) or code in seen:
                continue
            seen.add(code)
            is_limit = 1 if code in limit_up_codes else 0
            pct_val = raw.get("changePct")
            pct_sort = float(pct_val) if isinstance(pct_val, (int, float)) and math.isfinite(pct_val) else -999.0
            ranked.append((is_limit, pct_sort, code, name))
        ranked.sort(key=lambda item: (-item[0], -item[1], item[2]))
        return [(code, name) for _, _, code, name in ranked[:limit_count]]

    async def get_theme_news(
        self,
        board_code: str,
        board_name: Optional[str] = None,
        trade_date: Optional[str] = None,
        days: int = DEFAULT_NEWS_DAYS,
        limit: int = DEFAULT_NEWS_LIMIT,
    ) -> Dict[str, Any]:
        """检索题材名称及核心涨停/领涨成分股近期关联新闻（纯本地 DB，零外部抓取）。"""
        clean_code = self.validate_board_code(board_code)
        eff_date = self.validate_trade_date(trade_date) or shanghai_now().date().isoformat()
        lookback_days = int(days)
        if lookback_days < 1 or lookback_days > 60:
            raise ValueError("days 参数须在 1~60 之间")
        safe_limit = int(limit)
        if safe_limit < 1 or safe_limit > 50:
            raise ValueError("limit 参数须在 1~50 之间")

        db = self.db_manager
        if db is None:
            raise RuntimeError("数据库未初始化")

        clean_name_hint = str(board_name or "").strip()
        cache_key = f"news:{clean_code}:{eff_date}:{clean_name_hint}:{lookback_days}:{safe_limit}"
        cached = self._news_cache.get(cache_key)
        if cached is not None:
            return cached

        async def _load() -> Dict[str, Any]:
            cached_again = self._news_cache.get(cache_key)
            if cached_again is not None:
                return cached_again

            snapshot = await db.get_theme_constituent_snapshot(clean_code, eff_date)
            resolved_name = clean_name_hint or str((snapshot or {}).get("boardName") or "").strip()
            theme_terms = extract_theme_search_terms(resolved_name)

            stocks = (snapshot or {}).get("stocks") or []
            core_stocks: List[Tuple[str, str]] = []
            stock_keywords: List[str] = []
            if stocks:
                limit_up_available, limit_up_codes = await self._get_limit_up_codes(eff_date)
                core_stocks = self._select_core_news_stocks(
                    stocks,
                    limit_up_codes if limit_up_available else frozenset(),
                )
                seen_kw = set()
                for code, name in core_stocks:
                    for term in (name, code):
                        t = term.strip()
                        if len(t) >= 2 and t.lower() not in seen_kw:
                            seen_kw.add(t.lower())
                            stock_keywords.append(t)
                        if len(stock_keywords) >= MAX_NEWS_KEYWORDS:
                            break
                    if len(stock_keywords) >= MAX_NEWS_KEYWORDS:
                        break

            # 双路并行检索：每路独立抓取最多 safe_limit 条（适度超采样以抵消跨源括弧重复）
            db_fetch_limit = min(100, max(safe_limit * 2, 20))
            if theme_terms and stock_keywords:
                theme_rows, const_rows = await asyncio.gather(
                    db.search_unified_news_recent(
                        keywords=theme_terms,
                        days=lookback_days,
                        limit=db_fetch_limit,
                    ),
                    db.search_unified_news_recent(
                        keywords=stock_keywords,
                        days=lookback_days,
                        limit=db_fetch_limit,
                    ),
                )
            elif theme_terms:
                theme_rows = await db.search_unified_news_recent(
                    keywords=theme_terms,
                    days=lookback_days,
                    limit=db_fetch_limit,
                )
                const_rows = []
            elif stock_keywords:
                theme_rows = []
                const_rows = await db.search_unified_news_recent(
                    keywords=stock_keywords,
                    days=lookback_days,
                    limit=db_fetch_limit,
                )
            else:
                theme_rows, const_rows = [], []

            seen_hashes = set()
            seen_titles = set()

            def _is_dup(item_row: Dict[str, Any]) -> bool:
                th = str(item_row.get("title_hash") or "").strip()
                if th and th in seen_hashes:
                    return True
                title_keys = _extract_news_title_keys(item_row.get("title"))
                if any(k in seen_titles for k in title_keys):
                    return True
                if th:
                    seen_hashes.add(th)
                seen_titles.update(title_keys)
                return False

            theme_items: List[Dict[str, Any]] = []
            for row in theme_rows:
                if len(theme_items) >= safe_limit:
                    break
                if _is_dup(row):
                    continue
                haystack = f"{row.get('title') or ''} {row.get('content') or ''}".lower()
                hits = [t for t in theme_terms if t.lower() in haystack] or [theme_terms[0]]
                theme_items.append(
                    self._format_news_item(
                        row,
                        match_type="theme",
                        match_label="题材匹配",
                        matched_keywords=hits,
                    )
                )

            const_items: List[Dict[str, Any]] = []
            for row in const_rows:
                if len(const_items) >= safe_limit:
                    break
                if _is_dup(row):
                    continue
                haystack = (
                    f"{row.get('title') or ''} {row.get('content') or ''} "
                    f"{row.get('stocks_json') or ''}"
                ).lower()
                matched_label = "成分股关联"
                hits: List[str] = []
                for code, name in core_stocks:
                    name_hit = bool(name and len(name) >= 2 and name.lower() in haystack)
                    code_hit = bool(code and code in haystack)
                    if name_hit or code_hit:
                        display = name or code
                        if not hits:
                            matched_label = f"成分股关联 · {display}"
                        hits.append(display)
                const_items.append(
                    self._format_news_item(
                        row,
                        match_type="constituent",
                        match_label=matched_label,
                        matched_keywords=hits[:3],
                    )
                )

            final_items = theme_items + const_items
            final_items.sort(
                key=lambda it: (it["publishTime"], 1 if it["matchType"] == "theme" else 0),
                reverse=True,
            )
            theme_cnt = len(theme_items)
            const_cnt = len(const_items)
            result = {
                "boardCode": clean_code,
                "boardName": resolved_name,
                "days": lookback_days,
                "total": len(final_items),
                "themeMatchedCount": theme_cnt,
                "constituentMatchedCount": const_cnt,
                "items": final_items,
            }
            self._news_cache.set(cache_key, result, ttl_seconds=NEWS_TTL_SECONDS)
            return result

        return await self._singleflight.do(cache_key, _load)


theme_constituents_service = ThemeConstituentsService()
