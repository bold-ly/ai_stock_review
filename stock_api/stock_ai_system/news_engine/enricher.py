"""入库前统一富化流水线：指纹、情绪分类、口径打标与脏记录过滤。"""
from typing import Any, Dict, List, Optional

from stock_ai_system.news_engine.models import (
    default_include_in_stats,
    normalize_stocks,
    normalize_title_hash,
    parse_shanghai_dt,
)
from stock_ai_system.news_engine.sentiment import classify_sentiment


def enrich_item(raw: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """补齐 title_hash / trade_date / stocks / sentiment / include_in_stats。"""
    source = str(raw.get("source") or "").strip()[:32]
    content_type = str(raw.get("content_type") or "flash").strip()[:16]
    title = str(raw.get("title") or "").strip()[:512]
    content = str(raw.get("content") or "").strip()
    dt = parse_shanghai_dt(raw.get("publish_time"))
    if dt is None:
        return None

    sentiment_res = classify_sentiment(f"{title} {content}")
    include_flag = raw.get("include_in_stats")
    if include_flag is None:
        include_flag = default_include_in_stats(source, content_type)

    heat = raw.get("heat")
    fires = raw.get("fires")
    return {
        "source": source,
        "channel": str(raw.get("channel") or "default").strip()[:32],
        "content_type": content_type,
        "include_in_stats": bool(include_flag),
        "external_id": str(raw.get("external_id") or "").strip()[:128],
        "title": title,
        "title_hash": raw.get("title_hash") or normalize_title_hash(title, content),
        "content": content,
        "url": str(raw.get("url") or "").strip()[:1024],
        "publish_time": dt,
        "trade_date": dt.date(),
        "heat": float(heat) if heat is not None else None,
        "fires": int(fires) if fires is not None else None,
        "stocks": normalize_stocks(raw.get("stocks")),
        "sentiment": sentiment_res["sentiment"],
        "sentiment_score": sentiment_res["score"],
        "extra": dict(raw.get("extra")) if isinstance(raw.get("extra"), dict) else {},
    }


def enrich_batch(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """批量富化并过滤空标题/空ID/空内容脏记录，同批内按 (source, external_id) 去重。"""
    out: List[Dict[str, Any]] = []
    seen = set()
    for raw in items or []:
        if not isinstance(raw, dict):
            continue
        item = enrich_item(raw)
        if item is None or not item["source"] or not item["external_id"]:
            continue
        if not item["title"] and not item["content"]:
            continue
        if not item["title"]:
            item["title"] = item["content"][:80]
            item["title_hash"] = normalize_title_hash(item["title"], item["content"])
        key = (item["source"], item["external_id"])
        if key in seen:
            continue
        seen.add(key)
        out.append(item)
    return out
