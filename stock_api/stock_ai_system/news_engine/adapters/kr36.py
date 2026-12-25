"""36氪热榜适配器（默认标记 content_type='hot_rank', include_in_stats=False）。"""
from typing import Any, Dict, List

import httpx

from stock_ai_system.news_engine.adapters.common import DEFAULT_TIMEOUT, UA
from stock_ai_system.news_engine.models import build_unified_item, parse_shanghai_dt

KR36_HOT_URL = "https://gateway.36kr.com/api/mis/nav/home/nav/rank/hot"


def parse_kr36_payload(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows = ((payload or {}).get("data") or {}).get("hotRankList") or []
    out: List[Dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        material = row.get("templateMaterial") or {}
        if not isinstance(material, dict):
            material = {}
        eid = row.get("itemId") or material.get("itemId")
        if not eid:
            continue
        title = str(material.get("widgetTitle") or material.get("widgetContent") or "").strip()
        if not title:
            continue
        out.append(
            build_unified_item(
                source="kr36",
                channel="hot_rank",
                content_type="hot_rank",
                include_in_stats=False,
                external_id=eid,
                title=title,
                content=title,
                url=f"https://www.36kr.com/p/{eid}",
                publish_time=parse_shanghai_dt(material.get("publishTime") or row.get("publishTime")),
            )
        )
    return out


async def fetch_kr36() -> List[Dict[str, Any]]:
    headers = {
        "User-Agent": UA,
        "Referer": "https://www.36kr.com/",
        "Content-Type": "application/json",
    }
    body = {"partner_id": "wap", "param": {"siteId": 1, "platformId": 2}}
    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT, headers=headers) as client:
        resp = await client.post(KR36_HOT_URL, json=body)
        resp.raise_for_status()
        payload = resp.json()
    return parse_kr36_payload(payload)
