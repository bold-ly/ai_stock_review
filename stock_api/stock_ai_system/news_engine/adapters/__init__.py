"""统一新闻数据源适配器集合。"""
from typing import Awaitable, Callable, Dict, List, Tuple

from stock_ai_system.news_engine.adapters.akshare_sources import (
    fetch_cx,
    fetch_em,
    fetch_futu,
    fetch_ths,
)
from stock_ai_system.news_engine.adapters.cls import fetch_cls
from stock_ai_system.news_engine.adapters.jin10 import fetch_jin10
from stock_ai_system.news_engine.adapters.kr36 import fetch_kr36
from stock_ai_system.news_engine.adapters.sina import fetch_sina
from stock_ai_system.news_engine.adapters.wscn import fetch_wscn_articles, fetch_wscn_lives
from stock_ai_system.news_engine.adapters.xueqiu import fetch_xueqiu

AdapterFn = Callable[[], Awaitable[List[Dict]]]

# adapter_key -> (canonical_source, async_fetch_fn, timeout_seconds)
ADAPTER_REGISTRY: Dict[str, Tuple[str, AdapterFn, float]] = {
    "jin10": ("jin10", fetch_jin10, 15.0),
    "cls": ("cls", fetch_cls, 15.0),
    "wscn_live": ("wscn", fetch_wscn_lives, 15.0),
    "sina": ("sina", fetch_sina, 15.0),
    "xueqiu": ("xueqiu", fetch_xueqiu, 15.0),
    "kr36": ("kr36", fetch_kr36, 15.0),
    "wscn_article": ("wscn", fetch_wscn_articles, 15.0),
    "futu": ("futu", fetch_futu, 25.0),
    "ths": ("ths", fetch_ths, 25.0),
    "em": ("em", fetch_em, 25.0),
    "cx": ("cx", fetch_cx, 25.0),
}

__all__ = ["ADAPTER_REGISTRY", "AdapterFn"]
