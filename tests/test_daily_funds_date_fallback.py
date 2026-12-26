import asyncio
from concurrent.futures import Future
from datetime import datetime
import math
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "stock_api"))

from api.routes import daily_funds as route_mod
from models.daily_funds import BrokenLimitUpRawData, DailyFundsListItem, LimitDownRawData, LimitUpRawData
from services import daily_funds_service as svc
from stock_ai_system import get_zt_data


def _make_app():
    app = FastAPI()
    app.include_router(route_mod.router, prefix="/api/v1/daily-funds")
    return app


def _make_client():
    return TestClient(_make_app())


@pytest.fixture
def isolated_daily_funds(monkeypatch):
    monkeypatch.setattr(svc, "_CACHE", {})
    monkeypatch.setattr(svc, "_INFLIGHT", {})
    monkeypatch.setattr(svc, "_UPSTREAM_FUTURES", {})
    monkeypatch.setattr(svc, "_UPSTREAM_COOLDOWN", {})
    monkeypatch.setattr(svc, "shanghai_now", lambda: datetime(2026, 12, 26, 12))


def test_resolve_trade_date_saturday_falls_back_to_friday():
    sat = datetime(2026, 12, 26, 12, 15, 0)
    info = svc.resolve_trade_date("2026-12-26", now=sat)
    assert info["requested_date"] == "2026-12-26"
    assert info["trade_date"] == "2026-12-25"
    assert info["is_fallback"] is True
    assert info["reason"] == "non_trading_day"
    assert "2026-12-26" in info["message"] and "2026-12-25" in info["message"]


def test_resolve_trade_date_pre_market_falls_back_to_previous_day():
    mon_pre = datetime(2026, 12, 28, 9, 10, 0)
    info = svc.resolve_trade_date("2026-12-28", now=mon_pre)
    assert info["trade_date"] == "2026-12-25"
    assert info["is_fallback"] is True
    assert info["reason"] == "pre_market"


def test_resolve_trade_date_future_falls_back_to_latest_closed():
    sat = datetime(2026, 12, 26, 12, 15, 0)
    info = svc.resolve_trade_date("2026-12-30", now=sat)
    assert info["trade_date"] == "2026-12-25"
    assert info["is_fallback"] is True
    assert info["reason"] == "future"


def test_resolve_trade_date_valid_trading_day_no_fallback():
    sat = datetime(2026, 12, 26, 12, 15, 0)
    info = svc.resolve_trade_date("2026-12-25", now=sat)
    assert info["trade_date"] == "2026-12-25"
    assert info["is_fallback"] is False
    assert info["reason"] is None


def test_resolve_trade_date_invalid_format_raises_400():
    with pytest.raises(HTTPException) as exc:
        svc.resolve_trade_date("not-a-date")
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_fetch_daily_funds_falls_back_to_local_db_with_source_and_cooldown(monkeypatch):
    svc._CACHE.clear()
    svc._INFLIGHT.clear()
    svc._UPSTREAM_COOLDOWN.clear()
    svc._UPSTREAM_FUTURES.clear()
    calls = 0

    def boom(type_str, compact):
        nonlocal calls
        calls += 1
        raise RuntimeError("upstream down")

    async def fake_local(type_str, trade_date_iso):
        assert type_str == "limit-up"
        assert trade_date_iso == "2026-12-25"
        return [{"代码": "002212", "名称": "天融信", "所属行业": "软件开发", "最新价": 8.47, "流通市值": 1e10}]

    monkeypatch.setattr(svc, "_fetch_upstream_sync", boom)
    monkeypatch.setattr(svc, "_load_local_fallback", fake_local)

    rows, source = await svc.fetch_daily_funds_with_source_async("limit-up", "2026-12-25")
    assert len(rows) == 1
    assert rows[0]["代码"] == "002212"
    assert source == svc.SOURCE_FALLBACK
    assert calls == 1

    # Even after cache eviction, cooldown skips hitting upstream immediately
    svc._CACHE.clear()
    rows2, source2 = await svc.fetch_daily_funds_with_source_async("limit-up", "2026-12-25")
    assert len(rows2) == 1
    assert source2 == svc.SOURCE_FALLBACK
    assert calls == 1


@pytest.mark.asyncio
async def test_upstream_failure_with_empty_archive_raises_unavailable_503(monkeypatch):
    svc._CACHE.clear()
    svc._INFLIGHT.clear()
    svc._UPSTREAM_COOLDOWN.clear()
    svc._UPSTREAM_FUTURES.clear()

    def boom(type_str, compact):
        raise RuntimeError("eastmoney down")

    async def empty_local(type_str, trade_date_iso):
        return []

    monkeypatch.setattr(svc, "_fetch_upstream_sync", boom)
    monkeypatch.setattr(svc, "_load_local_fallback", empty_local)

    client = _make_client()
    r = client.get("/api/v1/daily-funds/list?type=limit-up&date=2026-12-25")
    assert r.status_code == 503
    body = r.json()
    assert body["success"] is False
    assert body["errorCode"] == "DATA_UNAVAILABLE"
    assert body["source"] is None


@pytest.mark.parametrize(("board_type", "sdk_method"), [
    ("limit-up", "stock_zt_pool_em"),
    ("crack", "stock_zt_pool_zbgc_em"),
    ("limit-down", "stock_zt_pool_dtgc_em"),
])
def test_sdk_parse_failure_is_not_published_as_empty(monkeypatch, isolated_daily_funds, board_type, sdk_method):
    def invalid_payload(*, date):
        raise TypeError("invalid upstream payload")

    async def empty_archive(*args):
        return []

    monkeypatch.setattr(get_zt_data.ak, sdk_method, invalid_payload)
    monkeypatch.setattr(svc, "_load_local_fallback", empty_archive)

    response = _make_client().get(f"/api/v1/daily-funds/list?type={board_type}&date=2026-12-25")
    assert response.status_code == 503
    assert response.json()["errorCode"] == "DATA_UNAVAILABLE"
    assert response.json()["data"] is None
    assert "invalid upstream payload" not in response.text
    assert not svc._CACHE


def test_empty_upstream_and_unavailable_archive_returns_503(monkeypatch, isolated_daily_funds):
    def unavailable_archive():
        raise RuntimeError("database is not initialized")

    monkeypatch.setattr(svc, "_fetch_upstream_sync", lambda *_: [])
    monkeypatch.setattr(svc, "get_async_db", unavailable_archive)

    response = _make_client().get("/api/v1/daily-funds/list?type=limit-up&date=2026-12-25")
    assert response.status_code == 503
    assert response.json()["data"] is None
    assert not svc._CACHE


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome", ["archive", "empty", "unavailable"])
async def test_concurrent_requests_wait_for_archive_and_keep_their_dates(monkeypatch, isolated_daily_funds, outcome):
    archive_started = asyncio.Event()
    archive_can_finish = asyncio.Event()
    second_requested = asyncio.Event()
    upstream_calls = []
    archive_calls = []
    archive_rows = [{"代码": "002212", "名称": "天融信", "所属行业": "软件开发"}] if outcome == "archive" else []

    def upstream(board_type, compact):
        upstream_calls.append((board_type, compact))
        if outcome == "unavailable":
            raise TypeError("invalid upstream payload")
        return []

    async def archive(board_type, trade_date):
        archive_calls.append((board_type, trade_date))
        archive_started.set()
        await archive_can_finish.wait()
        return archive_rows

    fetch = svc.fetch_daily_funds_with_source_async

    async def observe_request(board_type, trade_date, date_info=None):
        if date_info["requested_date"] == "2026-12-25":
            second_requested.set()
        return await fetch(board_type, trade_date, date_info=date_info)

    monkeypatch.setattr(svc, "_fetch_upstream_sync", upstream)
    monkeypatch.setattr(svc, "_load_local_fallback", archive)
    monkeypatch.setattr(svc, "fetch_daily_funds_with_source_async", observe_request)

    async with AsyncClient(transport=ASGITransport(app=_make_app()), base_url="http://testserver") as client:
        requests = [asyncio.create_task(client.get("/api/v1/daily-funds/sectors?type=limit-up&date=2026-12-26"))]
        try:
            await asyncio.wait_for(archive_started.wait(), timeout=2)
            requests.append(asyncio.create_task(client.get("/api/v1/daily-funds/list?type=limit-up&date=2026-12-25")))
            await asyncio.wait_for(second_requested.wait(), timeout=2)
            assert not svc._CACHE
            assert all(not request.done() for request in requests)
        finally:
            archive_can_finish.set()
            responses = await asyncio.gather(*requests)

    saturday, friday = responses
    assert upstream_calls == [("limit-up", "20261225")]
    assert archive_calls == [("limit-up", "2026-12-25")]
    sat_body, fri_body = saturday.json(), friday.json()
    assert (sat_body["requestedDate"], sat_body["tradeDate"], sat_body["isFallback"], sat_body["fallbackReason"]) == (
        "2026-12-26", "2026-12-25", True, "non_trading_day",
    )
    assert (fri_body["requestedDate"], fri_body["tradeDate"], fri_body["isFallback"], fri_body["fallbackReason"]) == (
        "2026-12-25", "2026-12-25", False, None,
    )
    if outcome == "unavailable":
        assert saturday.status_code == friday.status_code == 503
        assert sat_body["errorCode"] == fri_body["errorCode"] == "DATA_UNAVAILABLE"
        assert sat_body["data"] is None and fri_body["data"] is None
        assert not svc._CACHE
    else:
        assert saturday.status_code == friday.status_code == 200
        expected_source = svc.SOURCE_FALLBACK if archive_rows else svc.SOURCE_UPSTREAM
        assert sat_body["source"] == fri_body["source"] == expected_source
        assert len(sat_body["data"]) == fri_body["data"]["total"] == len(archive_rows)


def test_hung_upstream_future_caps_threads_without_spawning_duplicate():
    svc._UPSTREAM_FUTURES.clear()
    pending_fut = Future()
    pending_fut2 = Future()
    svc._UPSTREAM_FUTURES[("limit-up", "2026-12-25")] = pending_fut

    # Existing running future for same key is reused (no duplicate submission)
    got, started = svc._submit_upstream_future(("limit-up", "2026-12-25"), "limit-up", "20261225")
    assert got is pending_fut and started is False

    # When max_workers slots are occupied, new key refuses to queue behind hung threads
    svc._UPSTREAM_FUTURES[("crack", "2026-12-25")] = pending_fut2
    got_overflow, started_overflow = svc._submit_upstream_future(("limit-down", "2026-12-25"), "limit-down", "20261225")
    assert got_overflow is None and started_overflow is False

    pending_fut.set_result([])
    pending_fut2.set_result([])
    svc._UPSTREAM_FUTURES.clear()


def test_dto_distinguishes_missing_nan_from_real_zero_and_drops_sw_label():
    lu = DailyFundsListItem.from_limit_up(1, LimitUpRawData(代码="000001", 名称="样本"))
    assert lu.buyAmount == "—"
    assert lu.continuousBoards == "—"
    assert lu.openBoards == "—"
    assert lu.turnoverRate == "—"
    assert lu.circulatingValue == "—"
    assert "SW" not in lu.logicDesc

    # NaN / Inf from AkShare/pandas must normalize to None -> "—" (never "nan" / "nan%" / "nan亿")
    lu_nan = DailyFundsListItem.from_limit_up(
        1,
        LimitUpRawData(
            代码="000005", 名称="NaN样本",
            最新价=float("nan"), 涨跌幅=float("nan"), 封板资金=float("inf"),
            换手率=float("nan"), 流通市值=float("nan"), 炸板次数=float("nan"), 连板数=float("nan"),
        ),
    )
    assert lu_nan.price == "—"
    assert lu_nan.changePercent == "—"
    assert lu_nan.buyAmount == "—"
    assert lu_nan.turnoverRate == "—"
    assert lu_nan.circulatingValue == "—"
    assert lu_nan.openBoards == "—"
    assert lu_nan.continuousBoards == "—"

    # Real zeros remain explicit 0 values (including zero circulating market cap)
    lu_zero = DailyFundsListItem.from_limit_up(
        1, LimitUpRawData(代码="000002", 名称="零值", 涨跌幅=0.0, 封板资金=0.0, 流通市值=0.0)
    )
    assert lu_zero.changePercent == "0.00%"
    assert lu_zero.buyAmount == "0.00亿"
    assert lu_zero.circulatingValue == "0.0亿"

    cards = svc._build_sector_stocks("limit-up", "软件", [
        {"代码": "000006", "名称": "零市值", "所属行业": "软件", "最新价": 0.0, "流通市值": 0.0},
        {"代码": "000007", "名称": "缺失NaN", "所属行业": "软件", "最新价": math.nan, "流通市值": math.nan},
    ])
    assert cards[0].price == "0.00" and cards[0].value == "0.00亿"
    assert cards[1].price == "—" and cards[1].value == "—"

    zb = DailyFundsListItem.from_broken_limit_up(1, BrokenLimitUpRawData(代码="000003", 名称="炸板样本"))
    assert "日内振幅【—】" in zb.logicDesc
    assert "SW" not in zb.logicDesc

    dt = DailyFundsListItem.from_limit_down(1, LimitDownRawData(代码="000004", 名称="跌停样本"))
    assert "动态市盈率【—】" in dt.logicDesc
    assert "板上成交额【—】" in dt.logicDesc
    assert dt.continuousBoards == "—"
    assert "SW" not in dt.logicDesc


def test_daily_funds_routes_validation_and_error_sanitization(monkeypatch):
    client = _make_client()

    # Invalid enum type -> 422
    assert client.get("/api/v1/daily-funds/sectors?type=bad").status_code == 422
    assert client.get("/api/v1/daily-funds/list?type=bad").status_code == 422
    # PageSize over limit -> 422
    assert client.get("/api/v1/daily-funds/list?type=limit-up&pageSize=500").status_code == 422
    # Complete sectorId format validation -> 422
    assert client.get("/api/v1/daily-funds/sector-stocks?sectorId=bad:软件").status_code == 422
    assert client.get("/api/v1/daily-funds/sector-stocks?sectorId=sample").status_code == 422
    assert client.get("/api/v1/daily-funds/sector-stocks?sectorId=limit-up:").status_code == 422
    assert client.get("/api/v1/daily-funds/sector-stocks?sectorId=limit-up:   ").status_code == 422

    # Internal exception must NOT leak secret error text
    async def explode(type_str, date_str=None):
        raise RuntimeError("SECRET_DB_PASSWORD_LEAK")

    monkeypatch.setattr(route_mod.service, "get_daily_sectors_async", explode)
    r500 = client.get("/api/v1/daily-funds/sectors?type=limit-up&date=2026-12-25")
    assert r500.status_code == 500
    assert "SECRET_DB_PASSWORD_LEAK" not in r500.text
    assert r500.json()["detail"] == "涨跌停资金服务暂不可用"


def test_daily_funds_routes_return_fallback_metadata_and_source(monkeypatch):
    async def fake_sectors(type_str, date_str=None):
        info = {
            "requested_date": date_str or "2026-12-26",
            "trade_date": "2026-12-25",
            "is_fallback": True,
            "reason": "non_trading_day",
            "source": "本地归档回退",
            "message": "所选日期 2026-12-26 为非交易日，已自动显示最近交易日 2026-12-25 数据",
        }
        return info, [{"id": "limit-up:软件开发", "name": "软件开发", "count": 4}]

    monkeypatch.setattr(route_mod.service, "get_daily_sectors_async", fake_sectors)
    client = _make_client()
    resp = client.get("/api/v1/daily-funds/sectors?type=limit-up&date=2026-12-26")
    assert resp.status_code == 200
    body = resp.json()
    assert body["isFallback"] is True
    assert body["tradeDate"] == "2026-12-25"
    assert body["fallbackReason"] == "non_trading_day"
    assert body["source"] == "本地归档回退"
    assert body["data"] == [{"id": "limit-up:软件开发", "name": "软件开发", "count": 4}]
