"""Regression tests for the five pre-commit acceptance blockers."""
import asyncio
import sys
from datetime import date, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1] / "stock_api"
sys.path[:0] = [str(ROOT), str(ROOT / "stock_ai_system")]

from core.cache_utils import dashboard_cache
from services import lhb_analytics_service, lhb_coverage, lhb_detail_service, lhb_stocks_service
from services import stock_fund_flow_service as flow
from stock_ai_system import eastmoney_lhb_client as eastmoney
from stock_ai_system import get_lhb_yyb as yyb_store
from stock_ai_system import lhb_repository


@pytest.fixture(autouse=True)
def clear_cache():
    dashboard_cache.clear()
    flow._cache.clear()
    yield
    dashboard_cache.clear()
    flow._cache.clear()


@pytest.mark.asyncio
async def test_missing_data_field_is_not_a_confirmed_empty_page(monkeypatch):
    payload = {"code": 0, "success": True, "result": {"count": 2, "pages": 1, "rows": []}}
    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda _: httpx.Response(200, json=payload))) as client:
        monkeypatch.setattr(eastmoney, "_get_client", lambda: client)
        result = await eastmoney.datacenter_get("example", {}, retries=1)
    assert result["status"] == "error"


@pytest.mark.asyncio
@pytest.mark.parametrize("second", [
    {"status": "empty", "count": 0, "pages": 0, "data": []},
    {"status": "ok", "count": 2, "pages": 2, "data": [{"row": 1}]},
    {"status": "ok", "count": 3, "pages": 2, "data": [{"row": 2}]},
])
async def test_missing_duplicate_or_inconsistent_pages_are_partial(monkeypatch, second):
    first = {"status": "ok", "count": 2, "pages": 2, "data": [{"row": 1}]}
    fetch = AsyncMock(side_effect=[first, second])
    monkeypatch.setattr(eastmoney, "datacenter_get", fetch)
    pack = await eastmoney.datacenter_fetch_all_pages("example", {"pageSize": "1"})
    assert pack["status"] == "partial"


@pytest.mark.asyncio
async def test_partial_cycle_keeps_complete_snapshot_after_forced_fetch(monkeypatch):
    previous = [{"code": "000001"}, {"code": "000002"}]
    monkeypatch.setattr(lhb_stocks_service, "get_cycle_snapshot", AsyncMock(return_value={
        "items": previous, "as_of_date": "2026-12-18", "fetched_at": "2026-12-18 19:00:00",
    }))
    write = AsyncMock()
    monkeypatch.setattr(lhb_stocks_service, "upsert_cycle_snapshot", write)
    fetch = AsyncMock(return_value={"status": "partial", "count": 2, "data": previous[:1]})
    parse = lambda rows, _: (rows, "2026-12-18")
    result = await lhb_stocks_service._load_or_fetch_cycle_report("example", "1m", fetch, parse, True)
    assert result["status"] == "degraded"
    assert result["items"] == previous
    write.assert_not_awaited()
    assert await lhb_stocks_service._load_or_fetch_cycle_report("example", "1m", fetch, parse) == result
    fetch.assert_awaited_once()


@pytest.mark.asyncio
async def test_old_unverified_cycle_archive_is_only_used_as_degraded_fallback(monkeypatch):
    previous = [{"code": "000001"}]
    monkeypatch.setattr(lhb_stocks_service, "get_cycle_snapshot", AsyncMock(return_value={
        "items": previous, "verified": False, "as_of_date": "2026-12-18",
        "fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }))
    fetch = AsyncMock(return_value={"status": "error"})
    pack = await lhb_stocks_service._load_or_fetch_cycle_report("example", "1m", fetch, None)
    fetch.assert_awaited_once()
    assert pack["status"] == "degraded"
    assert pack["items"] == previous


@pytest.mark.asyncio
async def test_buy_only_refresh_does_not_replace_existing_sell_seats(monkeypatch):
    buy = [{"OPERATEDEPT_NAME": "Buy", "BUY": 10}]
    old_rows = [
        {"seat_rank": 1, "side": "BUY", "yyb_name": "Buy"},
        {"seat_rank": 1, "side": "SELL", "yyb_name": "Sell"},
    ]
    monkeypatch.setattr(lhb_detail_service, "fetch_lhb_stock_seats", AsyncMock(return_value={
        "status": "partial", "buy": buy, "sell": [],
    }))
    write = AsyncMock()
    monkeypatch.setattr(lhb_detail_service, "upsert_stock_seats", write)
    monkeypatch.setattr(lhb_detail_service, "query_lhb_stock_history_db", AsyncMock(return_value=[]))
    monkeypatch.setattr(lhb_detail_service, "fetch_lhb_stock_history", AsyncMock(return_value={"status": "empty"}))
    monkeypatch.setattr(lhb_detail_service, "get_stock_seats_from_db", AsyncMock(return_value=old_rows))
    archived = {"code": "000001", "sell_seats": '["Sell"]'}
    assert await lhb_detail_service.fetch_seats_for_record(archived, "2026-12-18") == archived
    result = await lhb_detail_service.get_stock_lhb_history_and_seats("000001", "2026-12-18")
    assert result["status"] == "degraded"
    assert result["sellSeats"][0]["yybName"] == "Sell"
    write.assert_not_awaited()


class Context:
    def __init__(self, item):
        self.item = item

    async def __aenter__(self):
        return self.item

    async def __aexit__(self, *_):
        return False


@pytest.mark.asyncio
@pytest.mark.parametrize("save,record", [
    (yyb_store.save_yyb_list_to_db_async, {"trade_date": "2026-12-18", "yyb_code": "1"}),
    (yyb_store.save_yyb_detail_to_db_async, {"trade_date": "2026-12-18", "yyb_code": "1", "stock_code": "000001"}),
])
async def test_failed_department_replace_rolls_back_delete(monkeypatch, save, record):
    calls = []

    async def execute(sql, params):
        assert sql.lstrip().startswith("DELETE")
        calls.append("delete")

    async def insert(*_):
        calls.append("insert")
        raise ValueError("insert failure")

    cursor = SimpleNamespace(execute=execute, executemany=insert)
    conn = SimpleNamespace(
        begin=AsyncMock(side_effect=lambda: calls.append("begin")),
        rollback=AsyncMock(side_effect=lambda: calls.append("rollback")),
        commit=AsyncMock(),
        cursor=lambda *_: Context(cursor),
    )
    monkeypatch.setattr(yyb_store, "get_async_db", lambda: SimpleNamespace(pool=SimpleNamespace(acquire=lambda: Context(conn))))
    assert not await save([record])
    assert calls == ["begin", "delete", "insert", "rollback"]
    conn.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_suspended_market_day_is_not_replaced_with_resumption(monkeypatch):
    listed = ("000001", "2026-12-11")
    cursor = SimpleNamespace(execute=AsyncMock(), fetchall=AsyncMock(return_value=[
        ("000001", date(2026, 12, 11), 10), ("000001", date(2026, 12, 15), 11),
    ]))
    conn = SimpleNamespace(cursor=lambda: Context(cursor))
    monkeypatch.setattr(lhb_repository, "get_async_db",
                        lambda: SimpleNamespace(pool=SimpleNamespace(acquire=lambda: Context(conn))))
    monkeypatch.setattr(lhb_repository, "shanghai_now", lambda: datetime(2026, 12, 18, 18))
    result = await lhb_repository.compute_post_returns_from_kline([listed], (1, 2))
    assert result[listed] == {1: None, 2: 10.0}
    raw = {"code": listed[0], "trade_date": listed[1], "post_1d": 10, "source_post_returns": None}
    result = await lhb_repository.resolve_lhb_post_returns([raw])
    assert result[0]["post_1d"] is None
    assert result[0]["post_2d"] == 10


@pytest.mark.asyncio
async def test_failed_fetch_leaves_daily_archive_and_retries_after_cooldown(monkeypatch):
    selected = "2026-12-18"
    current = datetime(2026, 12, 21, 18)
    existing = [{"trade_date": selected, "code": "000001"}]
    meta = {selected: {"status": "ready", "record_count": 1, "expected_count": 1}}
    monkeypatch.setattr(lhb_coverage, "shanghai_now", lambda: current)
    monkeypatch.setattr(lhb_coverage, "get_dataset_status_range", AsyncMock(return_value=meta))

    async def write_status(_, day, status, **params):
        meta[day] = {"status": status, "updated_at": current.isoformat(), **params}

    monkeypatch.setattr(lhb_coverage, "upsert_dataset_status", write_status)
    archive = AsyncMock()
    fetch = AsyncMock(return_value={"status": "error"})
    kwargs = dict(read=AsyncMock(return_value=existing), fetch=fetch, save=archive)
    failed = await lhb_coverage.ensure_daily_disclosures("main", selected, selected, force_refresh=True, **kwargs)
    assert failed["status"] == "degraded" and failed["rows"] == existing
    archive.assert_not_awaited()
    await lhb_coverage.ensure_daily_disclosures("main", selected, selected, force_refresh=False, **kwargs)
    fetch.assert_awaited_once()

    current = datetime(2026, 12, 21, 18, 2)
    fetch.return_value = {"status": "ok", "data": [{"TRADE_DATE": selected, "SECURITY_CODE": "000001"}]}
    recovered = await lhb_coverage.ensure_daily_disclosures("main", selected, selected, force_refresh=False, **kwargs)
    assert recovered["status"] == "ready"
    archive.assert_awaited_once()


@pytest.mark.asyncio
async def test_analytics_does_not_claim_coverage_for_missing_days(monkeypatch):
    days = ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18"]
    day = days[-1]
    main = {"status": "partial", "dayStatus": {day: "ready"}, "rows": [{"trade_date": day, "code": "000001", "name": "样本"}]}
    institution = {"status": "error", "dayStatus": {}, "rows": [], "error": "controlled error"}
    cursor = SimpleNamespace(execute=AsyncMock(), fetchall=AsyncMock(return_value=[]))
    conn = SimpleNamespace(cursor=lambda *_: Context(cursor))
    monkeypatch.setattr(lhb_analytics_service, "get_async_db",
                        lambda: SimpleNamespace(pool=SimpleNamespace(acquire=lambda: Context(conn))))
    monkeypatch.setattr(lhb_analytics_service, "load_concept_map", lambda: {})
    monkeypatch.setattr(lhb_analytics_service, "resolve_lhb_post_returns", AsyncMock(return_value=[]))
    monkeypatch.setattr(lhb_analytics_service, "ensure_lhb_detail_range", AsyncMock(return_value=main))
    monkeypatch.setattr(lhb_analytics_service, "ensure_jg_data_range", AsyncMock(return_value=institution))
    result = await lhb_analytics_service.get_lhb_analytics_overview(days=5, end_date=day)
    assert result["status"] == "degraded"
    assert result["missingDates"]["main"] == days[:-1]
    assert result["missingDates"]["institution"] == days
    assert result["marketTrend"][0]["listedStockCount"] is None
    assert result["institutionActivity"]["summary"]["totalNetBuyAmount"] is None


@pytest.mark.asyncio
async def test_scheduler_does_not_publish_bias_after_failed_institution_stage(monkeypatch):
    from core import scheduler
    from services import lhb_bias_service, lhb_jg_service
    from stock_ai_system import trading_utils

    monkeypatch.setattr(trading_utils, "shanghai_now", lambda: datetime(2026, 12, 18, 16, 30))
    monkeypatch.setattr(lhb_detail_service, "ensure_lhb_detail_range", AsyncMock(return_value={
        "status": "ready", "rows": [{"code": "000001"}],
    }))
    monkeypatch.setattr(lhb_jg_service, "ensure_jg_data_range", AsyncMock(return_value={"status": "degraded"}))
    seats = AsyncMock(return_value=1)
    bias = AsyncMock()
    monkeypatch.setattr(lhb_detail_service, "enrich_lhb_seats_for_date", seats)
    monkeypatch.setattr(lhb_bias_service, "calculate_and_save_daily_bias", bias)
    await scheduler._job_lhb_daily_refresh()
    seats.assert_awaited_once()
    bias.assert_not_awaited()
