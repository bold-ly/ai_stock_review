"""
调度入口：外网六源并发抓取，入库串行，避免 InnoDB 死锁。
单源失败只更新该源状态。
"""
import asyncio
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.flash_news.fetchers import FETCHERS

logger = logging.getLogger(__name__)

SOURCE_TIMEOUT = 15.0


async def _fetch_one(
    source: str,
    fetch_fn,
    fail_for_test: Optional[str] = None,
) -> Tuple[str, str, List[Dict[str, Any]], str]:
    """只做外网拉取，不写库。返回 source, status, items, error"""
    try:
        if fail_for_test == source:
            raise RuntimeError("forced_adapter_failure")
        items = await asyncio.wait_for(fetch_fn(), timeout=SOURCE_TIMEOUT)
        if not items:
            return source, "empty", [], ""
        return source, "ok", items, ""
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        return source, "error", [], str(exc)[:400]


def _is_recent_ok(prev_state: Optional[Dict[str, Any]], max_age_sec: int = 300) -> bool:
    if not prev_state or prev_state.get("status") != "ok":
        return False
    raw = str(prev_state.get("last_ok_at") or "").strip()
    if not raw:
        return False
    try:
        dt = datetime.strptime(raw[:19], "%Y-%m-%d %H:%M:%S")
        return (datetime.now() - dt).total_seconds() <= max_age_sec
    except Exception:
        return False


async def _write_one(
    source: str,
    status: str,
    items: List[Dict[str, Any]],
    error: str,
    prev_state: Optional[Dict[str, Any]] = None,
    force_error: bool = False,
) -> None:
    db = get_async_db()
    if status == "ok" and items:
        saved = await db.upsert_flash_news_items(items)
        if not saved:
            await db.upsert_flash_news_source_state(source, "error", "写入失败", 0)
            logger.warning(f"[快讯] {source} 写入失败")
            return
        await db.upsert_flash_news_source_state(source, "ok", "", len(items))
        logger.info(f"[快讯] {source} 写入 {len(items)} 条")
        return
    if status == "empty":
        await db.upsert_flash_news_source_state(source, "empty", "", 0)
        logger.info(f"[快讯] {source} 空列表")
        return
    if not force_error and _is_recent_ok(prev_state, max_age_sec=300):
        # 5 分钟内刚成功过时，单次偶发网络抖动不立即标红，也不刷新 last_ok_at，超时仍未恢复再标 error
        logger.warning(f"[快讯] {source} 偶发失败（5 分钟内曾成功，暂维持正常状态）: {error}")
        return
    await db.upsert_flash_news_source_state(source, "error", error, 0)
    logger.warning(f"[快讯] {source} 失败: {error}")


async def run_flash_news_sync(fail_for_test: Optional[str] = None, only: Optional[Sequence[str]] = None) -> None:
    """
    fail_for_test: 验收用，指定 source 人为失败，确认其他源仍写入
    only: 只跑部分源
    """
    db = get_async_db()
    prev_states = await db.list_flash_news_source_states()

    tasks = []
    sources = []
    for source, fetch_fn in FETCHERS.items():
        if only and source not in only:
            continue
        sources.append(source)
        tasks.append(_fetch_one(source, fetch_fn, fail_for_test=fail_for_test))
    if not tasks:
        return

    results = await asyncio.gather(*tasks, return_exceptions=True)
    for source, result in zip(sources, results):
        prev = prev_states.get(source)
        force_err = fail_for_test == source
        if isinstance(result, asyncio.CancelledError):
            raise result
        if isinstance(result, Exception):
            await _write_one(source, "error", [], str(result)[:400], prev_state=prev, force_error=force_err)
            continue
        src, status, items, error = result
        await _write_one(src, status, items, error, prev_state=prev, force_error=force_err)
