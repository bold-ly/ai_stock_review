"""华尔街见闻统一适配器（合并快讯 global/a-stock 与资讯文章 global/shares）。"""
import asyncio
import json
from typing import Any, Dict, List

import httpx

from stock_ai_system.news_engine.adapters.common import DEFAULT_TIMEOUT, UA
from stock_ai_system.news_engine.models import build_unified_item, parse_shanghai_dt

WSCN_LIVES_URL = "https://api-one-wscn.awtmt.com/apiv1/content/lives"
WSCN_ARTICLES_URL = "https://api-one-wscn.awtmt.com/apiv1/content/articles"

WSCN_HEADERS = {
    "User-Agent": UA,
    "Referer": "https://wallstreetcn.com/",
    "Origin": "https://wallstreetcn.com",
    "Connection": "close",
}


def parse_wscn_lives_payload(payload: Dict[str, Any], channel: str = "global-channel") -> List[Dict[str, Any]]:
    rows = ((payload or {}).get("data") or {}).get("items") or []
    out: List[Dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        eid = row.get("id")
        if not eid:
            continue
        content = str(row.get("content_text") or row.get("content") or row.get("title_complete") or "")
        title = str(row.get("title") or "")
        uri = str(row.get("uri") or "").strip() or f"https://wallstreetcn.com/lives/{eid}"
        out.append(
            build_unified_item(
                source="wscn",
                channel=channel,
                content_type="flash",
                external_id=f"live-{eid}",
                title=title,
                content=content,
                url=uri,
                publish_time=parse_shanghai_dt(row.get("display_time") or row.get("created_at")),
            )
        )
    return out


def parse_wscn_articles_payload(payload: Dict[str, Any], category: str = "global") -> List[Dict[str, Any]]:
    raw = (payload or {}).get("data")
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            return []
    if isinstance(raw, list):
        rows = raw
    elif isinstance(raw, dict):
        rows = raw.get("items") or []
    else:
        return []

    out: List[Dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        eid = row.get("id")
        if not eid:
            continue
        title = str(row.get("title") or "").strip()
        if not title:
            continue
        content = str(row.get("content_short") or row.get("content") or "")
        uri = str(row.get("uri") or "").strip()
        out.append(
            build_unified_item(
                source="wscn",
                channel=f"article-{category}",
                content_type="article",
                external_id=f"article-{eid}",
                title=title,
                content=content,
                url=uri,
                publish_time=parse_shanghai_dt(row.get("display_time") or row.get("created_at")),
            )
        )
    return out


async def _get_json_with_retry(client: httpx.AsyncClient, url: str, params: Dict[str, Any], attempts: int = 3) -> Dict[str, Any]:
    last_err: Exception | None = None
    for attempt in range(attempts):
        try:
            if attempt > 0:
                await asyncio.sleep(0.35 * attempt)
            resp = await client.get(url, params=params)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:
            last_err = exc
    assert last_err is not None
    raise last_err


async def fetch_wscn_lives() -> List[Dict[str, Any]]:
    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT, headers=WSCN_HEADERS) as client:
        results = await asyncio.gather(
            _get_json_with_retry(client, WSCN_LIVES_URL, {"channel": "global-channel", "client": "pc", "limit": 30}),
            _get_json_with_retry(client, WSCN_LIVES_URL, {"channel": "a-stock-channel", "client": "pc", "limit": 30}),
            return_exceptions=True,
        )
    out: List[Dict[str, Any]] = []
    seen = set()
    first_err: Exception | None = None
    for channel, res in zip(("global-channel", "a-stock-channel"), results):
        if isinstance(res, Exception):
            if first_err is None:
                first_err = res
            continue
        for item in parse_wscn_lives_payload(res, channel=channel):
            if item["external_id"] not in seen:
                seen.add(item["external_id"])
                out.append(item)
    if not out and first_err is not None:
        raise first_err
    return out


async def fetch_wscn_articles() -> List[Dict[str, Any]]:
    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT, headers=WSCN_HEADERS) as client:
        results = await asyncio.gather(
            _get_json_with_retry(client, WSCN_ARTICLES_URL, {"category": "global", "limit": 30, "platform": "wscn-platform"}),
            _get_json_with_retry(client, WSCN_ARTICLES_URL, {"category": "shares", "limit": 30, "platform": "wscn-platform"}),
            return_exceptions=True,
        )
    out: List[Dict[str, Any]] = []
    seen = set()
    first_err: Exception | None = None
    for category, res in zip(("global", "shares"), results):
        if isinstance(res, Exception):
            if first_err is None:
                first_err = res
            continue
        for item in parse_wscn_articles_payload(res, category=category):
            if item["external_id"] not in seen:
                seen.add(item["external_id"])
                out.append(item)
    if not out and first_err is not None:
        raise first_err
    return out
