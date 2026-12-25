"""同步 akshare 补充源适配器（独立低并发线程池隔离，禁止阻塞主事件循环）。"""
import asyncio
import hashlib
import re
from concurrent.futures import Future, ThreadPoolExecutor
from threading import Lock
from typing import Any, Callable, Dict, List
from urllib.parse import urlsplit

import akshare as ak

from stock_ai_system.news_engine.models import build_unified_item, normalize_title_hash, parse_shanghai_dt

# 4 个 akshare 补充源各留 1 个独立槽位，防止两个慢源占满池导致其余源连带超时
_AK_EXECUTOR = ThreadPoolExecutor(max_workers=4, thread_name_prefix="news_ak")
_AK_WORK_LOCK = Lock()
_AK_IN_FLIGHT: Dict[Callable[[], List[Dict[str, Any]]], Future] = {}
_FUTU_FLASH_PATH = re.compile(r"/flash/[0-9]+(?:/[^/\s]+)?/?")
_CAIXIN_ARTICLE_DATE = re.compile(r"/(\d{4}-\d{2}-\d{2})/")


def _safe_str(val: Any) -> str:
    s = str(val) if val is not None else ""
    return "" if s.lower() == "nan" else s.strip()


def _deterministic_id(source: str, url: str, title: str, publish_time: str = "") -> str:
    basis = url.strip() or f"{normalize_title_hash(title)}:{publish_time[:10]}"
    return f"{source}-{hashlib.sha256(basis.encode('utf-8')).hexdigest()[:24]}"


def is_futu_flash_url(url: str) -> bool:
    if any(char.isspace() or ord(char) < 32 for char in url):
        return False
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return parts.scheme == "https" and parts.netloc.lower() == "news.futunn.com" and bool(_FUTU_FLASH_PATH.fullmatch(parts.path))


def _sync_fetch_futu() -> List[Dict[str, Any]]:
    df = ak.stock_info_global_futu()
    if df is None or df.empty:
        return []
    out: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        content = _safe_str(row.get("内容", ""))
        title = _safe_str(row.get("标题", ""))
        url = _safe_str(row.get("链接", ""))
        if not content or not is_futu_flash_url(url):
            continue
        if not title:
            title = content[:40] + ("..." if len(content) > 40 else "")
        pub_raw = _safe_str(row.get("发布时间", ""))
        out.append(
            build_unified_item(
                source="futu",
                channel="live",
                content_type="flash",
                external_id=_deterministic_id("futu", url, title, pub_raw),
                title=title,
                content=content,
                url=url,
                publish_time=parse_shanghai_dt(pub_raw),
            )
        )
    return out


def _sync_fetch_ths() -> List[Dict[str, Any]]:
    df = ak.stock_info_global_ths()
    if df is None or df.empty:
        return []
    out: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        title = _safe_str(row.get("标题", ""))
        if not title:
            continue
        content = _safe_str(row.get("内容", ""))
        url = _safe_str(row.get("链接", ""))
        pub_raw = _safe_str(row.get("发布时间", ""))
        out.append(
            build_unified_item(
                source="ths",
                channel="live",
                content_type="flash",
                external_id=_deterministic_id("ths", url, title, pub_raw),
                title=title,
                content=content,
                url=url,
                publish_time=parse_shanghai_dt(pub_raw),
            )
        )
    return out


def _sync_fetch_em() -> List[Dict[str, Any]]:
    df = ak.stock_info_global_em()
    if df is None or df.empty:
        return []
    out: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        title = _safe_str(row.get("标题", ""))
        if not title:
            continue
        content = _safe_str(row.get("摘要", ""))
        url = _safe_str(row.get("链接", ""))
        pub_raw = _safe_str(row.get("发布时间", ""))
        out.append(
            build_unified_item(
                source="em",
                channel="live",
                content_type="flash",
                external_id=_deterministic_id("em", url, title, pub_raw),
                title=title,
                content=content,
                url=url,
                publish_time=parse_shanghai_dt(pub_raw),
            )
        )
    return out


def _sync_fetch_cx() -> List[Dict[str, Any]]:
    df = ak.stock_news_main_cx()
    if df is None or df.empty:
        return []
    out: List[Dict[str, Any]] = []
    for _, row in df.iterrows():
        tag = _safe_str(row.get("tag", ""))
        if not tag:
            continue
        summary = _safe_str(row.get("summary", ""))
        url = _safe_str(row.get("url", ""))
        # 当前 SDK 仅返回 tag/summary/url。官网文章路径提供发布日，分钟和秒未知。
        try:
            parts = urlsplit(url)
        except ValueError:
            continue
        match = _CAIXIN_ARTICLE_DATE.match(parts.path) if parts.hostname == "database.caixin.com" else None
        publish_date = parse_shanghai_dt(match[1]) if match else None
        if publish_date is None:
            continue
        out.append(
            build_unified_item(
                source="cx",
                channel="article",
                content_type="article",
                external_id=_deterministic_id("cx", url, tag),
                title=tag,
                content=summary,
                url=url,
                publish_time=publish_date,
                extra={"publish_time_precision": "date"},
            )
        )
    return out


async def _run_in_ak_pool(fn: Callable[[], List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    # 等待超时不能释放仍在运行的同步任务。同源重试继续等待同一个线程 Future。
    with _AK_WORK_LOCK:
        work = _AK_IN_FLIGHT.get(fn)
        if work is None or work.done():
            work = _AK_EXECUTOR.submit(fn)
            _AK_IN_FLIGHT[fn] = work
    return await asyncio.wrap_future(work)


async def fetch_futu() -> List[Dict[str, Any]]:
    return await _run_in_ak_pool(_sync_fetch_futu)


async def fetch_ths() -> List[Dict[str, Any]]:
    return await _run_in_ak_pool(_sync_fetch_ths)


async def fetch_em() -> List[Dict[str, Any]]:
    return await _run_in_ak_pool(_sync_fetch_em)


async def fetch_cx() -> List[Dict[str, Any]]:
    return await _run_in_ak_pool(_sync_fetch_cx)
