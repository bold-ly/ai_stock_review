"""游资龙虎榜资金 8 态行为公共模块与接口一致性测试"""
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "stock_api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from services.fund8_behavior import (
    classify_fund8_state,
    compute_fund8_detail_for_date,
    compute_fund8_summary_for_dates,
)


def test_classify_fund8_state_all_branches():
    assert classify_fund8_state(100.0, 50.0, False) == "addPos"
    assert classify_fund8_state(100.0, -20.0, False) == "turnBuy"
    assert classify_fund8_state(100.0, None, True) == "cover"
    assert classify_fund8_state(100.0, None, False) == "newIn"
    assert classify_fund8_state(-50.0, -20.0, False) == "contSell"
    assert classify_fund8_state(-50.0, 30.0, False) == "turnSell"
    assert classify_fund8_state(-50.0, None, False) == "reducePos"
    assert classify_fund8_state(0.0, 10.0, False) is None


class _FakeCursor:
    def __init__(self, responses):
        self._responses = responses
        self._idx = 0

    async def execute(self, sql, params=None):
        self._idx += 1

    async def fetchall(self):
        return self._responses[self._idx - 1]

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


class _FakeConn:
    def __init__(self, responses):
        self._responses = responses

    def cursor(self, *args, **kwargs):
        return _FakeCursor(self._responses)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False


class _FakePool:
    def __init__(self, responses):
        self._responses = responses

    def acquire(self):
        return _FakeConn(self._responses)


@pytest.mark.asyncio
async def test_fund8_detail_matches_market_analysis_summary_and_includes_exit():
    dates = [
        {"trade_date": "2026-12-22"},
        {"trade_date": "2026-12-21"},
        {"trade_date": "2026-12-18"},
    ]
    rows = [
        # 2026-12-22: 席位 A 加仓 000001、转卖 000002、回补 000003；席位 B 新进 000004
        {"trade_date": "2026-12-22", "yyb_code": "1001", "yyb_name": "席位A", "stock_code": "000001", "stock_name": "平安银行", "net_amt": 2e8},
        {"trade_date": "2026-12-22", "yyb_code": "1001", "yyb_name": "席位A", "stock_code": "000002", "stock_name": "万科A", "net_amt": -1e8},
        {"trade_date": "2026-12-22", "yyb_code": "1001", "yyb_name": "席位A", "stock_code": "000003", "stock_name": "国农科技", "net_amt": 0.5e8},
        {"trade_date": "2026-12-22", "yyb_code": "1002", "yyb_name": "席位B", "stock_code": "000004", "stock_name": "ST国华", "net_amt": 1.2e8},
        # 2026-12-21: 席位 A 买 000001/000002；席位 C 买 000005（22日离场）
        {"trade_date": "2026-12-21", "yyb_code": "1001", "yyb_name": "席位A", "stock_code": "000001", "stock_name": "平安银行", "net_amt": 1e8},
        {"trade_date": "2026-12-21", "yyb_code": "1001", "yyb_name": "席位A", "stock_code": "000002", "stock_name": "万科A", "net_amt": 0.8e8},
        {"trade_date": "2026-12-21", "yyb_code": "1003", "yyb_name": "席位C", "stock_code": "000005", "stock_name": "世纪星源", "net_amt": 0.6e8},
        # 2026-12-18: 席位 A 卖出 000003（供 22 日回补）
        {"trade_date": "2026-12-18", "yyb_code": "1001", "yyb_name": "席位A", "stock_code": "000003", "stock_name": "国农科技", "net_amt": -0.4e8},
    ]

    db1 = MagicMock()
    db1.pool = _FakePool([dates, rows])
    db2 = MagicMock()
    db2.pool = _FakePool([dates, rows])

    ma_summary = await compute_fund8_summary_for_dates(db1, ["2026-12-22"])
    lhb_detail = await compute_fund8_detail_for_date(db2, "2026-12-22")

    assert lhb_detail["hasData"] is True
    assert lhb_detail["prevDate"] == "2026-12-21"
    # 与市场分析汇总 100% 一致
    assert lhb_detail["summary"] == ma_summary["2026-12-22"]
    assert lhb_detail["summary"]["addPos"]["c"] == 1
    assert lhb_detail["summary"]["turnSell"]["c"] == 1
    assert lhb_detail["summary"]["cover"]["c"] == 1
    assert lhb_detail["summary"]["newIn"]["c"] == 1
    assert lhb_detail["summary"]["exit"]["c"] == 1

    # 席位 A 含多股行为明细
    seat_a = lhb_detail["seats"]["1001"]
    assert seat_a["onlyExit"] is False
    assert seat_a["stocks"]["000001"]["state"] == "addPos"
    assert seat_a["stocks"]["000002"]["state"] == "turnSell"
    assert seat_a["stocks"]["000003"]["state"] == "cover"

    # 席位 C 今日无记录 -> 标记 onlyExit，保留离场个股明细
    seat_c = lhb_detail["seats"]["1003"]
    assert seat_c["onlyExit"] is True
    assert seat_c["seatState"] == "exit"
    assert seat_c["exitedStocks"][0]["stockCode"] == "000005"
    assert seat_c["delta"] == -6e7


def test_fund8_behavior_route_contract():
    from contextlib import ExitStack
    from core.cache_utils import dashboard_cache
    from core.security import create_access_token
    from main import app

    dashboard_cache.delete_prefix("lhb_fund8_")
    users = {
        "u_vip1": {"id": 921, "username": "u_vip1", "vip_level": 1, "is_active": True, "role": "user", "is_admin": False, "session_id": "s1"},
        "u_vip3": {"id": 923, "username": "u_vip3", "vip_level": 3, "is_active": True, "role": "user", "is_admin": False, "session_id": "s3"},
    }
    tokens = {
        k: create_access_token({"sub": k, "user_id": u["id"], "session_id": u["session_id"]})
        for k, u in users.items()
    }
    sample = {
        "date": "2026-12-22",
        "prevDate": "2026-12-21",
        "hasData": True,
        "summary": {"addPos": {"c": 1, "a": 1.0}},
        "seats": {},
    }

    async def _get_user(username):
        return users.get(username)

    client = TestClient(app)
    with ExitStack() as stack:
        stack.enter_context(patch("api.dependencies.auth_service.get_current_user", side_effect=_get_user))
        stack.enter_context(patch("api.dependencies.matches_active_session", return_value=True))
        stack.enter_context(patch("api.dependencies.VipService.calculate_effective_vip_level", AsyncMock(side_effect=lambda u: int(u.get("vip_level") or 0))))
        stack.enter_context(patch("core.limiter.limiter.enabled", False))
        stack.enter_context(patch("api.routes.lhb_yyb.lhb_yyb_service.get_hot_money_fund8_behavior", AsyncMock(return_value=sample)))

        assert client.get("/api/v1/lhb/hot-money/fund8-behavior?date=2026-12-22").status_code == 401
        assert client.get(
            "/api/v1/lhb/hot-money/fund8-behavior?date=2026-12-22",
            headers={"Authorization": f"Bearer {tokens['u_vip1']}"},
        ).status_code == 403

        resp = client.get(
            "/api/v1/lhb/hot-money/fund8-behavior?date=2026-12-22",
            headers={"Authorization": f"Bearer {tokens['u_vip3']}"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        assert body["data"]["hasData"] is True
        assert body["data"]["prevDate"] == "2026-12-21"

        bad = client.get(
            "/api/v1/lhb/hot-money/fund8-behavior?date=bad-date",
            headers={"Authorization": f"Bearer {tokens['u_vip3']}"},
        )
        assert bad.status_code == 400
    dashboard_cache.delete_prefix("lhb_fund8_")
