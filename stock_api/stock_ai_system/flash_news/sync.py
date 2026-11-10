"""
调度入口：外网五源并发抓取，入库串行，避免 InnoDB 死锁。
单源失败只更新该源状态。
"""
import asyncio
import logging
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


async def _write_one(source: str, status: str, items: List[Dict[str, Any]], error: str) -> None:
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
    await db.upsert_flash_news_source_state(source, "error", error, 0)
    logger.warning(f"[快讯] {source} 失败: {error}")


async def run_flash_news_sync(fail_for_test: Optional[str] = None, only: Optional[Sequence[str]] = None) -> None:
    """
    fail_for_test: 验收用，指定 source 人为失败，确认其他源仍写入
    only: 只跑部分源
    """
    db = get_async_db()
    await db.upsert_flash_news_source_state("xueqiu", "not_connected", "本期未接入", 0)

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
        if isinstance(result, asyncio.CancelledError):
            raise result
        if isinstance(result, Exception):
            await _write_one(source, "error", [], str(result)[:400])
            continue
        src, status, items, error = result
        await _write_one(src, status, items, error)
