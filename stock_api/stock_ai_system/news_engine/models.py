"""统一新闻条目规范、标题指纹归一化与 Asia/Shanghai 时间工具。"""
import hashlib
import re
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from stock_ai_system.trading_utils import SH_TZ

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_NORM_STRIP_RE = re.compile(r"[^\w\u4e00-\u9fff]+")

# 规范 source 元数据（与 unified_news_item.source 一致）
SOURCE_SPECS: Dict[str, Dict[str, Any]] = {
    "jin10": {"name": "金十数据", "default_type": "flash", "include_in_stats": True},
    "cls": {"name": "财联社", "default_type": "flash", "include_in_stats": True},
    "wscn": {"name": "华尔街见闻", "default_type": "flash", "include_in_stats": True},
    "sina": {"name": "新浪财经", "default_type": "flash", "include_in_stats": True},
    "xueqiu": {"name": "雪球", "default_type": "ugc", "include_in_stats": False},
    "kr36": {"name": "36氪", "default_type": "hot_rank", "include_in_stats": False},
    "futu": {"name": "富途快讯", "default_type": "flash", "include_in_stats": True},
    "ths": {"name": "同花顺", "default_type": "flash", "include_in_stats": True},
    "em": {"name": "东方财富", "default_type": "flash", "include_in_stats": True},
    "cx": {"name": "财新网", "default_type": "article", "include_in_stats": True},
}

_STATS_EXCLUDED_TYPES = frozenset({"ugc", "hot_rank"})


def strip_html(text: Any) -> str:
    if text is None:
        return ""
    s = str(text)
    if s.lower() == "nan":
        return ""
    return _HTML_TAG_RE.sub("", s).replace("&nbsp;", " ").strip()


def normalize_title_hash(title: str, content: str = "") -> str:
    """生成用于跨源去重的 32 位归一化指纹。"""
    base = (title or "").strip() or (content or "")[:120].strip()
    cleaned = _NORM_STRIP_RE.sub("", base).lower()
    if not cleaned:
        cleaned = base.lower()
    return hashlib.sha256(cleaned.encode("utf-8")).hexdigest()[:32]


def parse_shanghai_dt(value: Any, *, default: Optional[datetime] = None) -> Optional[datetime]:
    """
    统一解析为 Asia/Shanghai naive datetime。
    - 带时区后缀的 ISO 字符串（如 Z / +00:00 / -05:00 / +08:00）先按原时区解析再换算至 Asia/Shanghai；
    - 支持 8 位 YYYYMMDD、10/12/14/16/19 位常见格式；
    - 无法解析时仅使用显式默认值，缺失时间保留 None。
    """
    fallback = parse_shanghai_dt(default) if default is not None else None
    if isinstance(value, datetime):
        if value.tzinfo is not None:
            return value.astimezone(SH_TZ).replace(tzinfo=None)
        return value
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day)
    if value is None or value == "":
        return fallback
    if isinstance(value, (int, float)):
        ts = float(value)
        if isinstance(value, bool) or ts <= 0:
            return fallback
        if ts > 10**12:
            ts /= 1000.0
        try:
            return datetime.fromtimestamp(ts, tz=SH_TZ).replace(tzinfo=None)
        except (OSError, OverflowError, ValueError):
            return fallback

    text = str(value).strip()
    if not text or text.lower() == "nan":
        return fallback

    # 1. 优先尝试带时区/标准 ISO 8601 解析（支持 Z / +HH:MM / -HH:MM / 小数秒）
    iso_candidate = text[:-1] + "+00:00" if text.endswith(("Z", "z")) else text
    if ("+" in iso_candidate[10:] or "-" in iso_candidate[10:] or "T" in iso_candidate or "t" in iso_candidate):
        try:
            parsed = datetime.fromisoformat(iso_candidate)
            if parsed.tzinfo is not None:
                return parsed.astimezone(SH_TZ).replace(tzinfo=None)
            return parsed
        except ValueError:
            pass

    # 2. 常见无时区格式（含 8 位 YYYYMMDD，修复历史央视新闻误落当前日期）
    normalized = text.replace("T", " ").replace("/", "-")
    for fmt, length in (
        ("%Y-%m-%d %H:%M:%S", 19),
        ("%Y-%m-%d %H:%M", 16),
        ("%Y-%m-%d", 10),
        ("%Y%m%d%H%M%S", 14),
        ("%Y%m%d%H%M", 12),
        ("%Y%m%d", 8),
    ):
        if len(normalized) == length or (length in (19, 16) and len(normalized) > length and normalized[length] in (".", " ")):
            try:
                return datetime.strptime(normalized[:length], fmt)
            except ValueError:
                continue
        elif fmt in ("%Y%m%d%H%M%S", "%Y%m%d%H%M") and normalized[:length].isdigit() and len(normalized) >= length:
            try:
                return datetime.strptime(normalized[:length], fmt)
            except ValueError:
                continue
    return fallback


def normalize_stocks(raw_stocks: Any) -> List[Dict[str, str]]:
    """标准化股票列表为去重后的 [{'name': ..., 'code': ...}]。"""
    if not isinstance(raw_stocks, list):
        return []
    out: List[Dict[str, str]] = []
    seen = set()
    for stk in raw_stocks:
        if isinstance(stk, dict):
            code = str(stk.get("code") or stk.get("StockID") or stk.get("stock_code") or "").strip().upper()
            name = str(stk.get("name") or stk.get("stock_name") or "").strip()
        elif isinstance(stk, str):
            code = stk.strip().upper()
            name = ""
        else:
            continue
        if not code and not name:
            continue
        dedup_key = (code, name) if not code else (code, "")
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        out.append({"name": name, "code": code})
    return out


def default_include_in_stats(source: str, content_type: str) -> bool:
    if content_type in _STATS_EXCLUDED_TYPES:
        return False
    spec = SOURCE_SPECS.get(source)
    if spec is None:
        return True
    return bool(spec.get("include_in_stats", True))


def build_unified_item(
    *,
    source: str,
    external_id: Any,
    title: str,
    content: str,
    url: str = "",
    publish_time: Any = None,
    channel: str = "default",
    content_type: Optional[str] = None,
    include_in_stats: Optional[bool] = None,
    heat: Optional[float] = None,
    fires: Optional[int] = None,
    stocks: Optional[List[Any]] = None,
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """构造规范新闻条目字典（未富化情绪前也可单测）。"""
    clean_content = strip_html(content)
    clean_title = strip_html(title)
    if not clean_title and clean_content:
        clean_title = clean_content[:80]

    spec = SOURCE_SPECS.get(source, {})
    resolved_type = content_type or spec.get("default_type") or "flash"
    resolved_include = (
        default_include_in_stats(source, resolved_type)
        if include_in_stats is None
        else bool(include_in_stats)
    )
    dt = parse_shanghai_dt(publish_time)
    t_date = dt.date() if dt is not None else None

    return {
        "source": str(source)[:32],
        "channel": str(channel or "default")[:32],
        "content_type": str(resolved_type)[:16],
        "include_in_stats": resolved_include,
        "external_id": str(external_id or "").strip()[:128],
        "title": clean_title[:512],
        "title_hash": normalize_title_hash(clean_title, clean_content),
        "content": clean_content,
        "url": str(url or "").strip()[:1024],
        "publish_time": dt,
        "trade_date": t_date,
        "heat": float(heat) if heat is not None else None,
        "fires": int(fires) if fires is not None else None,
        "stocks": normalize_stocks(stocks),
        "sentiment": "neutral",
        "sentiment_score": 0.0,
        "extra": dict(extra) if isinstance(extra, dict) else {},
    }
