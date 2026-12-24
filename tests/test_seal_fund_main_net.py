import os
import sys
from unittest.mock import AsyncMock

import pytest

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
STOCK_API_DIR = os.path.join(ROOT_DIR, "stock_api")
if STOCK_API_DIR not in sys.path:
    sys.path.insert(0, STOCK_API_DIR)

from services.news_service import NewsService


def test_calc_dedup_stocks_main_net_yi_deduplicates_and_handles_missing():
    rows = [
        {"code": "000001", "mainNetInflow": 5e8},
        {"code": "000001", "mainNetInflow": 5e8},  # 同股跨概念重复出现应忽略
        {"code": "000002", "mainNetInflow": 3e8},
        {"code": "000003", "mainNetInflow": None},
        {"code": "000004", "mainNetInflow": float("nan")},
    ]
    assert NewsService._calc_dedup_stocks_main_net_yi(rows) == 8.0
    assert NewsService._calc_dedup_stocks_main_net_yi([{"code": "000003", "mainNetInflow": None}]) is None
    assert NewsService._calc_dedup_stocks_main_net_yi([]) is None


@pytest.mark.asyncio
async def test_legacy_limit_stocks_cache_recalculates_dedup_main_net(monkeypatch):
    service = NewsService()
    legacy_cache = {
        "totalCount": 3,
        "sectorCount": 1070,
        "mainNetTotal": -12112.5,
        "groups": [
            {
                "name": "机器人",
                "netMoneyFlow": -50.0,
                "stocks": [
                    {"code": "000001", "mainNetInflow": 5.2e8},
                    {"code": "000002", "mainNetInflow": -1.2e8},
                ],
            },
            {
                "name": "人工智能",
                "netMoneyFlow": -80.0,
                "stocks": [
                    {"code": "000001", "mainNetInflow": 5.2e8},  # 跨概念重复
                    {"code": "000003", "mainNetInflow": 3.0e8},
                ],
            },
        ],
    }

    fake_db = AsyncMock()
    fake_db.get_news_limit_stocks_cache = AsyncMock(return_value=legacy_cache)
    monkeypatch.setattr("services.news_service.get_async_db", lambda: fake_db)

    # 即使前端只请求 group_limit=1，也应基于完整缓存个股去重重算：5.2 - 1.2 + 3.0 = 7.0亿
    res = await service.get_news_limit_stocks(trade_date="2026-12-18", group_limit=1, stock_limit=100, refresh=False)
    assert res["mainNetTotal"] == 7.0
    assert res["mainNetScope"] == "limit_stocks_dedup"
    assert len(res["groups"]) == 1


@pytest.mark.asyncio
async def test_new_dedup_limit_stocks_cache_uses_saved_main_net(monkeypatch):
    service = NewsService()
    new_cache = {
        "totalCount": 50,
        "sectorCount": 1070,
        "mainNetTotal": 76.13,
        "mainNetScope": "limit_stocks_dedup",
        "groups": [
            {
                "name": "商业航天",
                "netMoneyFlow": 12.3,
                "stocks": [{"code": "000001", "mainNetInflow": 5.0e8}],
            }
        ],
    }

    fake_db = AsyncMock()
    fake_db.get_news_limit_stocks_cache = AsyncMock(return_value=new_cache)
    monkeypatch.setattr("services.news_service.get_async_db", lambda: fake_db)

    res = await service.get_news_limit_stocks(trade_date="2026-12-18", group_limit=5, stock_limit=100, refresh=False)
    assert res["mainNetTotal"] == 76.13
    assert res["mainNetScope"] == "limit_stocks_dedup"


def test_limit_stocks_route_accepts_large_group_limit():
    from api.routes.news import get_news_limit_stocks
    import inspect

    sig = inspect.signature(get_news_limit_stocks)
    param = sig.parameters["group_limit"]
    # 验证路由允许全量题材拉取（例如 group_limit=500），不截断为 20
    le_values = [getattr(m, "le", None) for m in getattr(param.default, "metadata", [])]
    assert 500 in le_values


@pytest.mark.asyncio
async def test_save_news_limit_stocks_cache_persists_full_groups(monkeypatch):
    from datetime import date
    service = NewsService()
    fake_db = AsyncMock()
    fake_db.save_news_limit_stocks_cache = AsyncMock(return_value=True)
    monkeypatch.setattr("services.news_service.get_async_db", lambda: fake_db)

    captured_calls = []

    async def fake_get_news_limit_stocks(**kwargs):
        captured_calls.append(kwargs)
        return {
            "totalCount": 50,
            "sectorCount": 1000,
            "mainNetTotal": 50.0,
            "mainNetScope": "limit_stocks_dedup",
            "groups": [{"id": f"2026-12-24-t{i}", "name": f"t{i}", "stocks": []} for i in range(40)],
        }

    monkeypatch.setattr(service, "get_news_limit_stocks", fake_get_news_limit_stocks)
    ok = await service.save_news_limit_stocks_cache(target_date=date(2026, 12, 24))
    assert ok is True
    assert captured_calls[0]["group_limit"] >= 500
    saved_payload = fake_db.save_news_limit_stocks_cache.call_args[0][1]
    assert len(saved_payload["groups"]) == 40
