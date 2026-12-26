from unittest.mock import AsyncMock, MagicMock, patch
import pytest

from services.news_service import NewsService
from services.limit_board_service import LimitBoardService
from stock_ai_system import get_zt_data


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
