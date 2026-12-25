"""新浪财经 7x24 快讯适配器。"""
from typing import Any, Dict, List

import httpx

from stock_ai_system.news_engine.adapters.common import DEFAULT_TIMEOUT, UA
from stock_ai_system.news_engine.models import build_unified_item, parse_shanghai_dt, strip_html

SINA_ZHIBO_URL = "https://zhibo.sina.com.cn/api/zhibo/feed"


def parse_sina_payload(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows = ((((payload or {}).get("result") or {}).get("data") or {}).get("feed") or {}).get("list") or []
    out: List[Dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        eid = row.get("id")
        if not eid:
            continue
        content = strip_html(row.get("rich_text") or "")
        if not content:
            continue
        out.append(
            build_unified_item(
                source="sina",
                channel="live",
                content_type="flash",
                external_id=eid,
                title=content[:80],
                content=content,
                url="https://finance.sina.com.cn/7x24/",
                publish_time=parse_shanghai_dt(row.get("create_time")),
            )
        )
    return out


async def fetch_sina() -> List[Dict[str, Any]]:
    headers = {
        "User-Agent": UA,
        "Referer": "https://finance.sina.com.cn/7x24/",
    }
    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT, headers=headers) as client:
        resp = await client.get(
            SINA_ZHIBO_URL,
            params={"page": 1, "page_size": 20, "zhibo_id": 152, "tag_id": 0},
        )
        resp.raise_for_status()
        payload = resp.json()
    return parse_sina_payload(payload)
