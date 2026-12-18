import logging
from datetime import datetime
from typing import List, Dict, Any, Optional

import httpx

logger = logging.getLogger(__name__)

CLS_TELEGRAPH_URL = "https://www.cls.cn/api/cache"
CLS_TELEGRAPH_PARAMS = {
    "app": "CailianpressWeb",
    "os": "web",
    "sv": "8.4.6",
    "name": "telegraph",
}
CLS_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36"
    ),
    "Referer": "https://www.cls.cn/telegraph",
    "Origin": "https://www.cls.cn",
}
_HTTP_TIMEOUT = httpx.Timeout(connect=5.0, read=10.0, write=5.0, pool=5.0)


def parse_telegraph_payload(payload: Optional[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """将财联社电报响应 JSON 解析为 hot_tomorrow_news 入库结构。"""
    if not isinstance(payload, dict):
        return []
    items = (payload.get("data") or {}).get("roll_data") or []
    if not isinstance(items, list):
        return []

    news_list: List[Dict[str, Any]] = []
    now = datetime.now()
    for item in items:
        if not isinstance(item, dict):
            continue
        content = str(item.get("content") or item.get("brief") or "无内容")
        title = str(item.get("title") or "").strip() or content

        try:
            reading_num = float(item.get("reading_num") or 0)
        except (TypeError, ValueError):
            reading_num = 0.0
        heat = round(reading_num / 10000.0, 1) if reading_num else 0.0
        fires = 3 if heat > 10 else (2 if heat > 5 else 1)

        stock_list = item.get("stock_list")
        if not isinstance(stock_list, list):
            stock_list = []

        ctime = item.get("ctime")
        dt = now
        if ctime:
            try:
                dt = datetime.fromtimestamp(int(ctime))
            except (TypeError, ValueError, OSError):
                dt = now

        news_id = item.get("id") or int(now.timestamp() * 1000)
        news_list.append({
            "news_id": str(news_id),
            "date": dt.strftime("%Y-%m-%d"),
            "time": dt.strftime("%Y-%m-%d %H:%M:%S"),
            "title": title,
            "content": content,
            "heat": heat,
            "fires": fires,
            "source": "财联社",
            "stock_list": stock_list,
        })
    return news_list


async def fetch_telegraph_news(client: Optional[httpx.AsyncClient] = None) -> List[Dict[str, Any]]:
    """
    通过纯异步 httpx 直连财联社电报接口（零浏览器内核开销）。
    返回格式化后的新闻列表，包含 title, content, heat, fires, time, stock_list 等。
    """
    owns_client = client is None
    if owns_client:
        client = httpx.AsyncClient(
            timeout=_HTTP_TIMEOUT,
            trust_env=False,
            headers=CLS_HEADERS,
        )

    try:
        resp = await client.get(
            CLS_TELEGRAPH_URL,
            params=CLS_TELEGRAPH_PARAMS,
            headers=CLS_HEADERS,
        )
        resp.raise_for_status()
        payload = resp.json()
    except Exception as exc:
        logger.error("httpx 抓取财联社电报异常: %s", exc or type(exc).__name__)
        return []
    finally:
        if owns_client:
            await client.aclose()

    try:
        news_list = parse_telegraph_payload(payload)
        if not news_list:
            logger.warning("财联社电报接口返回空列表")
        return news_list
    except Exception as exc:
        logger.error("转换财联社数据结构失败: %s", exc)
        return []
