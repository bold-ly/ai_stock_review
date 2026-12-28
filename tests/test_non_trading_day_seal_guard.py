import sys
from pathlib import Path
from datetime import date, datetime
from unittest.mock import AsyncMock, MagicMock, patch
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "stock_api"))

from services.news_service import NewsService
from services.limit_board_service import LimitBoardService
from stock_ai_system import get_zt_data
from stock_ai_system import get_limit_board_data


def test_get_ztgc_today_skips_weekend_without_hitting_eastmoney():
    with patch.object(get_zt_data.ak, "stock_zt_pool_em") as mock_em:
        rows = get_zt_data.get_ztgc_today(date="20261226")
    assert rows == []
    mock_em.assert_not_called()


@pytest.mark.asyncio
async def test_news_limit_stocks_falls_back_to_last_trading_day_on_saturday():
    svc = NewsService()
    fake_db = MagicMock()
    fake_db.get_news_limit_stocks_cache = AsyncMock(return_value={
        "groups": [{"id": "g1", "name": "区块链", "netMoneyFlow": 100.0, "stocks": [{"code": "002104", "name": "恒宝股份", "mainNetInflow": 1e8}]}],
        "totalCount": 1,
        "sectorCount": 1,
        "mainNetTotal": 1.0,
        "mainNetScope": "limit_stocks_dedup",
    })
    with patch.object(type(svc), "db_manager", new=property(lambda self: fake_db)), \
         patch("stock_ai_system.get_zt_data.get_ztgc_today") as mock_zt:
        res = await svc.get_news_limit_stocks(trade_date="2026-12-26", group_limit=5, stock_limit=50, refresh=False)

    assert res["tradeDate"] == "2026-12-25"
    assert res["requestedDate"] == "2026-12-26"
    assert res["isFallback"] is True
    assert res["totalCount"] == 1
    mock_zt.assert_not_called()


@pytest.mark.asyncio
async def test_limit_board_statistics_does_not_fetch_or_write_on_saturday():
    svc = LimitBoardService()
    fake_db = MagicMock()
    fake_db.get_limit_board_statistics = AsyncMock(return_value={
        "trade_date": "2026-12-25",
        "limit_up_count": 24,
        "seal_amount": 20.99,
        "data_source": "东方财富",
    })
    fake_db.save_limit_board_statistics = AsyncMock(return_value=True)
    with patch.object(type(svc), "db_manager", new=property(lambda self: fake_db)):
        res = await svc.get_limit_board_statistics(trade_date="2026-12-26", force_refresh=True)

    assert res["is_historical"] is True
    assert res["historical_date"] == "2026-12-25"
    fake_db.save_limit_board_statistics.assert_not_awaited()


@pytest.mark.asyncio
async def test_news_limit_stocks_falls_back_pre_market_without_external_calls():
    svc = NewsService()
    fake_db = MagicMock()
    fake_db.get_news_limit_stocks_cache = AsyncMock(return_value={
        "groups": [{"id": "g1", "name": "区块链", "netMoneyFlow": 100.0, "stocks": [{"code": "002104", "name": "恒宝股份", "mainNetInflow": 1e8}]}],
        "totalCount": 1,
        "sectorCount": 1,
        "mainNetTotal": 1.0,
        "mainNetScope": "limit_stocks_dedup",
    })
    pre_market_now = datetime(2026, 12, 28, 8, 53, 0)
    with patch.object(type(svc), "db_manager", new=property(lambda self: fake_db)), \
         patch("stock_ai_system.trading_utils.shanghai_now", return_value=pre_market_now), \
         patch.object(svc, "_get_sector_fund_flow_rank", new=AsyncMock()) as mock_flow, \
         patch("stock_ai_system.get_zt_data.fetch_em_zt_pool_qdate") as mock_qdate, \
         patch("stock_ai_system.get_zt_data.get_ztgc_today") as mock_zt:
        res = await svc.get_news_limit_stocks(trade_date="2026-12-28", group_limit=5, stock_limit=50, refresh=True)

    assert res["tradeDate"] == "2026-12-25"
    assert res["requestedDate"] == "2026-12-28"
    assert res["isFallback"] is True
    assert res["fallbackReason"] == "pre_market"
    assert res["totalCount"] == 1
    mock_flow.assert_not_awaited()
    mock_qdate.assert_not_called()
    mock_zt.assert_not_called()


@pytest.mark.asyncio
async def test_news_limit_stocks_pre_market_empty_cache_does_not_hit_external_api():
    svc = NewsService()
    fake_db = MagicMock()
    fake_db.get_news_limit_stocks_cache = AsyncMock(return_value=None)
    pre_market_now = datetime(2026, 12, 28, 8, 53, 0)
    with patch.object(type(svc), "db_manager", new=property(lambda self: fake_db)), \
         patch("stock_ai_system.trading_utils.shanghai_now", return_value=pre_market_now), \
         patch.object(svc, "_get_sector_fund_flow_rank", new=AsyncMock()) as mock_flow, \
         patch("stock_ai_system.get_zt_data.fetch_em_zt_pool_qdate") as mock_qdate, \
         patch("stock_ai_system.get_zt_data.get_ztgc_today") as mock_zt:
        res = await svc.get_news_limit_stocks(trade_date="2026-12-28", group_limit=5, stock_limit=50, refresh=False)

    assert res["tradeDate"] == "2026-12-25"
    assert res["requestedDate"] == "2026-12-28"
    assert res["isFallback"] is True
    assert res["fallbackReason"] == "pre_market"
    assert res["dataSource"] == "empty"
    assert res["groups"] == []
    mock_flow.assert_not_awaited()
    mock_qdate.assert_not_called()
    mock_zt.assert_not_called()


@pytest.mark.asyncio
async def test_limit_board_statistics_skips_fetch_pre_market():
    svc = LimitBoardService()
    fake_db = MagicMock()
    fake_db.get_limit_board_statistics = AsyncMock(return_value={
        "trade_date": "2026-12-25",
        "limit_up_count": 24,
        "seal_amount": 20.99,
        "data_source": "东方财富",
    })
    fake_db.save_limit_board_statistics = AsyncMock(return_value=True)
    pre_market_now = datetime(2026, 12, 28, 8, 53, 0)
    with patch.object(type(svc), "db_manager", new=property(lambda self: fake_db)), \
         patch("stock_ai_system.trading_utils.shanghai_now", return_value=pre_market_now), \
         patch("services.limit_board_service.get_limit_board_statistics") as mock_fetch:
        res = await svc.get_limit_board_statistics(trade_date="2026-12-28", force_refresh=True)

    assert res["is_historical"] is True
    assert res["historical_date"] == "2026-12-25"
    mock_fetch.assert_not_called()
    fake_db.save_limit_board_statistics.assert_not_awaited()


def test_sync_get_limit_board_statistics_skips_pre_market():
    pre_market_now = datetime(2026, 12, 28, 8, 53, 0)
    fake_db = MagicMock()
    fake_db.get_limit_board_statistics.return_value = {
        "trade_date": "2026-12-25",
        "limit_up_count": 24,
    }
    with patch.object(get_limit_board_data, "shanghai_now", return_value=pre_market_now), \
         patch.object(get_limit_board_data, "DatabaseManager", return_value=fake_db), \
         patch.object(get_limit_board_data, "fetch_em_zt_pool_qdate") as mock_qdate, \
         patch.object(get_limit_board_data.ak, "stock_zt_pool_em") as mock_em:
        res = get_limit_board_data.get_limit_board_statistics(retry_count=3)

    assert res["is_historical"] is True
    assert res["from_database"] is True
    mock_qdate.assert_not_called()
    mock_em.assert_not_called()


@pytest.mark.asyncio
async def test_limit_board_pre_market_missing_prev_archive_never_labels_today_as_historical():
    """09:24 上一交易日无归档但当天有记录时，严禁把当天记录误标为历史数据。"""
    svc = LimitBoardService()
    today_d = date(2026, 12, 28)
    pre_market_now = datetime(2026, 12, 28, 9, 24, 0)

    async def fake_get_stats(trade_date=None):
        if trade_date == today_d:
            return {"trade_date": "2026-12-28", "limit_up_count": 5}
        return None

    fake_db = MagicMock()
    fake_db.get_limit_board_statistics = AsyncMock(side_effect=fake_get_stats)
    fake_db.save_limit_board_statistics = AsyncMock(return_value=True)

    with patch.object(type(svc), "db_manager", new=property(lambda self: fake_db)), \
         patch("stock_ai_system.trading_utils.shanghai_now", return_value=pre_market_now), \
         patch("services.limit_board_service.get_limit_board_statistics") as mock_fetch:
        res = await svc.get_limit_board_statistics(trade_date="2026-12-28", force_refresh=False)

    assert res["is_historical"] is False
    assert "historical_date" not in res
    assert res["trade_date"] != "2026-12-28" or res["from_database"] is False
    mock_fetch.assert_not_called()
    fake_db.save_limit_board_statistics.assert_not_awaited()
