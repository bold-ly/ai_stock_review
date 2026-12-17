"""
Tests for sector_anomaly_service: validation, rule-based scoring, contribution formula,
history builder, user watchlist isolation, and AI review fallback/compliance filtering.
"""

import asyncio
import json
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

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

    with patch.object(svc, "get_eastmoney_stock_event_sample", AsyncMock(return_value={
        "events": [], "source": "东方财富", "status": "available", "observed_at": "2026-12-17T11:00:00+08:00",
    })), \
         patch.object(svc, "_build_sector_rows", AsyncMock(return_value=(fake_rows, False))), \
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
    monkeypatch.setattr(svc, "_load_prev_board_turnovers", AsyncMock(return_value={"BK0428": (250_000, 500_000)}))
    monkeypatch.setattr(svc, "_load_archived_board_amounts", AsyncMock(return_value={}))

    items, degraded = await svc._refresh_sector_rows()
    assert degraded
    assert items[0]["turnover_yi"] == 0.005
    assert items[0]["turnover_change_pct"] == 100
    assert items[0]["volume_ratio"] == 1
    assert items[0]["change_pct"] is None
    assert items[0]["first_alert_at"] is None
    assert items[0]["total_changes"] is None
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


def test_archive_weekly_turnover_sums_only_complete_weeks():
    history = svc._archive_series([
        {"trade_date": "2026-12-07", "board_index": 100, "turnover": 1.2e9},
        {"trade_date": "2026-12-08", "board_index": 102, "turnover": 1.8e9},
        {"trade_date": "2026-12-14", "board_index": 103, "turnover": 2.0e9},
        {"trade_date": "2026-12-15", "board_index": 105, "turnover": None},
    ])
    assert history["weekly_close"][0] == {"date": "2026-12-08", "close": 102, "amount": 3.0e9}
    assert history["weekly_close"][1] == {"date": "2026-12-15", "close": 105, "amount": None}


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
    today_dt = datetime(2026, 12, 7, 11, tzinfo=svc.SH_TZ)
    class Monday(datetime):
        @classmethod
        def now(cls, tz=None):
            return today_dt

    monkeypatch.setattr(svc, "datetime", Monday)
    prev_day = "2026-12-04"
    queried_dates = []

    async def fake_ts(date_str: str):
        queried_dates.append(date_str)
        await asyncio.sleep(0.02)
        if date_str == prev_day:
            return [
                {"time": "09:30", "data": [{"sectorCode": "BK0428", "sectorName": "电力行业", "changePct": 1.25, "boardIndex": 1012.5, "turnover": 1.0e8}]},
                {"time": "09:31", "data": [{"sectorCode": "BK0428", "sectorName": "电力行业", "changePct": 1.50, "boardIndex": 1015.0, "turnover": 1.8e8}]},
                {"time": "09:32", "data": [{"sectorCode": "BK0428", "sectorName": "电力行业", "changePct": 1.40, "boardIndex": 1014.0, "turnover": 1.6e8}]},
                {"time": "14:57", "data": [{"sectorCode": "BK0428", "sectorName": "电力行业", "changePct": 2.40, "boardIndex": 1024.0, "turnover": 5.0e8}]},
            ]
        return []

    monkeypatch.setattr(svc, "get_async_db", lambda: SimpleNamespace(get_sector_fund_flow_timeseries=fake_ts))

    r1, r2 = await asyncio.gather(
        svc._fetch_timeseries_intraday("BK0428", "电力行业"),
        svc._fetch_timeseries_intraday("BK0428", "电力行业"),
    )
    assert len(r1) == 4 and r1 == r2
    assert r1[0]["date"] == prev_day
    assert r1[0]["amount"] == 1.0e8
    assert r1[1]["amount"] == 0.8e8
    # Cumulative drop (09:32) or multi-hour gap (09:32 -> 14:57) is not fabricated
    assert r1[2]["amount"] is None
    assert r1[3]["amount"] is None
    assert r1[3]["pct"] == 2.4
    assert queried_dates == [
        today_dt.strftime("%Y-%m-%d"),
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
    today = datetime.now(svc.SH_TZ).date()
    assert first_calls == sum(svc.is_a_share_session(today - timedelta(days=i)) for i in range(7))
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
    assert _is_sector_snapshot_window(datetime(2026, 10, 7, 10, 0)) is False  # 国庆休市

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


def test_history_counts_sessions_and_leaves_missing_session_unfilled():
    bars = [
        {"date": "2026-12-03", "close": 100},
        {"date": "2026-12-04", "close": 105},
        {"date": "2026-12-05", "close": 105},
        {"date": "2026-12-07", "close": 103},
        {"date": "2026-12-09", "close": 106},
    ]
    history = svc._build_sector_history("BK0428", "样本", 5, bars)
    event = next(row for row in history["records"] if row["event_time"] == "2026-12-04")
    assert event["return_1d"] == -1.9
    assert event["return_3d"] == 0.95
    assert event["return_5d"] is None
    assert all(row["event_time"] != "2026-12-09" for row in history["records"])


def test_history_and_archive_reject_open_session_and_known_holiday(monkeypatch):
    class BeforeClose(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 10, 9, 11, tzinfo=tz)

    monkeypatch.setattr(svc, "datetime", BeforeClose)
    archive = [
        {"trade_date": "2026-09-29", "board_index": 100},
        {"trade_date": "2026-09-30", "board_index": 105},
        {"trade_date": "2026-10-07", "board_index": 106},
        {"trade_date": "2026-10-08", "board_index": 107},
        {"trade_date": "2026-10-09", "board_index": 120},
    ]
    series = svc._archive_series(archive)["daily_close"]
    assert [row["date"] for row in series] == ["2026-09-29", "2026-09-30", "2026-10-08"]
    history = svc._build_sector_history("BK0428", "样本", 5, [
        {"date": row["trade_date"], "close": row["board_index"]} for row in archive
    ])
    event = next(row for row in history["records"] if row["event_time"] == "2026-09-30")
    assert event["return_1d"] == 1.9
    assert not any(row["event_time"] == "2026-10-09" for row in history["records"])


def test_same_day_intraday_prefers_fresher_tail_and_richer_tie():
    older = [{"date": "2026-12-17", "time": "09:36", "amount": 0, "volume": 0}]
    fresher = [{"date": "2026-12-17", "time": "11:25", "amount": None}]
    assert svc._select_intraday([], older, fresher) == (fresher, "1分钟分时快照")
    assert svc._select_intraday(fresher, older, fresher) == (fresher, "东方财富")


@pytest.mark.parametrize("total, expected", [(857, False), (2, True), (None, False)])
@pytest.mark.asyncio
async def test_detail_publishes_contributions_only_for_complete_coverage(monkeypatch, total, expected):
    candidates = [
        {"code": "600000", "name": "样本一", "circulatingMarketCap": 500, "changePct": 2},
        {"code": "600001", "name": "样本二", "circulatingMarketCap": 300, "changePct": 0},
    ]
    now = datetime.now(svc.SH_TZ).date().isoformat()
    row = {"sector_code": "BK0428", "sector_name": "样本", "change_pct": 2,
           "anomaly_score": 1, "anomaly_level": "一般", "score_breakdown": []}
    for key, value in {
        "_build_sector_rows": ([row], False),
        "_fetch_sector_quotes_payload": {"intraday": [{"date": now, "time": "15:00"}]},
        "_fetch_sector_archive": [],
        "_fetch_archived_intraday": None,
        "_fetch_timeseries_intraday": [],
        "_fetch_sector_news": [],
        "_compute_related_sectors": [],
    }.items():
        monkeypatch.setattr(svc, key, AsyncMock(return_value=value))
    monkeypatch.setattr(svc.eastmoney_api, "fetch_board_constituent_stocks",
                        AsyncMock(return_value={"items": candidates, "total": total}))
    result = await svc.get_sector_detail("BK0428")
    assert result["constituent_coverage"]["contribution_available"] is expected
    assert result["constituents"][0]["contribution_pct"] == (100 if expected else None)
    assert result["constituents"][1]["contribution_pct"] == (0 if expected else None)


@pytest.mark.asyncio
async def test_daily_writer_rejects_weekends_or_incomplete_source_before_acquiring_connection():
    from stock_ai_system.db_manager_async import AsyncDatabaseManager

    item = {"sectorCode": "BK0428", "sectorName": "样本", "archive_quote": {
        "changePct": 0, "boardIndex": 105, "netMoneyFlow": 0, "turnover": 0,
    }}
    manager = SimpleNamespace()
    assert await AsyncDatabaseManager.save_concept_board_daily(
        manager, [item], date(2026, 12, 5), source_total=1,
    ) is False
    assert await AsyncDatabaseManager.save_concept_board_daily(
        manager, [item], date(2026, 12, 7), source_total=2,
    ) is False
    item["archive_quote"]["netMoneyFlow"] = None
    assert await AsyncDatabaseManager.save_concept_board_daily(
        manager, [item], date(2026, 12, 7), source_total=1,
    ) is False



@pytest.mark.parametrize("write_fails", [False, True])
@pytest.mark.asyncio
async def test_daily_writer_uses_verified_quotes_and_rolls_back_failed_batches(write_fails):
    from stock_ai_system.db_manager_async import AsyncDatabaseManager

    cursor = AsyncMock()
    cursor.__aenter__.return_value = cursor
    if write_fails:
        cursor.execute.side_effect = RuntimeError("write failed")
    conn = AsyncMock()
    conn.__aenter__.return_value = conn
    conn.cursor = lambda *_: cursor
    manager = SimpleNamespace(pool=SimpleNamespace(acquire=lambda: conn))
    item = {
        "sectorCode": "BK0428", "sectorName": "样本", "changePct": 99, "turnover": 99,
        "archive_quote": {"changePct": 0, "boardIndex": 105, "netMoneyFlow": 0, "turnover": 0},
    }
    assert await AsyncDatabaseManager.save_concept_board_daily(
        manager, [item], date(2026, 12, 7), source_total=1,
    ) is (not write_fails)
    params = cursor.execute.await_args.args[1]
    assert (params[4], params[7], params[17], params[22]) == (0, 105, 0, 0)
    assert conn.commit.await_count == (0 if write_fails else 1)
    assert conn.rollback.await_count == (1 if write_fails else 0)


def test_constituent_event_column_uses_only_latest_matching_eastmoney_event():
    stocks = [
        {"stock_code": "301383", "anomaly_type": "快速拉升"},
        {"stock_code": "002045", "anomaly_type": "接近涨停"},
    ]
    snapshot = {"status": "partial", "source": "东方财富", "observed_at": "2026-12-17T11:26:00+08:00",
                "events": [
                    {"code": "301383", "typeCode": 8201, "time": "11:12", "rawTm": 111210},
                    {"code": "000001", "typeCode": 8193, "time": "11:12", "rawTm": 111211},
                    {"code": "301383", "typeCode": 8194, "time": "11:12", "rawTm": 111212},
                    {"code": "002045", "typeCode": 4, "time": "00:00", "rawTm": 0},
                    {"code": "301383", "typeCode": 12345, "time": "11:16", "rawTm": 111612},
                    {"code": "002045", "typeCode": 4, "time": "10:61", "rawTm": 106119},
                ]}
    meta = svc._attach_constituent_events(stocks, snapshot)
    assert meta == {"status": "partial", "source": "东方财富",
                    "observed_at": "2026-12-17T11:26:00+08:00", "matched_count": 1,
                    "pages_read": None, "complete_types": None, "total_types": None}
    assert stocks[0]["anomaly_event"] == {
        "label": "大笔卖出", "type_code": 8194, "time": "11:12:12", "direction": -1,
    }
    assert stocks[1]["anomaly_event"] is None
    assert stocks[1]["anomaly_type"] is None


def test_constituent_events_mark_source_unavailable_without_rule_fallback():
    stocks = [{"stock_code": "301383", "anomaly_type": "快速拉升"}]
    meta = svc._attach_constituent_events(stocks, None)
    assert meta["status"] == "unavailable"
    assert stocks[0]["anomaly_event"] is None
    assert stocks[0]["anomaly_type"] is None


@pytest.mark.asyncio
async def test_eastmoney_constituent_feed_does_not_publish_previous_day_snapshot(monkeypatch):
    from services import anomaly_workbench_service as wb

    class MarketNow(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 17, 11, 33, tzinfo=tz)

    events = [{"code": "301383", "typeCode": 8193, "rawTm": 100213}]
    loader = AsyncMock(return_value={
        "events": [], "source": "东方财富", "status": "unavailable", "observed_at": None,
        "session_date": "2026-12-17",
    })
    yesterday = {"session_date": "2026-12-16", "events": events,
                 "observed_at": "2026-12-16T11:30:00+08:00", "status": "available"}
    monkeypatch.setattr(wb, "datetime", MarketNow)
    monkeypatch.setattr(wb, "_stock_event_snapshot", yesterday)
    monkeypatch.setattr(wb, "_stock_event_sample_task", None)
    monkeypatch.setattr(wb, "_refresh_eastmoney_stock_event_pages", loader)
    stale = await wb.get_eastmoney_stock_event_sample()
    assert stale["status"] == "unavailable"
    assert stale["events"] == []
    loader.assert_awaited_once_with("2026-12-17")


@pytest.mark.asyncio
async def test_eastmoney_event_sample_survives_waiter_cancellation(monkeypatch):
    from services import anomaly_workbench_service as wb

    class MarketNow(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 17, 11, 33, tzinfo=tz)

    started = asyncio.Event()
    finish = asyncio.Event()
    events = [{"code": "301383", "typeCode": 8193, "time": "10:02:13"}]
    async def load(session_date):
        started.set()
        await finish.wait()
        return {
            "events": events, "observed_at": "2026-12-17T11:33:00+08:00",
            "session_date": session_date, "status": "available",
        }

    loader = AsyncMock(side_effect=load)
    monkeypatch.setattr(wb, "datetime", MarketNow)
    monkeypatch.setattr(wb, "_stock_event_snapshot", None)
    monkeypatch.setattr(wb, "_stock_event_sample_task", None)
    monkeypatch.setattr(wb, "_refresh_eastmoney_stock_event_pages", loader)
    first = asyncio.create_task(wb.get_eastmoney_stock_event_sample())
    await started.wait()
    first.cancel()
    with pytest.raises(asyncio.CancelledError):
        await first
    second = asyncio.create_task(wb.get_eastmoney_stock_event_sample())
    finish.set()
    assert (await second)["events"] == events
    assert loader.await_count == 1



@pytest.mark.asyncio
async def test_eastmoney_constituent_event_is_found_on_next_vendor_page(monkeypatch):
    from services import anomaly_workbench_service as wb

    monkeypatch.setattr(wb, "STOCK_EVENT_PAGE_SIZE", 2)
    def page(rows, total):
        return SimpleNamespace(content=json.dumps({"rc": 0, "data": {"tc": total, "allstock": rows}}).encode(),
                               raise_for_status=lambda: None)

    client = SimpleNamespace(get=AsyncMock(side_effect=[
        page([{"c": "600001", "tm": 112950, "t": 8201}, {"c": "600003", "tm": 112943, "t": 8201}], 3),
        page([{"c": "002045", "tm": 93003, "t": 8201}], 3),
    ]))
    events = {}
    pages, complete = await wb._read_em_stock_event_type(client, asyncio.Semaphore(1), "8201", events)
    assert (pages, complete) == (2, True)
    assert events["002045"] == {"code": "002045", "rawTm": 93003, "typeCode": 8201}
    assert [call.kwargs["params"]["pageindex"] for call in client.get.await_args_list] == [0, 1]


@pytest.mark.asyncio
async def test_eastmoney_constituent_pagination_reports_failed_followup(monkeypatch):
    from services import anomaly_workbench_service as wb
    import httpx

    monkeypatch.setattr(wb, "STOCK_EVENT_PAGE_SIZE", 1)
    first = SimpleNamespace(
        content=b'{"rc":0,"data":{"tc":2,"allstock":[{"c":"600001","tm":101005,"t":8201}]}}',
        raise_for_status=lambda: None,
    )
    client = SimpleNamespace(get=AsyncMock(side_effect=[first, httpx.ReadTimeout("test")]))
    events = {}
    assert await wb._read_em_stock_event_type(client, asyncio.Semaphore(1), "8201", events) == (1, False)
    assert events["600001"]["rawTm"] == 101005


def test_eastmoney_null_success_payload_is_empty():
    from services import anomaly_workbench_service as wb
    assert wb._decode_em_stock_event_page(b'{"rc":0,"data":null}', "8211") == (0, 0, [])
    with pytest.raises(ValueError):
        wb._decode_em_stock_event_page(b'{"rc":1,"data":null}', "8211")


def test_constituent_paging_preserves_eastmoney_auction_seconds():
    from services import anomaly_workbench_service as wb
    event = {"c": "301581", "t": 8207, "tm": 92413}
    payload = json.dumps({"rc": 0, "data": {"tc": 1, "allstock": [event]}}).encode()
    _, _, decoded = wb._decode_em_stock_event_page(payload, "8207")
    row = {"stock_code": "301581"}
    svc._attach_constituent_events([row], {
        "events": decoded, "status": "available", "source": "EastMoney", "observed_at": None,
    })
    assert row["anomaly_event"]["time"] == "09:24:13"



def test_eastmoney_open_limit_boards_use_official_codes_and_stable_time_ties():
    from services import anomaly_workbench_service as wb
    assert wb.CHANGE_TYPE_META[16][0] == "打开涨停板"
    assert wb.CHANGE_TYPE_META[32][0] == "打开跌停板"
    same_second = [{"rawTm": 93024, "typeCode": 8193}, {"rawTm": 93024, "typeCode": 4}]
    assert max(same_second, key=wb._stock_event_order)["typeCode"] == 4


@pytest.mark.asyncio
async def test_panorama_broad_pool_filter_and_bull_bear_breakdown(monkeypatch):
    bk_rows = {
        "融资融券": {
            "code": "BK0596", "name": "融资融券", "changePct": 0.6, "mainNetInflowWan": -350000.0,
            "totalChanges": 5400, "observedAt": datetime.now(svc.SH_TZ).isoformat(timespec="seconds"),
            "topStock": {"code": "002685", "name": "华东重机", "type": "大笔卖出", "direction": -1},
            "topTypes": [{"name": "火箭发射", "count": 1200, "direction": 1}, {"name": "大笔卖出", "count": 800, "direction": -1}],
        },
        "智能音箱": {
            "code": "BK1766", "name": "智能音箱", "changePct": 4.5, "mainNetInflowWan": 160000.0,
            "totalChanges": 180, "observedAt": datetime.now(svc.SH_TZ).isoformat(timespec="seconds"),
            "topStock": {"code": "002045", "name": "国光电器", "type": "大笔买入", "direction": 1},
            "topTypes": [{"name": "火箭发射", "count": 45, "direction": 1}, {"name": "高台跳水", "count": 5, "direction": -1}],
        },
    }
    monkeypatch.setattr(svc, "_fetch_em_board_changes", AsyncMock(return_value=bk_rows))
    monkeypatch.setattr(svc, "_fetch_board_snapshot_maps", AsyncMock(return_value=({}, {})))
    monkeypatch.setattr(svc, "_load_prev_board_turnovers", AsyncMock(return_value={}))
    monkeypatch.setattr(svc, "_load_archived_board_amounts", AsyncMock(return_value={}))
    svc._sector_rows_cache.update(ts=0.0, rows=[], degraded=False)

    all_res = await svc.get_sector_anomalies(sort_by="total_changes", exclude_broad=False)
    assert [r["sector_code"] for r in all_res["items"]] == ["BK0596", "BK1766"]
    assert all_res["items"][0]["bullish_ratio"] == 60.0
    assert all_res["items"][1]["bullish_ratio"] == 90.0
    assert all_res["items"][0]["top_stock"]["type"] == "大笔卖出"

    pure_res = await svc.get_sector_anomalies(sort_by="total_changes", exclude_broad=True)
    assert [r["sector_code"] for r in pure_res["items"]] == ["BK1766"]
    assert pure_res["counts"]["realtime"] == 1


@pytest.mark.asyncio
async def test_em_fast_get_reconnects_once_on_remote_protocol_error(monkeypatch):
    import httpx

    shared_client = SimpleNamespace(
        get=AsyncMock(side_effect=httpx.RemoteProtocolError("Server disconnected"))
    )
    monkeypatch.setattr(svc.eastmoney_api, "_get_shared_client", AsyncMock(return_value=shared_client))

    ok_resp = MagicMock()
    ok_resp.raise_for_status = MagicMock()
    ok_resp.json.return_value = {"rc": 0, "data": {"klines": ["2026-12-16,10,11,12,9,100,1000,1.0"]}}

    class FakeShortClient:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None):
            return ok_resp

    monkeypatch.setattr(svc.httpx, "AsyncClient", FakeShortClient)
    payload = await svc._em_fast_get("https://push2his.eastmoney.com/api/qt/stock/kline/get", {"secid": "90.BK1766"}, timeout=3.5)
    assert payload["rc"] == 0
    assert shared_client.get.await_count == 1


@pytest.mark.asyncio
async def test_sector_kline_cache_uses_ttl_and_stale_fallback(monkeypatch):
    svc._sector_kline_cache.clear()
    calls = {"daily": 0, "weekly": 0}
    fail_mode = {"on": False}

    async def fake_em_get(url, params, timeout=3.5):
        if "trends2" in url:
            return {}
        if params.get("klt") == "101":
            calls["daily"] += 1
            if fail_mode["on"]:
                return {}
            return {"rc": 0, "data": {"klines": ["2026-12-16,100,105,106,99,1000,500000000,2.5"]}}
        if params.get("klt") == "102":
            calls["weekly"] += 1
            if fail_mode["on"]:
                return {}
            return {"rc": 0, "data": {"klines": ["2026-12-16,98,105,107,97,3000,1500000000,5.0"]}}
        return {}

    monkeypatch.setattr(svc, "_em_fast_get", fake_em_get)
    res1 = await svc._fetch_sector_quotes_payload("BK1766", range_days=60)
    assert len(res1["daily"]) == 1 and len(res1["weekly"]) == 1
    assert not res1["kline_stale"]
    assert calls == {"daily": 1, "weekly": 1}

    # 2nd call within TTL uses cache without calling upstream
    res2 = await svc._fetch_sector_quotes_payload("BK1766", range_days=60)
    assert len(res2["daily"]) == 1
    assert calls == {"daily": 1, "weekly": 1}

    # Expire TTL and fail upstream -> stale fallback preserves full candlestick instead of dropping to []
    svc._sector_kline_cache[("BK1766", 60)]["ts"] -= 10000.0
    fail_mode["on"] = True
    res3 = await svc._fetch_sector_quotes_payload("BK1766", range_days=60)
    assert calls == {"daily": 2, "weekly": 2}
    assert len(res3["daily"]) == 1 and res3["daily"][0]["high"] == 106.0
    assert res3["kline_stale"] is True


@pytest.mark.asyncio
async def test_snapshot_cache_allows_minor_drift_and_uses_f12_sort(monkeypatch):
    monkeypatch.setattr(svc, "_board_snapshot_lock", None)
    monkeypatch.setattr(svc, "_board_snapshot_cache", {"ts": 0.0, "fail_ts": 0.0, "by_name": {}, "by_code": {}})
    seen_kwargs = {}

    async def fake_snap(**kwargs):
        seen_kwargs.update(kwargs)
        items = [
            {"sectorCode": f"BK{i:04d}", "sectorName": f"板块{i}", "turnover": 1.0e8}
            for i in range(97)
        ]
        return {"items": items, "total": 100}

    monkeypatch.setattr(svc.eastmoney_api, "fetch_concept_board_snapshot", fake_snap)
    by_code, _ = await svc._fetch_board_snapshot_maps()
    assert seen_kwargs.get("sort_field") == "f12"
    assert len(by_code) == 97
    assert len(svc._board_snapshot_cache["by_code"]) == 97


@pytest.mark.asyncio
async def test_intraday_timeseries_fallback_supplies_turnover_when_snapshot_missing(monkeypatch):
    today_str = datetime.now(svc.SH_TZ).strftime("%Y-%m-%d")
    monkeypatch.setattr(svc, "_format_trade_header", lambda: {"tradingStatus": "交易中"})
    monkeypatch.setattr(svc, "get_async_db", lambda: SimpleNamespace(pool=None))
    monkeypatch.setattr(
        svc,
        "_timeseries_intraday_cache",
        {
            "ts": 999999.0,
            "fail_ts": 0.0,
            "today": today_str,
            "date": today_str,
            "snapshots": [
                {"time": "14:49", "data": [{"sectorCode": "BK1766", "sectorName": "智能音箱", "turnover": 1.65e10}]}
            ],
        },
    )
    amounts = await svc._load_archived_board_amounts()
    assert amounts == {"BK1766": 1.65e10}


def test_official_eastmoney_change_type_meta_and_label_source():
    from services import anomaly_workbench_service as wb

    assert wb.CHANGE_TYPE_META[256][0] == "机构买单" and wb.CHANGE_TYPE_META[256][3] == 1
    assert wb.CHANGE_TYPE_META[512][0] == "机构卖单" and wb.CHANGE_TYPE_META[512][3] == -1
    assert wb.CHANGE_TYPE_META[8195][0] == "拖拉机买"
    assert wb.CHANGE_TYPE_META[8205][0] == "买入撤单" and wb.CHANGE_TYPE_META[8205][3] == -1
    assert wb.CHANGE_TYPE_META[16][3] == -1 and wb.CHANGE_TYPE_META[32][3] == 1


@pytest.mark.asyncio
async def test_sector_overview_exposes_label_source_and_real_count(monkeypatch):
    bk_rows = {
        "智能音箱": {
            "code": "BK1766", "name": "智能音箱", "changePct": 4.2, "mainNetInflowWan": 160000.0,
            "totalChanges": 139, "observedAt": datetime.now(svc.SH_TZ).isoformat(timespec="seconds"),
            "topStock": {"code": "002045", "name": "国光电器", "type": "大笔买入", "direction": 1},
            "topTypes": [{"name": "火箭发射", "count": 43, "direction": 1}, {"name": "大笔买入", "count": 26, "direction": 1}],
        },
        "跌停板块": {
            "code": "BK9999", "name": "跌停板块", "changePct": -3.1, "mainNetInflowWan": -50000.0,
            "totalChanges": 50, "observedAt": datetime.now(svc.SH_TZ).isoformat(timespec="seconds"),
            "topStock": {"code": "000001", "name": "样本股", "type": "加速下跌", "direction": -1},
            "topTypes": [{"name": "加速下跌", "count": 12, "direction": -1}],
        },
    }
    monkeypatch.setattr(svc, "_fetch_em_board_changes", AsyncMock(return_value=bk_rows))
    monkeypatch.setattr(svc, "_fetch_board_snapshot_maps", AsyncMock(return_value=({}, {})))
    monkeypatch.setattr(svc, "_load_prev_board_turnovers", AsyncMock(return_value={}))
    monkeypatch.setattr(svc, "_load_archived_board_amounts", AsyncMock(return_value={}))
    svc._sector_rows_cache.update(ts=0.0, rows=[], degraded=False)

    res = await svc.get_sector_anomalies()
    by_code = {r["sector_code"]: r for r in res["items"]}
    assert by_code["BK1766"]["anomaly_label"] == "火箭发射"
    assert by_code["BK1766"]["anomaly_label_source"] == "eastmoney"
    assert by_code["BK1766"]["anomaly_label_count"] == 43
    assert by_code["BK9999"]["anomaly_label"] == "异动预警"
    assert by_code["BK9999"]["anomaly_label_source"] == "rule"
    assert by_code["BK9999"]["anomaly_label_count"] is None
