"""财联社电报统一适配器（合并原快讯与 cailianpress_api，单次请求取全热度与关联股）。"""
from typing import Any, Dict, List, Optional

import httpx

from stock_ai_system.news_engine.adapters.common import DEFAULT_TIMEOUT, UA
from stock_ai_system.news_engine.models import build_unified_item, parse_shanghai_dt

CLS_TELEGRAPH_URL = "https://www.cls.cn/api/cache"
CLS_TELEGRAPH_PARAMS = {
    "app": "CailianpressWeb",
    "os": "web",
    "sv": "8.4.6",
    "name": "telegraph",
}
CLS_HEADERS = {
    "User-Agent": UA,
    "Referer": "https://www.cls.cn/telegraph",
    "Origin": "https://www.cls.cn",
}


def parse_cls_payload(payload: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """将财联社 /api/cache 响应解析为统一条目，真实有 reading_num 时才写 heat/fires。"""
    if not isinstance(payload, dict):
        return []
    rows = (payload.get("data") or {}).get("roll_data") or []
    if not isinstance(rows, list):
        return []

    out: List[Dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        eid = row.get("id")
        if not eid:
            continue

        content = str(row.get("content") or row.get("brief") or "").strip()
        title = str(row.get("title") or "").strip()

        heat: Optional[float] = None
        fires: Optional[int] = None
        raw_reading = row.get("reading_num")
        if raw_reading is not None and raw_reading != "":
            try:
                reading_num = float(raw_reading)
                if reading_num >= 0:
                    heat = round(reading_num / 10000.0, 1)
                    fires = 3 if heat > 10 else (2 if heat > 5 else 1)
            except (TypeError, ValueError):
                heat = None
                fires = None

        raw_stocks = row.get("stock_list") if isinstance(row.get("stock_list"), list) else []
        out.append(
            build_unified_item(
                source="cls",
                channel="telegraph",
                content_type="flash",
                external_id=eid,
                title=title,
                content=content,
                url=f"https://www.cls.cn/detail/{eid}",
                publish_time=parse_shanghai_dt(row.get("ctime")),
                heat=heat,
                fires=fires,
                stocks=raw_stocks,
                extra={"reading_num": raw_reading} if raw_reading is not None else {},
            )
        )
    return out


async def fetch_cls() -> List[Dict[str, Any]]:
    async with httpx.AsyncClient(timeout=DEFAULT_TIMEOUT, headers=CLS_HEADERS) as client:
        resp = await client.get(CLS_TELEGRAPH_URL, params=CLS_TELEGRAPH_PARAMS)
        resp.raise_for_status()
        payload = resp.json()
    return parse_cls_payload(payload)
