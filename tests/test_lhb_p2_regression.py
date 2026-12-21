"""Regression tests for dragon-tiger list P2 fixes (market=main filtering)."""
import sys
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

ROOT = Path(__file__).resolve().parents[1] / "stock_api"
sys.path[:0] = [str(ROOT), str(ROOT / "stock_ai_system")]

from core.cache_utils import dashboard_cache
from services import lhb_jg_service


@pytest.fixture(autouse=True)
def clear_cache():
    dashboard_cache.clear()
    yield
    dashboard_cache.clear()


def _sample_row(code, name, market, buy, sell, net):
    return {
        "trade_date": "2026-12-18",
        "code": code,
        "name": name,
        "market": market,
        "close_price": 10.0,
        "change_pct": 5.0,
        "buy_org_count": 2,
        "sell_org_count": 1,
        "buy_amount": buy,
        "sell_amount": sell,
        "net_buy_amount": net,
        "market_turnover": 1_000_000_000.0,
        "net_ratio": 1.0,
        "reason": "日涨幅偏离值达7%",
    }


@pytest.mark.asyncio
async def test_org_trades_market_main_includes_sh_and_sz_only(monkeypatch):
    rows = [
        _sample_row("600001", "沪市主板A", "SH", 200.0, 50.0, 150.0),
        _sample_row("000721", "深市主板B", "SZ", 120.0, 20.0, 100.0),
        _sample_row("002001", "深市主板C", None, 80.0, 30.0, 50.0),  # 缺失 market 字段，需按代码回退
        _sample_row("300086", "创业板D", "CYB", 300.0, 100.0, 200.0),
        _sample_row("688130", "科创板E", "KCB", 400.0, 100.0, 300.0),
        _sample_row("920309", "北交所F", "BJ", 90.0, 10.0, 80.0),
    ]
    monkeypatch.setattr(
        lhb_jg_service,
        "ensure_jg_data_range",
        AsyncMock(return_value={"status": "ready", "rows": rows, "error": None}),
    )

    main_res = await lhb_jg_service.get_jg_trade_details_view(date="2026-12-18", days=1, market="main")
    assert [it["code"] for it in main_res["items"]] == ["600001", "000721", "002001"]
    assert main_res["total"] == 3
    assert main_res["summary"]["stockCount"] == 3
    assert main_res["summary"]["netBuy"] == 300.0

    # 各细分市场枚举校验
    expected_by_market = {
        "all": 6,
        "sh": 1,
        "sz": 2,
        "cyb": 1,
        "kcb": 1,
        "bj": 1,
    }
    for mkt, expected_count in expected_by_market.items():
        res = await lhb_jg_service.get_jg_trade_details_view(date="2026-12-18", days=1, market=mkt)
        assert res["total"] == expected_count, f"market={mkt} expected {expected_count}, got {res['total']}"
