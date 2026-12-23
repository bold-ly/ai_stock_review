"""卡密核销安全性与防降级逻辑单元测试"""
import sys
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "stock_api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))
if str(API_DIR / "stock_ai_system") not in sys.path:
    sys.path.insert(0, str(API_DIR / "stock_ai_system"))

from services.auth_service import AuthService
from stock_ai_system.db_manager_async import AsyncDatabaseManager


@pytest.mark.asyncio
async def test_redeem_cdk_normalizes_code_and_blocks_downgrade():
    svc = AuthService()
    mock_db = MagicMock()
    mock_db.get_cdk_by_code = AsyncMock(return_value={"id": 1, "vip_level": 1, "duration_days": 30, "is_used": 0})
    mock_db.get_user_by_username = AsyncMock(return_value={"id": 10, "username": "u1", "vip_expire_at": "2099-01-01 00:00:00"})
    mock_db.redeem_cdk_transaction = AsyncMock(return_value={"success": False, "reason": "downgrade", "current_level": 3})

    with patch("services.auth_service.get_async_db", return_value=mock_db):
        res = await svc.redeem_cdk("u1", "  abcd1234ef567890  ")

    mock_db.get_cdk_by_code.assert_awaited_once_with("ABCD1234EF567890")
    assert res["success"] is False
    assert "VIP3" in res["message"]
    assert "降级" in res["message"]


@pytest.mark.asyncio
async def test_redeem_cdk_transaction_rollback_on_downgrade():
    db = AsyncDatabaseManager.__new__(AsyncDatabaseManager)
    future_expire = (datetime.now() + timedelta(days=30)).strftime("%Y-%m-%d %H:%M:%S")
    executed_sql = []

    cursor = AsyncMock()
    cursor.fetchone = AsyncMock(return_value={"vip_level": 3, "vip_expire_at": future_expire})
    cursor.execute = AsyncMock(side_effect=lambda sql, params=None: executed_sql.append(sql))
    cursor.__aenter__ = AsyncMock(return_value=cursor)
    cursor.__aexit__ = AsyncMock(return_value=False)

    conn = MagicMock()
    conn.begin = AsyncMock()
    conn.commit = AsyncMock()
    conn.rollback = AsyncMock()
    conn.cursor = MagicMock(return_value=cursor)
    conn.__aenter__ = AsyncMock(return_value=conn)
    conn.__aexit__ = AsyncMock(return_value=False)

    pool = MagicMock()
    pool.acquire = MagicMock(return_value=conn)
    db.pool = pool

    res = await db.redeem_cdk_transaction(10, "u1", {"id": 99, "vip_level": 1, "duration_days": 30}, future_expire)
    assert res == {"success": False, "reason": "downgrade", "current_level": 3}
    conn.rollback.assert_awaited_once()
    conn.commit.assert_not_awaited()
    assert not any("UPDATE vip_cdks" in s for s in executed_sql)
    assert not any("UPDATE users" in s for s in executed_sql)


@pytest.mark.asyncio
async def test_redeem_cdk_transaction_stacks_same_tier_and_upgrades_from_now():
    db = AsyncDatabaseManager.__new__(AsyncDatabaseManager)
    future_expire = datetime.now() + timedelta(days=10)
    captured_params = []

    async def _exec(sql, params=None):
        if "UPDATE users" in sql:
            captured_params.append(params)

    # Case 1: 同级 VIP2 未过期顺延叠加
    cursor1 = AsyncMock()
    cursor1.fetchone = AsyncMock(return_value={"vip_level": 2, "vip_expire_at": future_expire.strftime("%Y-%m-%d %H:%M:%S")})
    cursor1.rowcount = 1
    cursor1.execute = AsyncMock(side_effect=_exec)
    cursor1.__aenter__ = AsyncMock(return_value=cursor1)
    cursor1.__aexit__ = AsyncMock(return_value=False)

    conn1 = MagicMock()
    conn1.begin = AsyncMock()
    conn1.commit = AsyncMock()
    conn1.rollback = AsyncMock()
    conn1.cursor = MagicMock(return_value=cursor1)
    conn1.__aenter__ = AsyncMock(return_value=conn1)
    conn1.__aexit__ = AsyncMock(return_value=False)

    pool1 = MagicMock()
    pool1.acquire = MagicMock(return_value=conn1)
    db.pool = pool1

    res1 = await db.redeem_cdk_transaction(10, "u1", {"id": 1, "vip_level": 2, "duration_days": 30}, None)
    assert res1["success"] is True
    exp1 = datetime.fromisoformat(res1["vip_expire_at"])
    assert 38 <= (exp1 - datetime.now()).days <= 41

    # Case 2: VIP1 升 VIP3 从当前起算，避免低价天数折算成高等级
    cursor2 = AsyncMock()
    cursor2.fetchone = AsyncMock(return_value={"vip_level": 1, "vip_expire_at": (datetime.now() + timedelta(days=90)).strftime("%Y-%m-%d %H:%M:%S")})
    cursor2.rowcount = 1
    cursor2.execute = AsyncMock(side_effect=_exec)
    cursor2.__aenter__ = AsyncMock(return_value=cursor2)
    cursor2.__aexit__ = AsyncMock(return_value=False)

    conn2 = MagicMock()
    conn2.begin = AsyncMock()
    conn2.commit = AsyncMock()
    conn2.rollback = AsyncMock()
    conn2.cursor = MagicMock(return_value=cursor2)
    conn2.__aenter__ = AsyncMock(return_value=conn2)
    conn2.__aexit__ = AsyncMock(return_value=False)

    pool2 = MagicMock()
    pool2.acquire = MagicMock(return_value=conn2)
    db.pool = pool2

    res2 = await db.redeem_cdk_transaction(10, "u1", {"id": 2, "vip_level": 3, "duration_days": 30}, None)
    assert res2["success"] is True
    exp2 = datetime.fromisoformat(res2["vip_expire_at"])
    assert 29 <= (exp2 - datetime.now()).days <= 31


def test_redeem_cdk_route_has_rate_limit():
    from api.routes.auth import router
    route = next(r for r in router.routes if r.path == "/redeem-cdk")
    assert "POST" in route.methods
    assert "limiter" in str(route.endpoint.__globals__.get("limiter", "")) or hasattr(route.endpoint, "__wrapped__")


@pytest.mark.asyncio
async def test_member_plans_single_annual_and_redemptions_masked():
    from services.auth_service import MEMBER_PLANS

    assert len(MEMBER_PLANS) == 1
    plan = MEMBER_PLANS[0]
    assert plan["id"] == "vip3"
    assert plan["price"] == "99"
    assert plan["unit"] == "/年"
    assert plan["durationDays"] == 365

    svc = AuthService()
    mock_db = MagicMock()
    mock_db.get_user_cdk_redemptions = AsyncMock(
        return_value=[
            {"cdk_code": "A1B2C3D4E5F67890", "vip_level": 3, "duration_days": 365, "used_at": "2026-12-23 09:00:00"}
        ]
    )
    with patch("services.auth_service.get_async_db", return_value=mock_db):
        res = await svc.get_member_redemptions(user_id=42, limit=20)

    mock_db.get_user_cdk_redemptions.assert_awaited_once_with(user_id=42, limit=20)
    assert res["success"] is True
    assert res["data"][0]["masked_code"] == "A1B2****7890"
    assert res["data"][0]["duration_days"] == 365
    assert res["data"][0]["vip_name"] == "VIP3"


@pytest.mark.asyncio
async def test_member_info_non_vip_validity_not_permanent_and_has_ai_quota():
    svc = AuthService()
    mock_db = MagicMock()
    mock_db.get_user_by_username = AsyncMock(
        return_value={
            "id": 7,
            "username": "free_u",
            "phone": "13800138000",
            "email": "a@b.com",
            "vip_level": 0,
            "vip_expire_at": None,
            "trial_expire_at": None,
            "is_admin": False,
            "role": "user",
            "created_at": "2026-06-17 10:00:00",
        }
    )
    mock_db.get_user_ai_daily_used = AsyncMock(return_value=3)

    with (
        patch("services.auth_service.get_async_db", return_value=mock_db),
        patch("services.vip_service.VipService.is_trading_day_cached", AsyncMock(return_value=True)),
        patch("services.vip_service.VipService.calculate_effective_vip_level", AsyncMock(return_value=0)),
        patch(
            "services.ai_token_budget.get_effective_ai_runtime_config",
            AsyncMock(return_value={"vip_quotas": {0: 50, 1: 100, 2: 200, 3: 400}}),
        ),
    ):
        res = await svc.get_member_info("free_u")

    assert res["success"] is True
    data = res["data"]
    assert data["validity"] == "未开通"
    assert data["ai_quota"] == {
        "used": 3,
        "limit": 50,
        "unlimited": False,
        "vip0_limit": 50,
        "vip3_limit": 400,
    }
    assert data["is_holiday_boost"] is False


def test_member_redemptions_route_requires_auth():
    from fastapi.testclient import TestClient
    from main import app

    client = TestClient(app)
    assert client.get("/api/v1/auth/member/redemptions").status_code == 401


@pytest.mark.asyncio
async def test_member_info_admin_shows_admin_permanent_access():
    svc = AuthService()
    mock_db = MagicMock()
    mock_db.get_user_by_username = AsyncMock(
        return_value={
            "id": 1,
            "username": "admin_u",
            "phone": "15070557429",
            "email": "admin@example.com",
            "vip_level": 0,
            "vip_expire_at": None,
            "trial_expire_at": None,
            "is_admin": True,
            "role": "admin",
            "created_at": "2026-06-17 10:00:00",
        }
    )
    mock_db.get_user_ai_daily_used = AsyncMock(return_value=0)

    with (
        patch("services.auth_service.get_async_db", return_value=mock_db),
        patch("services.vip_service.VipService.is_trading_day_cached", AsyncMock(return_value=True)),
        patch("services.vip_service.VipService.calculate_effective_vip_level", AsyncMock(return_value=99)),
        patch(
            "services.ai_token_budget.get_effective_ai_runtime_config",
            AsyncMock(return_value={"vip_quotas": {0: 50, 1: 100, 2: 200, 3: 400}}),
        ),
    ):
        res = await svc.get_member_info("admin_u")

    assert res["success"] is True
    data = res["data"]
    assert data["is_admin"] is True
    assert data["vip_name"] == "管理员"
    assert data["user_level"] == "超级管理员"
    assert data["status_text"] == "全功能永久开放"
    assert data["validity"] == "永久"
    assert data["ai_quota"]["unlimited"] is True
    assert data["ai_quota"]["limit"] is None
