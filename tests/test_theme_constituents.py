"""题材成分股服务、路由与数据访问层自动化测试。"""
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from pathlib import Path
import sys
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
STOCK_API = ROOT / "stock_api"
for p in (str(STOCK_API), str(STOCK_API / "stock_ai_system")):
    if p not in sys.path:
        sys.path.insert(0, p)

from api import dependencies  # noqa: E402
from api.dependencies import get_current_user  # noqa: E402
from api.routes import theme_constituents as tc_route  # noqa: E402
from core.limiter import limiter  # noqa: E402
from core.security import create_access_token  # noqa: E402
from main import app as main_app  # noqa: E402
from services import theme_constituents_service as tcs_mod  # noqa: E402
from services.dark_pool_service import RateLimitError  # noqa: E402
from services.theme_constituents_service import (  # noqa: E402
    FETCH_CONCURRENCY,
    ThemeConstituentsService,
    ThemeConstituentsUnavailableError,
    UNKNOWN_INDUSTRY_LABEL,
)
from stock_ai_system.eastmoney_api import fetch_board_constituent_stocks_once  # noqa: E402
from core import scheduler as market_scheduler  # noqa: E402


def _sample_upstream(items=None, total=None):
    if items is None:
        items = [
            {
                "code": "000001",
                "name": "平安银行",
                "latestPrice": 12.34,
                "changePct": 10.02,
                "turnoverRate": 3.5,
                "circulatingMarketCap": 230_000_000_000,
                "totalMarketCap": 240_000_000_000,
                "industry": "银行",
                "region": "广东",
            },
            {
                "code": "002048",
                "name": "宁波华翔",
                "latestPrice": 0.0,
                "changePct": 0.0,
                "turnoverRate": None,
                "circulatingMarketCap": None,
                "totalMarketCap": 12_500_000_000,
                "industry": "-",
                "region": "浙江",
            },
            {
                "code": "300001",
                "name": "特锐德",
                "latestPrice": 20.5,
                "changePct": -2.15,
                "turnoverRate": 1.2,
                "circulatingMarketCap": 15_000_000_000,
                "totalMarketCap": 18_000_000_000,
                "industry": "银行",
                "region": "山东",
            },
        ]
    return {
        "items": items,
        "total": len(items) if total is None else total,
        "boardName": "示例概念",
    }


@pytest.fixture(autouse=True)
def _freeze_market_clock(monkeypatch):
    monkeypatch.setattr(tcs_mod, "shanghai_now", lambda: datetime(2026, 12, 30, 12))


@asynccontextmanager
async def _collection_lock():
    yield True


def _make_fake_db(limit_up_rows=None, kline_batch=None):
    db = MagicMock()
    db.get_limit_up_stocks = AsyncMock(return_value=limit_up_rows if limit_up_rows is not None else [])
    db.get_stock_kline_daily_batch = AsyncMock(return_value=kline_batch if kline_batch is not None else {})
    db.get_theme_constituent_snapshot = AsyncMock(return_value=None)
    db.get_theme_constituent_members = AsyncMock(return_value={})
    db.save_theme_constituent_snapshot = AsyncMock()
    db.theme_constituent_collection_lock.side_effect = _collection_lock
    return db


def _auth_header(session_id="tc-session-1", expires_delta=None):
    token = create_access_token(
        {"sub": "tc-user", "session_id": session_id},
        expires_delta=expires_delta,
    )
    return {"Authorization": f"Bearer {token}"}


# ── 1. 参数校验与边界 ──────────────────────────────────────────


def test_validation_helpers():
    assert ThemeConstituentsService.validate_board_code("bk1042") == "BK1042"
    assert ThemeConstituentsService.validate_board_code("BK12345678") == "BK12345678"
    for bad in ("", "   ", "000001", "BK12", "BK123456789", "BK1042;DROP", "SH000001"):
        with pytest.raises(ValueError):
            ThemeConstituentsService.validate_board_code(bad)

    assert ThemeConstituentsService.validate_trade_date(None) is None
    assert ThemeConstituentsService.validate_trade_date("   ") is None
    assert ThemeConstituentsService.validate_trade_date("2026-12-30") == "2026-12-30"
    for bad_date in ("2026/12/30", "2026-13-40", "not-a-date"):
        with pytest.raises(ValueError):
            ThemeConstituentsService.validate_trade_date(bad_date)

    assert ThemeConstituentsService.normalize_stock_codes(["000001", "000001", "920113", "002048"]) == [
        "000001",
        "920113",
        "002048",
    ]
    assert ThemeConstituentsService.normalize_stock_codes([]) == []
    assert len(ThemeConstituentsService.normalize_stock_codes([f"{i:06d}" for i in range(100)])) == 100
    for bad_codes in (["600519", "abc"], ["12345"], ["sh600519"], [f"{i:06d}" for i in range(101)]):
        with pytest.raises(ValueError):
            ThemeConstituentsService.normalize_stock_codes(bad_codes)


# ── 2. 数据映射、None vs 0、涨停标记与行业分组 ─────────────────


@pytest.mark.asyncio
async def test_constituents_preserves_none_zero_and_unknown_industry_last():
    svc = ThemeConstituentsService()
    fake_db = _make_fake_db(limit_up_rows=[{"code": "000001"}])

    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        new=AsyncMock(return_value=_sample_upstream()),
    ):
        data = await svc.refresh_constituents("BK1042", trade_date="2026-12-30")

    assert data["boardCode"] == "BK1042"
    assert data["source"] == "东方财富"
    assert data["fromCache"] is False
    assert data["degraded"] is False
    assert data["partial"] is False
    assert data["limitUpAvailable"] is True
    assert data["limitUpCount"] == 1

    by_code = {s["stockCode"]: s for s in data["stocks"]}
    assert by_code["000001"]["isLimitUp"] is True
    assert by_code["000001"]["floatMarketCap"] == 2300.0
    assert by_code["002048"]["isLimitUp"] is False
    assert by_code["002048"]["latestPrice"] == 0.0
    assert by_code["002048"]["changePct"] == 0.0
    assert by_code["002048"]["turnoverRate"] is None
    assert by_code["002048"]["floatMarketCap"] is None
    assert by_code["002048"]["totalMarketCap"] == 125.0
    assert by_code["002048"]["industry"] == UNKNOWN_INDUSTRY_LABEL

    assert [g["groupName"] for g in data["stockGroups"]] == ["银行", UNKNOWN_INDUSTRY_LABEL]
    assert data["stockGroups"][0]["limitUpCount"] == 1
    assert data["stockGroups"][0]["upCount"] == 1
    assert data["stockGroups"][0]["downCount"] == 1
    assert data["stockGroups"][0]["avgChangePct"] == pytest.approx(3.94, abs=1e-2)


@pytest.mark.asyncio
async def test_industry_groups_tie_break_and_all_missing_pct():
    svc = ThemeConstituentsService()
    fake_db = _make_fake_db(limit_up_rows=[])
    items = [
        {"code": "000001", "name": "A", "latestPrice": None, "changePct": None, "turnoverRate": None,
         "circulatingMarketCap": None, "totalMarketCap": None, "industry": "证券", "region": ""},
        {"code": "000002", "name": "B", "latestPrice": None, "changePct": None, "turnoverRate": None,
         "circulatingMarketCap": None, "totalMarketCap": None, "industry": "保险", "region": ""},
        {"code": "000003", "name": "C", "latestPrice": None, "changePct": None, "turnoverRate": None,
         "circulatingMarketCap": None, "totalMarketCap": None, "industry": "", "region": ""},
    ]
    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        new=AsyncMock(return_value=_sample_upstream(items=items)),
    ):
        data = await svc.refresh_constituents("BK1042", trade_date="2026-12-30")

    names = [g["groupName"] for g in data["stockGroups"]]
    assert names[-1] == UNKNOWN_INDUSTRY_LABEL
    assert sorted(names[:2]) == names[:2]  # 同数量按名称字典序稳定排序
    assert all(g["avgChangePct"] is None for g in data["stockGroups"])
    assert all(g["upCount"] == 0 and g["downCount"] == 0 for g in data["stockGroups"])


@pytest.mark.asyncio
async def test_constituents_limit_up_empty_does_not_guess():
    svc = ThemeConstituentsService()
    fake_db = _make_fake_db(limit_up_rows=[])

    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        new=AsyncMock(return_value=_sample_upstream()),
    ):
        data = await svc.refresh_constituents("BK1042", trade_date="2026-12-30")

    assert data["limitUpAvailable"] is False
    assert data["limitUpCount"] is None
    assert all(s["isLimitUp"] is None for s in data["stocks"])
    assert all(g["limitUpCount"] is None for g in data["stockGroups"])


@pytest.mark.asyncio
async def test_limit_up_cache_hits_on_success_and_does_not_cache_db_error():
    svc = ThemeConstituentsService()
    fake_db = _make_fake_db()
    fake_db.get_limit_up_stocks = AsyncMock(side_effect=[RuntimeError("db blip"), [{"code": "000001"}]])

    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        new=AsyncMock(return_value=_sample_upstream()),
    ):
        first = await svc.refresh_constituents("BK1042", trade_date="2026-12-30")
        assert first["limitUpAvailable"] is False

        # 异常未被错误缓存，第二次重新查询 DB 并拿到真实涨停池
        second = await svc.refresh_constituents("BK1042", trade_date="2026-12-30")
        assert second["limitUpAvailable"] is True
        assert second["limitUpCount"] == 1

        # 第三次命中 limit_up 内存缓存，不再额外查 DB
        third = await svc.refresh_constituents("BK1042", trade_date="2026-12-30")
        assert third["limitUpCount"] == 1

    assert fake_db.get_limit_up_stocks.await_count == 2


# ── 3. 并发控制、Singleflight、超时与熔断降级 ─────────────────


@pytest.mark.asyncio
async def test_singleflight_and_waiter_cancellation():
    svc = ThemeConstituentsService()
    fake_db = _make_fake_db(limit_up_rows=[])
    call_count = 0

    async def slow_fetch(board_code, **kwargs):
        nonlocal call_count
        call_count += 1
        await asyncio.sleep(0.05)
        return _sample_upstream()

    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        side_effect=slow_fetch,
    ):
        t1 = asyncio.create_task(svc.refresh_constituents("BK1042", trade_date="2026-12-30"))
        await asyncio.sleep(0.01)
        t2 = asyncio.create_task(svc.refresh_constituents("BK1042", trade_date="2026-12-30"))
        t3 = asyncio.create_task(svc.refresh_constituents("BK1042", trade_date="2026-12-30"))
        t1.cancel()
        with pytest.raises(asyncio.CancelledError):
            await t1
        r2, r3 = await asyncio.gather(t2, t3)

    assert call_count == 1
    assert r2["total"] == 3
    assert r3["total"] == 3

    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        new=AsyncMock(side_effect=AssertionError("should hit fresh cache")),
    ):
        cached = await svc.refresh_constituents("BK1042", trade_date="2026-12-30")
    assert cached["fromCache"] is True
    assert cached["degraded"] is False


@pytest.mark.asyncio
async def test_singleflight_failure_shares_one_guard_failure():
    svc = ThemeConstituentsService()
    fake_db = _make_fake_db(limit_up_rows=[])
    call_count = 0

    async def failing_fetch(board_code, **kwargs):
        nonlocal call_count
        call_count += 1
        await asyncio.sleep(0.03)
        raise RuntimeError("upstream error")

    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        side_effect=failing_fetch,
    ):
        results = await asyncio.gather(
            svc.refresh_constituents("BK1042", trade_date="2026-12-30"),
            svc.refresh_constituents("BK1042", trade_date="2026-12-30"),
            return_exceptions=True,
        )

    assert call_count == 1
    assert all(isinstance(r, ThemeConstituentsUnavailableError) for r in results)
    # 共享同一轮失败，只能计 1 次失败，尚未到达 2 次熔断阈值
    assert svc._guard.consecutive_failures == 1
    assert svc._guard.is_cooling_down() is False


@pytest.mark.asyncio
async def test_semaphore_caps_concurrent_upstream_calls():
    svc = ThemeConstituentsService()
    fake_db = _make_fake_db(limit_up_rows=[])
    in_flight = 0
    max_in_flight = 0

    async def tracked_fetch(board_code, **kwargs):
        nonlocal in_flight, max_in_flight
        sem = kwargs.get("sem")
        if sem is not None:
            async with sem:
                in_flight += 1
                max_in_flight = max(max_in_flight, in_flight)
                await asyncio.sleep(0.04)
                in_flight -= 1
                return _sample_upstream()
        in_flight += 1
        max_in_flight = max(max_in_flight, in_flight)
        await asyncio.sleep(0.04)
        in_flight -= 1
        return _sample_upstream()

    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        side_effect=tracked_fetch,
    ):
        await asyncio.gather(*(svc.refresh_constituents(f"BK10{i:02d}", trade_date="2026-12-30") for i in range(8)))

    assert 1 <= max_in_flight <= FETCH_CONCURRENCY


@pytest.mark.asyncio
async def test_hard_timeout_triggers_unavailable_and_stale_fallback(monkeypatch):
    svc = ThemeConstituentsService()
    fake_db = _make_fake_db(limit_up_rows=[])
    monkeypatch.setattr(tcs_mod, "FETCH_TOTAL_TIMEOUT", 0.03)

    async def hang_fetch(board_code, **kwargs):
        await asyncio.sleep(0.3)
        return _sample_upstream()

    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        side_effect=hang_fetch,
    ):
        with pytest.raises(ThemeConstituentsUnavailableError):
            await svc.refresh_constituents("BK1042", trade_date="2026-12-30")
    assert svc._guard.consecutive_failures == 1

    # 已有 stale 时超时回退 stale 并标 degraded=True
    svc._put_stale("BK1042", {
        "boardCode": "BK1042", "boardName": "", "source": "东方财富",
        "cachedAt": "2026-12-30 09:50:00", "expectedTotal": 3, "total": 3,
        "partial": False, "stocks": [],
    })
    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        side_effect=hang_fetch,
    ):
        degraded = await svc.refresh_constituents("BK1042", trade_date="2026-12-30")
    assert degraded["degraded"] is True
    assert degraded["collectorStatus"]["state"] == "cooldown"  # 第 2 次连续超时触发冷却


@pytest.mark.asyncio
async def test_partial_and_empty_responses_handling():
    svc = ThemeConstituentsService()
    fake_db = _make_fake_db(limit_up_rows=[])
    mock_fetch = AsyncMock(return_value=_sample_upstream(total=520))

    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        new=mock_fetch,
    ):
        with pytest.raises(ThemeConstituentsUnavailableError):
            await svc.refresh_constituents("BK9999", trade_date="2026-12-30")
        assert svc._get_stale("BK9999") is None
        assert svc._fresh_cache.get("BK9999") is None
        fake_db.save_theme_constituent_snapshot.assert_not_awaited()

    assert mock_fetch.await_count == 1
    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        new=AsyncMock(return_value=_sample_upstream()),
    ):
        complete = await svc.refresh_constituents("BK9999", trade_date="2026-12-30")
    svc._fresh_cache.delete("BK9999")

    # 空响应计入失败且不覆盖已有 stale
    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        new=AsyncMock(return_value={"items": [], "total": 0, "boardName": ""}),
    ):
        fallback = await svc.refresh_constituents("BK9999", trade_date="2026-12-30")
    assert fallback["degraded"] is True
    assert fallback["total"] == complete["total"] == 3
    assert fake_db.save_theme_constituent_snapshot.await_count == 1


@pytest.mark.asyncio
async def test_rate_limit_cooldown_ladder_and_stale_expiry_eviction(monkeypatch):
    svc = ThemeConstituentsService()
    fake_db = _make_fake_db(limit_up_rows=[])

    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        new=AsyncMock(return_value=_sample_upstream()),
    ):
        await svc.refresh_constituents("BK1042", trade_date="2026-12-30")

    # 3 次限流冷却阶梯递增（第 1/2/3 次分别 cooldown_level -> 1/2/2，持续期增加）
    svc._fresh_cache.clear()
    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        new=AsyncMock(side_effect=RateLimitError("HTTP 429")),
    ):
        d1 = await svc.refresh_constituents("BK1042", trade_date="2026-12-30")
        assert d1["degraded"] is True
        assert svc._guard.cooldown_level == 1

        # 冷却期内不请求上游
        with patch(
            "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
            new=AsyncMock(side_effect=AssertionError("must skip upstream in cooldown")),
        ):
            again = await svc.refresh_constituents("BK1042", trade_date="2026-12-30")
            assert again["degraded"] is True
            with pytest.raises(ThemeConstituentsUnavailableError):
                await svc.refresh_constituents("BK8888", trade_date="2026-12-30")

    # 模拟 stale 过期（超过 STALE_MAX_AGE_SECONDS）-> 必须丢弃并抛 503 语义异常
    monkeypatch.setattr(tcs_mod, "STALE_MAX_AGE_SECONDS", -1)
    assert svc._get_stale("BK1042") is None
    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db):
        with pytest.raises(ThemeConstituentsUnavailableError):
            await svc.refresh_constituents("BK1042", trade_date="2026-12-30")

    # 验证 stale LRU 上限淘汰
    monkeypatch.setattr(tcs_mod, "STALE_MAX_AGE_SECONDS", 3600)
    monkeypatch.setattr(tcs_mod, "CACHE_MAX_ENTRIES", 2)
    svc._put_stale("BK0001", {"boardCode": "BK0001"})
    svc._put_stale("BK0002", {"boardCode": "BK0002"})
    assert svc._get_stale("BK0001") is not None  # 刷新最近使用
    svc._put_stale("BK0003", {"boardCode": "BK0003"})
    assert svc._get_stale("BK0002") is None
    assert svc._get_stale("BK0001") is not None


@pytest.mark.asyncio
async def test_two_consecutive_failures_trigger_cooldown_and_recovery_clears():
    svc = ThemeConstituentsService()
    fake_db = _make_fake_db(limit_up_rows=[])

    mock_fail = AsyncMock(side_effect=asyncio.TimeoutError("boom"))
    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        new=mock_fail,
    ):
        with pytest.raises(ThemeConstituentsUnavailableError):
            await svc.refresh_constituents("BK1001", trade_date="2026-12-30")
        assert svc._guard.is_cooling_down() is False

        with pytest.raises(ThemeConstituentsUnavailableError):
            await svc.refresh_constituents("BK1001", trade_date="2026-12-30")
        assert svc._guard.is_cooling_down() is True

    svc._guard.cooldown_until = None
    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        new=AsyncMock(return_value=_sample_upstream()),
    ):
        recovered = await svc.refresh_constituents("BK1001", trade_date="2026-12-30")
    assert recovered["degraded"] is False
    assert recovered["collectorStatus"]["state"] == "normal"


# ── 4. 东财单次 HTTP 封装 MockTransport 测试 ──────────────────


@pytest.mark.asyncio
async def test_fetch_once_mock_transport_parsing_and_errors():
    def ok_handler(request):
        assert request.url.params["fs"] == "b:BK1042+f:!50"
        return httpx.Response(200, json={
            "rc": 0,
            "data": {
                "total": 2,
                "diff": [
                    {
                        "f12": "000001", "f14": "平安银行",
                        "f2": 12.34, "f3": 0.0, "f8": "-",
                        "f21": 230_000_000_000, "f20": "", "f100": "银行", "f102": "广东",
                    },
                    {"f12": "920113", "f14": "北交示例", "f2": 18.0, "f3": 5.2, "f8": 3.1, "f21": 5e8, "f20": 8e8, "f100": "-", "f102": ""},
                    {"f12": "BAD", "f14": "应过滤"},
                ],
            },
        })

    async with httpx.AsyncClient(transport=httpx.MockTransport(ok_handler)) as client:
        with patch("stock_ai_system.eastmoney_api._get_shared_client", new=AsyncMock(return_value=client)):
            out = await fetch_board_constituent_stocks_once("BK1042")

    assert out["total"] == 2
    assert len(out["items"]) == 2
    assert out["items"][0]["code"] == "000001"
    assert out["items"][0]["changePct"] == 0.0
    assert out["items"][0]["turnoverRate"] is None
    assert out["items"][0]["totalMarketCap"] is None
    assert out["items"][1]["code"] == "920113"

    # bool total 不应误当成 int；rc != 0 应抛异常；500 应抛 HTTPStatusError；429/403 抛 RateLimitError
    async with httpx.AsyncClient(transport=httpx.MockTransport(
        lambda req: httpx.Response(200, json={"rc": 0, "data": {"total": True, "diff": []}})
    )) as client:
        with patch("stock_ai_system.eastmoney_api._get_shared_client", new=AsyncMock(return_value=client)):
            out_bool = await fetch_board_constituent_stocks_once("BK1042")
    assert out_bool["total"] is None

    async with httpx.AsyncClient(transport=httpx.MockTransport(
        lambda req: httpx.Response(200, json={"rc": -1})
    )) as client:
        with patch("stock_ai_system.eastmoney_api._get_shared_client", new=AsyncMock(return_value=client)):
            with pytest.raises(RuntimeError):
                await fetch_board_constituent_stocks_once("BK1042")

    async with httpx.AsyncClient(transport=httpx.MockTransport(lambda req: httpx.Response(500))) as client:
        with patch("stock_ai_system.eastmoney_api._get_shared_client", new=AsyncMock(return_value=client)):
            with pytest.raises(httpx.HTTPStatusError):
                await fetch_board_constituent_stocks_once("BK1042")

    for status in (429, 403):
        calls = 0

        def limit_handler(req, code=status):
            nonlocal calls
            calls += 1
            return httpx.Response(code)

        async with httpx.AsyncClient(transport=httpx.MockTransport(limit_handler)) as client:
            with patch("stock_ai_system.eastmoney_api._get_shared_client", new=AsyncMock(return_value=client)):
                with pytest.raises(RateLimitError):
                    await fetch_board_constituent_stocks_once("BK1042")
        assert calls == 1


@pytest.mark.asyncio
async def test_fetch_once_paginates_up_to_max_pages_deduplicates_and_shares_semaphore():
    # 1. 350 只板块（4 页）-> 全量拉齐且去重，capped=False
    seen_pages = []
    in_flight = 0
    max_in_flight = 0
    sem = asyncio.Semaphore(2)

    def make_page_items(pn, count=100, start_offset=None):
        base = (pn - 1) * 100 if start_offset is None else start_offset
        return [
            {
                "f12": f"{base + i + 1:06d}", "f14": f"股{base + i + 1}",
                "f2": 10.0, "f3": 1.0, "f8": 2.0, "f21": 1e9, "f20": 2e9, "f100": "软件开发", "f102": "",
            }
            for i in range(count)
        ]

    def handler_350(request):
        pn = int(request.url.params["pn"])
        seen_pages.append(pn)
        if pn == 1:
            return httpx.Response(200, json={"rc": 0, "data": {"total": 350, "diff": make_page_items(1, 100)}})
        if pn == 2:
            # 模拟第 2 页末尾有 1 条与第 1 页重复的边界票，同时总数仍覆盖
            dup_items = make_page_items(2, 99) + [make_page_items(1, 1)[0]]
            return httpx.Response(200, json={"rc": 0, "data": {"total": 350, "diff": dup_items}})
        if pn == 3:
            return httpx.Response(200, json={"rc": 0, "data": {"total": 350, "diff": make_page_items(3, 100)}})
        return httpx.Response(200, json={"rc": 0, "data": {"total": 350, "diff": make_page_items(4, 50)}})

    class _TrackingClient:
        def __init__(self, fn):
            self._fn = fn

        async def get(self, url, params=None, timeout=None):
            nonlocal in_flight, max_in_flight
            in_flight += 1
            max_in_flight = max(max_in_flight, in_flight)
            await asyncio.sleep(0.02)
            in_flight -= 1
            req = httpx.Request("GET", url, params=params)
            resp = self._fn(req)
            resp.request = req
            return resp

    with patch("stock_ai_system.eastmoney_api._get_shared_client", new=AsyncMock(return_value=_TrackingClient(handler_350))):
        out = await fetch_board_constituent_stocks_once("BK1184", max_pages=8, sem=sem)

    assert sorted(seen_pages) == [1, 2, 3, 4]
    assert out["total"] == 350
    assert out["capped"] is False
    assert out["pagesFetched"] == 4
    assert len(out["items"]) == 349  # 去重后
    assert 1 <= max_in_flight <= 2


@pytest.mark.asyncio
async def test_fetch_once_caps_mega_board_and_short_caches():
    seen_pages = []

    def handler_mega(request):
        pn = int(request.url.params["pn"])
        seen_pages.append(pn)
        items = [
            {"f12": f"{(pn - 1) * 100 + i + 1:06d}", "f14": "超大", "f2": 10, "f3": 1, "f8": 1, "f21": 1e9, "f20": 1e9, "f100": "银行", "f102": ""}
            for i in range(100)
        ]
        return httpx.Response(200, json={"rc": 0, "data": {"total": 1250, "diff": items}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler_mega)) as client:
        with patch("stock_ai_system.eastmoney_api._get_shared_client", new=AsyncMock(return_value=client)):
            out = await fetch_board_constituent_stocks_once("BK0683", max_pages=8)

    assert sorted(seen_pages) == [1, 2, 3, 4, 5, 6, 7, 8]
    assert out["total"] == 1250
    assert out["capped"] is True
    assert len(out["items"]) == 800

    # 服务层应对达到 max_pages 上限的截断结果标 partial=True 且允许 120s 短缓存（第 2 次命中缓存）
    svc = ThemeConstituentsService()
    fake_db = _make_fake_db(limit_up_rows=[])
    mock_fetch = AsyncMock(return_value=out)
    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        new=mock_fetch,
    ):
        first = await svc.refresh_constituents("BK0683", trade_date="2026-12-30")
        second = await svc.refresh_constituents("BK0683", trade_date="2026-12-30")

    assert first["partial"] is True
    assert first["expectedTotal"] == 1250
    assert first["total"] == 800
    assert second["fromCache"] is True
    assert mock_fetch.await_count == 1


@pytest.mark.asyncio
async def test_fetch_once_cancels_siblings_and_prioritizes_rate_limit():
    cancelled_pages = []
    started_slow = asyncio.Event()

    class _MixedFailClient:
        async def get(self, url, params=None, timeout=None):
            pn = int(params["pn"])
            req = httpx.Request("GET", url, params=params)
            if pn == 1:
                items = [{"f12": f"{i + 1:06d}", "f14": "A", "f2": 10, "f3": 1, "f8": 1, "f21": 1e9, "f20": 1e9, "f100": "银行", "f102": ""} for i in range(100)]
                return httpx.Response(200, json={"rc": 0, "data": {"total": 400, "diff": items}}, request=req)
            if pn == 2:
                await asyncio.sleep(0)
                return httpx.Response(500, request=req)
            if pn == 3:
                await asyncio.sleep(0)
                return httpx.Response(429, request=req)
            started_slow.set()
            try:
                await asyncio.sleep(5)
            except asyncio.CancelledError:
                cancelled_pages.append(pn)
                raise

    with patch("stock_ai_system.eastmoney_api._get_shared_client", new=AsyncMock(return_value=_MixedFailClient())):
        with pytest.raises(RateLimitError):
            await fetch_board_constituent_stocks_once("BK1184", max_pages=8)

    assert 4 in cancelled_pages or not started_slow.is_set()


@pytest.mark.asyncio
async def test_mid_pagination_failure_rejects_whole_round_and_falls_back(monkeypatch):
    svc = ThemeConstituentsService()
    fake_db = _make_fake_db(limit_up_rows=[])

    # 先写入一条有效的 100 只 stale 快照
    svc._put_stale("BK1184", {
        "boardCode": "BK1184", "boardName": "人形机器人", "source": "东方财富",
        "cachedAt": "2026-12-30 11:00:00", "expectedTotal": 350, "total": 100,
        "partial": True, "stocks": [],
    })

    # 模拟多页拉取中途 429 失败 -> 整批拒绝，立即冷却并回退 stale
    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db), patch(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once",
        new=AsyncMock(side_effect=RateLimitError("HTTP 429 on page 3")),
    ):
        degraded = await svc.refresh_constituents("BK1184", trade_date="2026-12-30")

    assert degraded["degraded"] is True
    assert degraded["collectorStatus"]["state"] == "cooldown"
    assert degraded["cachedAt"] == "2026-12-30 11:00:00"



@pytest.mark.asyncio
async def test_incomplete_uncapped_snapshot_cannot_replace_last_complete_snapshot(monkeypatch):
    svc = ThemeConstituentsService()
    monkeypatch.setattr(tcs_mod, "get_async_db", lambda: _make_fake_db())
    upstream = AsyncMock(side_effect=[
        _sample_upstream(),
        _sample_upstream(items=[_sample_upstream()["items"][0]], total=3),
        RuntimeError("connection lost"),
    ])
    monkeypatch.setattr(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once", upstream
    )

    complete = await svc.refresh_constituents("BK1042", trade_date="2026-12-30")
    assert complete["total"] == 3 and complete["partial"] is False
    svc._fresh_cache.delete("BK1042")
    await svc.refresh_constituents("BK1042", trade_date="2026-12-30")
    fallback = await svc.refresh_constituents("BK1042", trade_date="2026-12-30")

    assert fallback["degraded"] is True
    assert fallback["stocks"] == complete["stocks"]
    assert fallback["partial"] is False


@pytest.mark.asyncio
async def test_constituents_get_cache_miss_does_not_call_collector(monkeypatch):
    app = FastAPI()
    app.state.limiter = limiter
    app.include_router(tc_route.router, prefix="/api/v1/theme")
    app.dependency_overrides[get_current_user] = lambda: {"id": 1, "vip_level": 0}
    monkeypatch.setattr(tc_route, "theme_constituents_service", ThemeConstituentsService())
    monkeypatch.setattr(tcs_mod, "get_async_db", lambda: _make_fake_db())
    upstream = AsyncMock(return_value=_sample_upstream())
    monkeypatch.setattr(
        "stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once", upstream
    )

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        await client.get("/api/v1/theme/constituents", params={"board_code": "BK1042"})

    upstream.assert_not_awaited()


@pytest.mark.asyncio
async def test_workbench_catalog_from_db_does_not_rebuild_missing_concept_map(monkeypatch):
    from api.routes.hot_sectors import router as hot_sectors_router

    db = _make_fake_db(limit_up_rows=[{"code": "000001"}])
    db.get_concept_board_daily = AsyncMock(return_value=[{
        "sectorCode": "BK1042", "sectorName": "测试题材", "upCount": 1, "downCount": 0,
    }])
    db.get_board_leader_stocks = AsyncMock(return_value={})
    monkeypatch.setattr("services.hot_sectors_service.get_async_db", lambda: db)
    monkeypatch.setattr("stock_ai_system.concept_map_cache.load_concept_map", lambda: {})
    rebuild = AsyncMock(return_value={})
    monkeypatch.setattr("stock_ai_system.concept_map_cache.build_concept_map_via_eastmoney", rebuild)
    app = FastAPI()
    app.include_router(hot_sectors_router, prefix="/api/v1/hot-sectors")

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        result = await client.get("/api/v1/hot-sectors/realtime", params={"from_db": "true"})

    assert result.status_code == 200
    assert result.json()["data"]["items"][0]["sectorCode"] == "BK1042"
    rebuild.assert_not_awaited()


@pytest.mark.asyncio
async def test_catalog_and_constituents_use_the_same_published_members_and_pool(monkeypatch):
    from api.routes.hot_sectors import router as hot_sectors_router

    day = "2026-12-30"
    db = _make_fake_db(limit_up_rows=[{"code": "000001"}, {"code": "600519"}])
    db.get_concept_board_daily = AsyncMock(return_value=[
        {"sectorCode": "BK0800", "sectorName": "人工智能", "limitUpCount": 0},
        {"sectorCode": "BK1042", "sectorName": "未采集题材", "limitUpCount": 0},
    ])
    db.get_board_leader_stocks = AsyncMock(return_value={})
    db.get_theme_constituent_members = AsyncMock(return_value={"BK0800": ["000001", "002048"]})
    db.get_theme_constituent_snapshot = AsyncMock(return_value={
        "boardCode": "BK0800", "cachedAt": day + " 11:30:00", "snapshotTradeDate": day,
        "total": 2, "expectedTotal": 2, "partial": False, "capped": False,
        "stocks": [
            {"stockCode": "000001", "industry": "银行"},
            {"stockCode": "002048", "industry": "汽车零部件"},
        ],
    })
    svc = ThemeConstituentsService()
    monkeypatch.setattr(tcs_mod, "get_async_db", lambda: db)
    monkeypatch.setattr("services.hot_sectors_service.get_async_db", lambda: db)
    monkeypatch.setattr(tcs_mod, "theme_constituents_service", svc)
    monkeypatch.setattr(tc_route, "theme_constituents_service", svc)
    upstream = AsyncMock(side_effect=AssertionError("只读接口不可采集"))
    monkeypatch.setattr("stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once", upstream)

    app = FastAPI()
    app.state.limiter = limiter
    app.include_router(hot_sectors_router, prefix="/api/v1/hot-sectors")
    app.include_router(tc_route.router, prefix="/api/v1/theme")
    app.dependency_overrides[get_current_user] = lambda: {"id": 1, "vip_level": 0}

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        catalog = await client.get("/api/v1/hot-sectors/realtime", params={
            "from_db": True, "constituent_counts": True, "trade_date": day,
        })
        detail = await client.get("/api/v1/theme/constituents", params={
            "board_code": "BK0800", "trade_date": day,
        })

    assert catalog.status_code == detail.status_code == 200
    counts = {row["sectorCode"]: row["limitUpCount"] for row in catalog.json()["data"]["items"]}
    stocks = detail.json()["data"]
    assert counts == {"BK0800": 1, "BK1042": None}
    assert counts["BK0800"] == stocks["limitUpCount"]
    assert stocks["limitUpTradeDate"] == day
    assert [row["stockCode"] for row in stocks["stocks"] if row["isLimitUp"]] == ["000001"]
    assert db.get_limit_up_stocks.await_count == 1
    upstream.assert_not_awaited()


@pytest.mark.asyncio
async def test_fetch_once_rejects_total_drift_between_pages():
    def handler(request):
        page = int(request.url.params["pn"])
        start, end = (0, 100) if page == 1 else (100, 125)
        rows = [{"f12": f"{i:06d}", "f14": f"股票{i}"} for i in range(start, end)]
        return httpx.Response(200, json={"rc": 0, "data": {"total": 125 + (page - 1), "diff": rows}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with patch("stock_ai_system.eastmoney_api._get_shared_client", new=AsyncMock(return_value=client)):
            with pytest.raises(RuntimeError, match="total"):
                await fetch_board_constituent_stocks_once("BK0800")


@pytest.mark.asyncio
async def test_constituent_pagination_does_not_follow_intraday_change_rank():
    def handler(request):
        params = request.url.params
        page = int(params["pn"])
        codes = list(range(150, 50, -1)) if page == 1 else list(range(50, 0, -1))
        if params["fid"] == "f3" and page == 2:
            codes[0] = 51  # A rank change moved an already observed stock into page two.
        diff = [{"f12": f"{code:06d}", "f14": f"股票{code}"} for code in codes]
        return httpx.Response(200, json={"rc": 0, "data": {"total": 150, "diff": diff}})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with patch("stock_ai_system.eastmoney_api._get_shared_client", new=AsyncMock(return_value=client)):
            result = await fetch_board_constituent_stocks_once("BK0800")

    assert result["total"] == len(result["items"]) == 150
    assert {row["code"] for row in result["items"]} == {f"{code:06d}" for code in range(1, 151)}


@pytest.mark.asyncio
async def test_only_admin_can_publish_and_regular_user_reads_the_published_snapshot(monkeypatch):
    db = _make_fake_db(limit_up_rows=[{"code": "000001"}])

    async def publish(snapshot, captured_at):
        db.get_theme_constituent_snapshot.return_value = snapshot

    db.save_theme_constituent_snapshot.side_effect = publish
    svc = ThemeConstituentsService()
    monkeypatch.setattr(tcs_mod, "get_async_db", lambda: db)
    monkeypatch.setattr(tc_route, "theme_constituents_service", svc)
    upstream = AsyncMock(return_value=_sample_upstream())
    monkeypatch.setattr("stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once", upstream)
    user = {"id": 1, "role": "user", "vip_level": 0}
    app = FastAPI()
    app.state.limiter = limiter
    app.include_router(tc_route.router, prefix="/api/v1/theme")
    app.dependency_overrides[get_current_user] = lambda: user

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        params = {"board_code": "BK0800"}
        missing = await client.get("/api/v1/theme/constituents", params=params)
        forbidden = await client.post("/api/v1/theme/constituents/refresh", params=params)
        assert missing.status_code == 404
        assert forbidden.status_code == 403
        upstream.assert_not_awaited()
        db.save_theme_constituent_snapshot.assert_not_awaited()

        user["role"] = "admin"
        published = await client.post("/api/v1/theme/constituents/refresh", params=params)
        assert published.status_code == 200
        assert published.json()["data"]["snapshotTradeDate"] == "2026-12-30"
        user["role"] = "user"
        detail = await client.get("/api/v1/theme/constituents", params=params)
        assert detail.status_code == 200
        assert detail.json()["data"]["limitUpCount"] == 1

    upstream.assert_awaited_once()
    db.save_theme_constituent_snapshot.assert_awaited_once()


@pytest.mark.asyncio
async def test_previous_day_snapshot_does_not_attach_current_day_limit_up_flags(monkeypatch):
    db = _make_fake_db(limit_up_rows=[{"code": "000001"}])
    db.get_theme_constituent_snapshot.return_value = {
        "boardCode": "BK0800", "cachedAt": "2026-12-29 15:05:00", "snapshotTradeDate": "2026-12-29",
        "total": 1, "expectedTotal": 1, "partial": False, "capped": False,
        "stocks": [{"stockCode": "000001", "industry": "银行"}],
    }
    monkeypatch.setattr(tcs_mod, "get_async_db", lambda: db)

    detail = await ThemeConstituentsService().get_constituents("BK0800", "2026-12-30")

    assert detail["snapshotTradeDate"] == "2026-12-29"
    assert detail["limitUpTradeDate"] == "2026-12-30"
    assert detail["degraded"] is True
    assert detail["limitUpCount"] is None
    assert detail["stocks"][0]["isLimitUp"] is None
    db.get_limit_up_stocks.assert_not_awaited()


@pytest.mark.asyncio
async def test_settlement_backfills_all_576_after_rank_changes_and_missed_ticks(monkeypatch):
    start = datetime(2026, 12, 30, 15, 5)
    now = start
    codes = [f"BK{i:04d}" for i in range(425, 1001)]
    published = {}
    calls_per_tick = []
    db = _make_fake_db()
    db.theme_constituent_collection_lock.side_effect = lambda **options: _collection_lock()
    db.get_concept_board_daily = AsyncMock()

    async def get_progress(trade_date, window_start, as_of):
        assert trade_date == start.date()
        assert window_start == start and as_of == now
        return {code: published.get(code) for code in reversed(codes)}

    async def collect(code, **kwargs):
        calls_per_tick.append(code)
        published[code] = now
        return {"partial": False}

    db.get_theme_constituent_progress = AsyncMock(side_effect=get_progress)
    svc = ThemeConstituentsService()
    monkeypatch.setattr(svc, "collect_board_snapshot", collect)
    monkeypatch.setattr(tcs_mod, "theme_constituents_service", svc)
    monkeypatch.setattr(market_scheduler, "get_async_db", lambda: db)
    monkeypatch.setattr(market_scheduler, "shanghai_now", lambda: now)

    for minute in range(76):
        if minute in range(32, 38):
            continue
        now = start + timedelta(minutes=minute)
        shift = (minute * 53) % len(codes)
        db.get_concept_board_daily.return_value = [
            {"sectorCode": code} for code in codes[shift:] + codes[:shift]
        ]
        calls_per_tick.clear()
        await market_scheduler._job_theme_constituent_snapshots()
        assert len(calls_per_tick) <= 12

    assert set(published) == set(codes)
    assert not calls_per_tick


@pytest.mark.asyncio
async def test_settlement_revisits_limited_and_timed_out_boards_without_starving_peers(monkeypatch):
    start = datetime(2026, 12, 30, 15, 5)
    now = start
    codes = ["BK0425", "BK0429", "BK0447", "BK0470"]
    published = {}
    calls = []
    db = _make_fake_db()
    db.theme_constituent_collection_lock.side_effect = lambda **options: _collection_lock()
    db.get_concept_board_daily = AsyncMock(return_value=[{"sectorCode": code} for code in codes])
    db.get_theme_constituent_progress = AsyncMock(side_effect=lambda *_: {
        code: published.get(code) for code in codes
    })
    svc = ThemeConstituentsService()

    async def collect(code, **kwargs):
        calls.append((now, code))
        if code == "BK0425" and now == start:
            svc._guard.record_failure(RateLimitError("HTTP 429"), now=now)
            raise RateLimitError("HTTP 429")
        if code == "BK0429" and now == start + timedelta(minutes=5):
            raise asyncio.TimeoutError()
        published[code] = now
        return {"partial": False}

    monkeypatch.setattr(svc, "collect_board_snapshot", collect)
    monkeypatch.setattr(tcs_mod, "theme_constituents_service", svc)
    monkeypatch.setattr(market_scheduler, "get_async_db", lambda: db)
    monkeypatch.setattr(market_scheduler, "shanghai_now", lambda: now)

    await market_scheduler._job_theme_constituent_snapshots()
    assert calls == [(start, "BK0425")]
    now = start + timedelta(minutes=1)
    await market_scheduler._job_theme_constituent_snapshots()
    assert calls == [(start, "BK0425")]
    now = start + timedelta(minutes=5)
    await market_scheduler._job_theme_constituent_snapshots()
    assert set(published) == {"BK0425", "BK0447", "BK0470"}
    now = start + timedelta(minutes=7)
    await market_scheduler._job_theme_constituent_snapshots()
    assert published["BK0429"] == now
    assert [code for when, code in calls if when == now] == ["BK0429"]


@pytest.mark.asyncio
async def test_scheduled_deadline_cancels_collection_owner_and_leaves_no_snapshot(monkeypatch):
    db = _make_fake_db()
    svc = ThemeConstituentsService()
    stopped = asyncio.Event()

    async def upstream(board_code, **kwargs):
        try:
            await asyncio.Event().wait()
        finally:
            stopped.set()

    monkeypatch.setattr(tcs_mod, "get_async_db", lambda: db)
    monkeypatch.setattr("stock_ai_system.eastmoney_api.fetch_board_constituent_stocks_once", upstream)
    with pytest.raises(asyncio.TimeoutError):
        await svc.collect_board_snapshot("BK0800", deadline=asyncio.get_running_loop().time() + 0.04)
    await asyncio.wait_for(stopped.wait(), timeout=0.2)
    db.save_theme_constituent_snapshot.assert_not_awaited()
    assert svc._get_stale("BK0800") is None


# ── 5. 批量迷你日 K 线服务与 DB 查询层 ─────────────────────────


@pytest.mark.asyncio
async def test_mini_klines_batch_coverage_and_latest_date():
    svc = ThemeConstituentsService()
    fake_db = _make_fake_db(
        kline_batch={
            "000001": [
                {"date": "2026-12-28", "open": 10.0, "high": 10.5, "low": 9.9, "close": 10.2},
                {"date": "2026-12-29", "open": 10.2, "high": 10.8, "low": 10.1, "close": 10.7},
            ]
        }
    )
    with patch("services.theme_constituents_service.get_async_db", return_value=fake_db):
        res = await svc.get_mini_klines(["000001", "002048", "000001"], days=15)
        empty_res = await svc.get_mini_klines([], days=15)

    fake_db.get_stock_kline_daily_batch.assert_awaited_once_with(["000001", "002048"], days=15)
    assert res["days"] == 15
    assert res["latestDate"] == "2026-12-29"
    assert res["coverage"] == {"requested": 2, "hit": 1}
    assert "000001" in res["items"]
    assert "002048" not in res["items"]
    assert empty_res == {"days": 15, "latestDate": None, "coverage": {"requested": 0, "hit": 0}, "items": {}}


@pytest.mark.asyncio
async def test_db_get_stock_kline_daily_batch_sql_and_error_propagation():
    from stock_ai_system.db_manager_async import AsyncDatabaseManager

    mgr = AsyncDatabaseManager.__new__(AsyncDatabaseManager)
    mgr.pool = MagicMock()

    # 空列表/全非法代码不触达连接池
    assert await mgr.get_stock_kline_daily_batch(["bad", "123"]) == {}
    mgr.pool.acquire.assert_not_called()

    fake_cursor = MagicMock()
    fake_cursor.fetchall = AsyncMock(return_value=[
        {"code": "000001", "trade_date": "2026-12-29", "open_price": 10.2, "high_price": 10.8, "low_price": 10.1, "close_price": 10.7},
        {"code": "000001", "trade_date": "2026-12-28", "open_price": 0.0, "high_price": 0.0, "low_price": 0.0, "close_price": 0.0},
        {"code": "000001", "trade_date": "2026-12-27", "open_price": None, "high_price": 10.4, "low_price": 9.9, "close_price": 10.1},
        {"code": "000001", "trade_date": "2026-12-26", "open_price": 10.0, "high_price": 10.4, "low_price": 9.9, "close_price": 10.1},
        {"code": "000001", "trade_date": "2026-12-25", "open_price": 9.8, "high_price": 10.1, "low_price": 9.7, "close_price": 10.0},
    ])
    fake_cursor.execute = AsyncMock()
    cursor_ctx = MagicMock()
    cursor_ctx.__aenter__ = AsyncMock(return_value=fake_cursor)
    cursor_ctx.__aexit__ = AsyncMock(return_value=False)

    fake_conn = MagicMock()
    fake_conn.cursor = MagicMock(return_value=cursor_ctx)
    conn_ctx = MagicMock()
    conn_ctx.__aenter__ = AsyncMock(return_value=fake_conn)
    conn_ctx.__aexit__ = AsyncMock(return_value=False)
    mgr.pool.acquire = MagicMock(return_value=conn_ctx)

    out = await mgr.get_stock_kline_daily_batch(["000001", "000001", "invalid"], days=2)
    assert fake_cursor.execute.await_count == 1
    assert [b["date"] for b in out["000001"]] == ["2026-12-26", "2026-12-29"]

    # DB 异常必须向上抛出（不得静默返回 {} 掩盖故障）
    fake_cursor.execute = AsyncMock(side_effect=RuntimeError("mysql down"))
    with pytest.raises(RuntimeError):
        await mgr.get_stock_kline_daily_batch(["000001"], days=2)


# ── 6. 路由单测 + 全应用中间件/鉴权/限流集成测试 ─────────────────


def test_routes_validation_and_error_contracts():
    app = FastAPI()
    app.state.limiter = limiter
    app.include_router(tc_route.router, prefix="/api/v1/theme")

    client_no_auth = TestClient(app)
    assert client_no_auth.get("/api/v1/theme/constituents?board_code=BK1042").status_code in (401, 403)

    app.dependency_overrides[get_current_user] = lambda: {"id": 1, "username": "u", "vip_level": 0}
    client = TestClient(app)

    assert client.get("/api/v1/theme/constituents?board_code=000001").status_code == 400
    assert client.post("/api/v1/theme/mini-klines", json={"codes": [f"{i:06d}" for i in range(101)], "days": 15}).status_code == 400
    assert client.post("/api/v1/theme/mini-klines", json={"codes": ["abc"], "days": 15}).status_code == 400
    assert client.post("/api/v1/theme/mini-klines", json={"codes": ["000001"], "days": 2}).status_code == 422
    assert client.post("/api/v1/theme/mini-klines", json={"codes": ["000001"], "days": 31}).status_code == 422

    # 未预期异常不泄露内部错误信息（如主机/堆栈）
    with patch.object(
        tc_route.theme_constituents_service,
        "get_mini_klines",
        new=AsyncMock(side_effect=RuntimeError("mysql://secret-internal-host:3306")),
    ):
        r_err = client.post("/api/v1/theme/mini-klines", json={"codes": ["000001"], "days": 15})
    assert r_err.status_code == 503
    assert "secret-internal-host" not in r_err.text
    assert r_err.json()["detail"] == "批量读取日K线失败，请稍后重试"


@pytest.mark.asyncio
async def test_main_app_full_auth_middleware_and_endpoints(monkeypatch):
    monkeypatch.setattr(
        dependencies.auth_service,
        "get_current_user",
        AsyncMock(return_value={"id": 9, "username": "tc-user", "session_id": "tc-session-1", "vip_level": 0, "is_active": 1}),
    )
    fake_const = {
        "boardCode": "BK1042", "boardName": "人形机器人", "source": "东方财富",
        "cachedAt": "2026-12-30 10:00:00", "fromCache": True, "degraded": False,
        "notice": None, "collectorStatus": {"state": "normal"},
        "expectedTotal": 1, "total": 1, "partial": False,
        "limitUpTradeDate": "2026-12-30", "limitUpAvailable": True, "limitUpCount": 0,
        "stocks": [], "stockGroups": [],
    }
    fake_kline = {
        "days": 15, "latestDate": "2026-12-29",
        "coverage": {"requested": 2, "hit": 1},
        "items": {"920113": [{"date": "2026-12-29", "open": 10.0, "high": 10.5, "low": 9.8, "close": 10.3}]},
    }
    mock_const = AsyncMock(return_value=fake_const)
    mock_kline = AsyncMock(return_value=fake_kline)
    monkeypatch.setattr(tc_route.theme_constituents_service, "get_constituents", mock_const)
    monkeypatch.setattr(tc_route.theme_constituents_service, "get_mini_klines", mock_kline)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main_app), base_url="http://tc.test") as client:
        # 1. 未鉴权 / 非法令牌 / 过期令牌 / 被挤下线旧会话 -> 全部 401 且无数据泄露
        for bad_headers in (
            {},
            {"Authorization": "Bearer not-a-jwt"},
            _auth_header(session_id="kicked-old-session"),
            _auth_header(expires_delta=timedelta(seconds=-10)),
        ):
            r1 = await client.get("/api/v1/theme/constituents?board_code=BK1042", headers=bad_headers)
            r2 = await client.post("/api/v1/theme/mini-klines", json={"codes": ["000001"]}, headers=bad_headers)
            assert r1.status_code == 401 and r1.json().get("data") is None
            assert r2.status_code == 401 and r2.json().get("data") is None

        # 2. VIP 0 正常登录用户可访问两个新端点
        ok_const = await client.get(
            "/api/v1/theme/constituents?board_code=bk1042&trade_date=2026-12-30",
            headers=_auth_header(),
        )
        ok_kline = await client.post(
            "/api/v1/theme/mini-klines",
            json={"codes": ["000001", "920113"], "days": 15},
            headers=_auth_header(),
        )

    assert ok_const.status_code == 200 and ok_const.json()["data"]["boardCode"] == "BK1042"
    assert ok_kline.status_code == 200 and ok_kline.json()["data"]["coverage"] == {"requested": 2, "hit": 1}
    assert mock_const.await_count == 1
    assert mock_kline.await_count == 1


# ── 7. 题材相关新闻检索、去重补齐与鉴权契约 (TDD) ─────────────────


def test_extract_theme_search_terms_cleans_suffixes_and_deduplicates():
    extract = getattr(tcs_mod, "extract_theme_search_terms")
    assert extract("网络安全") == ["网络安全"]
    assert extract("华为概念") == ["华为概念", "华为"]
    assert extract("昨日连板_含一字") == ["昨日连板", "连板"]
    # 后缀剥离后不足 2 字时不单独作为泛词检索
    assert extract("S概念") == ["S概念"]
    assert extract("") == []


@pytest.mark.asyncio
async def test_theme_news_prioritizes_theme_then_supplements_constituents_and_caches():
    svc = ThemeConstituentsService()
    fake_db = _make_fake_db(limit_up_rows=[{"code": "002268"}])
    fake_db.get_theme_constituent_snapshot = AsyncMock(return_value={
        "boardCode": "BK0655",
        "boardName": "网络安全概念",
        "snapshotTradeDate": "2026-12-30",
        "cachedAt": "2026-12-30 12:00:00",
        "partial": False,
        "stocks": [
            {"stockCode": "002268", "stockName": "电科网安", "changePct": 10.01},
            {"stockCode": "601360", "stockName": "三六零", "changePct": 4.2},
            {"stockCode": "300001", "stockName": "特锐德", "changePct": -1.5},
        ],
    })

    theme_rows = [
        {
            "source": "cls",
            "channel": "telegraph",
            "content_type": "flash",
            "title": "网络安全产业迎政策利好",
            "title_hash": "hash-theme-1",
            "content": "多部门推动网络安全产业发展。",
            "url": "https://www.cls.cn/detail/1",
            "publish_time": "2026-12-30 11:20:00",
            "trade_date": "2026-12-30",
            "sentiment": "bullish",
            "sentiment_score": 0.85,
            "stocks_json": [],
        }
    ]
    constituent_rows = [
        # 同 hash 去重，不得重复出现
        {
            "source": "eastmoney",
            "channel": "news",
            "content_type": "news",
            "title": "网络安全产业迎政策利好（电科网安）",
            "title_hash": "hash-theme-1",
            "content": "电科网安受益网络安全政策。",
            "url": "https://example.com/dup",
            "publish_time": "2026-12-30 11:25:00",
            "trade_date": "2026-12-30",
            "sentiment": "neutral",
            "sentiment_score": 0.1,
            "stocks_json": ["电科网安"],
        },
        {
            "source": "ths",
            "channel": "flash",
            "content_type": "flash",
            "title": "电科网安今日盘中封板",
            "title_hash": "hash-stock-2",
            "content": "资金关注龙头电科网安表现。",
            "url": "javascript:alert(1)",
            "publish_time": "2026-12-30 11:30:00",
            "trade_date": "2026-12-30",
            "sentiment": "bullish",
            "sentiment_score": 0.72,
            "stocks_json": ["002268"],
        },
    ]

    search_mock = AsyncMock(side_effect=[theme_rows, constituent_rows])
    fake_db.search_unified_news_recent = search_mock
    svc._fresh_cache  # ensure instance intact

    with patch.object(ThemeConstituentsService, "db_manager", new_callable=lambda: property(lambda self: fake_db)):
        res = await svc.get_theme_news(board_code="bk0655", trade_date="2026-12-30", days=14, limit=10)
        cached = await svc.get_theme_news(board_code="BK0655", trade_date="2026-12-30", days=14, limit=10)

    assert res["boardCode"] == "BK0655"
    assert res["boardName"] == "网络安全概念"
    assert res["total"] == 2
    assert search_mock.await_count == 2  # 第二次命中缓存不再查库
    assert res == cached

    first_terms = search_mock.await_args_list[0].kwargs["keywords"]
    second_terms = search_mock.await_args_list[1].kwargs["keywords"]
    assert first_terms == ["网络安全概念", "网络安全"]
    assert "电科网安" in second_terms and "002268" in second_terms

    # 按 publish_time DESC 排序：11:30 在前、11:20 在后，且不安全 url 被清空
    items = res["items"]
    assert [it["titleHash"] for it in items] == ["hash-stock-2", "hash-theme-1"]
    assert items[0]["matchType"] == "constituent"
    assert "电科网安" in items[0]["matchLabel"]
    assert items[0]["url"] == ""
    assert items[1]["matchType"] == "theme"
    assert items[1]["matchLabel"] == "题材匹配"
    assert items[1]["url"] == "https://www.cls.cn/detail/1"


@pytest.mark.asyncio
async def test_theme_news_runs_dual_queries_even_when_theme_full_and_dedups_brackets():
    svc = ThemeConstituentsService()
    fake_db = _make_fake_db(limit_up_rows=[{"code": "002268"}])
    fake_db.get_theme_constituent_snapshot = AsyncMock(return_value={
        "boardCode": "BK0655",
        "boardName": "网络安全",
        "snapshotTradeDate": "2026-12-30",
        "cachedAt": "2026-12-30 12:00:00",
        "partial": False,
        "stocks": [{"stockCode": "002268", "stockName": "电科网安", "changePct": 10.01}],
    })
    theme_rows = [
        {
            "source": "em",
            "title": "印度Jio金融服务遭网络攻击",
            "title_hash": "hash-em-1",
            "content": "详情见内文",
            "url": "https://example.com/1",
            "publish_time": "2026-12-30 14:18:00",
            "trade_date": "2026-12-30",
            "sentiment": "bearish",
            "sentiment_score": -0.5,
            "stocks_json": [],
        },
        # 不同 hash 且【标题】后拼接首句正文的重复转载也应去重
        {
            "source": "sina",
            "title": "【印度Jio金融服务遭网络攻击】印度Jio金融服务公司12月30日披露全资子公司遭攻击",
            "title_hash": "hash-sina-2",
            "content": "详情见内文",
            "url": "https://example.com/2",
            "publish_time": "2026-12-30 14:17:00",
            "trade_date": "2026-12-30",
            "sentiment": "bearish",
            "sentiment_score": -0.5,
            "stocks_json": [],
        },
    ]
    constituent_rows = [
        {
            "source": "cls",
            "title": "电科网安公告签约新项目",
            "title_hash": "hash-stock-9",
            "content": "公告内容",
            "url": "https://example.com/3",
            "publish_time": "2026-12-30 14:10:00",
            "trade_date": "2026-12-30",
            "sentiment": "bullish",
            "sentiment_score": 0.6,
            "stocks_json": ["电科网安"],
        }
    ]
    search_mock = AsyncMock(side_effect=[theme_rows, constituent_rows])
    fake_db.search_unified_news_recent = search_mock

    with patch.object(ThemeConstituentsService, "db_manager", new_callable=lambda: property(lambda self: fake_db)):
        res = await svc.get_theme_news(board_code="BK0655", trade_date="2026-12-30", days=14, limit=5)

    assert search_mock.await_count == 2
    assert res["themeMatchedCount"] == 1
    assert res["constituentMatchedCount"] == 1
    assert res["total"] == 2
    assert [it["titleHash"] for it in res["items"]] == ["hash-em-1", "hash-stock-9"]


@pytest.mark.asyncio
async def test_db_search_unified_news_recent_escapes_like_and_propagates_errors():
    from stock_ai_system.db_manager_async import AsyncDatabaseManager

    mgr = AsyncDatabaseManager.__new__(AsyncDatabaseManager)
    mgr.pool = MagicMock()

    assert await mgr.search_unified_news_recent([], days=14, limit=10) == []

    fake_cursor = MagicMock()
    fake_cursor.fetchall = AsyncMock(return_value=[
        {
            "source": "cls",
            "channel": "telegraph",
            "content_type": "flash",
            "include_in_stats": 1,
            "external_id": "id-1",
            "title": "S*ST板块异动_测试100%",
            "title_hash": "h-1",
            "content": "正文",
            "url": "https://example.com/1",
            "publish_time": datetime(2026, 12, 30, 10, 0, 0),
            "trade_date": datetime(2026, 12, 30).date(),
            "heat": 1.0,
            "fires": 2,
            "stocks_json": "[]",
            "sentiment": "neutral",
            "sentiment_score": 0.0,
            "extra_json": "{}",
            "fetched_at": datetime(2026, 12, 30, 10, 0, 5),
        }
    ])
    fake_cursor.execute = AsyncMock()
    cursor_ctx = MagicMock()
    cursor_ctx.__aenter__ = AsyncMock(return_value=fake_cursor)
    cursor_ctx.__aexit__ = AsyncMock(return_value=False)
    fake_conn = MagicMock()
    fake_conn.cursor = MagicMock(return_value=cursor_ctx)
    conn_ctx = MagicMock()
    conn_ctx.__aenter__ = AsyncMock(return_value=fake_conn)
    conn_ctx.__aexit__ = AsyncMock(return_value=False)
    mgr.pool.acquire = MagicMock(return_value=conn_ctx)

    rows = await mgr.search_unified_news_recent(["100%_测试", "100%_测试"], days=14, limit=5)
    assert len(rows) == 1
    assert rows[0]["title_hash"] == "h-1"
    sql, params = fake_cursor.execute.await_args.args
    normalized_sql = " ".join(sql.split())
    assert "ROW_NUMBER() OVER ( PARTITION BY title_hash" in normalized_sql
    assert "%100\\%\\_测试%" in params

    fake_cursor.execute = AsyncMock(side_effect=RuntimeError("mysql read failed"))
    with pytest.raises(RuntimeError):
        await mgr.search_unified_news_recent(["网络安全"], days=14, limit=5)


@pytest.mark.asyncio
async def test_theme_news_route_auth_validation_and_error_masking(monkeypatch):
    app = FastAPI()
    app.state.limiter = limiter
    app.include_router(tc_route.router, prefix="/api/v1/theme")

    client_no_auth = TestClient(app)
    assert client_no_auth.get("/api/v1/theme/news?board_code=BK0655").status_code in (401, 403)

    app.dependency_overrides[get_current_user] = lambda: {"id": 1, "username": "u", "vip_level": 0}
    client = TestClient(app)
    assert client.get("/api/v1/theme/news?board_code=bad").status_code == 400
    assert client.get("/api/v1/theme/news?board_code=BK0655&days=0").status_code == 422
    assert client.get("/api/v1/theme/news?board_code=BK0655&limit=51").status_code == 422

    with patch.object(
        tc_route.theme_constituents_service,
        "get_theme_news",
        new=AsyncMock(side_effect=RuntimeError("mysql://secret-news-host:3306")),
    ):
        r_err = client.get("/api/v1/theme/news?board_code=BK0655")
    assert r_err.status_code == 503
    assert "secret-news-host" not in r_err.text
    assert r_err.json()["detail"] == "读取题材相关新闻失败，请稍后重试"

    # 主应用完整鉴权链验证
    monkeypatch.setattr(
        dependencies.auth_service,
        "get_current_user",
        AsyncMock(return_value={"id": 9, "username": "tc-user", "session_id": "tc-session-1", "vip_level": 0, "is_active": 1}),
    )
    mock_news = AsyncMock(return_value={
        "boardCode": "BK0655",
        "boardName": "网络安全",
        "days": 14,
        "total": 1,
        "themeMatchedCount": 1,
        "constituentMatchedCount": 0,
        "items": [{"title": "网络安全快讯", "matchType": "theme", "matchLabel": "题材匹配"}],
    })
    monkeypatch.setattr(tc_route.theme_constituents_service, "get_theme_news", mock_news)

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=main_app), base_url="http://tc.test") as async_client:
        unauth = await async_client.get("/api/v1/theme/news?board_code=BK0655")
        assert unauth.status_code == 401
        ok = await async_client.get(
            "/api/v1/theme/news?board_code=bk0655&board_name=网络安全&trade_date=2026-12-30",
            headers=_auth_header(),
        )
    assert ok.status_code == 200
    assert ok.json()["data"]["boardCode"] == "BK0655"
    assert mock_news.await_count == 1
