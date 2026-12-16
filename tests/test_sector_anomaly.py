"""
Tests for sector_anomaly_service: validation, rule-based scoring, contribution formula,
history builder, user watchlist isolation, and AI review fallback/compliance filtering.
"""

import asyncio
import json
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from stock_api.services import sector_anomaly_service as svc


def test_validate_sector_code():
    assert svc.validate_sector_code("BK0428") == "BK0428"
    assert svc.validate_sector_code(" bk1033 ") == "bk1033"
    with pytest.raises(ValueError):
        svc.validate_sector_code("")
    with pytest.raises(ValueError):
        svc.validate_sector_code("bad code!")
    with pytest.raises(ValueError):
        svc.validate_sector_code("../etc/passwd")


def test_calc_sector_anomaly_score():
    score, level, breakdown = svc.calc_sector_anomaly_score(
        change_pct=5.2,
        total_changes=320,
        main_net_inflow_wan=150000.0,
        turnover_change_pct=65.0,
    )
    assert 0.0 <= score <= 10.0
    assert score >= 7.0
    assert level in ("极强", "强", "中等", "一般")
    assert len(breakdown) == 4
    assert sum(item["score"] for item in breakdown) == pytest.approx(score, abs=0.05)

    low_score, low_level, _ = svc.calc_sector_anomaly_score(0.2, 0, None, None)
    assert low_score < 2.0
    assert low_level == "一般"


def test_calc_constituent_contributions():
    items = [
        {"code": "300001", "name": "特锐德", "latestPrice": 25.0, "changePct": 10.0, "turnoverRate": 8.0, "circulatingMarketCap": 2e10},
        {"code": "300002", "name": "神州泰岳", "latestPrice": 15.0, "changePct": 5.0, "turnoverRate": 6.0, "circulatingMarketCap": 1e10},
        {"code": "300003", "name": "乐普医疗", "latestPrice": 12.0, "changePct": -2.0, "turnoverRate": 2.0, "circulatingMarketCap": 0.0},
    ]
    res = svc.calc_constituent_contributions(items)
    assert len(res) == 3
    assert res[0]["contribution_pct"] > res[1]["contribution_pct"] > 0
    assert res[2]["contribution_pct"] is None

    # No circulatingMarketCap -> contribution_pct should be None
    no_cap = svc.calc_constituent_contributions(
        [{"code": "600000", "name": "浦发银行", "changePct": 2.0, "circulatingMarketCap": None}]
    )
    assert no_cap[0]["contribution_pct"] is None


def test_build_sector_history():
    empty_hist = svc._build_sector_history("BK0428", "电力行业", 3.5, [])
    assert empty_hist["insufficient"] is True
    assert empty_hist["records"] == []

    bars = []
    close = 100.0
    for i in range(25):
        if i in (5, 12):
            close = close * 1.045
        else:
            close = close * 1.005
        bars.append({"date": f"2026-11-{i + 1:02d}", "close": round(close, 2)})

    hist = svc._build_sector_history("BK0428", "电力行业", 4.2, bars)
    assert hist["insufficient"] is False
    assert len(hist["records"]) >= 2
    assert hist["performance"]["sample_count"] >= 2
    assert hist["performance"]["avg_1d"] is not None


@pytest.mark.asyncio
async def test_get_sector_detail_watchlist_isolation():
    fake_rows = [
        {
            "rank": 1,
            "sector_code": "BK0428",
            "sector_name": "电力行业",
            "sector_type": "行业",
            "change_pct": 4.5,
            "turnover": 25000000000.0,
            "turnover_yi": 250.0,
            "turnover_change_pct": 42.0,
            "volume_ratio": 1.42,
            "anomaly_score": 8.1,
            "anomaly_level": "极强",
            "anomaly_type": "持续走强",
            "first_alert_at": "09:42:00",
            "total_changes": 180,
            "main_net_inflow_wan": 82000.0,
            "main_net_inflow_yi": 8.2,
            "score_breakdown": [],
            "top_types": [{"type": "大笔买入", "count": 40}],
        }
    ]
    fake_db = SimpleNamespace(
        get_user_sector_watchlist=AsyncMock(
            side_effect=lambda uid: [{"sector_code": "BK0428"}] if uid == 1 else []
        )
    )

    with patch.object(svc, "_build_sector_rows", AsyncMock(return_value=(fake_rows, False))), \
         patch.object(svc, "_fetch_sector_quotes_payload", AsyncMock(return_value={"intraday": [], "daily": [], "weekly": [], "fund_flow": []})), \
         patch.object(svc.eastmoney_api, "fetch_board_constituent_stocks", AsyncMock(return_value=[])), \
         patch.object(svc, "_fetch_sector_news", AsyncMock(return_value=[])), \
         patch.object(svc, "_compute_related_sectors", AsyncMock(return_value=[])), \
         patch.object(svc, "get_async_db", return_value=fake_db):
        d1 = await svc.get_sector_detail("BK0428", range_days=60, user_id=1)
        d2 = await svc.get_sector_detail("BK0428", range_days=60, user_id=2)
        assert d1["overview"]["is_watchlisted"] is True
        assert d2["overview"]["is_watchlisted"] is False


@pytest.mark.asyncio
async def test_generate_sector_ai_review_fallback_and_compliance():
    svc._sector_ai_cache.clear()
    fake_detail = {
        "overview": {
            "sector_code": "BK0428",
            "sector_name": "电力行业",
            "change_pct": 4.2,
            "turnover": 1.2e10,
            "turnover_yi": 120.0,
            "turnover_change_pct": 35.0,
            "main_net_inflow_yi": 5.0,
            "anomaly_score": 7.8,
            "anomaly_level": "强",
            "anomaly_type": "快速拉升",
        },
        "analysis": {
            "trigger_reasons": ["板块涨幅扩大至 +4.20%"],
            "capital": {"main_net_inflow_wan": 50000.0, "available": True},
            "news": [{"title": "电力市场化改革推进", "source": "财联社", "publish_time": "2026-12-15 10:00", "url": ""}],
            "score": 7.8,
            "level": "强",
        },
        "constituents": [{"stock_name": "华能国际", "change_pct": 9.9}],
        "related_sectors": [],
        "history": {"performance": {"avg_1d": 1.2, "avg_3d": 2.4, "sample_count": 3}},
    }

    # Case 1: LLM unavailable/raises -> fallback
    with patch.object(svc, "get_sector_detail", AsyncMock(return_value=fake_detail)), \
         patch.object(svc.ai_llm_service, "chat_completion", AsyncMock(side_effect=RuntimeError("LLM offline"))):
        res = await svc.generate_sector_ai_review("BK0428", operator="tester", force=True)
        assert res["is_fallback"] is True
        assert "不构成任何投资建议" in res["disclaimer"]
        assert res["event_summary"]

    # Case 2: LLM returns forbidden word -> caught and downgraded to safe fallback
    with patch.object(svc, "get_sector_detail", AsyncMock(return_value=fake_detail)), \
         patch.object(svc.ai_llm_service, "chat_completion", AsyncMock(return_value='{"event_summary": "保证赚钱必涨", "core_drivers": [], "risk_warnings": [], "follow_up_watch": []}')), \
         patch.object(svc, "check_compliance_forbidden_words", return_value=["保证赚钱"]):
        res2 = await svc.generate_sector_ai_review("BK0428", operator="tester", force=True)
        assert res2["is_fallback"] is True
        assert "保证赚钱" not in res2["event_summary"]

@pytest.mark.asyncio
async def test_missing_market_values_preserve_null_and_amount_unit(monkeypatch):
    observed = datetime.now(svc.SH_TZ).isoformat()
    rows = {"测试": {"code": "BK0428", "name": "测试", "observedAt": observed}}
    snapshot = {"BK0428": {"turnover": 500_000, "observedAt": observed}}
    monkeypatch.setattr(svc, "_fetch_em_board_changes", AsyncMock(return_value=rows))
    monkeypatch.setattr(svc, "_fetch_board_snapshot_maps", AsyncMock(return_value=(snapshot, {})))
    monkeypatch.setattr(svc, "_load_prev_board_turnovers", AsyncMock(return_value={"测试": (250_000, 500_000)}))
    monkeypatch.setattr(svc, "_load_archived_board_amounts", AsyncMock(return_value={}))

    items, degraded = await svc._refresh_sector_rows()
    assert degraded
    assert items[0]["turnover_yi"] == 0.005
    assert items[0]["turnover_change_pct"] == 100
    assert items[0]["volume_ratio"] == 1
    assert items[0]["change_pct"] is None
    assert items[0]["first_alert_at"] is None
    assert items[0]["updated_at"] == observed


@pytest.mark.parametrize("fail", [True, False])
@pytest.mark.asyncio
async def test_snapshot_failure_cooldown_inside_singleflight(monkeypatch, fail):
    async def upstream(*args, **kwargs):
        await asyncio.sleep(.02)
        if fail:
            raise TimeoutError
        return {"items": []}

    source = AsyncMock(side_effect=upstream)
    monkeypatch.setattr(svc, "_board_snapshot_lock", None)
    monkeypatch.setattr(svc, "_board_snapshot_cache", {"ts": 0., "fail_ts": 0., "by_name": {}, "by_code": {}})
    monkeypatch.setattr(svc.eastmoney_api, "fetch_concept_board_snapshot", source)
    assert await asyncio.gather(*(svc._fetch_board_snapshot_maps() for _ in range(8))) == [({}, {})] * 8
    assert source.await_count == 1


@pytest.mark.asyncio
async def test_board_rows_survive_cancelled_waiter(monkeypatch):
    entered = asyncio.Event()
    release = asyncio.Event()

    async def refresh():
        entered.set()
        await release.wait()
        return [{"sector_code": "BK0428"}], False

    source = AsyncMock(side_effect=refresh)
    monkeypatch.setattr(svc, "_sector_rows_task", None)
    monkeypatch.setattr(svc, "_sector_rows_cache", {"ts": 0., "rows": [], "degraded": False})
    monkeypatch.setattr(svc, "_refresh_sector_rows", source)
    first = asyncio.create_task(svc._build_sector_rows())
    await entered.wait()
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first
    second = asyncio.create_task(svc._build_sector_rows())
    release.set()
    assert await second == ([{"sector_code": "BK0428"}], False)
    assert source.await_count == 1


def test_archive_uses_observed_closes_and_fund_flow_in_wan():
    history = svc._archive_series([
        {"trade_date": "2026-12-14", "board_index": 100, "net_money_flow": 2_450_000, "change_pct": 0},
        {"trade_date": "2026-12-15", "board_index": 105, "net_money_flow": 0, "change_pct": None},
    ])
    assert history["daily_close"] == [
        {"date": "2026-12-14", "close": 100, "amount": None},
        {"date": "2026-12-15", "close": 105, "amount": None},
    ]
    assert history["weekly_close"] == history["daily_close"][-1:]
    assert history["fund_flow"][0]["main_net_flow"] == 245
    assert history["fund_flow"][0]["change_pct"] == 0
    assert len(history["fund_flow"]) == 1


def test_rise_direction_and_bj_limit_boundary():
    row = {"anomaly_type": "rapid_rise", "change_pct": -7, "main_net_inflow_wan": None}
    assert not svc._matches_filter(row, "rapid_rise")
    assert not svc._matches_filter({**row, "change_pct": 2}, "sustained_strong")
    rows = svc.calc_constituent_contributions([
        {"code": "920123", "name": "北交所个股", "changePct": 20.0},
        {"code": "600123", "name": "ST个股", "changePct": 4.99},
        {"code": "301123", "name": "C个股", "changePct": 30.0},
    ])
    assert [row["anomaly_type"] for row in rows] == ["快速拉升", "接近涨停", "快速拉升"]


@pytest.mark.asyncio
async def test_ai_downgrades_empty_payload_with_missing_constituent_change(monkeypatch):
    fixture = {
        "overview": {"sector_name": "板块", "change_pct": 1.8, "anomaly_score": 3, "anomaly_level": "一般"},
        "constituents": [{"stock_name": "成分", "change_pct": None}],
        "analysis": {},
    }
    result = AsyncMock(return_value=json.dumps({
        "event_summary": "", "core_drivers": [], "risk_warnings": [], "follow_up_watch": [],
    }))
    monkeypatch.setattr(svc, "get_sector_detail", AsyncMock(return_value=fixture))
    monkeypatch.setattr(svc.ai_llm_service, "chat_completion", result)
    response = await svc._generate_sector_ai_review("BK0428", "tester")
    assert response["is_fallback"]
    assert "不构成任何投资建议" in response["disclaimer"]
    assert "涨跌幅缺失" in str(response["core_drivers"])
    assert result.await_count == 1


@pytest.mark.asyncio
async def test_slow_detail_returns_partial_archive_under_budget(monkeypatch):
    async def slow(*args, **kwargs):
        await asyncio.sleep(5)

    row = {"sector_code": "BK0428", "sector_name": "板块", "change_pct": None,
           "anomaly_score": 1, "anomaly_level": "一般", "score_breakdown": []}
    monkeypatch.setattr(svc, "DETAIL_BUDGET", 0.9)
    monkeypatch.setattr(svc, "_build_sector_rows", AsyncMock(return_value=([row], False)))
    monkeypatch.setattr(svc, "_fetch_sector_quotes_payload", slow)
    monkeypatch.setattr(svc.eastmoney_api, "fetch_board_constituent_stocks", slow)
    monkeypatch.setattr(svc, "_fetch_sector_news", AsyncMock(return_value=[]))
    monkeypatch.setattr(svc, "_compute_related_sectors", AsyncMock(return_value=[]))
    monkeypatch.setattr(svc, "_fetch_sector_archive", AsyncMock(return_value=[
        {"trade_date": "2026-12-15", "board_index": 105, "net_money_flow": 2_000_000},
    ]))
    result = await asyncio.wait_for(svc.get_sector_detail("BK0428"), timeout=1)
    assert result["quotes"]["daily"] == []
    assert result["quotes"]["daily_close"][0]["close"] == 105
    assert result["quotes"]["fund_flow"][0]["main_net_flow"] == 200
    assert result["degraded"]

def test_intraday_archive_preserves_trade_date_and_uses_real_previous_close():
    record = {"trade_date": "2026-12-15", "data_json": [
        {"time": "09:29:00", "close": 50},
        {"time": "09:30:00", "close": 105},
        {"time": "09:31:00", "close": 110, "amount": 0},
        {"time": "15:05:00", "close": 200},
    ]}
    archive = [{"trade_date": "2026-12-14", "board_index": 100}, {"trade_date": "2026-12-15", "board_index": 110}]
    rows = svc._normalize_archived_intraday(record, archive)
    assert [row["time"] for row in rows] == ["09:30", "09:31"]
    assert [row["pct"] for row in rows] == [5.0, 10.0]
    assert rows[0]["date"] == "2026-12-15"
    assert rows[0]["amount"] is None and rows[1]["amount"] == 0
    assert svc._normalize_archived_intraday(record, [])[0]["pct"] is None


@pytest.mark.asyncio
async def test_timeseries_intraday_fallbacks_to_recent_trading_day_with_lock(monkeypatch):
    svc._timeseries_intraday_cache.update(ts=0.0, fail_ts=0.0, today="", date="", snapshots=[])
    svc._timeseries_intraday_lock = None
    today_dt = datetime.now(svc.SH_TZ)
    prev_day = (today_dt - svc.timedelta(days=2)).strftime("%Y-%m-%d")
    queried_dates = []

    async def fake_ts(date_str: str):
        queried_dates.append(date_str)
        await asyncio.sleep(0.02)
        if date_str == prev_day:
            return [
                {"time": "09:30", "data": [{"sectorCode": "BK0428", "sectorName": "电力行业", "changePct": 1.25, "boardIndex": 1012.5}]},
                {"time": "14:57", "data": [{"sectorCode": "BK0428", "sectorName": "电力行业", "changePct": 2.40, "boardIndex": 1024.0}]},
            ]
        return []

    monkeypatch.setattr(svc, "get_async_db", lambda: SimpleNamespace(get_sector_fund_flow_timeseries=fake_ts))

    r1, r2 = await asyncio.gather(
        svc._fetch_timeseries_intraday("BK0428", "电力行业"),
        svc._fetch_timeseries_intraday("BK0428", "电力行业"),
    )
    assert len(r1) == 2 and r1 == r2
    assert r1[0]["date"] == prev_day
    assert r1[1]["pct"] == 2.4
    assert queried_dates == [
        today_dt.strftime("%Y-%m-%d"),
        (today_dt - svc.timedelta(days=1)).strftime("%Y-%m-%d"),
        prev_day,
    ]


@pytest.mark.asyncio
async def test_timeseries_intraday_fail_cooldown(monkeypatch):
    svc._timeseries_intraday_cache.update(ts=0.0, fail_ts=0.0, today="", date="", snapshots=[])
    svc._timeseries_intraday_lock = None
    calls = 0

    async def empty_ts(date_str: str):
        nonlocal calls
        calls += 1
        return []

    monkeypatch.setattr(svc, "get_async_db", lambda: SimpleNamespace(get_sector_fund_flow_timeseries=empty_ts))
    assert await svc._fetch_timeseries_intraday("BK0428", "电力行业") == []
    first_calls = calls
    assert first_calls == 7
    assert await svc._fetch_timeseries_intraday("BK0428", "电力行业") == []
    assert calls == first_calls


def test_sector_snapshot_window_and_compact_fields():
    from core.scheduler import _compact_sector_snapshot_items, _is_sector_snapshot_window

    assert _is_sector_snapshot_window(datetime(2026, 12, 16, 9, 29)) is False
    assert _is_sector_snapshot_window(datetime(2026, 12, 16, 9, 30)) is True
    assert _is_sector_snapshot_window(datetime(2026, 12, 16, 11, 30)) is True
    assert _is_sector_snapshot_window(datetime(2026, 12, 16, 12, 0)) is False
    assert _is_sector_snapshot_window(datetime(2026, 12, 16, 13, 0)) is True
    assert _is_sector_snapshot_window(datetime(2026, 12, 16, 15, 0)) is True
    assert _is_sector_snapshot_window(datetime(2026, 12, 16, 15, 5)) is False
    assert _is_sector_snapshot_window(datetime(2026, 12, 19, 10, 0)) is False  # 周六

    compact = _compact_sector_snapshot_items([
        {
            "sectorCode": "BK1766",
            "sectorName": "智能音箱",
            "changePct": 2.04,
            "boardIndex": 984.17,
            "turnover": 4120318298.0,
            "mainNetFlow": 6.05,
            "leaderStock": "国光电器",
            "totalValue": 409106960000.0,
            "laggardStock": "华勤技术",
        },
        {"sectorCode": "", "sectorName": "无效"},
    ])
    assert len(compact) == 1
    assert set(compact[0].keys()) == {
        "sectorCode", "sectorName", "changePct", "boardIndex", "turnover", "mainNetFlow", "leaderStock"
    }
    assert compact[0]["turnover"] == 4120318298.0
