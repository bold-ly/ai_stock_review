"""
快讯要闻看板服务：只读统一新闻主表（unified_news_item），不访问外部网络。
六列顺序与菜单固定，缺数据也返回完整结构。
"""
import logging
from typing import Any, Dict, List

from stock_ai_system.news_engine.repository import unified_news_repo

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

# 看板列对应的健康状态 adapter_key 与内容类型（严格对齐，wscn 快讯列仅取实时 flash，不含文章）
_STATE_ADAPTER_KEY: Dict[str, str] = {
    "wscn": "wscn_live",
}
_COLUMN_CONTENT_TYPE: Dict[str, str] = {
    "wscn": "flash",
}

COLUMN_LIMIT = 40


def _sanitize_public_error(status: str, raw_error: str) -> str:
    """对外脱敏错误信息：不透传原始异常栈、URL 或数据库内部报错。"""
    if status != "error":
        return ""
    lower = (raw_error or "").lower()
    if "timeout" in lower:
        return "数据源抓取超时"
    if any(tok in lower for tok in ("connect", "network", "ssl", "proxy", "http", "502", "503", "504", "429")):
        return "数据源网络暂不可用"
    if any(tok in lower for tok in ("写入", "lock", "sql", "mysql", "database")):
        return "数据入库暂异常"
    return "数据源暂不可用"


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
    if items:
        return "ok"
    return "empty"


class FlashNewsService:
    """看板组装，禁止在此发 http / akshare / playwright"""

    async def get_board(self) -> Dict[str, Any]:
        states = await unified_news_repo.list_source_states()
        columns = []
        for meta in FLASH_NEWS_SOURCES:
            source_id = meta["id"]
            try:
                items = await unified_news_repo.list_by_source(
                    source_id,
                    limit=COLUMN_LIMIT,
                    content_type=_COLUMN_CONTENT_TYPE.get(source_id),
                )
            except Exception as exc:
                logger.warning(f"快讯列读取失败 source={source_id}: {exc}")
                items = []
            state_key = _STATE_ADAPTER_KEY.get(source_id, source_id)
            state = states.get(state_key) or states.get(source_id) or {}
            status = _derive_status(source_id, state, items)
            columns.append({
                "id": source_id,
                "name": meta["name"],
                "badge": meta["badge"],
                "status": status,
                "last_ok_at": state.get("last_ok_at") or "",
                "last_error": _sanitize_public_error(status, state.get("last_error") or ""),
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
