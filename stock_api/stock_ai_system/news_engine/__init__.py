"""统一新闻数据源引擎。"""
from stock_ai_system.news_engine.adapters import ADAPTER_REGISTRY
from stock_ai_system.news_engine.enricher import enrich_batch, enrich_item
from stock_ai_system.news_engine.models import (
    SOURCE_SPECS,
    build_unified_item,
    normalize_stocks,
    normalize_title_hash,
    parse_shanghai_dt,
)
from stock_ai_system.news_engine.pipeline import maybe_rebuild_news_overview, run_unified_news_sync
from stock_ai_system.news_engine.repository import UnifiedNewsRepository, unified_news_repo
from stock_ai_system.news_engine.sentiment import (
    NEGATIVE_WORDS,
    POSITIVE_WORDS,
    classify_sentiment,
)

__all__ = [
    "ADAPTER_REGISTRY",
    "NEGATIVE_WORDS",
    "POSITIVE_WORDS",
    "SOURCE_SPECS",
    "UnifiedNewsRepository",
    "build_unified_item",
    "classify_sentiment",
    "enrich_batch",
    "enrich_item",
    "maybe_rebuild_news_overview",
    "normalize_stocks",
    "normalize_title_hash",
    "parse_shanghai_dt",
    "run_unified_news_sync",
    "unified_news_repo",
]
