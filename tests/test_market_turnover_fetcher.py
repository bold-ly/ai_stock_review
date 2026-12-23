import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "stock_api") not in sys.path:
    sys.path.insert(0, str(ROOT / "stock_api"))
if str(ROOT / "stock_api" / "stock_ai_system") not in sys.path:
    sys.path.insert(0, str(ROOT / "stock_api" / "stock_ai_system"))

from core.cache_utils import dashboard_cache
from services.market_turnover_fetcher import (
    _CACHE_KEY,
    fetch_live_two_market_turnover,
    parse_sina_turnover,
    parse_tencent_turnover,
)


def _make_tencent_body(sh_wan="30568900", sz_wan="39919600", ts="20261222104935"):
    sh_fields = ["0"] * 40
    sh_fields[1] = "上证指数"
    sh_fields[30] = ts
    sh_fields[37] = sh_wan
    sz_fields = ["0"] * 40
    sz_fields[1] = "深证成指"
    sz_fields[30] = ts
    sz_fields[37] = sz_wan
    return (
        f'v_sh000001="{"~".join(sh_fields)}";\n'
        f'v_sz399001="{"~".join(sz_fields)}";\n'
    )


def _make_sina_body(sh_wan="30435500", sz_wan="39751100"):
    return (
        f'var hq_str_s_sh000001="上证指数,3615.10,-9.16,-0.25,200000,{sh_wan}";\n'
        f'var hq_str_s_sz399001="深证成指,10764.32,-68.71,-0.63,280000,{sz_wan}";\n'
    )


def test_parse_tencent_and_sina_turnover():
    t = parse_tencent_turnover(_make_tencent_body())
    assert t is not None
    assert t["shYi"] == 3056.89
    assert t["szYi"] == 3991.96
    assert t["totalYi"] == 7048.85
    assert t["source"] == "腾讯指数"

    s = parse_sina_turnover(_make_sina_body())
    assert s is not None
    assert s["shYi"] == 3043.55
    assert s["szYi"] == 3975.11
    assert s["totalYi"] == 7018.66
    assert s["source"] == "新浪指数"

    # Reject zero or incomplete payloads
    assert parse_tencent_turnover(_make_tencent_body(sh_wan="0")) is None
    assert parse_sina_turnover(_make_sina_body(sz_wan="0")) is None
    assert parse_tencent_turnover("invalid") is None


def test_fallback_order_tencent_to_sina_to_none():
    dashboard_cache.delete(_CACHE_KEY)

    with patch("services.market_turnover_fetcher._fetch_from_tencent", new=AsyncMock(return_value=None)) as m_t, \
         patch("services.market_turnover_fetcher._fetch_from_sina", new=AsyncMock(return_value={
             "shYi": 3043.55, "szYi": 3975.11, "totalYi": 7018.66, "source": "新浪指数", "quoteTime": ""
         })) as m_s:
        res = asyncio.run(fetch_live_two_market_turnover(force_refresh=True))

    assert m_t.await_count == 1
    assert m_s.await_count == 1
    assert res["source"] == "新浪指数"

    # Both fail -> returns None so caller falls back to L3 DB
    dashboard_cache.delete(_CACHE_KEY)
    with patch("services.market_turnover_fetcher._fetch_from_tencent", new=AsyncMock(return_value=None)), \
         patch("services.market_turnover_fetcher._fetch_from_sina", new=AsyncMock(return_value=None)):
        res_none = asyncio.run(fetch_live_two_market_turnover(force_refresh=True))
    assert res_none is None
