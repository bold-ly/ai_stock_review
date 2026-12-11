from datetime import date, datetime
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "stock_api"))

from services.leader_analysis_jobs import _prepare_ranking, build_group
from services.leader_analysis_service import market_metrics, sentiment_stage
from stock_ai_system.eastmoney_api import BOARD_FLOW_METRICS, fetch_board_fund_ranking


@pytest.mark.asyncio
async def test_duplicate_page_cannot_be_published():
    def page(request):
        return httpx.Response(200, json={"rc": 0, "data": {
            "total": 2, "diff": [{"f12": "BK1234", "f14": "样本", "f3": 0, "f62": 0}],
        }})

    async with httpx.AsyncClient(transport=httpx.MockTransport(page)) as client:
        with pytest.raises(ValueError, match="重复"):
            await fetch_board_fund_ranking(client, "concept", 1)


@pytest.mark.asyncio
async def test_market_zero_and_missing_fields_are_distinct():
    def page(request):
        return httpx.Response(200, json={"rc": 0, "data": {
            "total": 1, "diff": [{"f12": "BK1234", "f14": "样本", "f3": 0, "f62": 0, "f106": "-"}],
        }})

    async with httpx.AsyncClient(transport=httpx.MockTransport(page)) as client:
        row = (await fetch_board_fund_ranking(client, "concept", 1))["items"][0]
    assert row["mainNet"] == 0
    assert row["flatCountCandidate"] is None
    assert row["largeNet"] is None


def test_december_9_market_reference_and_missing_quotes():
    metrics = market_metrics({
        "trade_time": datetime.combine(date(2026, 12, 9), datetime.min.time()),
        "limit_up_count": 53, "limit_down_count": 7, "bomb_count": 21, "max_board_count": 5,
    }, {"x": 2, "y": None})
    assert metrics["strength"] == 0.8833
    assert metrics["brokenRate"] == 28.38
    assert metrics["previousLimitAvg"] == 2
    assert metrics["previousLimitCovered"] == 1
    assert metrics["previousLimitTotal"] == 2


def test_group_roles_use_observed_seals_instead_of_return_only():
    board = {"boardId": "BK1234", "name": "样本", "changePct": 2.1}
    def member(code, pct):
        return {"code": code, "name": code, "price": 10, "changePct": pct,
                "amount": 150, "floatCap": 300}
    items = [member("600001", 10), member("600002", 20), member("600003", 7)]
    sealed = {"600001": {"code": "600001", "board_count": 2, "limit_stat": "3/2",
                         "first_limit_time": "095000", "amount": 100}}
    grp = build_group(board, "concept", items, sealed, ["600001", "600004"])
    assert grp["stocks"][0]["code"] == "600001"
    assert grp["stocks"][0]["role"] == "龙头"
    assert grp["stocks"][0]["label"] == "3天2板"
    assert grp["previousLimitCovered"] == 1


def test_prepare_ranking_keeps_flat_count():
    item = {
        "boardId": "BK0001", "name": "半导体", "changePct": 2.0,
        "upCount": 42, "downCount": 11,
        "flatCountCandidate": 9, "maxInflowNameCandidate": "中芯国际", "maxInflowCodeCandidate": "688981",
        **{k: 1.0 for k in BOARD_FLOW_METRICS},
    }
    prepared = _prepare_ranking({"items": [item], "total": 1}, period=1)
    assert prepared["items"][0]["flatCount"] == 9
    assert prepared["fullFlow"] is True


def test_sentiment_stage_works_with_half_coverage():
    cur = {"strength": 0.90, "previousLimitAvg": 2.5, "brokenRate": 22.0, "previousLimitCovered": 50, "previousLimitTotal": 90}
    prev = {"strength": 0.85, "previousLimitAvg": 1.2, "brokenRate": 26.0, "previousLimitCovered": 60, "previousLimitTotal": 100}
    assert sentiment_stage(cur, prev) == "回暖"


@pytest.mark.asyncio
async def test_stocks_deduplicate_by_code_and_merge_boards(monkeypatch):
    from services import leader_analysis_service as mod

    groups = [
        {
            "boardId": "B1", "name": "旅游酒店", "category": "concept",
            "stocks": [
                {"code": "000888", "name": "峨眉山A", "role": "先锋", "changePct": 9.98},
                {"code": "000721", "name": "西安饮食", "role": "龙头", "changePct": 10.07},
            ],
        },
        {
            "boardId": "B2", "name": "旅游概念", "category": "concept",
            "stocks": [
                {"code": "000888", "name": "峨眉山A", "role": "龙头", "changePct": 9.98},
            ],
        },
    ]

    async def fake_snapshot(day, dataset, allow_previous=False):
        return {"trade_date": day, "as_of": datetime.now(), "is_final": True, "payload": {"groups": groups}}

    async def fake_closes(codes, first, last):
        return {}

    async def fake_calendar():
        return frozenset({date(2026, 12, 9)})

    monkeypatch.setattr(mod.store, "snapshot", fake_snapshot)
    monkeypatch.setattr(mod.store, "stock_closes", fake_closes)
    monkeypatch.setattr(mod.leader_analysis_service, "_calendar", fake_calendar)
    mod.leader_analysis_service.invalidate()

    res = await mod.leader_analysis_service.stocks(date(2026, 12, 9), "concept", None)
    assert len(res["rows"]) == 2
    ems = next(r for r in res["rows"] if r["code"] == "000888")
    assert ems["role"] == "龙头"
    assert ems["board"] == "旅游酒店 / 旅游概念"


def test_generic_concept_filter_covers_channel_and_yesterday_tags():
    from services.leader_analysis_store import is_generic_concept

    assert is_generic_concept("沪股通") is True
    assert is_generic_concept("机构重仓") is True
    assert is_generic_concept("昨日涨停") is True
    assert is_generic_concept("昨日打二板以上表现") is True
    assert is_generic_concept("华为算力") is False


@pytest.mark.asyncio
async def test_dates_filters_weekends_and_non_calendar_days(monkeypatch):
    from services import leader_analysis_service as mod

    async def fake_days():
        return [date(2026, 12, 10), date(2026, 12, 9), date(2026, 12, 5)]

    async def fake_calendar():
        return frozenset({date(2026, 12, 10), date(2026, 12, 9)})

    monkeypatch.setattr(mod.leader_analysis_service, "_days", fake_days)
    monkeypatch.setattr(mod.leader_analysis_service, "_calendar", fake_calendar)
    res = await mod.leader_analysis_service.dates()
    assert res["dates"] == ["2026-12-10", "2026-12-09"]
