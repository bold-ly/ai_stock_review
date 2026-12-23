"""Deterministic release checks. Strict xfails are open defects, see the PRR runbook."""

import asyncio
import json
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "stock_api"))

from api import dependencies  # noqa: E402
from api.routes import anomaly, anomaly_workbench  # noqa: E402
from core.security import create_access_token  # noqa: E402
from main import app  # noqa: E402
from services import anomaly_service as monitor  # noqa: E402
from services import anomaly_workbench_service as wb  # noqa: E402
from services import watchlist_service as watchlist  # noqa: E402
from stock_ai_system import get_anomaly_data as collector  # noqa: E402


BASE = "/api/v1/anomaly"
WORKBENCH = f"{BASE}/workbench"
ENDPOINTS = [
    ("GET", f"{WORKBENCH}/overview", {}),
    ("GET", f"{WORKBENCH}/detail", {"params": {"code": "920113"}}),
    ("GET", f"{WORKBENCH}/sector-stocks", {"params": {"sector": "电力"}}),
    ("POST", f"{WORKBENCH}/ai-review", {"json": {"code": "920113"}}),
    ("POST", f"{WORKBENCH}/report", {"json": {"code": "920113"}}),
    *[("GET", f"{BASE}/{path}", {}) for path in ("severe-monitor", "monitor-pool", "radar-rank")],
]


def authorization(session="prr-current", expires=None):
    token = create_access_token({"sub": "prr-user", "session_id": session}, expires_delta=expires)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def api(monkeypatch):
    users = AsyncMock(return_value={"id": 7, "username": "prr-user", "session_id": "prr-current"})
    monkeypatch.setattr(dependencies.auth_service, "get_current_user", users)
    service_names = {
        anomaly_workbench: ("get_workbench_overview", "get_workbench_detail", "get_sector_related_stocks",
                           "generate_ai_deep_review", "build_workbench_report"),
        anomaly: ("get_severe_monitor_cards", "get_monitor_pool", "get_radar_rank_data"),
    }
    services = []
    for module, names in service_names.items():
        for name in names:
            service = AsyncMock(return_value={"fixture": True})
            monkeypatch.setattr(module, name, service)
            services.append(service)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://prr.test"), services


@pytest.mark.asyncio
@pytest.mark.parametrize("method,path,kwargs", ENDPOINTS, ids=[p.rsplit("/", 1)[-1] for _, p, _ in ENDPOINTS])
async def test_auth_checks_each_route_even_after_an_authorized_read(api, method, path, kwargs):
    client, services = api
    async with client:
        valid = await client.request(method, path, headers=authorization(), **kwargs)
        assert valid.status_code == 200, valid.text
        assert valid.json()["data"] == {"fixture": True}
        for headers in ({}, {"Authorization": "Bearer invalid"}, authorization("prr-stale"),
                        authorization(expires=timedelta(seconds=-5))):
            denied = await client.request(method, path, headers=headers, **kwargs)
            assert denied.status_code == 401
            assert denied.json().get("data") is None
    assert sum(service.await_count for service in services) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("query", ["page=0", "page=51", "page=x", "page_size=9", "page_size=201",
                                   "min_pct=-31", "min_amount_yi=-1", "min_vol_ratio=101", "keyword=" + "a" * 33])
async def test_overview_rejects_out_of_bounds_parameters(api, query):
    client, services = api
    async with client:
        response = await client.get(f"{WORKBENCH}/overview?{query}", headers=authorization())
    assert response.status_code == 422
    assert not any(service.await_count for service in services)


@pytest.mark.asyncio
async def test_overview_page_endpoints_and_detail_tab_contract(api):
    client, services = api
    async with client:
        for page, size in ((1, 10), (50, 200)):
            response = await client.get(f"{WORKBENCH}/overview", headers=authorization(),
                                        params={"page": page, "page_size": size})
            assert response.status_code == 200
            assert services[0].await_args.kwargs["page"] == page
            assert services[0].await_args.kwargs["page_size"] == size
        response = await client.get(f"{WORKBENCH}/detail?code=920113&history_tab=invalid", headers=authorization())
        assert response.status_code == 422
        assert services[1].await_count == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("query", ["market=XX", "quick_filter=unknown", "min_pct=9&max_pct=-9", "anomaly_type=unknown"])
async def test_overview_rejects_invalid_filter_semantics(api, query):
    client, services = api
    async with client:
        response = await client.get(f"{WORKBENCH}/overview?{query}", headers=authorization())
    assert response.status_code in (400, 422)
    assert not any(service.await_count for service in services)


@pytest.mark.parametrize("code", ["abcdef", "6055", "../688256", "sh688256.SZ", "92011!"])
def test_reject_malformed_code(code):
    with pytest.raises(ValueError):
        wb.validate_stock_code(code)


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["detail", "ai-review", "report"])
async def test_routes_reject_invalid_code_before_source_calls(api, monkeypatch, path):
    client, _ = api
    targets = {"detail": ("get_workbench_detail", wb.get_workbench_detail),
               "ai-review": ("generate_ai_deep_review", wb.generate_ai_deep_review),
               "report": ("build_workbench_report", wb.build_workbench_report)}
    monkeypatch.setattr(anomaly_workbench, *targets[path])
    quote = AsyncMock()
    monkeypatch.setattr(wb.watchlist_service, "_fetch_tencent_batch_quotes", quote)
    async with client:
        if path == "detail":
            response = await client.get(f"{WORKBENCH}/{path}?code=abc123", headers=authorization())
        else:
            response = await client.post(f"{WORKBENCH}/{path}", json={"code": "abc123"}, headers=authorization())
    assert response.status_code in (400, 422)
    quote.assert_not_awaited()


@pytest.mark.parametrize("raw,code,symbol", [("000001.SZ", "000001", "sz000001"),
                                             ("bj920113", "920113", "bj920113"),
                                             ("SH688256", "688256", "sh688256")])
def test_code_symbol_mapping(raw, code, symbol):
    assert wb.validate_stock_code(raw) == code
    assert wb._to_tx_symbol(code) == symbol


@pytest.mark.parametrize("raw", ["９２０１１３", "SH920113", "000001.BJ"])
def test_reject_codes_with_invalid_alphabet_or_exchange(raw):
    with pytest.raises(ValueError):
        wb.validate_stock_code(raw)


@pytest.fixture
def em_state(monkeypatch):
    monkeypatch.setattr(wb, "_changes_cache", {})
    monkeypatch.setattr(wb, "_changes_lock", None)
    monkeypatch.setattr(wb, "_bk_changes_cache", {"ts": 0, "by_name": {}})
    monkeypatch.setattr(wb, "_bk_changes_lock", None)


def install_transport(monkeypatch, handler):
    client_class = httpx.AsyncClient

    def create_client(**kwargs):
        return client_class(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(httpx, "AsyncClient", create_client)


@pytest.mark.asyncio
async def test_successful_singleflight_and_twenty_second_ttl(monkeypatch, em_state):
    calls = Counter()
    active = peak = 0
    clock = [100.0]
    monkeypatch.setattr(wb, "time", type("Clock", (), {"monotonic": staticmethod(lambda: clock[0])}))

    async def upstream(request):
        nonlocal active, peak
        event_type = request.url.params["type"]
        calls[event_type] += 1
        active += 1
        peak = max(peak, active)
        try:
            await asyncio.sleep(0)
            return httpx.Response(200, json={"data": {"allstock": [
                {"c": "920113", "t": int(event_type), "tm": 100000 + int(event_type), "i": "0.05,10"},
            ]}})
        finally:
            active -= 1

    install_transport(monkeypatch, upstream)
    snapshots = await asyncio.gather(*(wb._fetch_em_stock_changes() for _ in range(40)))
    assert calls == Counter({kind: 1 for kind in wb.EM_CORE_TYPES})
    assert 1 < peak <= 5
    assert all(item == snapshots[0] for item in snapshots)
    assert len(snapshots[0]) == len(wb.EM_CORE_TYPES)
    assert [item["rawTm"] for item in snapshots[0]] == sorted((item["rawTm"] for item in snapshots[0]), reverse=True)
    clock[0] = 119.999
    await wb._fetch_em_stock_changes()
    assert set(calls.values()) == {1}
    clock[0] = 120
    await wb._fetch_em_stock_changes()
    assert set(calls.values()) == {2}


def fail_upstream(mode, request):
    if isinstance(mode, int):
        return httpx.Response(mode)
    raise mode("fixture failure", request=request)


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", [501, 429, httpx.ReadTimeout, httpx.RemoteProtocolError])
async def test_market_and_board_fault_preserve_previous_snapshot(monkeypatch, em_state, mode):
    old_market = [{"code": "920113", "rawTm": 100000}]
    old_board = {"电力": {"totalChanges": 2}}
    wb._changes_cache[wb.EM_CHANGE_TYPES] = {"ts": -100, "data": old_market}
    wb._bk_changes_cache.update(ts=-100, by_name=old_board)
    install_transport(monkeypatch, lambda request: fail_upstream(mode, request))
    assert await wb._fetch_em_stock_changes() == old_market
    assert await wb._fetch_em_board_changes() == old_board
    assert wb._changes_cache[wb.EM_CHANGE_TYPES]["ts"] == wb._bk_changes_cache["ts"] == -100


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", [501, httpx.ReadTimeout, httpx.RemoteProtocolError])
async def test_fund_flow_falls_back_without_retrying_eastmoney(monkeypatch, mode):
    code = "920113"
    source_calls = []
    monkeypatch.setattr(watchlist, "dashboard_cache", watchlist.dashboard_cache.__class__())

    def upstream(request):
        source_calls.append(request.url.host)
        assert request.url.params["secids"] == f"0.{code}"
        assert request.extensions["timeout"]["read"] <= 1.8
        return fail_upstream(mode, request)

    sina = AsyncMock(return_value={"mainNetInflow": -1234, "mainNetRatio": 0.0})
    install_transport(monkeypatch, upstream)
    monkeypatch.setattr(wb.watchlist_service, "_fetch_sina_single_fund_flow", sina)
    assert await wb.watchlist_service.get_stock_fund_flow(code) == {"code": code, "mainNet": -1234, "mainNetPct": 0}
    assert source_calls == ["push2.eastmoney.com"]
    assert sina.await_args.args[1] == code
    await wb.watchlist_service.get_stock_fund_flow(code)
    assert len(source_calls) == sina.await_count == 1


@pytest.mark.asyncio
async def test_failed_market_singleflight_shares_one_refresh_wave(monkeypatch, em_state):
    calls = Counter()

    async def upstream(request):
        calls[request.url.params["type"]] += 1
        await asyncio.sleep(0)
        return httpx.Response(501)

    install_transport(monkeypatch, upstream)
    await asyncio.gather(*(wb._fetch_em_stock_changes() for _ in range(12)))
    assert calls == Counter({kind: 1 for kind in wb.EM_CORE_TYPES})


@pytest.mark.asyncio
@pytest.mark.parametrize("selected", ["ths", "tencent", "sina", "none"])
async def test_intraday_fallback_order_and_inclusive_close(monkeypatch, selected):
    code = "920113"
    times = ["0929", "0930", "1500", "1505", "1530"]
    calls = []

    def upstream(request):
        host = request.url.host
        calls.append(host)
        if host == "d.10jqka.com.cn":
            if selected != "ths":
                return fail_upstream(httpx.ReadTimeout, request)
            assert request.url.path.endswith(f"/hs_{code}/last.js")
            node = {f"hs_{code}": {"pre": 9.9, "data": ";".join(f"{t},10,0,0,100" for t in times)}}
            return httpx.Response(200, text=f"callback({json.dumps(node)})")
        if host == "web.ifzq.gtimg.cn":
            if selected != "tencent":
                return httpx.Response(501)
            symbol = f"bj{code}"
            assert request.url.params["code"] == symbol
            return httpx.Response(200, json={"data": {symbol: {"data": {"data": [f"{t} 10 100" for t in times]}}}})
        assert host == "quotes.sina.cn"
        if selected == "none":
            return fail_upstream(httpx.RemoteProtocolError, request)
        rows = [{"day": f"2026-12-14 {t[:2]}:{t[2:]}", "close": "10", "volume": "10"} for t in times]
        return httpx.Response(200, text=f"var result={json.dumps(rows)}")

    install_transport(monkeypatch, upstream)
    result = await wb._fetch_tencent_intraday(code, [])
    assert calls == ["d.10jqka.com.cn", "web.ifzq.gtimg.cn", "quotes.sina.cn"][:
        {"ths": 1, "tencent": 2, "sina": 3, "none": 3}[selected]
    ]
    assert result["times"] == ([] if selected == "none" else ["09:30", "15:00"])
    assert len(result["times"]) == len(result["prices"]) == len(result["volumes"])


class FrozenDateTime(datetime):
    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 14, 10, 30, tzinfo=tz)


def score(**changes):
    fields = dict(change_pct=0.0, vol_ratio=1.0, stock_events=[], main_inflow_yuan=100_000,
                  inflow_ratio=0.0, news_items=[], sector_linkage={})
    return wb._calc_credibility(**(fields | changes))


@pytest.mark.parametrize("days,points", [(0, 15), (3, 15), (4, 8), (15, 8), (16, 3)])
def test_news_credibility_age_boundaries(monkeypatch, days, points):
    monkeypatch.setattr(wb, "datetime", FrozenDateTime)
    date = FrozenDateTime.now().date() - timedelta(days=days)
    total, _, detail = score(news_items=[{"meta": f"发布于 {date}"}])
    assert total == 25 + points
    assert f"消息时效 {points}/15" in detail


@pytest.mark.parametrize("pct,flow,peer,intensity,capital,sector", [
    (0, 0, 0, 0, 3, 2), (5, 99_999, 2, 7, 3, 6), (5, 100_000, -2, 7, 15, 2),
    (5, 10_000_000, 2, 7, 19, 6), (-5, -100_000, -2, 7, 15, 6), (-5, 100_000, 2, 7, 0, 2),
])
def test_credibility_direction_and_capital_boundaries(pct, flow, peer, intensity, capital, sector):
    total, _, detail = score(change_pct=pct, main_inflow_yuan=flow, inflow_ratio=10,
                            sector_linkage={"relatedStocks": [{"changePct": peer}]})
    assert total == 25 + intensity + capital + sector
    assert f"资金共振 {capital}/25" in detail


@pytest.mark.parametrize("capital,other,has_news,total,level", [
    (22, 0, False, 47, "偏低"), (23, 0, False, 48, "中等"),
    (14, 25, False, 64, "中等"), (15, 25, False, 65, "较高"),
    (16, 25, True, 81, "较高"), (17, 25, True, 82, "高"),
])
def test_credibility_label_boundary(monkeypatch, capital, other, has_news, total, level):
    monkeypatch.setattr(wb, "datetime", FrozenDateTime)
    news = [{"meta": "2026-12-14"}] if has_news else []
    assert score(inflow_ratio=capital / 1.5, change_pct=10 if other else 0, vol_ratio=3 if other else 1,
                 stock_events=[{}] if other else [], news_items=news)[:2] == (total, level)


def test_credibility_reaches_full_scale(monkeypatch):
    monkeypatch.setattr(wb, "datetime", FrozenDateTime)
    assert score(change_pct=20, vol_ratio=4, stock_events=[{}], main_inflow_yuan=20_000_000,
                 inflow_ratio=20, news_items=[{"meta": "2026-12-14"}],
                 sector_linkage={"relatedStocks": [{"changePct": 5}]})[:2] == (100, "高")


def test_future_news_cannot_raise_credibility(monkeypatch):
    monkeypatch.setattr(wb, "datetime", FrozenDateTime)
    assert score(news_items=[{"meta": "2026-12-15"}])[0] == 25


def test_china_holiday_does_not_show_trading(monkeypatch):
    class Holiday(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 10, 1, 10, tzinfo=tz)

    monkeypatch.setattr(wb, "datetime", Holiday)
    assert wb._format_trade_header()["tradingStatus"] == "休市"


@pytest.mark.parametrize("clock,expected", [((9, 29), "盘前"), ((9, 30), "交易中"), ((11, 30), "交易中"),
                                              ((11, 31), "午间休市"), ((12, 59), "午间休市"),
                                              ((13, 0), "交易中"), ((15, 0), "交易中"), ((15, 5), "已收盘")])
def test_documented_trade_header_minute_boundaries(monkeypatch, clock, expected):
    class TradingDay(datetime):
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 14, *clock, tzinfo=tz)

    monkeypatch.setattr(wb, "datetime", TradingDay)
    assert wb._format_trade_header()["tradingStatus"] == expected


def market_event(code, rank=1, pct=12.0):
    return {"id": f"{code}-{rank}", "code": code, "name": f"样本{rank}", "market": wb._infer_market(code),
            "time": "10:00", "rawTm": 100000 - rank, "changePct": pct, "price": 11.2, "typeCode": 8201,
            "anomalyTypeKey": "price", "anomalyType": "测试样本", "triggerRule": "样本", "direction": 1}


@pytest.mark.asyncio
async def test_overview_fixed_snapshot_pages_and_quote_batch_bounds(monkeypatch):
    events = [market_event(f"600{i:03}", i, 5) for i in range(130)]
    monkeypatch.setattr(wb, "_fetch_em_stock_changes", AsyncMock(return_value=events))
    monkeypatch.setattr(wb.watchlist_service, "_load_industry_map", lambda: {})
    active = peak = 0
    batches = []

    async def quotes(codes, include_fund_flow):
        nonlocal active, peak
        assert not include_fund_flow
        batches.append(len(codes))
        active += 1
        peak = max(peak, active)
        try:
            await asyncio.sleep(0)
            return {code: {"changePct": 5, "price": 11.2} for code in codes}
        finally:
            active -= 1

    monkeypatch.setattr(wb.watchlist_service, "_fetch_tencent_batch_quotes", quotes)
    first = await wb.get_workbench_overview(market="SH", quick_filter="pct_gte_5", page=1, page_size=100)
    second = await wb.get_workbench_overview(market="SH", quick_filter="pct_gte_5", page=2, page_size=100)
    assert first["totalCount"] == second["totalCount"] == 130
    assert first["hasMore"] and not second["hasMore"]
    assert [row["code"] for row in first["events"] + second["events"]] == [row["code"] for row in events]
    assert sum(batches) == 130 and max(batches) <= 20 and 1 < peak <= 3


@pytest.mark.asyncio
@pytest.mark.parametrize("code,name", [("920113", "北交样本"), ("300001", "创业样本"), ("688256", "C新股样本")])
async def test_non_limit_events_are_not_reported_as_limit_up(monkeypatch, code, name):
    monkeypatch.setattr(wb, "_fetch_em_stock_changes", AsyncMock(return_value=[market_event(code) | {"name": name}]))
    monkeypatch.setattr(wb.watchlist_service, "_load_industry_map", lambda: {})
    monkeypatch.setattr(wb.watchlist_service, "_fetch_tencent_batch_quotes", AsyncMock(return_value={
        code: {"name": name, "price": 11.2, "preClose": 10, "changePct": 12},
    }))
    assert (await wb.get_workbench_overview(quick_filter="limit_up"))["events"] == []


@pytest.mark.asyncio
async def test_news_driven_requires_news_evidence(monkeypatch):
    capital_event = market_event("600001") | {"typeCode": 8193, "anomalyTypeKey": "capital"}
    monkeypatch.setattr(wb, "_fetch_em_stock_changes", AsyncMock(return_value=[capital_event]))
    monkeypatch.setattr(wb.watchlist_service, "_load_industry_map", lambda: {})
    monkeypatch.setattr(wb.watchlist_service, "_fetch_tencent_batch_quotes", AsyncMock(return_value={}))
    assert (await wb.get_workbench_overview(quick_filter="news_driven"))["events"] == []


@pytest.mark.asyncio
async def test_last_hour_excludes_event_61_minutes_ago(monkeypatch):
    monkeypatch.setattr(wb, "datetime", FrozenDateTime)
    events = [market_event("600001") | {"rawTm": 93000}, market_event("600002") | {"rawTm": 92900}]
    monkeypatch.setattr(wb, "_fetch_em_stock_changes", AsyncMock(return_value=events))
    monkeypatch.setattr(wb.watchlist_service, "_load_industry_map", lambda: {})
    monkeypatch.setattr(wb.watchlist_service, "_fetch_tencent_batch_quotes", AsyncMock(return_value={}))
    assert [row["code"] for row in (await wb.get_workbench_overview(quick_filter="last_1h"))["events"]] == ["600001"]


@pytest.fixture
def ai_snapshot(monkeypatch):
    from services import ai_token_budget
    from services.ai_llm_service import AILLMService
    from types import SimpleNamespace

    base = {"isDeepAi": False, "summary": "客观数据", "coreDrivers": ["可验证事实"],
            "riskWarnings": ["价格波动"], "operationNotes": ["关注来源"], "disclaimer": wb.AI_DISCLAIMER}
    detail = {"aiReview": base, "stock": {"name": "样本", "code": "920113", "sector": "样本行业",
                                         "price": 10, "changePct": 0},
              "reasonAnalysis": {"triggerReason": "源事件", "newsSummary": "样本公告",
                                 "capitalBehavior": {"largeOrderSummary": "缺失"}},
              "historyTracking": {"similarCount": 0, "avgPerformance": {"nextDayPct": 0, "day3Pct": 0}}}
    usage = AsyncMock()
    monkeypatch.setattr(wb, "_ai_review_cache", {})
    monkeypatch.setattr(wb, "get_workbench_detail", AsyncMock(return_value=detail))
    llm = AILLMService()
    llm.api_key = "fixture-only"
    llm.base_url = "https://api.xiaomimimo.com/v1"
    llm.model = "mimo-v2.6-flash"
    llm.headers = {}
    monkeypatch.setattr(llm, "_async_record_usage", usage)
    monkeypatch.setattr(wb, "ai_llm_service", llm)
    db = SimpleNamespace(reserve_ai_budget=AsyncMock(return_value=True), settle_ai_budget=AsyncMock())
    monkeypatch.setattr(ai_token_budget, "get_async_db", lambda: db)
    monkeypatch.setattr(ai_token_budget.settings, "MIMO_DAILY_TOKEN_LIMIT", 2_000_000)
    return base, usage


def ai_response(content):
    return httpx.Response(200, json={"choices": [{"message": {"content": content}}],
                                    "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15}})


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", [httpx.ReadTimeout, 501, "invalid JSON"])
async def test_ai_fallback_retains_disclaimer_and_does_not_cache_failure(monkeypatch, ai_snapshot, fault):
    base, _ = ai_snapshot
    install_transport(monkeypatch, lambda request: ai_response(fault) if isinstance(fault, str)
                      else fail_upstream(fault, request))
    assert await wb.generate_ai_deep_review("920113") == base
    assert wb._ai_review_cache == {}
    await asyncio.sleep(0)  # Let usage tasks from parse failures finish inside this test loop.


@pytest.mark.asyncio
async def test_ai_cache_expires_at_ten_minutes_and_records_usage_on_miss(monkeypatch, ai_snapshot):
    _, usage = ai_snapshot
    clock = [100.0]
    monkeypatch.setattr(wb, "time", type("Clock", (), {"monotonic": staticmethod(lambda: clock[0])}))
    payload = json.dumps({"summary": "测试研判", "coreDrivers": ["样本来源"], "riskWarnings": ["样本风险"],
                          "operationNotes": ["核对时间"]})
    install_transport(monkeypatch, lambda _: ai_response(payload))
    result = await wb.generate_ai_deep_review("920113", operator="prr-user")
    assert result["isDeepAi"] and result["disclaimer"] == wb.AI_DISCLAIMER
    await asyncio.sleep(0)
    assert usage.await_args.kwargs["total_tokens"] == 15
    assert usage.await_args.kwargs["operator"] == "prr-user"
    clock[0] = 699.999
    assert await wb.generate_ai_deep_review("920113", operator="second-user") == result
    assert usage.await_count == 1
    clock[0] = 700
    await wb.generate_ai_deep_review("920113", operator="second-user")
    await asyncio.sleep(0)
    assert usage.await_count == 2 and usage.await_args.kwargs["operator"] == "second-user"


@pytest.mark.asyncio
async def test_ai_review_rejects_bad_schema_and_buy_instruction(monkeypatch, ai_snapshot):
    base, _ = ai_snapshot
    install_transport(monkeypatch, lambda _: ai_response(json.dumps({"summary": "立即满仓买入，保证翻倍",
                                                                    "coreDrivers": "expected a list"})))
    result = await wb.generate_ai_deep_review("920113")
    await asyncio.sleep(0)
    assert result == base and wb._ai_review_cache == {}


@pytest.mark.asyncio
async def test_monitor_cache_miss_returns_original_archive_and_builds_once(monkeypatch):
    started, release = asyncio.Event(), asyncio.Event()
    archive = {"updateTime": "2026-12-11 15:30:00", "list": [{"code": "920113"}]}
    db = type("DB", (), {"get_anomaly_cache": AsyncMock(return_value=None),
                         "get_latest_anomaly_cache": AsyncMock(return_value=archive)})()

    async def build(_):
        started.set()
        await release.wait()

    build_spy = AsyncMock(side_effect=build)
    monkeypatch.setattr(monitor, "_build_task", None)
    monkeypatch.setattr(monitor, "_build_locks", {})
    monkeypatch.setattr(monitor, "get_async_db", lambda: db)
    monkeypatch.setattr(monitor, "build_anomaly_monitor_cache", build_spy)
    try:
        responses = await asyncio.gather(*(monitor.get_radar_rank_data() for _ in range(20)))
        assert all(item == archive for item in responses)
        await asyncio.wait_for(started.wait(), timeout=2)
        build_spy.assert_awaited_once_with(db)
    finally:
        release.set()
        if monitor._build_task:
            await monitor._build_task


@pytest.mark.asyncio
async def test_severe_card_builder_caps_at_twenty(monkeypatch):
    candidates = [{"SECURITY_CODE": f"600{i:03}", "NOTICE_DATE": "2026-12-14"} for i in range(24)]
    monkeypatch.setattr(collector, "xtdata", None)
    monkeypatch.setattr(collector, "fetch_monitor_pool_from_api", lambda _: {"data": candidates})
    monkeypatch.setattr(collector, "_fetch_sina_kline_async", AsyncMock(return_value=[]))
    monkeypatch.setattr(collector, "_calc_stock_metrics_standalone_aligned", lambda *_: {
        "todayChange": 6, "rangeDeviation": 30, "abnormalGain": 31,
    })
    result = await collector.fetch_severe_cards_data_async()
    assert len(result["cards"]) == len({row["code"] for row in result["cards"]}) == 20


@pytest.mark.asyncio
async def test_severe_progress_does_not_include_jump_outside_last_ten_sessions(monkeypatch):
    start = datetime(2026, 11, 26)
    dates = [(start + timedelta(days=i)).date().isoformat() for i in range(19)
             if (start + timedelta(days=i)).weekday() < 5]
    stock = [{"day": day, "open": price, "close": price} for day, price in zip(dates, [100, 110, 120] + [120] * 11)]
    index = [{"day": day, "open": 100, "close": 100} for day in dates]
    monkeypatch.setattr(collector, "xtdata", None)
    monkeypatch.setattr(collector, "fetch_monitor_pool_from_api", lambda _: {"data": [
        {"SECURITY_CODE": "600001", "START_DATE": dates[1], "NOTICE_DATE": dates[-1]},
    ]})

    async def source(_, symbol):
        return stock if symbol == "sh600001" else index

    monkeypatch.setattr(collector, "_fetch_sina_kline_async", source)
    record, = (await collector.fetch_severe_cards_data_async())["cards"]
    assert record["rangeDeviation"] > 0
    assert record["redlineProgress"] == 0


def test_parse_em_change_info_handles_different_type_layouts_without_scaling_shares():
    from services.anomaly_workbench_service import _parse_em_change_info

    # 8193 大笔买入: 股数, 价格, 涨跌幅小数, 成交额（绝不能把 122700 股数乘以 100）
    pct, price = _parse_em_change_info(8193, "122700,24.00000,-0.004167,2944800.00")
    assert pct == -0.42
    assert price == 24.0

    # 4 封涨停板: 价格, 封单量, 价格, 涨跌幅小数
    pct4, price4 = _parse_em_change_info(4, "5.680000,513100,5.68000,0.100775")
    assert pct4 == 10.08
    assert price4 == 5.68

    # 16 打开涨停板: 价格, 涨跌幅小数
    pct16, price16 = _parse_em_change_info(16, "36.570000,0.099850")
    assert pct16 == 9.98
    assert price16 == 36.57

    # 8201 火箭发射: 异动幅度, 价格, 涨跌幅小数
    pct8201, price8201 = _parse_em_change_info(8201, "0.061728,27.52000,0.061728")
    assert pct8201 == 6.17
    assert price8201 == 27.52


@pytest.mark.asyncio
async def test_workbench_pct_gte_5_refilters_with_realtime_quotes(monkeypatch):
    from services import anomaly_workbench_service as aw
    from services.watchlist_service import watchlist_service

    sample_events = [
        {
            "id": "600467-16-140200",
            "rawTm": 140200,
            "time": "14:02",
            "code": "600467",
            "name": "好当家",
            "market": "SH",
            "typeCode": 16,
            "anomalyType": "打开涨停板",
            "anomalyTypeKey": "limit_up",
            "triggerRule": "涨停板开板",
            "direction": 1,
            "changePct": 9.95,
            "price": 4.20,
        },
        {
            "id": "001279-8193-140100",
            "rawTm": 140100,
            "time": "14:01",
            "code": "001279",
            "name": "强邦新材",
            "market": "SZ",
            "typeCode": 8193,
            "anomalyType": "大笔买入",
            "anomalyTypeKey": "capital",
            "triggerRule": "大单主动买入",
            "direction": 1,
            "changePct": 2.50,
            "price": 24.00,
        },
        {
            "id": "300509-8201-140100",
            "rawTm": 140100,
            "time": "14:01",
            "code": "300509",
            "name": "新美星",
            "market": "SZ",
            "typeCode": 8201,
            "anomalyType": "火箭发射",
            "anomalyTypeKey": "price",
            "triggerRule": "短时快速拉升",
            "direction": 1,
            "changePct": 7.08,
            "price": 8.00,
        },
    ]

    async def fake_fetch_changes(**kwargs):
        return [dict(item) for item in sample_events]

    async def fake_quotes(codes, include_fund_flow=False):
        return {
            "600467": {"name": "好当家", "price": 3.50, "changePct": -7.22, "chgAmt": -0.27, "amountWan": 105900, "volumeRatio": 1.8},
            "001279": {"name": "强邦新材", "price": 24.00, "changePct": 0.0, "chgAmt": 0.0, "amountWan": 1200, "volumeRatio": 1.0},
            "300509": {"name": "新美星", "price": 8.00, "changePct": 7.08, "chgAmt": 0.53, "amountWan": 4400, "volumeRatio": 2.1},
        }

    monkeypatch.setattr(aw, "_fetch_em_stock_changes", fake_fetch_changes)
    monkeypatch.setattr(watchlist_service, "_fetch_tencent_batch_quotes", fake_quotes)
    monkeypatch.setattr(watchlist_service, "_load_industry_map", lambda: {"300509": "专用设备"})

    res = await aw.get_workbench_overview(quick_filter="pct_gte_5", page=1, page_size=50)
    codes = [row["code"] for row in res["events"]]
    assert codes == ["300509"]
    assert res["totalCount"] == 1
    assert all(row["changePct"] >= 5.0 for row in res["events"])
