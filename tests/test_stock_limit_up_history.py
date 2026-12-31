"""个股涨停历史 DB、Service 与 Route 自动化测试（TDD）。"""
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import sys
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient
import pytest

ROOT = Path(__file__).resolve().parent.parent
STOCK_API = ROOT / "stock_api"
for p in (str(STOCK_API), str(STOCK_API / "stock_ai_system")):
    if p not in sys.path:
        sys.path.insert(0, p)

from api.dependencies import get_current_user  # noqa: E402
from main import app as main_app  # noqa: E402
from services import watchlist_service as ws_mod  # noqa: E402
from services.watchlist_service import WatchlistService  # noqa: E402
from stock_ai_system.db_manager_async import AsyncDatabaseManager  # noqa: E402


def _make_fake_pool(execute_plan):
    """构造支持多步 SELECT 的 Fake asyncmy pool。

    execute_plan: list[tuple[callable_or_rows, fetchone_or_fetchall]]
      依次响应每次 cursor.execute(...) 后调用的 fetchone / fetchall。
    """
    executed_queries = []
    step_idx = {"i": 0}

    class _FakeCursor:
        async def __aenter__(self):
            return self

        async def __aexit__(self, exc_type, exc, tb):
            return False

        async def execute(self, sql, params=None):
            executed_queries.append((sql, params))
            self._current_idx = step_idx["i"]
            step_idx["i"] += 1

        async def fetchone(self):
            payload = execute_plan[self._current_idx]
            if callable(payload):
                return payload(executed_queries[-1])
            return payload

        async def fetchall(self):
            payload = execute_plan[self._current_idx]
            if callable(payload):
                return payload(executed_queries[-1])
            return payload

    class _FakeConn:
        def cursor(self, *_args, **_kwargs):
            return _FakeCursor()

    @asynccontextmanager
    async def _acquire():
        yield _FakeConn()

    pool = MagicMock()
    pool.acquire = _acquire
    return pool, executed_queries


class TestAsyncDbStockLimitUpHistory:
    @pytest.mark.asyncio
    async def test_empty_archived_window_returns_empty_without_row_query(self):
        mgr = AsyncDatabaseManager.__new__(AsyncDatabaseManager)
        pool, queries = _make_fake_pool([
            {"range_start": None, "range_end": None, "archived_days": 0},
        ])
        mgr.pool = pool

        result = await mgr.get_stock_limit_up_history("002972", days=120)

        assert result == {
            "rangeStart": None,
            "rangeEnd": None,
            "archivedDays": 0,
            "items": [],
        }
        assert len(queries) == 1

    @pytest.mark.asyncio
    async def test_merges_reason_priority_and_preserves_zero_vs_none(self):
        mgr = AsyncDatabaseManager.__new__(AsyncDatabaseManager)
        cache_day1 = json.dumps({
            "groups": [
                {
                    "tag": "轨道交通",
                    "stocks": [
                        {"code": "002972", "name": "科安达", "reason": "轨交信号 + 无人驾驶"},
                        {"code": "000001", "name": "平安银行", "reason": "银行"},
                    ],
                }
            ]
        }, ensure_ascii=False)
        pool, queries = _make_fake_pool([
            {"range_start": date(2026, 7, 8), "range_end": date(2026, 12, 30), "archived_days": 120},
            [
                # 1. limit_up_stocks.reason 有值时优先生效
                {
                    "trade_date": date(2026, 12, 30),
                    "code": "002972",
                    "name": "科安达",
                    "latest_price": Decimal("24.82"),
                    "change_pct": Decimal("10.02"),
                    "first_limit_time": "100709",
                    "last_limit_time": "100709",
                    "open_times": 0,
                    "board_count": 2,
                    "limit_stat": "2连板",
                    "turnover_rate": Decimal("8.35"),
                    "amount": Decimal("123456789.00"),
                    "seal_amount": Decimal("56000000.00"),
                    "circulation_value": Decimal("2000000000.00"),
                    "industry": "轨交设备",
                    "reason": "直接涨停原因",
                },
                # 2. reason 为空，命中当日 news_limit_stocks_cache.reason
                {
                    "trade_date": date(2026, 11, 28),
                    "code": "002972",
                    "name": "科安达",
                    "latest_price": Decimal("22.56"),
                    "change_pct": Decimal("9.99"),
                    "first_limit_time": "92500",
                    "last_limit_time": "92500",
                    "open_times": None,
                    "board_count": 1,
                    "limit_stat": "1/1",
                    "turnover_rate": Decimal("0.00"),
                    "amount": Decimal("50000000.00"),
                    "seal_amount": Decimal("0.00"),
                    "circulation_value": Decimal("1800000000.00"),
                    "industry": "轨交设备",
                    "reason": "",
                },
                # 3. reason 为空，缓存 JSON 损坏/无匹配时降级为 industry
                {
                    "trade_date": date(2026, 9, 7),
                    "code": "002972",
                    "name": "科安达",
                    "latest_price": Decimal("19.10"),
                    "change_pct": Decimal("10.02"),
                    "first_limit_time": "143210",
                    "last_limit_time": "145601",
                    "open_times": 3,
                    "board_count": 1,
                    "limit_stat": "首板",
                    "turnover_rate": Decimal("12.40"),
                    "amount": Decimal("90000000.00"),
                    "seal_amount": None,
                    "circulation_value": Decimal("1500000000.00"),
                    "industry": "轨交设备",
                    "reason": None,
                },
            ],
            [
                {"trade_date": date(2026, 11, 28), "groups_data": cache_day1},
                {"trade_date": date(2026, 9, 7), "groups_data": "{broken-json"},
            ],
        ])
        mgr.pool = pool

        result = await mgr.get_stock_limit_up_history("002972", days=120)

        assert result["rangeStart"] == "2026-07-08"
        assert result["rangeEnd"] == "2026-12-30"
        assert result["archivedDays"] == 120
        assert len(result["items"]) == 3

        item0, item1, item2 = result["items"]
        assert item0["reason"] == "直接涨停原因"
        assert item0["reasonSource"] == "limit_up"
        assert item0["openTimes"] == 0

        assert item1["reason"] == "轨交信号 + 无人驾驶"
        assert item1["reasonSource"] == "news_cache"
        assert item1["openTimes"] is None
        assert item1["sealAmount"] == 0.0
        assert item1["turnoverRate"] == 0.0

        assert item2["reason"] == "轨交设备"
        assert item2["reasonSource"] == "industry"
        assert item2["openTimes"] == 3
        assert item2["sealAmount"] is None

        # 只查询了缺 reason 的 2 个日期 + stock_code，并通过 JSON_TABLE 提取轻量字段
        cache_query_sql, cache_query_params = queries[2]
        assert "news_limit_stocks_cache" in cache_query_sql
        assert "JSON_TABLE" in cache_query_sql
        assert "JSON_VALID" in cache_query_sql
        assert len(cache_query_params) == 3
        assert cache_query_params[-1] == "002972"

    @pytest.mark.asyncio
    async def test_db_failure_propagates_instead_of_silently_empty(self):
        mgr = AsyncDatabaseManager.__new__(AsyncDatabaseManager)

        @asynccontextmanager
        async def _broken_acquire():
            raise RuntimeError("mysql connection lost")
            yield  # pragma: no cover

        pool = MagicMock()
        pool.acquire = _broken_acquire
        mgr.pool = pool

        with pytest.raises(RuntimeError, match="mysql connection lost"):
            await mgr.get_stock_limit_up_history("002972", days=120)


class TestWatchlistServiceLimitUpHistory:
    @pytest.mark.asyncio
    async def test_rejects_invalid_stock_code(self):
        svc = WatchlistService()
        for bad_code in ("", "abc", "00297", "1234567", "sh002972"):
            with pytest.raises(ValueError, match="股票代码"):
                await svc.get_stock_limit_up_history(bad_code)

    @pytest.mark.asyncio
    async def test_formats_times_fields_and_caches_without_http(self, monkeypatch):
        ws_mod._limit_up_history_cache.clear()
        fake_db = MagicMock()
        fake_db.get_stock_limit_up_history = AsyncMock(return_value={
            "rangeStart": "2026-07-08",
            "rangeEnd": "2026-12-30",
            "archivedDays": 120,
            "items": [
                {
                    "tradeDate": "2026-12-30",
                    "code": "002972",
                    "name": "科安达",
                    "latestPrice": 24.82,
                    "changePct": 10.02,
                    "firstLimitTime": "92500",
                    "lastLimitTime": "145903",
                    "openTimes": 0,
                    "boardCount": 2,
                    "limitStat": "2连板",
                    "turnoverRate": 8.35,
                    "sealAmount": 56000000.0,
                    "industry": "轨交设备",
                    "reason": "轨交信号",
                    "reasonSource": "news_cache",
                },
                {
                    "tradeDate": "2026-11-28",
                    "code": "002972",
                    "name": "科安达",
                    "latestPrice": None,
                    "changePct": None,
                    "firstLimitTime": "09:31:05",
                    "lastLimitTime": "-",
                    "openTimes": None,
                    "boardCount": 1,
                    "limitStat": "",
                    "turnoverRate": None,
                    "sealAmount": None,
                    "industry": "轨交设备",
                    "reason": "轨交设备",
                    "reasonSource": "industry",
                },
            ],
        })
        monkeypatch.setattr(ws_mod, "get_async_db", lambda: fake_db)

        svc = WatchlistService()
        with patch("services.watchlist_service.httpx.AsyncClient") as http_cls:
            first = await svc.get_stock_limit_up_history(" 002972 ", days=120)
            second = await svc.get_stock_limit_up_history("002972", days=120)
            http_cls.assert_not_called()

        assert fake_db.get_stock_limit_up_history.await_count == 1
        assert first == second
        assert first["code"] == "002972"
        assert first["archivedDays"] == 120
        assert first["totalCount"] == 2

        row0, row1 = first["items"]
        assert row0["firstLimitTime"] == "09:25:00"
        assert row0["lastLimitTime"] == "14:59:03"
        assert row0["openTimes"] == 0
        assert row0["boardCount"] == 2
        assert row0["limitStat"] == "2连板"
        assert row0["sealAmount"] == 56000000.0

        assert row1["firstLimitTime"] == "09:31:05"
        assert row1["lastLimitTime"] is None
        assert row1["openTimes"] is None
        assert row1["sealAmount"] is None
        assert row1["limitStat"] == "首板"

        # 不同 days 参数不应复用同一个缓存键
        await svc.get_stock_limit_up_history("002972", days=60)
        assert fake_db.get_stock_limit_up_history.await_count == 2


class TestLimitUpHistoryRoute:
    def test_requires_authentication(self):
        client = TestClient(main_app)
        resp = client.get("/api/v1/stock/002972/limit-up-history")
        assert resp.status_code == 401

    def test_authenticated_success_validation_and_error_masking(self, monkeypatch):
        main_app.dependency_overrides[get_current_user] = lambda: {"id": 1, "username": "tester"}
        try:
            client = TestClient(main_app)

            mock_svc = AsyncMock(return_value={
                "code": "002972",
                "rangeStart": "2026-07-08",
                "rangeEnd": "2026-12-30",
                "archivedDays": 120,
                "totalCount": 1,
                "items": [
                    {
                        "tradeDate": "2026-12-30",
                        "boardCount": 1,
                        "limitStat": "首板",
                        "reason": "轨交设备",
                        "reasonSource": "industry",
                        "industry": "轨交设备",
                        "firstLimitTime": "10:07:09",
                        "lastLimitTime": "10:07:09",
                        "openTimes": 0,
                        "sealAmount": 12000000.0,
                        "turnoverRate": 6.5,
                        "latestPrice": 18.2,
                        "changePct": 10.02,
                    }
                ],
            })
            monkeypatch.setattr(ws_mod.watchlist_service, "get_stock_limit_up_history", mock_svc)

            ok = client.get("/api/v1/stock/002972/limit-up-history?days=120")
            assert ok.status_code == 200
            body = ok.json()
            assert body["success"] is True
            assert body["data"]["code"] == "002972"
            assert body["data"]["archivedDays"] == 120
            assert len(body["data"]["items"]) == 1

            bad_days = client.get("/api/v1/stock/002972/limit-up-history?days=999")
            assert bad_days.status_code == 422

            monkeypatch.setattr(
                ws_mod.watchlist_service,
                "get_stock_limit_up_history",
                AsyncMock(side_effect=ValueError("无效的股票代码")),
            )
            bad_code = client.get("/api/v1/stock/badcode/limit-up-history")
            assert bad_code.status_code == 400
            assert bad_code.json()["success"] is False
            assert bad_code.json()["message"] == "无效的股票代码"

            monkeypatch.setattr(
                ws_mod.watchlist_service,
                "get_stock_limit_up_history",
                AsyncMock(side_effect=RuntimeError("SECRET_MYSQL_DSN_PASSWORD")),
            )
            err = client.get("/api/v1/stock/002972/limit-up-history")
            assert err.status_code == 503
            assert "SECRET_MYSQL_DSN_PASSWORD" not in err.text
        finally:
            main_app.dependency_overrides.clear()
