"""股票搜索大小写英文字母匹配单测：英文简称、拼音首字母简拼及交易所前缀/后缀代码。"""
import os
import sys
from unittest.mock import AsyncMock

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api", "stock_ai_system")))

from services.watchlist_service import WatchlistService, _matches_stock_keyword, _pinyin_initials


def test_pinyin_initials_and_case_insensitive_matching():
    assert _pinyin_initials("贵州茅台") == "gzmt"
    assert _pinyin_initials("TCL科技") == "tclkj"

    assert _matches_stock_keyword("600519", "贵州茅台", "gzmt") is True
    assert _matches_stock_keyword("600519", "贵州茅台", "GZMT") is True
    assert _matches_stock_keyword("600519", "贵州茅台", "sh600519") is True
    assert _matches_stock_keyword("600519", "贵州茅台", "SH600519") is True
    assert _matches_stock_keyword("600519", "贵州茅台", "600519.SH") is True
    assert _matches_stock_keyword("000100", "TCL科技", "tcl") is True
    assert _matches_stock_keyword("000100", "TCL科技", "TCL") is True
    assert _matches_stock_keyword("920113", "北交样本", "BJ920113") is True
    assert _matches_stock_keyword("920113", "北交样本", "920113.bj") is True
    assert _matches_stock_keyword("603359", "*ST东珠", "st") is True
    assert _matches_stock_keyword("600519", "贵州茅台", "sz600519") is False


@pytest.mark.asyncio
async def test_watchlist_search_stocks_supports_pinyin_and_prefix(monkeypatch):
    svc = WatchlistService()
    snapshot = {
        "600519": {"name": "贵州茅台", "price": 1500.0, "changePct": 1.2},
        "000100": {"name": "TCL科技", "price": 4.8, "changePct": 0.5},
        "920113": {"name": "北交样本", "price": 12.3, "changePct": 2.1},
    }
    monkeypatch.setattr(svc, "_get_snapshot_safe", AsyncMock(return_value=snapshot))

    assert [r["code"] for r in await svc.search_stocks("GZMT")] == ["600519"]
    assert [r["code"] for r in await svc.search_stocks("tcl")] == ["000100"]
    assert [r["code"] for r in await svc.search_stocks("bj920113")] == ["920113"]
