import pytest
from unittest.mock import AsyncMock, patch
from services.theme_search_service import ThemeSearchService


def test_opt_float_distinguishes_zero_and_missing():
    assert ThemeSearchService._opt_float(0) == 0.0
    assert ThemeSearchService._opt_float("0") == 0.0
    assert ThemeSearchService._opt_float("12.345") == 12.35
    assert ThemeSearchService._opt_float(None) is None
    assert ThemeSearchService._opt_float("-") is None
    assert ThemeSearchService._opt_float("--") is None
    assert ThemeSearchService._opt_float("NaN") is None
    assert ThemeSearchService._opt_float(float("inf")) is None
    assert ThemeSearchService._opt_float(-10, allow_negative=False) is None
    assert ThemeSearchService._opt_float(250_000_000, scale=1e8, allow_negative=False) == 2.5


def test_is_st_stock():
    assert ThemeSearchService._is_st_stock("*ST某股") is True
    assert ThemeSearchService._is_st_stock("ST某股") is True
    assert ThemeSearchService._is_st_stock("sst某股") is True
    assert ThemeSearchService._is_st_stock("正常股份") is False


def test_sort_items_sinks_missing_values():
    rows = [
        {"stockCode": "000001", "changePct": None, "lastLimitDate": ""},
        {"stockCode": "000002", "changePct": -2.0, "lastLimitDate": "2026-12-20"},
        {"stockCode": "000003", "changePct": 0.0, "lastLimitDate": ""},
        {"stockCode": "000004", "changePct": 5.5, "lastLimitDate": "2026-12-25"},
    ]
    desc = ThemeSearchService._sort_items(rows, "changePct", "desc")
    assert [r["stockCode"] for r in desc] == ["000004", "000003", "000002", "000001"]

    asc = ThemeSearchService._sort_items(rows, "changePct", "asc")
    assert [r["stockCode"] for r in asc] == ["000002", "000003", "000004", "000001"]


@pytest.mark.asyncio
async def test_search_theme_stocks_union_intersect_filters_and_summary():
    svc = ThemeSearchService()
    cached_payload = {
        "items": [
            {
                "stockCode": "300001", "stockName": "共振股A",
                "latestPrice": 20.0, "changePct": 5.0, "turnoverRate": 8.0,
                "floatMarketCap": 100.0, "totalMarketCap": 120.0,
                "industry": "半导体", "theme": "人形机器人、汽车芯片",
                "matchedBoards": ["人形机器人", "汽车芯片"], "matchedBoardCount": 2,
                "lastLimitTime": "2026-12-25 10:00:00", "lastLimitDate": "2026-12-25",
                "limitInfo": "首板",
            },
            {
                "stockCode": "000002", "stockName": "*ST机器人B",
                "latestPrice": 5.0, "changePct": -2.0, "turnoverRate": 3.0,
                "floatMarketCap": 20.0, "totalMarketCap": 25.0,
                "industry": "专用设备", "theme": "人形机器人",
                "matchedBoards": ["人形机器人"], "matchedBoardCount": 1,
                "lastLimitTime": "2026-12-20 13:00:00", "lastLimitDate": "2026-12-20",
                "limitInfo": "首板",
            },
            {
                "stockCode": "688003", "stockName": "停牌芯片C",
                "latestPrice": None, "changePct": None, "turnoverRate": None,
                "floatMarketCap": 80.0, "totalMarketCap": 90.0,
                "industry": "半导体", "theme": "汽车芯片",
                "matchedBoards": ["汽车芯片"], "matchedBoardCount": 1,
                "lastLimitTime": "暂无记录", "lastLimitDate": "",
                "limitInfo": "-",
            },
        ],
        "matchedBoards": [
            {"sectorCode": "BK001", "sectorName": "人形机器人"},
            {"sectorCode": "BK002", "sectorName": "汽车芯片"},
        ],
        "keywordGroups": [["人形机器人"], ["汽车芯片"]],
        "cachedAt": "2026-12-25 15:30:00",
    }

    with patch.object(svc, "_load_search_items", new=AsyncMock(return_value=(cached_payload, True, False))):
        res_union = await svc.search_theme_stocks("机器人,芯片", page=1, page_size=50, match_mode="union")
        assert res_union["total"] == 3
        assert res_union["cachedAt"] == "2026-12-25 15:30:00"
        assert res_union["summary"] == {
            "total": 3, "upCount": 1, "downCount": 1,
            "flatOrMissingCount": 1, "limitUpCount": 2,
        }

        res_inter = await svc.search_theme_stocks("机器人,芯片", page=1, page_size=50, match_mode="intersect")
        assert [r["stockCode"] for r in res_inter["items"]] == ["300001"]
        assert res_inter["totalBeforeFilter"] == 3

        res_filtered = await svc.search_theme_stocks(
            "机器人,芯片", page=1, page_size=50, only_limit_up=True, exclude_st=True
        )
        assert [r["stockCode"] for r in res_filtered["items"]] == ["300001"]


@pytest.mark.asyncio
async def test_kpl_detail_preserves_quote_fields_and_none():
    svc = ThemeSearchService()
    svc._kpl_detail_cache.clear()
    fake_boards = [{"sectorCode": "BK999", "sectorName": "测试概念"}]
    fake_stocks = {
        "total": 2,
        "items": [
            {
                "code": "300001", "name": "甲股", "industry": "软件",
                "latestPrice": 12.5, "changePct": 0.0, "turnoverRate": 4.2,
                "circulatingMarketCap": 500_000_000, "totalMarketCap": 800_000_000,
            },
            {
                "code": "300002", "name": "乙股", "industry": "软件",
                "latestPrice": None, "changePct": None, "turnoverRate": None,
                "circulatingMarketCap": None, "totalMarketCap": None,
            },
        ],
    }

    with patch.object(svc, "_get_concept_boards", new=AsyncMock(return_value=fake_boards)), \
         patch("stock_ai_system.eastmoney_api.fetch_board_constituent_stocks", new=AsyncMock(return_value=fake_stocks)):
        detail = await svc.get_kpl_theme_detail("测试概念")

    assert detail["source"] == "东方财富"
    assert detail["partial"] is False
    stocks = detail["stockGroups"][0]["stocks"]
    assert stocks[0]["changePct"] == 0.0
    assert stocks[0]["floatMarketCap"] == 5.0
    assert stocks[1]["latestPrice"] is None
    assert stocks[1]["changePct"] is None
