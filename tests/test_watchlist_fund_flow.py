"""自选股分档资金流链路单测：webguest ulist 主链路、daykline/新浪全5档双兜底（含>5只）及缓存隔离。"""
import os
import sys
from unittest.mock import AsyncMock

import httpx
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api", "stock_ai_system")))

from core.cache_utils import dashboard_cache
from services import watchlist_service as wl_mod
from services.watchlist_service import EM_UT, WatchlistService


def _tx_quote_line(code: str, name: str = "样本股") -> str:
    fields = [""] * 55
    fields[1] = name
    fields[2] = code
    fields[3] = "18.53"
    fields[4] = "18.58"
    fields[5] = "18.50"
    fields[6] = "12000"
    fields[30] = "20261223150000"
    fields[31] = "-0.05"
    fields[32] = "-0.27"
    fields[33] = "18.80"
    fields[34] = "18.20"
    fields[37] = "2200"
    fields[38] = "1.5"
    fields[39] = "20.1"
    return f'v_sh{code}="' + "~".join(fields) + '";'


@pytest.fixture(autouse=True)
def _clear_watchlist_ff_cache():
    codes = ["603706", "000034", "300047", "000001", "600519", "000858"]
    for c in codes:
        dashboard_cache.delete(f"tx_ff_last_{c}")
        dashboard_cache.delete(f"tx_ff_fresh_{c}")
        dashboard_cache.delete(f"tx_ff_full_last_{c}")
    dashboard_cache.delete("tx_quotes_ff_603706")
    dashboard_cache.delete("tx_quotes_ff_000001_000034_000858_300047_600519_603706")
    yield
    for c in codes:
        dashboard_cache.delete(f"tx_ff_last_{c}")
        dashboard_cache.delete(f"tx_ff_fresh_{c}")
        dashboard_cache.delete(f"tx_ff_full_last_{c}")
    dashboard_cache.delete("tx_quotes_ff_603706")
    dashboard_cache.delete("tx_quotes_ff_000001_000034_000858_300047_600519_603706")


@pytest.mark.asyncio
async def test_watchlist_quotes_use_webguest_ulist_with_ut_and_direct_client(monkeypatch):
    captured = {}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "qt.gtimg.cn":
            return httpx.Response(200, text=_tx_quote_line("603706", "东方环宇"))
        if request.url.host == "push2.eastmoney.com":
            captured["path"] = request.url.path
            captured["ut"] = request.url.params.get("ut")
            captured["invt"] = request.url.params.get("invt")
            return httpx.Response(
                200,
                json={
                    "rc": 0,
                    "data": {
                        "diff": [
                            {
                                "f12": "603706",
                                "f30": -1047,
                                "f62": 5036377.0,
                                "f184": 2.46,
                                "f64": 14722292.0,
                                "f65": 14970533.0,
                                "f66": -248241.0,
                                "f69": -0.12,
                                "f70": 35754775.0,
                                "f71": 30470157.0,
                                "f72": 5284618.0,
                                "f75": 2.58,
                                "f76": 70749714.0,
                                "f77": 59404046.0,
                                "f78": 11345668.0,
                                "f81": 5.55,
                                "f82": 83294568.0,
                                "f83": 99676612.0,
                                "f84": -16382044.0,
                                "f87": -8.01,
                            }
                        ]
                    },
                },
            )
        raise AssertionError(f"Unexpected host: {request.url}")

    real_async_client = httpx.AsyncClient
    trust_env_flags = []

    def patched_async_client(*args, **kwargs):
        trust_env_flags.append(kwargs.get("trust_env"))
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(wl_mod.httpx, "AsyncClient", patched_async_client)

    svc = WatchlistService()
    quotes = await svc._fetch_tencent_batch_quotes(["603706"])
    ff = quotes["603706"]["fundFlow"]

    assert trust_env_flags == [False]
    assert captured == {
        "path": "/webguest/api/qt/ulist.np/get",
        "ut": EM_UT,
        "invt": "2",
    }
    assert ff["mainNetInflow"] == 5036377.0
    assert ff["mainNetRatio"] == 2.46
    assert ff["superNet"] == -248241.0
    assert ff["superRatio"] == -0.12
    assert ff["bigNet"] == 5284618.0
    assert ff["bigRatio"] == 2.58
    assert ff["midNet"] == 11345668.0
    assert ff["midRatio"] == 5.55
    assert ff["smallNet"] == -16382044.0
    assert ff["smallRatio"] == -8.01


@pytest.mark.asyncio
async def test_watchlist_daykline_fallback_parses_all_five_tiers_over_five_stocks(monkeypatch):
    codes = ["603706", "000034", "300047", "000001", "600519", "000858"]

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "qt.gtimg.cn":
            return httpx.Response(200, text="".join(_tx_quote_line(c) for c in codes))
        if request.url.host in ("push2.eastmoney.com", "push2delay.eastmoney.com"):
            return httpx.Response(502)
        if request.url.host == "push2his.eastmoney.com":
            secid = request.url.params["secid"]
            code = secid.split(".")[-1]
            return httpx.Response(
                200,
                json={
                    "rc": 0,
                    "data": {
                        "code": code,
                        "klines": [
                            "2026-12-23,1000000,-300000,-200000,400000,600000,5.2,-1.5,-1.0,2.1,3.1"
                        ],
                    },
                },
            )
        raise AssertionError(f"Unexpected host: {request.url}")

    real_async_client = httpx.AsyncClient

    def patched_async_client(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(wl_mod.httpx, "AsyncClient", patched_async_client)

    svc = WatchlistService()
    quotes = await svc._fetch_tencent_batch_quotes(codes)
    for c in codes:
        ff = quotes[c]["fundFlow"]
        assert ff["mainNetInflow"] == 1000000.0
        assert ff["mainNetRatio"] == 5.2
        assert ff["superNet"] == 600000.0
        assert ff["superRatio"] == 3.1
        assert ff["bigNet"] == 400000.0
        assert ff["bigRatio"] == 2.1
        assert ff["midNet"] == -200000.0
        assert ff["midRatio"] == -1.0
        assert ff["smallNet"] == -300000.0
        assert ff["smallRatio"] == -1.5


@pytest.mark.asyncio
async def test_watchlist_sina_fallback_populates_full_tiers_and_isolates_cache(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "qt.gtimg.cn":
            return httpx.Response(200, text=_tx_quote_line("603706", "东方环宇"))
        if request.url.host in ("push2.eastmoney.com", "push2delay.eastmoney.com", "push2his.eastmoney.com"):
            return httpx.Response(503)
        if request.url.host == "vip.stock.finance.sina.com.cn":
            return httpx.Response(
                200,
                json=[
                    {
                        "r0_in": "2000000",
                        "r0_out": "1000000",
                        "r0": "3000000",
                        "r1_in": "1500000",
                        "r1_out": "500000",
                        "r1": "2000000",
                        "r2_in": "800000",
                        "r2_out": "1200000",
                        "r2": "2000000",
                        "r3_in": "1000000",
                        "r3_out": "2000000",
                        "r3": "3000000",
                    }
                ],
            )
        raise AssertionError(f"Unexpected host: {request.url}")

    real_async_client = httpx.AsyncClient

    def patched_async_client(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return real_async_client(*args, **kwargs)

    monkeypatch.setattr(wl_mod.httpx, "AsyncClient", patched_async_client)

    # 先模拟单股懒加载写入仅含 2 字段的 tx_ff_last_603706，验证不会污染自选完整 5 档缓存
    dashboard_cache.set(
        "tx_ff_last_603706",
        {"mainNetInflow": 111.0, "mainNetRatio": 1.1, "source": "eastmoney"},
        ttl_seconds=60,
    )

    svc = WatchlistService()
    quotes = await svc._fetch_tencent_batch_quotes(["603706"])
    ff = quotes["603706"]["fundFlow"]
    assert ff["source"] == "sina"
    assert ff["mainNetInflow"] == 2000000.0
    assert ff["mainNetRatio"] == 20.0
    assert ff["superNet"] == 1000000.0
    assert ff["superRatio"] == 10.0
    assert ff["bigNet"] == 1000000.0
    assert ff["bigRatio"] == 10.0
    assert ff["midNet"] == -400000.0
    assert ff["midRatio"] == -4.0
    assert ff["smallNet"] == -1000000.0
    assert ff["smallRatio"] == -10.0

    # 二次回落（新浪也断连）应命中隔离后的 tx_ff_full_last_603706，而非 2 字段 tx_ff_last_603706
    dashboard_cache.delete("tx_quotes_ff_603706")
    monkeypatch.setattr(svc, "_fetch_em_now_volumes", AsyncMock(return_value={}))
    quotes_cached = await svc._fetch_tencent_batch_quotes(["603706"])
    assert quotes_cached["603706"]["fundFlow"]["superNet"] == 1000000.0
    assert dashboard_cache.get("tx_ff_last_603706")["mainNetInflow"] == 111.0
