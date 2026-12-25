"""金十数据快讯适配器。"""
from typing import Any, Dict, List

import httpx

from stock_ai_system.news_engine.adapters.common import DEFAULT_TIMEOUT, UA
from stock_ai_system.news_engine.models import build_unified_item, parse_shanghai_dt

JIN10_URL = "https://flash-api.jin10.com/get_flash_list"


def parse_jin10_payload(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows = (payload or {}).get("data") or []
    out: List[Dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        data = row.get("data") or {}
        if not isinstance(data, dict):
            continue
        eid = row.get("id") or data.get("id")
        if not eid:
            continue
        pub = parse_shanghai_dt(str(eid)[:12])
        link = str(data.get("link") or data.get("source_link") or "").strip()
        if not link.startswith("http"):
            link = f"https://flash.jin10.com/detail/{eid}"
        out.append(
            build_unified_item(
                source="jin10",
                channel="live",
                content_type="flash",
                external_id=eid,
                title=str(data.get("title") or ""),
                content=str(data.get("content") or ""),
                url=link,
                publish_time=pub,
            )
        )
    return out


async def fetch_jin10() -> List[Dict[str, Any]]:
    headers = {
        "User-Agent": UA,
        "Referer": "https://www.jin10.com/",
        "x-app-id": "bVBF4FyRTn5NJF5n",
        "x-version": "1.0.0",
    }
    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT, headers=headers) as client:
        resp = await client.get(JIN10_URL, params={"channel": "-8200"})
        resp.raise_for_status()
        payload = resp.json()
    return parse_jin10_payload(payload)
