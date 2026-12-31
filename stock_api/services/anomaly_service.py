"""Read the scheduled severe-anomaly snapshots."""
from datetime import date

from stock_ai_system.anomaly_prediction import (
    HISTORY_SOURCE, HISTORY_TAB, PREDICTION_FILTERS, PREDICTION_SOURCE, PREDICTION_TAB,
)
from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.trading_utils import get_latest_closed_trading_day, shanghai_now


async def _read_cache(tab_type: str, default_data: dict) -> dict:
    db = get_async_db()
    if db is None:
        return default_data
    cached = await db.get_anomaly_cache(shanghai_now().date().isoformat(), tab_type)
    return cached or await db.get_latest_anomaly_cache(tab_type) or default_data


async def get_radar_rank_data() -> dict:
    cached = await _read_cache("radar_rank", {})
    return {"updateTime": cached.get("updateTime"), "list": cached.get("list", [])}


async def get_radar_rank_list() -> list:
    return (await get_radar_rank_data())["list"]


def _metadata(cached: dict, source: str, expected_date: date, available: bool) -> dict:
    trade_date = cached.get("tradeDate") if available else None
    return {
        "source": source,
        "available": available,
        "tradeDate": trade_date,
        "updateTime": cached.get("updateTime") if available else None,
        "degraded": not trade_date or trade_date < expected_date.isoformat(),
    }


async def get_severe_monitor_cards(rise_only: bool = False, include_bse: bool = True) -> dict:
    db = get_async_db()
    cached = (await db.get_latest_anomaly_cache(PREDICTION_TAB) if db is not None else None) or {}
    variant = PREDICTION_FILTERS[rise_only, include_bse]
    cards = cached.get("cards") if variant == "all" else cached.get("variants", {}).get(variant)
    available = cached.get("source") == PREDICTION_SOURCE and isinstance(cards, list)
    cards = cards if available else []
    expected = get_latest_closed_trading_day(cutoff_hour=9, cutoff_minute=30)
    return {**_metadata(cached, PREDICTION_SOURCE, expected, available), "total": len(cards), "cards": cards}


async def get_severe_prediction_history(
    rise_only: bool, include_bse: bool, page: int, page_size: int, trade_date: date | None,
) -> dict:
    db = get_async_db()
    cached = (await db.get_anomaly_history_page(
        HISTORY_TAB, rise_only=rise_only, include_bse=include_bse,
        trade_date=trade_date.isoformat() if trade_date is not None else None,
        page_size=page_size, offset=(page - 1) * page_size,
    ) if db is not None else None) or {}
    available = cached.get("source") == HISTORY_SOURCE
    expected = get_latest_closed_trading_day(cutoff_hour=16, cutoff_minute=15)
    return {
        **_metadata(cached, HISTORY_SOURCE, expected, available),
        "archiveTotal": cached["archiveTotal"] if available else 0,
        "total": cached["total"] if available else 0, "list": cached["list"] if available else [],
        "page": page, "pageSize": page_size,
    }


async def get_monitor_pool() -> dict:
    return await _read_cache("monitor_pool", {"total": 0, "list": []})
