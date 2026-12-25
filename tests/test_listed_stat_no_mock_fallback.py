"""上榜统计：异常时不得回退模拟数据，必须返回明确失败响应"""
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "stock_api") not in sys.path:
    sys.path.insert(0, str(ROOT / "stock_api"))

import services.listed_stat_service as svc
import api.routes.capital as capital_route


def test_no_mock_fallback_helpers_exist():
    assert not hasattr(svc, "_mock_chart_data")
    assert not hasattr(svc, "_mock_list_data")


def test_service_returns_none_on_exception(monkeypatch):
    def _broken_db():
        raise RuntimeError("database temporarily unavailable")

    monkeypatch.setattr(svc, "get_async_db", _broken_db)
    assert asyncio.run(svc.get_listed_stat_charts("2026-12-25", 5)) is None
    assert asyncio.run(svc.get_listed_stat_list("2026-12-25", 5)) is None


def test_routes_return_explicit_failure_on_none(monkeypatch):
    async def _none_charts(date, days, force_refresh=False):
        return None

    async def _none_list(date, days, force_refresh=False):
        return None

    monkeypatch.setattr(capital_route, "get_listed_stat_charts", _none_charts)
    monkeypatch.setattr(capital_route, "get_listed_stat_list", _none_list)

    chart_resp = asyncio.run(
        capital_route.listed_stat_charts(date="2026-12-25", days=5, effective_vip=1)
    )
    list_resp = asyncio.run(
        capital_route.listed_stat_list(date="2026-12-25", days=5, effective_vip=1)
    )
    assert chart_resp.success is False and chart_resp.data is None
    assert list_resp.success is False and list_resp.data is None
