import os
import sys
import asyncio
from datetime import date
from unittest.mock import AsyncMock, patch

import pytest

# 确保可以导入 stock_api 内部模块
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
STOCK_API_DIR = os.path.join(ROOT_DIR, "stock_api")
if STOCK_API_DIR not in sys.path:
    sys.path.insert(0, STOCK_API_DIR)

from core.cache_utils import MemoryTTLCache, dashboard_cache
from services.theme_trend_service import ThemeTrendService


def test_memory_ttl_cache_delete_prefix():
    cache = MemoryTTLCache()
    cache.set("theme_trend:scatter:2026-12-08:20", {"a": 1}, ttl_seconds=60)
    cache.set("theme_trend:table:2026-12-08:20", {"b": 2}, ttl_seconds=60)
    cache.set("other:key", {"c": 3}, ttl_seconds=60)

    deleted = cache.delete_prefix("theme_trend:")
    assert deleted == 2
    assert cache.get("theme_trend:scatter:2026-12-08:20") is None
    assert cache.get("theme_trend:table:2026-12-08:20") is None
    assert cache.get("other:key") == {"c": 3}


def test_scatter_cache_aside_backfills_memory():
    dashboard_cache.clear()
    svc = ThemeTrendService()
    fake_rows = [{"name": "机器人", "x": 12.3, "y": 35.1, "isPositive": True}]

    mock_db = AsyncMock()
    mock_db.get_theme_trend_cache = AsyncMock(return_value=fake_rows)

    async def _run():
        with patch.object(svc, "_get_db", return_value=mock_db):
            res1 = await svc.get_scatter_data(date="2026-12-08", period=20)
            assert res1["fromCache"] is True
            assert res1["data"] == fake_rows
            # 第二次应直接命中内存缓存，不再查 DB
            res2 = await svc.get_scatter_data(date="2026-12-08", period=20)
            assert res2["data"] == fake_rows
            assert mock_db.get_theme_trend_cache.await_count == 1

    asyncio.run(_run())


def test_scatter_timeout_falls_back_to_latest_db():
    dashboard_cache.clear()
    svc = ThemeTrendService()
    fallback_payload = {
        "tradeDate": "2026-12-05",
        "data": [{"name": "AI", "x": 8.5, "y": 28.0, "isPositive": True}],
        "total": 1,
    }

    mock_db = AsyncMock()
    mock_db.get_theme_trend_cache = AsyncMock(return_value=[])
    mock_db.get_latest_theme_trend_cache = AsyncMock(return_value=fallback_payload)

    async def _run():
        with patch.object(svc, "_get_db", return_value=mock_db), \
             patch.object(svc, "_get_board_items_cached", side_effect=asyncio.TimeoutError):
            res = await svc.get_scatter_data(date="2026-12-08", period=20)
            assert res["fromCache"] is True
            assert res.get("isFallback") is True
            assert res["tradeDate"] == "2026-12-05"
            assert len(res["data"]) == 1

    asyncio.run(_run())


def test_write_db_then_delete_and_refresh_cache_order():
    dashboard_cache.clear()
    svc = ThemeTrendService()
    mem_key = "theme_trend:scatter:2026-12-08:20"
    dashboard_cache.set(mem_key, {"stale": True}, ttl_seconds=600)

    call_order = []

    class OrderCheckDB:
        async def save_theme_trend_cache(self, *args, **kwargs):
            # 写 DB 时，旧内存缓存尚未被替换成新结果
            call_order.append(("save_db", dashboard_cache.get(mem_key)))
            return True

    async def _run():
        with patch.object(svc, "_get_db", return_value=OrderCheckDB()):
            new_rows = [{"name": "芯片", "x": 5.0, "y": 20.0, "isPositive": True}]
            res = await svc._write_db_and_refresh_cache("2026-12-08", 20, "scatter", new_rows)
            call_order.append(("after_refresh", dashboard_cache.get(mem_key)))
            assert res["fromCache"] is False
            assert call_order[0][0] == "save_db"
            assert call_order[0][1] == {"stale": True}
            assert call_order[1][0] == "after_refresh"
            assert call_order[1][1]["data"] == new_rows

    asyncio.run(_run())


def test_table_all_zero_cache_is_rejected():
    dashboard_cache.clear()
    svc = ThemeTrendService()
    poisoned_rows = [
        {
            "id": 0,
            "name": "智算中心",
            "sectorCode": "BK1794",
            "coreIncrease": "0.00",
            "twentyDayIncrease": 0.0,
            "annualVolatility": 0.0,
            "rangeIncrease": "0.00",
            "rangeVolatility": "0.00",
            "rangeDays": 0,
        }
    ]
    valid_fallback = {
        "tradeDate": "2026-12-07",
        "data": [{**poisoned_rows[0], "twentyDayIncrease": 12.5, "rangeDays": 20}],
        "total": 1,
    }

    mock_db = AsyncMock()
    mock_db.get_theme_trend_cache = AsyncMock(return_value=poisoned_rows)
    mock_db.get_latest_theme_trend_cache = AsyncMock(return_value=valid_fallback)

    async def _run():
        with patch.object(svc, "_get_db", return_value=mock_db), \
             patch.object(svc, "_get_board_items_cached", return_value=[]):
            res = await svc.get_table_data(date="2026-12-08", period=20)
            assert res["tradeDate"] == "2026-12-07"
            assert res["data"][0]["rangeDays"] == 20

    asyncio.run(_run())


def test_db_write_failure_preserves_existing_cache():
    dashboard_cache.clear()
    svc = ThemeTrendService()
    mem_key = "theme_trend:table:2026-12-10:20"
    old_cached = {"data": [{"name": "旧板块", "rangeDays": 20}], "total": 1}
    dashboard_cache.set(mem_key, old_cached, ttl_seconds=600)

    mock_db = AsyncMock()
    mock_db.save_theme_trend_cache = AsyncMock(return_value=False)

    async def _run():
        with patch.object(svc, "_get_db", return_value=mock_db):
            res = await svc._write_db_and_refresh_cache("2026-12-10", 20, "table", [{"name": "新板块", "rangeDays": 20}])
            assert res["dbSaved"] is False
            assert dashboard_cache.get(mem_key) == old_cached

    asyncio.run(_run())
