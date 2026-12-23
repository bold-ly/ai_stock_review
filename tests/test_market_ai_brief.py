import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "stock_api") not in sys.path:
    sys.path.insert(0, str(ROOT / "stock_api"))
if str(ROOT / "stock_api" / "stock_ai_system") not in sys.path:
    sys.path.insert(0, str(ROOT / "stock_api" / "stock_ai_system"))

from core.cache_utils import dashboard_cache
from api.dependencies import get_current_user, get_effective_vip_level
from api.routes import market
from services.market_ai_brief_service import (
    MarketAiBriefService,
    _CACHE_KEY_LATEST,
    parse_and_validate_brief,
)


def test_parse_and_validate_brief_accepts_fenced_and_rejects_bad():
    fenced = """```json
    {
      "headline": "两市成交放量，个股涨多跌少，结构分化明显。",
      "temperature": "上涨家数多于下跌家数，连板高度保持在四板。",
      "mainline": "软件开发与影视院线涨幅居前，白酒小幅回落。",
      "risk": "1只标的已触发严重异动红线，19只处于临界区间。"
    }
    ```"""
    parsed = parse_and_validate_brief(fenced)
    assert parsed is not None
    assert "软件开发" in parsed["mainline"]

    assert parse_and_validate_brief("not json") is None
    assert parse_and_validate_brief('{"headline": "only one"}') is None
    assert parse_and_validate_brief(json.dumps({
        "headline": "x" * 120,
        "temperature": "ok",
        "mainline": "ok",
        "risk": "ok",
    })) is None

    full_payload = {
        "headline": "两市成交放量，个股涨多跌少，结构分化明显。",
        "temperature": "上涨家数多于下跌家数，连板高度保持在四板。",
        "mainline": "软件开发与影视院线涨幅居前，白酒小幅回落。",
        "risk": "1只标的已触发严重异动红线，19只处于临界区间。",
        "cards": {
            "distribution": "涨跌分布显示多数个股上涨，上涨宽度为正。",
            "sentiment": "短线情绪处于活跃区间，昨日涨停表现偏暖。",
            "limitBoard": "连板高度维持四板，梯队结构相对完整。",
            "limitBoardEffect": "打板成功率与次日溢价表现温和。",
            "hotSectors": "软件开发领涨，成交与资金关注度集中。",
            "coreLeader": "前排连板标的带动板块热度，关注分歧变化。",
        },
    }
    parsed_full = parse_and_validate_brief(json.dumps(full_payload, ensure_ascii=False), require_cards=True)
    assert parsed_full is not None
    assert parsed_full["cards"]["coreLeader"].startswith("前排连板")

    # 缺少 cards 字段时在 require_cards=True 模式下拒绝
    missing_cards = {k: v for k, v in full_payload.items() if k != "cards"}
    assert parse_and_validate_brief(json.dumps(missing_cards, ensure_ascii=False), require_cards=True) is None

    # 含违规投顾词时拒绝
    bad_compliance = json.loads(json.dumps(full_payload, ensure_ascii=False))
    bad_compliance["cards"]["distribution"] = "市场强势，建议积极买入。"
    assert parse_and_validate_brief(json.dumps(bad_compliance, ensure_ascii=False), require_cards=True) is None


def test_generate_brief_invalid_llm_output_does_not_overwrite_db():
    dashboard_cache.delete(_CACHE_KEY_LATEST)
    svc = MarketAiBriefService()
    svc._get_by_date_window = AsyncMock(return_value=None)
    svc._save_brief = AsyncMock(return_value=True)
    svc.collect_public_snapshot = AsyncMock(
        return_value={
            "todayDate": "2026-12-22",
            "sessionWindow": "pre",
            "sessionLabel": "盘前",
            "sourceSnapshotDate": "2026-12-21",
            "market": {"limitUp": 86},
            "industries": None,
            "anomaly": None,
        }
    )

    mock_llm = MagicMock()
    mock_llm.api_key = "test-key"
    mock_llm.model = "test-model"
    mock_llm.chat_completion = AsyncMock(return_value="invalid output without json")

    with patch("services.market_ai_brief_service.ai_llm_service", mock_llm):
        res = asyncio.run(svc.generate_brief(session_window="pre", force=True, operator="scheduler"))

    assert res["success"] is False
    svc._save_brief.assert_not_awaited()


def test_get_latest_brief_never_calls_llm_and_marks_stale():
    dashboard_cache.delete(_CACHE_KEY_LATEST)
    svc = MarketAiBriefService()

    fake_cursor = AsyncMock()
    fake_cursor.execute = AsyncMock()
    fake_cursor.fetchone = AsyncMock(
        return_value={
            "trade_date": "2026-12-21",
            "session_window": "post",
            "summary_json": json.dumps(
                {
                    "headline": "上一交易日普涨收官。",
                    "temperature": "量能温和。",
                    "mainline": "软件开发领涨。",
                    "risk": "注意异动监控。",
                },
                ensure_ascii=False,
            ),
            "source_snapshot_date": "2026-12-21",
            "model_name": "test-model",
            "generated_at": "2026-12-21 15:20:05",
        }
    )

    class _Ctx:
        def __init__(self, obj):
            self._obj = obj

        async def __aenter__(self):
            return self._obj

        async def __aexit__(self, *args):
            return False

    fake_conn = MagicMock()
    fake_conn.cursor = MagicMock(return_value=_Ctx(fake_cursor))
    fake_db = MagicMock()
    fake_db.pool = MagicMock()
    fake_db.pool.acquire = MagicMock(return_value=_Ctx(fake_conn))

    mock_llm = MagicMock()
    mock_llm.chat_completion = AsyncMock()

    with patch("services.market_ai_brief_service.get_async_db", return_value=fake_db), \
         patch("services.market_ai_brief_service.ai_llm_service", mock_llm):
        res = asyncio.run(svc.get_latest_brief())

    assert res["hasData"] is True
    assert res["sessionLabel"] == "盘后"
    assert res["isStale"] is True
    fake_cursor.execute.assert_awaited_once()
    assert fake_cursor.execute.await_args.args[0].lstrip().startswith("SELECT ")
    fake_conn.commit.assert_not_called()
    mock_llm.chat_completion.assert_not_awaited()


def test_manual_brief_reserves_all_windows_and_coalesces_same_window():
    svc = MarketAiBriefService()
    svc._save_brief = AsyncMock()
    model = MagicMock(api_key="test-key")
    model.chat_completion = AsyncMock(return_value="invalid JSON")

    async def verify():
        collecting = asyncio.Event()
        release = asyncio.Event()

        async def collect(window):
            assert window == "pre"
            collecting.set()
            await release.wait()
            return {"market": {"limitUp": 5}}

        svc.collect_public_snapshot = AsyncMock(side_effect=collect)
        # 管理员用户名与调度来源同名时，路由仍明确标识手动操作。
        first = asyncio.create_task(svc.generate_brief("pre", True, "scheduler", manual=True))
        await asyncio.wait_for(collecting.wait(), timeout=2)
        same = asyncio.create_task(svc.generate_brief("pre", True, "admin"))
        try:
            other = await asyncio.wait_for(svc.generate_brief("midday", True, "admin"), timeout=2)
            assert other["success"] is False
            assert other["cooldownRemaining"] > 0
            model.chat_completion.assert_not_awaited()
        finally:
            release.set()
            first_result, same_result = await asyncio.gather(first, same)

        assert first_result == same_result
        assert first_result["success"] is False
        model.chat_completion.assert_awaited_once()
        svc._save_brief.assert_not_awaited()
        assert (await svc.generate_brief("post", True, "admin"))["cooldownRemaining"] >= 299

    with patch("services.market_ai_brief_service.ai_llm_service", model):
        asyncio.run(verify())


def test_public_snapshot_excludes_vip_hot_tomorrow():
    svc = MarketAiBriefService()
    fake_db = MagicMock()
    fake_db.get_market_analysis_cache = AsyncMock(return_value=[{"date": "2026-12-21", "limitUp": 86, "marketAmount": 13597}])
    fake_db.get_industry_panorama_cache = AsyncMock(return_value={"updatedAt": "2026-12-21 15:20:00", "aSectors": [{"name": "软件开发", "pct": 6.93, "flow": 65.9}]})
    fake_db.get_anomaly_cache = AsyncMock(return_value=None)
    fake_db.get_latest_anomaly_cache = AsyncMock(return_value={"cards": [], "total": 14, "updateTime": "2026-12-21 21:00:00"})
    fake_db.get_core_leader = AsyncMock(
        return_value={
            "total_limit_up": 86,
            "update_time": "2026-12-21 15:00:00",
            "leaders": [{"name": "测试龙头", "board_count": 4, "leader_type": "总龙头", "theme": "软件开发", "is_yizi": False}],
        }
    )
    fake_db.get_hot_tomorrow_news_grouped = AsyncMock()

    with patch("services.market_ai_brief_service.get_async_db", return_value=fake_db):
        snap = asyncio.run(svc.collect_public_snapshot("pre"))

    assert snap["market"]["limitUp"] == 86
    assert snap["industries"]["topGainers"][0]["name"] == "软件开发"
    assert snap["coreLeader"]["topLeaders"][0]["name"] == "测试龙头"
    fake_db.get_hot_tomorrow_news_grouped.assert_not_awaited()


def test_dashboard_read_routes_hide_internal_exception_details(caplog):
    app = FastAPI()
    app.state.limiter = market.limiter
    app.include_router(market.router)
    app.dependency_overrides[get_current_user] = lambda: {"role": "user"}
    app.dependency_overrides[get_effective_vip_level] = lambda: 0
    sentinel = "QA_INTERNAL_ERROR_MARKER"

    with (
        TestClient(app) as client,
        patch.object(market.market_ai_brief_service, "get_latest_brief", side_effect=RuntimeError(sentinel)),
        patch.object(market.focus_guide_service, "get_focus_guide", side_effect=RuntimeError(sentinel)),
    ):
        for path in ("/ai-brief", "/focus-guide"):
            response = client.get(path)
            assert response.status_code == 200
            assert response.json()["errorCode"] == "INTERNAL_ERROR"
            assert sentinel not in response.text

    assert sentinel not in caplog.text


def test_generate_ai_brief_route_removed():
    app = FastAPI()
    app.state.limiter = market.limiter
    app.include_router(market.router)
    with TestClient(app) as client:
        response = client.post("/ai-brief/generate")
    assert response.status_code == 404
