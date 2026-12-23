"""自选工作台升级单测：个股分时事实接口、批量移出/转池权限与上限校验、路由鉴权。"""
import os
import sys
from unittest.mock import AsyncMock

import httpx
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api", "stock_ai_system")))

from core.cache_utils import dashboard_cache
from main import app
from services import stock_workbench_service as wb_mod
from services.stock_workbench_service import StockWorkbenchService
from services.watchlist_service import WatchlistService


@pytest.fixture(autouse=True)
def _clear_wb_cache():
    dashboard_cache.delete("wb_intraday_603706")
    yield
    dashboard_cache.delete("wb_intraday_603706")


@pytest.mark.asyncio
async def test_stock_intraday_facts_parses_tencent_minute_and_caches(monkeypatch):
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        assert request.url.host == "web.ifzq.gtimg.cn"
        assert request.url.params["code"] == "sh603706"
        return httpx.Response(
            200,
            json={
                "code": 0,
                "data": {
                    "sh603706": {
                        "data": {
                            "date": "20261223",
                            "data": [
                                "0930 18.60 100 186000.00",
                                "0931 18.80 300 562000.00",
                                "1500 18.53 500 932600.00",
                                "1530 18.53 510 951130.00",  # 盘后定价应过滤
                            ],
                        },
                        "qt": {"sh603706": ["1", "东方环宇", "603706", "18.53", "18.58"]},
                    }
                },
            },
        )

    real_async_client = httpx.AsyncClient

    def patched_client(*args, **kwargs):
        assert kwargs.get("trust_env") is False
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(wb_mod.httpx, "AsyncClient", patched_client)

    svc = StockWorkbenchService()
    res = await svc.get_kline_facts("603706", period="intraday")
    assert res["period"] == "intraday"
    assert res["tradeDate"] == "2026-12-23"
    assert res["preClose"] == 18.58
    assert len(res["bars"]) == 3
    assert res["bars"][0] == {
        "time": "09:30",
        "price": 18.6,
        "avgPrice": 18.6,
        "changePct": 0.11,
        "volume": 100.0,
        "amount": 186000.0,
    }
    assert res["bars"][1]["volume"] == 200.0
    assert res["bars"][2]["time"] == "15:00"

    # 二次调用命中 5s 缓存
    res2 = await svc.get_kline_facts("603706", period="intraday")
    assert res2["bars"] == res["bars"]
    assert calls["n"] == 1


@pytest.mark.asyncio
async def test_watchlist_batch_remove_and_batch_group_enforce_isolation_and_caps(monkeypatch):
    svc = WatchlistService()
    mock_db = AsyncMock()
    mock_db.batch_remove_user_watchlist = AsyncMock(return_value=2)
    mock_db.batch_update_user_watchlist_group = AsyncMock(return_value=2)
    mock_db.get_user_watchlist = AsyncMock(
        return_value=[{"code": f"6000{i:02d}", "groupName": "hold"} for i in range(19)]
        + [
            {"code": "000001", "groupName": "chance"},
            {"code": "000002", "groupName": "chance"},
        ]
    )
    monkeypatch.setattr(WatchlistService, "db", property(lambda self: mock_db))

    # 批量移出自动去重与过滤非法代码
    rem = await svc.batch_remove_watchlist(101, ["000001", "000001", "invalid", "000002"])
    assert rem["success"] is True
    assert rem["data"]["removed"] == 2
    mock_db.batch_remove_user_watchlist.assert_awaited_with(101, ["000001", "000002"])

    # 转入 hold：hold 已有 19 只（上限 20），同时转 2 只必须拦截
    over = await svc.batch_update_group(101, ["000001", "000002"], "hold")
    assert over["success"] is False
    assert over["status_code"] == 400
    assert "超过持仓上限" in over["message"]

    # 未归属当前用户的代码（越权）不得写入
    alien = await svc.batch_update_group(101, ["999999"], "hold")
    assert alien["success"] is False
    assert alien["status_code"] == 404

    # 合法范围内批量转池成功
    ok = await svc.batch_update_group(101, ["600001", "600002"], "chance")
    assert ok["success"] is True
    assert ok["data"]["updated"] == 2
    mock_db.batch_update_user_watchlist_group.assert_awaited_with(101, ["600001", "600002"], "chance")


def test_watchlist_batch_routes_require_auth():
    with TestClient(app) as client:
        r1 = client.post("/api/v1/watchlist/batch-remove", json={"codes": ["000001"]})
        r2 = client.put("/api/v1/watchlist/batch-group", json={"codes": ["000001"], "group_name": "chance"})
        assert r1.status_code == 401
        assert r2.status_code == 401


@pytest.mark.asyncio
async def test_ai_brief_snapshot_includes_five_tier_flow_and_materials(monkeypatch):
    from services.watchlist_service import watchlist_service

    svc = StockWorkbenchService()
    mock_quotes = AsyncMock(
        return_value={
            "603706": {
                "name": "东方环宇",
                "price": 18.53,
                "changePct": -0.27,
                "pe": 20.1,
                "pb": 2.4,
                "totalMvYi": 35.1,
                "turnoverRate": 1.5,
                "volumeRatio": 1.1,
                "fundFlow": {
                    "source": "eastmoney",
                    "mainNetInflow": 5036377.0,
                    "mainNetRatio": 2.46,
                    "superNet": -248241.0,
                    "bigNet": 5284618.0,
                    "midNet": 11345668.0,
                    "smallNet": -16382044.0,
                },
            }
        }
    )

    async def fake_materials(code, tab="events"):
        if tab == "events":
            return {"items": [{"title": "今日涨停：2连板", "meta": "2026-12-23", "sentiment": "pos"}]}
        if tab == "notice":
            return {"items": [{"title": "关于回购股份进展公告", "meta": "2026-12-22", "sentiment": "pos"}]}
        return {"items": [{"title": "券商：维持推荐评级", "meta": "2026-12-21", "sentiment": "pos"}]}

    monkeypatch.setattr(watchlist_service, "_fetch_tencent_batch_quotes", mock_quotes)
    monkeypatch.setattr(
        watchlist_service,
        "get_stock_diagnosis",
        AsyncMock(return_value={"code": "603706", "name": "东方环宇", "concepts": ["天然气"], "boardTag": "", "lhb": [], "anomaly": {}}),
    )
    monkeypatch.setattr(
        svc,
        "get_kline_facts",
        AsyncMock(return_value={"bars": [{"date": "2026-12-23", "open": 18.5, "high": 18.8, "low": 18.2, "close": 18.53, "volume": 1000}], "indicators": {"ma20": [18.0]}, "chips": {"profitRatio": 68.0}}),
    )
    monkeypatch.setattr(svc, "get_financial_summary", AsyncMock(return_value={"reportDate": "2026-09-30", "revenueYoy": "12%"}))
    monkeypatch.setattr(svc, "get_materials", fake_materials)

    snap, _ = await svc._build_8dim_snapshot_and_prompt({
        "code": "603706",
        "pool": "hold",
        "today_str": "2026-12-23",
        "user_id": 101,
    })
    assert mock_quotes.await_args.kwargs.get("include_fund_flow") is True
    assert snap["fund_flow"]["superNet"] == -248241.0
    assert snap["fund_flow"]["bigNet"] == 5284618.0
    assert snap["recent_events"][0]["title"] == "今日涨停：2连板"
    assert snap["recent_notices"][0]["title"] == "关于回购股份进展公告"
    assert snap["recent_reports"][0]["title"] == "券商：维持推荐评级"


@pytest.mark.asyncio
async def test_ai_brief_stream_validates_sanitizes_and_caches(monkeypatch):
    import json
    from services.stock_workbench_service import _diagnosis_cache
    from services.watchlist_service import watchlist_service

    cache_key = "wb_aibrief_603706_hold_2026-12-23"
    _diagnosis_cache.delete(cache_key)
    svc = StockWorkbenchService()
    monkeypatch.setattr(
        svc,
        "_build_brief_snapshot_and_prompt",
        AsyncMock(return_value=({"code": "603706"}, "sys")),
    )

    brief_json = json.dumps({
        "meta": {"code": "603706", "name": "东方环宇", "as_of": "2026-12-23", "engine": "KB-AI-Brief v1.0"},
        "logic_status": "主力净流入",
        "one_line_summary": "今日主力净流入503.6万，建议立即买入关注后续。",
        "theme_fit": "燃气板块温和活跃",
        "position_chips": "位于20日区间中上部，获利盘约68%",
        "flow_summary": "大单净流入528万，超大单小幅流出24.8万",
        "catalysts": ["关于回购股份进展公告（2026-12-22）"],
        "capital_risk": "近10日无异动与龙虎榜风险，注意避雷短线回调",
        "watch_points": ["证伪线：若后续放量跌破MA20则弱势转弱"],
    }, ensure_ascii=False)

    class _FakeStream:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            async def _gen():
                chunk_size = 60
                for i in range(0, len(brief_json), chunk_size):
                    yield {"choices": [{"delta": {"content": brief_json[i:i + chunk_size]}}]}
                yield {"usage": {"prompt_tokens": 120, "completion_tokens": 180, "total_tokens": 300}}
            return _gen()

        async def __aexit__(self, *args):
            return False

    monkeypatch.setattr(watchlist_service.llm, "stream_completion", lambda *args, **kwargs: _FakeStream())
    monkeypatch.setattr(watchlist_service.llm, "_async_record_usage", AsyncMock())

    ctx = {
        "success": True,
        "cached": None,
        "code": "603706",
        "pool": "hold",
        "today_str": "2026-12-23",
        "cache_key": "wb_aibrief_603706_hold_2026-12-23",
        "user_id": 101,
        "operator": "tester",
    }
    frames = []
    async for raw in svc.stream_ai_brief_events(ctx):
        frames.append(json.loads(raw.removeprefix("data:").strip()))

    progress_stages = [f["stage"] for f in frames if f.get("type") == "progress"]
    assert progress_stages
    assert all("D1" not in s and "D3" not in s and "八维" not in s for s in progress_stages)
    done = [f for f in frames if f.get("type") == "done"][-1]
    assert "买入" not in done["brief"]["one_line_summary"]
    assert "避雷" not in done["brief"]["capital_risk"]
    assert done["brief"]["flow_summary"] == "大单净流入528万，超大单小幅流出24.8万"
    assert done["fromCache"] is False

    # 二次命中缓存直接秒回 done
    cached_entry = _diagnosis_cache.get(cache_key)
    assert cached_entry is not None
    cached_frames = []
    async for raw in svc.stream_ai_brief_events({**ctx, "cached": cached_entry}):
        cached_frames.append(json.loads(raw.removeprefix("data:").strip()))
    assert len(cached_frames) == 1
    assert cached_frames[0]["fromCache"] is True
    assert cached_frames[0]["brief"]["flow_summary"] == done["brief"]["flow_summary"]
    _diagnosis_cache.delete(cache_key)

    with TestClient(app) as client:
        r = client.post("/api/v1/stock/603706/ai-brief/stream")
        assert r.status_code == 401
