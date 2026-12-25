"""统一新闻入库流水线：并发抓取 + 单键防抖 + 串行 upsert + 健康状态 + 概览物化防抖。"""
import asyncio
import logging
import os
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

from core.cache_utils import SingleflightGroup
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.news_engine.adapters import ADAPTER_REGISTRY, AdapterFn
from stock_ai_system.news_engine.enricher import enrich_batch
from stock_ai_system.trading_utils import shanghai_now

logger = logging.getLogger(__name__)

_ADAPTER_FLIGHT = SingleflightGroup()
_OVERVIEW_FLIGHT = SingleflightGroup()
_WRITE_LOCKS: Dict[asyncio.AbstractEventLoop, asyncio.Lock] = {}

WRITER_ADVISORY_LOCK = "unified_news_writer"
JITTER_TOLERANCE_SECONDS = 300
OVERVIEW_DEBOUNCE_SECONDS = 300

_overview_dirty: bool = False
_last_overview_rebuild_at: float = 0.0
_consecutive_failures: Dict[str, int] = {}
MAX_TRANSIENT_FAILURE_SKIP = 1  # 5 分钟内仅容忍单次偶发抖动，连续 2 次失败立即标红


def _get_write_lock() -> asyncio.Lock:
    """按事件循环隔离的进程内写锁，确保任意并发路径峰值仅 1 个写入者。"""
    loop = asyncio.get_running_loop()
    lock = _WRITE_LOCKS.get(loop)
    if lock is None:
        lock = asyncio.Lock()
        _WRITE_LOCKS[loop] = lock
    return lock


def _overview_publish_enabled() -> bool:
    """阶段 3 起默认开启，由统一新闻引擎防抖重算并发布 news_overview。"""
    return os.getenv("UNIFIED_NEWS_OVERVIEW_ENABLED", "1").strip().lower() in ("1", "true", "yes")


def _is_recent_ok(prev_state: Optional[Dict[str, Any]], max_age_sec: int = JITTER_TOLERANCE_SECONDS) -> bool:
    if not prev_state or prev_state.get("status") != "ok":
        return False
    raw = str(prev_state.get("last_ok_at") or "").strip()
    if not raw:
        return False
    try:
        dt = datetime.strptime(raw[:19], "%Y-%m-%d %H:%M:%S")
        return 0 <= (shanghai_now() - dt).total_seconds() <= max_age_sec
    except ValueError:
        return False


async def _sync_one_adapter(
    db,
    adapter_key: str,
    source: str,
    fetch_fn: AdapterFn,
    timeout_sec: float,
    prev_state: Optional[Dict[str, Any]],
    fail_for_test: Optional[str] = None,
) -> Dict[str, Any]:
    """
    同键 singleflight 覆盖完整「抓取 → 富化 → 串行落库 → 状态更新」生命周期。
    并发调用同一适配器只会产生 1 次抓取与 1 次写入。
    """
    async def _run_full() -> Dict[str, Any]:
        key, src, status, raw_items, err, latency_ms = await _fetch_one_raw(
            adapter_key, source, fetch_fn, timeout_sec, fail_for_test=fail_for_test
        )
        async with _get_write_lock():
            return await _write_one(
                db, key, src, status, raw_items, err, latency_ms,
                prev_state=prev_state, force_error=(fail_for_test == adapter_key),
            )

    return await _ADAPTER_FLIGHT.do(adapter_key, _run_full)


async def _fetch_one_raw(
    adapter_key: str,
    source: str,
    fetch_fn: AdapterFn,
    timeout_sec: float,
    fail_for_test: Optional[str] = None,
) -> Tuple[str, str, str, List[Dict[str, Any]], str, int]:
    """只做外网抓取与耗时统计，不写库。"""
    started = time.perf_counter()
    try:
        if fail_for_test == adapter_key:
            raise RuntimeError("forced_adapter_failure")

        raw_items = await asyncio.wait_for(fetch_fn(), timeout=timeout_sec)
        latency_ms = int((time.perf_counter() - started) * 1000)
        if not raw_items:
            return adapter_key, source, "empty", [], "", latency_ms
        return adapter_key, source, "ok", raw_items, "", latency_ms
    except asyncio.CancelledError:
        raise
    except asyncio.TimeoutError:
        latency_ms = int((time.perf_counter() - started) * 1000)
        return adapter_key, source, "error", [], f"timeout after {timeout_sec:.0f}s", latency_ms
    except Exception as exc:
        latency_ms = int((time.perf_counter() - started) * 1000)
        err_text = (str(exc).strip() or type(exc).__name__)[:400]
        return adapter_key, source, "error", [], err_text, latency_ms


async def _write_one(
    db,
    adapter_key: str,
    source: str,
    status: str,
    raw_items: List[Dict[str, Any]],
    error: str,
    latency_ms: int,
    prev_state: Optional[Dict[str, Any]] = None,
    force_error: bool = False,
) -> Dict[str, Any]:
    """串行写入单适配器结果，避免 InnoDB 死锁。"""
    global _overview_dirty

    if status == "ok" and raw_items:
        enriched = enrich_batch(raw_items)
        if not enriched:
            await db.upsert_news_source_state(adapter_key, source, "empty", "", 0, latency_ms)
            return {"adapter": adapter_key, "status": "empty", "written": 0, "affected": 0}

        res = await db.upsert_unified_news_items(enriched)
        if not res or not res.get("saved"):
            err_msg = (res or {}).get("error") or "写入失败"
            await db.upsert_news_source_state(adapter_key, source, "error", err_msg, 0, latency_ms)
            logger.warning(f"[统一新闻] {adapter_key} 入库失败: {err_msg}")
            return {"adapter": adapter_key, "status": "error", "written": 0, "affected": 0}

        affected = int(res.get("affected") or 0)
        _consecutive_failures[adapter_key] = 0
        await db.upsert_news_source_state(adapter_key, source, "ok", "", len(enriched), latency_ms)
        if affected > 0 and any(item.get("include_in_stats") for item in enriched):
            _overview_dirty = True
        logger.info(f"[统一新闻] {adapter_key} 写入 {len(enriched)} 条 (affected={affected}, {latency_ms}ms)")
        return {"adapter": adapter_key, "status": "ok", "written": len(enriched), "affected": affected}

    if status == "empty":
        _consecutive_failures[adapter_key] = 0
        await db.upsert_news_source_state(adapter_key, source, "empty", "", 0, latency_ms)
        return {"adapter": adapter_key, "status": "empty", "written": 0, "affected": 0}

    fail_streak = _consecutive_failures.get(adapter_key, 0) + 1
    _consecutive_failures[adapter_key] = fail_streak
    if not force_error and fail_streak <= MAX_TRANSIENT_FAILURE_SKIP and _is_recent_ok(prev_state):
        logger.warning(f"[统一新闻] {adapter_key} 第 {fail_streak} 次偶发失败（5 分钟内曾成功，暂维持正常状态）: {error}")
        return {"adapter": adapter_key, "status": "degraded_ok", "written": 0, "affected": 0}

    await db.upsert_news_source_state(adapter_key, source, "error", error or "unknown_error", 0, latency_ms)
    logger.warning(f"[统一新闻] {adapter_key} 失败 (连续 {fail_streak} 次): {error}")
    return {"adapter": adapter_key, "status": "error", "written": 0, "affected": 0}


async def maybe_rebuild_news_overview(*, force: bool = False) -> bool:
    """
    从 unified_news_item 防抖重算当日 news_overview。
    阶段 1/2 需显式设置 UNIFIED_NEWS_OVERVIEW_ENABLED=1 或 force=True 才会覆盖线上 news_overview。
    """
    global _overview_dirty, _last_overview_rebuild_at

    if not force and not _overview_publish_enabled():
        return False
    if not force and not _overview_dirty:
        return False
    now_ts = time.time()
    if not force and (now_ts - _last_overview_rebuild_at) < OVERVIEW_DEBOUNCE_SECONDS:
        return False

    async def _do_rebuild() -> bool:
        global _overview_dirty, _last_overview_rebuild_at
        db = get_async_db()
        if db is None:
            return False
        today = shanghai_now().date()
        stats = await db.get_unified_daily_sentiment_stats(today, include_in_stats=1)
        if not stats:
            return False
        from services.news_service import NewsService, _normalize_unified_news_rows, extract_keywords

        rows = await db.list_unified_news_dedup(today, include_in_stats=1, limit=None)
        news_list = _normalize_unified_news_rows(rows)

        keywords = await asyncio.to_thread(extract_keywords, news_list) if news_list else []
        negative_list = [n for n in news_list if n.get("sentiment") == "negative"]
        top_negative = sorted(negative_list, key=lambda x: x.get("sentiment_score", 0))[:10]
        trend = await NewsService().get_sentiment_trend(end_date=today)
        overview = {
            "total_count": stats["total_count"],
            "positive_count": stats["positive_count"],
            "neutral_count": stats["neutral_count"],
            "negative_count": stats["negative_count"],
            "positive_pct": stats["positive_pct"],
            "neutral_pct": stats["neutral_pct"],
            "negative_pct": stats["negative_pct"],
            "keywords": keywords,
            "top_negative": top_negative,
            "trend": trend,
            "update_time": shanghai_now().strftime("%Y-%m-%d %H:%M:%S"),
            "from_cache": False,
        }
        saved = await db.save_news_overview(overview, trade_date=today)
        if saved:
            _overview_dirty = False
            _last_overview_rebuild_at = time.time()
            logger.info(f"[统一新闻] 已重算并发布 news_overview ({today}, total={stats['total_count']})")
            return True
        return False

    return bool(await _OVERVIEW_FLIGHT.do("rebuild_overview", _do_rebuild))


async def run_unified_news_sync(
    *,
    only: Optional[Sequence[str]] = None,
    fail_for_test: Optional[str] = None,
    rebuild_overview: Optional[bool] = None,
) -> Dict[str, Any]:
    """
    统一新闻同步入口：并发拉取选中适配器，串行富化入库，单源失败不牵连其余源。
    """
    db = get_async_db()
    prev_states = await db.list_news_source_states()

    selected: List[Tuple[str, str, AdapterFn, float]] = []
    for adapter_key, (source, fn, timeout_sec) in ADAPTER_REGISTRY.items():
        if only is not None and adapter_key not in only:
            continue
        selected.append((adapter_key, source, fn, timeout_sec))
    if not selected:
        return {"results": [], "overview_rebuilt": False}

    tasks = [
        _sync_one_adapter(
            db, key, source, fn, timeout_sec,
            prev_state=prev_states.get(key),
            fail_for_test=fail_for_test,
        )
        for key, source, fn, timeout_sec in selected
    ]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    summary_results: List[Dict[str, Any]] = []
    for (adapter_key, source, _, _), result in zip(selected, results):
        if isinstance(result, asyncio.CancelledError):
            raise result
        if isinstance(result, Exception):
            async with _get_write_lock():
                summary_results.append(
                    await _write_one(
                        db, adapter_key, source, "error", [], str(result)[:400], 0,
                        prev_state=prev_states.get(adapter_key),
                        force_error=(fail_for_test == adapter_key),
                    )
                )
            continue
        summary_results.append(result)

    should_rebuild = _overview_publish_enabled() if rebuild_overview is None else bool(rebuild_overview)
    rebuilt = False
    if should_rebuild:
        try:
            rebuilt = await maybe_rebuild_news_overview(force=False)
        except Exception as exc:
            logger.warning(f"[统一新闻] 触发 news_overview 重算失败: {exc}")

    return {"results": summary_results, "overview_rebuilt": rebuilt}
