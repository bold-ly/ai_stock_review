"""
五源异步抓取。每源独立超时，失败抛给上层记状态，不互相牵连。
禁止在 async 里用 requests / akshare。
"""
import logging
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
)
TIMEOUT = 12.0


def _strip_html(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text or "").replace("&nbsp;", " ").strip()


def _item(
    source: str,
    external_id: Any,
    title: str,
    content: str,
    url: str = "",
    publish_time: Optional[datetime] = None,
    stocks: Optional[List[Any]] = None,
) -> Dict[str, Any]:
    title = (title or "").strip()
    content = (content or "").strip()
    if not title:
        title = content[:80] if content else "无标题"
    return {
        "source": source,
        "external_id": str(external_id),
        "title": title[:512],
        "content": content,
        "url": url or "",
        "publish_time": publish_time or datetime.now(),
        "stocks": stocks or [],
    }


def _parse_dt(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value
    if value is None:
        return datetime.now()
    if isinstance(value, (int, float)):
        ts = int(value)
        if ts > 10**12:
            ts = ts / 1000
        try:
            return datetime.fromtimestamp(ts)
        except Exception:
            return datetime.now()
    text = str(value).strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y/%m/%d %H:%M:%S"):
        try:
            return datetime.strptime(text[:19], fmt)
        except Exception:
            continue
    return datetime.now()


async def fetch_jin10() -> List[Dict[str, Any]]:
    url = "https://flash-api.jin10.com/get_flash_list"
    headers = {
        "User-Agent": UA,
        "Referer": "https://www.jin10.com/",
        "x-app-id": "bVBF4FyRTn5NJF5n",
        "x-version": "1.0.0",
    }
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=headers) as client:
        resp = await client.get(url, params={"channel": "-8200"})
        resp.raise_for_status()
        payload = resp.json()
    rows = payload.get("data") or []
    out = []
    for row in rows:
        data = row.get("data") or {}
        eid = row.get("id") or data.get("id")
        if not eid:
            continue
        pub = None
        try:
            pub = datetime.strptime(str(eid)[:12], "%Y%m%d%H%M")
        except Exception:
            pub = datetime.now()
        # 普通快讯 type=0 没有 data.link，官网详情是 flash.jin10.com/detail/{id}
        # 文章 type=2 才带 xnews 链接；source_link 偶发有外链
        link = (data.get("link") or data.get("source_link") or "").strip()
        if not link.startswith("http"):
            link = f"https://flash.jin10.com/detail/{eid}"
        out.append(
            _item(
                "jin10",
                eid,
                data.get("title") or "",
                _strip_html(data.get("content") or ""),
                link,
                pub,
            )
        )
    return out


async def fetch_cls() -> List[Dict[str, Any]]:
    # 探测确认可用；禁止走会签名失败的 /v1/roll/get_roll_list
    url = "https://www.cls.cn/api/cache"
    headers = {
        "User-Agent": UA,
        "Referer": "https://www.cls.cn/telegraph",
        "Origin": "https://www.cls.cn",
    }
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=headers) as client:
        resp = await client.get(
            url,
            params={"app": "CailianpressWeb", "os": "web", "sv": "8.4.6", "name": "telegraph"},
        )
        resp.raise_for_status()
        payload = resp.json()
    rows = (payload.get("data") or {}).get("roll_data") or []
    out = []
    for row in rows:
        eid = row.get("id")
        if not eid:
            continue
        stocks = []
        for stk in row.get("stock_list") or []:
            if isinstance(stk, dict):
                stocks.append({"name": stk.get("name") or "", "code": stk.get("StockID") or stk.get("code") or ""})
            else:
                stocks.append(stk)
        out.append(
            _item(
                "cls",
                eid,
                row.get("title") or "",
                row.get("content") or row.get("brief") or "",
                f"https://www.cls.cn/detail/{eid}" if eid else "",
                _parse_dt(row.get("ctime")),
                stocks,
            )
        )
    return out


async def fetch_wscn() -> List[Dict[str, Any]]:
    url = "https://api-one.wallstcn.com/apiv1/content/lives"
    headers = {
        "User-Agent": UA,
        "Referer": "https://wallstreetcn.com/",
        "Origin": "https://wallstreetcn.com",
    }
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=headers) as client:
        resp = await client.get(url, params={"channel": "global-channel", "client": "pc", "limit": 20})
        resp.raise_for_status()
        payload = resp.json()
    rows = (payload.get("data") or {}).get("items") or []
    out = []
    for row in rows:
        eid = row.get("id")
        if not eid:
            continue
        content = _strip_html(row.get("content") or row.get("title_complete") or "")
        title = _strip_html(row.get("title") or "") or content[:80]
        uri = row.get("uri") or ""
        out.append(
            _item(
                "wscn",
                eid,
                title,
                content,
                uri,
                _parse_dt(row.get("display_time") or row.get("created_at")),
            )
        )
    return out


async def fetch_sina() -> List[Dict[str, Any]]:
    url = "https://zhibo.sina.com.cn/api/zhibo/feed"
    headers = {
        "User-Agent": UA,
        "Referer": "https://finance.sina.com.cn/7x24/",
    }
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=headers) as client:
        resp = await client.get(
            url,
            params={"page": 1, "page_size": 20, "zhibo_id": 152, "tag_id": 0},
        )
        resp.raise_for_status()
        payload = resp.json()
    rows = (((payload.get("result") or {}).get("data") or {}).get("feed") or {}).get("list") or []
    out = []
    for row in rows:
        eid = row.get("id")
        if not eid:
            continue
        content = _strip_html(row.get("rich_text") or "")
        out.append(
            _item(
                "sina",
                eid,
                content[:80],
                content,
                "https://finance.sina.com.cn/7x24/",
                _parse_dt(row.get("create_time")),
            )
        )
    return out


async def fetch_kr36() -> List[Dict[str, Any]]:
    url = "https://gateway.36kr.com/api/mis/nav/home/nav/rank/hot"
    headers = {
        "User-Agent": UA,
        "Referer": "https://www.36kr.com/",
        "Content-Type": "application/json",
    }
    body = {"partner_id": "wap", "param": {"siteId": 1, "platformId": 2}}
    async with httpx.AsyncClient(timeout=TIMEOUT, headers=headers) as client:
        resp = await client.post(url, json=body)
        resp.raise_for_status()
        payload = resp.json()
    rows = (payload.get("data") or {}).get("hotRankList") or []
    out = []
    for row in rows:
        eid = row.get("itemId") or (row.get("templateMaterial") or {}).get("itemId")
        if not eid:
            continue
        material = row.get("templateMaterial") or {}
        title = material.get("widgetTitle") or material.get("widgetContent") or ""
        out.append(
            _item(
                "kr36",
                eid,
                title,
                title,
                f"https://www.36kr.com/p/{eid}",
                _parse_dt(material.get("publishTime") or row.get("publishTime")),
            )
        )
    return out


FETCHERS = {
    "jin10": fetch_jin10,
    "cls": fetch_cls,
    "wscn": fetch_wscn,
    "sina": fetch_sina,
    "kr36": fetch_kr36,
}
