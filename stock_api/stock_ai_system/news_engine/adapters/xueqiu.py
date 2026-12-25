"""雪球今日话题适配器（匿名临时 Cookie；默认标记 content_type='ugc', include_in_stats=False）。"""
import re
from typing import Any, Dict, List

import httpx

from stock_ai_system.news_engine.adapters.common import DEFAULT_TIMEOUT, UA
from stock_ai_system.news_engine.models import build_unified_item, parse_shanghai_dt, strip_html

_STOCK_LINK_RE = re.compile(r"https?://xueqiu\.com/S/([A-Za-z0-9.]+)")


def parse_xueqiu_hot_items(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    """纯解析函数，方便单测回归。"""
    out: List[Dict[str, Any]] = []
    for row in (payload or {}).get("items") or []:
        if not isinstance(row, dict):
            continue
        post = row.get("original_status") or row.get("status") or row
        if not isinstance(post, dict):
            continue
        eid = post.get("id")
        if not eid:
            continue

        raw_content = str(post.get("description") or post.get("text") or "")
        content = strip_html(raw_content)
        title = strip_html(post.get("title") or post.get("rawTitle") or post.get("topic_title") or "")
        if not title:
            title = content[:80]
        if not title and not content:
            continue

        target = str(post.get("target") or "").strip()
        if target.startswith("/"):
            target = f"https://xueqiu.com{target}"

        stocks = [{"name": "", "code": code.upper()} for code in _STOCK_LINK_RE.findall(raw_content)]
        out.append(
            build_unified_item(
                source="xueqiu",
                channel="ugc",
                content_type="ugc",
                include_in_stats=False,
                external_id=eid,
                title=title,
                content=content,
                url=target,
                publish_time=parse_shanghai_dt(post.get("created_at")),
                stocks=stocks,
            )
        )
    return out


async def fetch_xueqiu() -> List[Dict[str, Any]]:
    """同一 AsyncClient 内先访问首页领取匿名 xq_a_token，不读浏览器 Cookie。"""
    common_headers = {
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9",
    }
    async with httpx.AsyncClient(
        timeout=DEFAULT_TIMEOUT,
        headers=common_headers,
        follow_redirects=True,
    ) as client:
        home = await client.get("https://xueqiu.com/")
        home.raise_for_status()
        if not client.cookies.get("xq_a_token"):
            raise RuntimeError("雪球首页未下发匿名访问令牌")

        resp = await client.get(
            "https://api.xueqiu.com/statuses/hot/listV2.json",
            params={"since_id": -1, "max_id": -1, "size": 20},
            headers={
                "Referer": "https://xueqiu.com/",
                "Origin": "https://xueqiu.com",
                "Accept": "application/json, text/plain, */*",
            },
        )
        resp.raise_for_status()
        payload = resp.json()
    return parse_xueqiu_hot_items(payload)
