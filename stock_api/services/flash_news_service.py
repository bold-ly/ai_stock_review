"""
快讯要闻看板服务：只读数据库，不访问外部网络。
六列顺序与菜单固定，缺数据也返回完整结构。
"""
import logging
from typing import Any, Dict, List

from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)

# 列顺序与拍板一致，id 写入 source 字段
FLASH_NEWS_SOURCES: List[Dict[str, str]] = [
    {"id": "jin10", "name": "金十数据", "badge": ""},
    {"id": "cls", "name": "财联社", "badge": ""},
    {"id": "wscn", "name": "华尔街见闻", "badge": ""},
    {"id": "sina", "name": "新浪财经", "badge": ""},
    {"id": "xueqiu", "name": "雪球", "badge": ""},
    {"id": "kr36", "name": "36氪", "badge": "热榜"},
]

# 探测结论：雪球本期不接，无状态行时也标未接入
NOT_CONNECTED_SOURCES = {"xueqiu"}

COLUMN_LIMIT = 40


def _flash_item_url(source_id: str, row: Dict[str, Any]) -> str:
    """库里有 url 用库里的；金十缺链接时拼官网详情页"""
    url = (row.get("url") or "").strip()
    if url:
        return url
    eid = row.get("external_id") or ""
    if source_id == "jin10" and eid:
        return f"https://flash.jin10.com/detail/{eid}"
    return ""


def _derive_status(source_id: str, state: Dict[str, Any], items: List[Dict[str, Any]]) -> str:
    if state.get("status"):
        return state["status"]
    if source_id in NOT_CONNECTED_SOURCES:
        return "not_connected"
    if items:
        return "ok"
    return "empty"


class FlashNewsService:
    """看板组装，禁止在此发 http / akshare / playwright"""

    async def get_board(self) -> Dict[str, Any]:
        db = get_async_db()
        states = await db.list_flash_news_source_states()
        columns = []
        for meta in FLASH_NEWS_SOURCES:
            source_id = meta["id"]
            try:
                items = await db.list_flash_news_items(source_id, COLUMN_LIMIT)
            except Exception as exc:
                logger.warning(f"快讯列读取失败 source={source_id}: {exc}")
                items = []
            state = states.get(source_id) or {}
            columns.append({
                "id": source_id,
                "name": meta["name"],
                "badge": meta["badge"],
                "status": _derive_status(source_id, state, items),
                "last_ok_at": state.get("last_ok_at") or "",
                "last_error": state.get("last_error") or "",
                "last_count": int(state.get("last_count") or len(items) or 0),
                "items": [
                    {
                        "id": row.get("external_id"),
                        "title": row.get("title") or "",
                        "content": row.get("content") or "",
                        # 金十旧缓存可能 url 为空，读时补详情页，不依赖下一次调度
                        "url": _flash_item_url(source_id, row),
                        "publish_time": row.get("publish_time") or "",
                        "stocks": row.get("stocks_json") or [],
                    }
                    for row in items
                ],
            })
        return {"columns": columns}


flash_news_service = FlashNewsService()
