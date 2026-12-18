import asyncio
import json
import os
import sys
from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock

import httpx

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
STOCK_API_DIR = os.path.join(ROOT_DIR, "stock_api")
if STOCK_API_DIR not in sys.path:
    sys.path.insert(0, STOCK_API_DIR)

from stock_ai_system.cailianpress_api import fetch_telegraph_news, parse_telegraph_payload
from stock_ai_system.db_manager_async import AsyncDatabaseManager
from stock_ai_system.ths_hot_api import THSHotCrawler, parse_ths_hot_plates, parse_ths_hot_stocks


def test_parse_telegraph_payload_and_fires():
    payload = {
        "data": {
            "roll_data": [
                {
                    "id": 2565687,
                    "title": "",
                    "content": "海口封关相关概念异动",
                    "reading_num": 125000,
                    "ctime": 1797560160,
                    "stock_list": [{"name": "海南高速", "code": "000886"}],
                },
                {
                    "id": 2565688,
                    "title": "算力板块拉升",
                    "content": "多只算力股走强",
                    "reading_num": 62000,
                    "ctime": 1797560100,
                    "stock_list": [],
                },
            ]
        }
    }
    rows = parse_telegraph_payload(payload)
    assert len(rows) == 2
    assert rows[0]["news_id"] == "2565687"
    assert rows[0]["title"] == "海口封关相关概念异动"
    assert rows[0]["heat"] == 12.5
    assert rows[0]["fires"] == 3
    assert len(rows[0]["stock_list"]) == 1
    assert rows[1]["heat"] == 6.2
    assert rows[1]["fires"] == 2


def test_fetch_telegraph_news_httpx_success_and_error():
    async def _run():
        def handler(request: httpx.Request) -> httpx.Response:
            assert request.url.path == "/api/cache"
            assert request.url.params["name"] == "telegraph"
            return httpx.Response(
                200,
                json={
                    "data": {
                        "roll_data": [
                            {"id": 1001, "title": "快讯A", "content": "正文A", "reading_num": 30000, "ctime": 1797560160}
                        ]
                    }
                },
            )

        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            rows = await fetch_telegraph_news(client=client)
        assert len(rows) == 1
        assert rows[0]["title"] == "快讯A"
        assert rows[0]["heat"] == 3.0
        assert rows[0]["fires"] == 1

        def err_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(503, text="unavailable")

        async with httpx.AsyncClient(transport=httpx.MockTransport(err_handler)) as client:
            err_rows = await fetch_telegraph_news(client=client)
        assert err_rows == []

    asyncio.run(_run())


def test_ths_hot_parsers_and_fetch_all_avoids_duplicate_plate():
    stock_payload = {
        "status_code": 0,
        "data": {
            "stock_list": [
                {
                    "order": 1,
                    "code": "002467",
                    "name": "二六三",
                    "rate": "1191140.0",
                    "rise_and_fall": 1.34,
                    "tag": {"popularity_tag": "9天6板", "concept_tag": ["云办公", "Web3.0"]},
                    "analyse_title": "AI应用催化",
                    "analyse": "资金关注度提升",
                }
            ]
        },
    }
    plate_payload = {
        "status_code": 0,
        "data": {
            "plate_list": [
                {
                    "order": 1,
                    "code": "886069",
                    "name": "人形机器人",
                    "rate": "397193.0",
                    "rise_and_fall": 2.15,
                    "hot_tag": "连续上榜",
                    "tag": "4家涨停",
                    "etf_name": "机器人ETF",
                    "etf_rise_and_fall": 1.85,
                }
            ]
        },
    }

    now = datetime(2026, 12, 18, 10, 30, 0)
    stocks = parse_ths_hot_stocks(stock_payload, query_type="hour", now=now)
    plates = parse_ths_hot_plates(plate_payload, now=now)
    assert stocks[0]["tags"] == ["9天6板", "云办公", "Web3.0"]
    assert stocks[0]["reason"] == "AI应用催化\n资金关注度提升"
    assert round(stocks[0]["heat"], 2) == 119.11
    assert plates[0]["etf_info"] == "机器人ETF +1.85%"

    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.url.path, dict(request.url.params)))
        if request.url.path.endswith("/v1/stock"):
            return httpx.Response(200, json=stock_payload)
        if request.url.path.endswith("/v1/plate"):
            return httpx.Response(200, json=plate_payload)
        return httpx.Response(404)

    async def _run():
        db = AsyncMock()
        db.save_ths_hot_stocks = AsyncMock(return_value=True)
        db.save_ths_hot_sectors = AsyncMock(return_value=True)
        crawler = THSHotCrawler(db)
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            ok = await crawler.fetch_and_save_all(client=client)
        assert ok is True
        assert db.save_ths_hot_stocks.await_count == 2
        assert db.save_ths_hot_sectors.await_count == 1
        plate_calls = [c for c in calls if c[0].endswith("/v1/plate")]
        assert len(plate_calls) == 1

    asyncio.run(_run())


def test_ths_hot_non_zero_status_preserves_db():
    def bad_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"status_code": 4001, "status_msg": "blocked"})

    async def _run():
        db = AsyncMock()
        db.save_ths_hot_stocks = AsyncMock()
        db.save_ths_hot_sectors = AsyncMock()
        crawler = THSHotCrawler(db)
        async with httpx.AsyncClient(transport=httpx.MockTransport(bad_handler)) as client:
            ok = await crawler.fetch_and_save_all(client=client)
        assert ok is False
        assert db.save_ths_hot_stocks.await_count == 0
        assert db.save_ths_hot_sectors.await_count == 0

    asyncio.run(_run())


def test_get_hot_tomorrow_news_grouped_falls_back_when_recent_5_days_empty():
    fallback_row = {
        "id": 1,
        "news_id": "2500001",
        "date": date(2026, 12, 7),
        "time": datetime(2026, 12, 7, 15, 8, 16),
        "title": "历史兜底快讯",
        "content": "正文",
        "heat": 9.5,
        "fires": 2,
        "source": "财联社",
        "stock_list": json.dumps([{"name": "测试股", "code": "000001"}]),
    }

    cursor = MagicMock()
    cursor.execute = AsyncMock()
    cursor.fetchall = AsyncMock(
        side_effect=[
            [],  # 近 5 个自然日无数据
            [{"date": date(2026, 12, 7)}],  # DISTINCT 最近有数据的日期
            [fallback_row],  # 回退查询结果
        ]
    )
    cursor_ctx = MagicMock()
    cursor_ctx.__aenter__ = AsyncMock(return_value=cursor)
    cursor_ctx.__aexit__ = AsyncMock(return_value=False)

    conn = MagicMock()
    conn.cursor = MagicMock(return_value=cursor_ctx)
    pool_ctx = MagicMock()
    pool_ctx.__aenter__ = AsyncMock(return_value=conn)
    pool_ctx.__aexit__ = AsyncMock(return_value=False)

    mgr = AsyncDatabaseManager.__new__(AsyncDatabaseManager)
    mgr.pool = MagicMock()
    mgr.pool.acquire = MagicMock(return_value=pool_ctx)

    async def _run():
        grouped = await mgr.get_hot_tomorrow_news_grouped(days=5)
        assert len(grouped) == 1
        assert grouped[0]["date"] == "2026-12-07"
        assert grouped[0]["items"][0]["rank"] == 1
        assert grouped[0]["items"][0]["title"] == "历史兜底快讯"

    asyncio.run(_run())
