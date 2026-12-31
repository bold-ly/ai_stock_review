"""Regression coverage for the public Eastmoney prediction and history feeds."""
from pathlib import Path
import sys
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi import FastAPI

STOCK_API = Path(__file__).resolve().parents[1] / "stock_api"
for path in (str(STOCK_API), str(STOCK_API / "stock_ai_system")):
    if path not in sys.path:
        sys.path.insert(0, path)


def current_response(rows, day=20261230):
    return {"result": 0, "date": day, "count": len(rows), "pages": 1, "open": False, "data": rows}


def prediction(code, rule, **fields):
    return {"m": 0, "c": code, "n": "测试证券", "s": 1, "e": rule, "x": 42.5,
            "d": 9, "t": 0, "a": 0, "o": 1, **fields}


def archive_row(code, rule, *, market="SZ", positive="1", happened="1"):
    return {
        "SECUCODE": f"{code}.{market}", "SECURITY_CODE": code, "SECURITY_NAME_ABBR": "测试证券",
        "TRADE_DATE": "2026-12-30 00:00:00", "MARKET_CODE": "0", "CHANGE_RATE": 0,
        "MAX_DAYS": 9, "DEVUATION_VALUE": 42.5, "CHANGE_RATE_TARGET": 0, "IS_HAPPEN": happened,
        "UNUSUAL_TYPE": rule, "IS_POSITIVE": positive,
    }


@pytest.mark.asyncio
async def test_current_prediction_uses_public_filters_and_preserves_multiple_rules():
    from stock_ai_system.anomaly_prediction import fetch_prediction_snapshot

    up = prediction("300044", 6, a=-3.25)
    other = prediction("300044", 2, o=2)
    beijing = prediction("920575", 7, o=0)
    responses = {(0, 1): [up, other, beijing], (1, 1): [up], (0, 0): [up, other], (1, 0): [up]}
    seen = set()

    def handle(request):
        assert request.url.path == "/price-anomaly/list"
        assert "cookie" not in request.headers
        key = tuple(int(request.url.params[k]) for k in ("riseOnly", "showBJS"))
        seen.add(key)
        return httpx.Response(200, json=current_response(responses[key]))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        result = await fetch_prediction_snapshot(client)

    assert seen == set(responses)
    assert result["tradeDate"] == "2026-12-30"
    assert [(r["code"], r["ruleCode"]) for r in result["cards"]] == [
        ("300044", 6), ("300044", 2), ("920575", 7),
    ]
    assert len({r["id"] for r in result["cards"]}) == 3
    assert result["cards"][0]["triggerChange"] == 0
    assert [r["predictionState"] for r in result["cards"]] == ["已触发", "次日预警", "未触发"]
    assert [r["ruleCode"] for r in result["variants"]["rising"]] == [6]
    assert result["variants"]["rising"][0]["todayChange"] == -3.25
    assert [r["code"] for r in result["variants"]["excludeBse"]] == ["300044", "300044"]


@pytest.mark.asyncio
async def test_history_reads_all_pages_preserves_rules_and_publishes_once(monkeypatch):
    from stock_ai_system import anomaly_prediction as upstream

    monkeypatch.setattr(upstream, "HISTORY_PAGE_SIZE", 2)
    pages = {
        1: [archive_row("300044", "规则 A"), archive_row("300044", "规则 B", positive="0")],
        2: [archive_row("920575", "规则 C", market="BJ", happened="0")],
    }
    seen = []

    def handle(request):
        assert request.url.params["reportName"] == "RPT_WATCH_UNUSUAL_FLUCTUATE"
        page = int(request.url.params["pageNumber"])
        seen.append(page)
        return httpx.Response(200, json={"success": True, "result": {
            "count": 3, "pages": 2, "data": pages[page],
        }})

    db = AsyncMock()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        result = await upstream.publish_prediction_history(db, client)

    assert seen == [1, 2]
    assert result["total"] == 3 and result["pages"] == 2
    assert [(r["code"], r["rule"]) for r in result["records"]] == [
        ("300044", "规则 A"), ("300044", "规则 B"), ("920575", "规则 C"),
    ]
    assert len({r["id"] for r in result["records"]}) == 3
    assert result["records"][2]["isBse"] is True
    assert result["records"][1]["isPositive"] is False
    db.save_anomaly_cache.assert_awaited_once()
    assert db.save_anomaly_cache.await_args.args[2] == result


@pytest.mark.asyncio
@pytest.mark.parametrize("failure", ["limited", "timeout", "repeated_row", "total_changed"])
async def test_history_does_not_publish_an_incomplete_round(monkeypatch, failure):
    from stock_ai_system import anomaly_prediction as upstream

    monkeypatch.setattr(upstream, "HISTORY_PAGE_SIZE", 1)
    first = archive_row("300044", "规则 A")

    def handle(request):
        if request.url.params["pageNumber"] == "1":
            return httpx.Response(200, json={"success": True, "result": {"count": 2, "pages": 2, "data": [first]}})
        if failure == "limited":
            return httpx.Response(429)
        if failure == "timeout":
            raise httpx.ReadTimeout("archive page timed out", request=request)
        return httpx.Response(200, json={"success": True, "result": {
            "count": 3 if failure == "total_changed" else 2, "pages": 2,
            "data": [first if failure == "repeated_row" else archive_row("300044", "规则 B")],
        }})

    db = AsyncMock()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        with pytest.raises(httpx.ReadTimeout if failure == "timeout" else RuntimeError):
            await upstream.publish_prediction_history(db, client)
    db.save_anomaly_cache.assert_not_awaited()


@pytest.mark.asyncio
async def test_history_endpoint_filters_on_cached_rows_without_losing_rules(monkeypatch):
    from api import dependencies
    from api.routes.anomaly import router
    from services import anomaly_service

    db = AsyncMock()
    db.get_anomaly_history_page.return_value = {
        "source": "RPT_WATCH_UNUSUAL_FLUCTUATE", "tradeDate": "2026-12-30",
        "updateTime": "2026-12-30 16:20:00", "archiveTotal": 4, "total": 2,
        "list": [
            {"id": "B", "code": "300044", "rule": "规则 B", "isPositive": True, "isBse": False},
        ],
    }
    db.get_latest_anomaly_cache.side_effect = RuntimeError("history must not download the full stored snapshot")
    monkeypatch.setattr(anomaly_service, "get_async_db", lambda: db)
    api = FastAPI()
    api.include_router(router)
    api.dependency_overrides[dependencies.get_current_user] = lambda: {"id": 1}
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=api), base_url="http://test") as client:
        res = await client.get("/severe-history", params={
            "rise_only": True, "include_bse": False, "page": 2, "page_size": 1,
        })

    assert res.status_code == 200
    data = res.json()["data"]
    assert data["total"] == 2 and data["archiveTotal"] == 4
    assert [r["id"] for r in data["list"]] == ["B"]
    db.get_anomaly_history_page.assert_awaited_once_with(
        "severe_prediction_history", rise_only=True, include_bse=False,
        trade_date=None, page_size=1, offset=1,
    )
    db.get_latest_anomaly_cache.assert_not_awaited()
    db.save_anomaly_cache.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize("changes_date", [False, True])
async def test_current_prediction_follows_all_pages_and_rejects_mixed_dates(changes_date):
    from stock_ai_system.anomaly_prediction import fetch_prediction_snapshot

    def handle(request):
        if request.url.params["riseOnly"] == "1":
            body = current_response([])
            body["pages"] = 0
            return httpx.Response(200, json=body)
        page = int(request.url.params["pageNo"])
        rows = [prediction("300044", 4, s=6, t=None)] if page == 1 else [prediction("300044", 5)]
        day = 20261231 if changes_date and page == 2 else 20261230
        return httpx.Response(200, json={**current_response(rows, day), "pages": 2})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        if changes_date:
            with pytest.raises(RuntimeError, match="交易日不一致"):
                await fetch_prediction_snapshot(client)
            return
        result = await fetch_prediction_snapshot(client)

    assert [row["ruleCode"] for row in result["cards"]] == [4, 5]
    assert "+150%" in result["cards"][0]["rule"]
    assert result["cards"][0]["triggerChange"] is None
    assert result["variants"]["rising"] == []


@pytest.mark.asyncio
async def test_prediction_reads_cold_and_stale_empty_variants_as_distinct_states(monkeypatch):
    from datetime import date
    from services import anomaly_service
    from stock_ai_system import anomaly_prediction as source

    db = AsyncMock()
    db.get_latest_anomaly_cache.side_effect = [None, {
        "source": source.PREDICTION_SOURCE, "tradeDate": "2026-12-29",
        "updateTime": "2026-12-29 15:06:00", "cards": [{"id": "unfiltered"}],
        "variants": {"risingExcludeBse": []},
    }]
    monkeypatch.setattr(anomaly_service, "get_async_db", lambda: db)
    monkeypatch.setattr(anomaly_service, "get_latest_closed_trading_day", lambda **_: date(2026, 12, 30))
    refresh = AsyncMock()
    monkeypatch.setattr(source, "refresh_anomaly_predictions", refresh)

    cold = await anomaly_service.get_severe_monitor_cards(rise_only=True, include_bse=False)
    stale = await anomaly_service.get_severe_monitor_cards(rise_only=True, include_bse=False)

    assert cold["available"] is False and cold["updateTime"] is None
    assert stale["available"] is True and stale["degraded"] is True
    assert stale["tradeDate"] == "2026-12-29" and stale["cards"] == []
    assert all(call.args == (source.PREDICTION_TAB,) for call in db.get_latest_anomaly_cache.await_args_list)
    db.save_anomaly_cache.assert_not_awaited()
    refresh.assert_not_awaited()
