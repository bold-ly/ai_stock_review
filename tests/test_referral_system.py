"""
阶段二：推荐拉新核心业务、防白嫖风控与配额隔离单元测试
"""
import os
import sys
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api", "stock_ai_system")))

from core.cache_utils import slider_pass_cache
from core.security import create_access_token, hash_password
from main import app
from services.ai_guard import consume_ai_quota
from services.auth_service import AuthService
from services.referral_service import ReferralService
from services.vip_service import VipService


def _issue_slider_token(token: str = "tok_test_1") -> str:
    slider_pass_cache.set(f"sp_{token}", True, ttl_seconds=120)
    return token


def _make_referral_db():
    db = MagicMock()
    db.get_user_by_username = AsyncMock(return_value=None)
    db.get_user_by_phone = AsyncMock(return_value=None)
    db.get_user_by_email = AsyncMock(return_value=None)
    db.get_user_by_login = AsyncMock(return_value=None)
    db.get_user_by_id = AsyncMock(return_value=None)
    db.get_user_by_referral_code = AsyncMock(return_value=None)
    db.ensure_user_referral_code = AsyncMock(return_value="CODE8888")
    db.create_user = AsyncMock(return_value=202)
    db.update_user = AsyncMock(return_value=True)
    db.record_login = AsyncMock(return_value=True)
    db.log_user_activity = AsyncMock(return_value=True)
    db.get_and_use_sms_code = AsyncMock(return_value="ok")
    db.has_phone_claimed_trial = AsyncMock(return_value=False)
    db.grant_new_user_trial = AsyncMock(return_value={})
    db.create_pending_referral_tx = AsyncMock(return_value={"success": True, "status": "pending"})
    db.activate_referral_reward_tx = AsyncMock(
        return_value={"success": True, "inviter_reward_days": 7, "invitee_reward_days": 3}
    )
    db.list_user_referral_records = AsyncMock(
        return_value={
            "rewarded_count": 1,
            "total_reward_days": 7,
            "records": [
                {
                    "id": 1,
                    "status": "rewarded",
                    "inviter_reward_days": 7,
                    "created_at": datetime(2026, 12, 24, 8, 0, 0),
                    "rewarded_at": datetime(2026, 12, 24, 8, 1, 0),
                    "invitee_phone": "13912345678",
                    "invitee_username": "user_13912345678",
                }
            ],
        }
    )
    db.get_referral_config = AsyncMock(
        return_value={
            "enabled": True,
            "inviter_reward_days": 7,
            "invitee_reward_days": 3,
            "max_rewards_per_user": 12,
            "ip_daily_limit": 2,
            "inviter_cooldown_hours": 24,
            "bind_grace_hours": 24,
            "gift_vip3_daily_quota": 20,
        }
    )
    return db


def test_virtual_carrier_phones_rejected_and_sms_login_requires_slider():
    client = TestClient(app)
    for prefix in ("170", "171", "162", "165", "167"):
        res_reg = client.post(
            "/api/v1/auth/register",
            json={
                "username": f"{prefix}12345678",
                "phone": f"{prefix}12345678",
                "sms_code": "123456",
                "password": "Password1",
                "slider_pass_token": "any",
                "agreed_terms": True,
            },
        )
        assert res_reg.status_code == 422

        res_sms = client.post(
            "/api/v1/auth/login-sms",
            json={
                "phone": f"{prefix}12345678",
                "code": "123456",
                "slider_pass_token": "any",
                "agreed_terms": True,
            },
        )
        assert res_sms.status_code == 422

    # register 与 login-sms 缺失 slider_pass_token 必须返回 422
    res_reg_no_slider = client.post(
        "/api/v1/auth/register",
        json={
            "username": "13800138000",
            "phone": "13800138000",
            "sms_code": "123456",
            "password": "Password1",
            "agreed_terms": True,
        },
    )
    assert res_reg_no_slider.status_code == 422

    res_no_slider = client.post(
        "/api/v1/auth/login-sms",
        json={"phone": "13800138000", "code": "123456", "agreed_terms": True},
    )
    assert res_no_slider.status_code == 422


@pytest.mark.asyncio
async def test_referral_check_minimal_disclosure(monkeypatch):
    svc = ReferralService()
    mock_db = _make_referral_db()
    monkeypatch.setattr(ReferralService, "_db", property(lambda self: mock_db))

    # 1. 不存在 -> valid=False
    r_missing = await svc.check_code_available("NOPE9999")
    assert r_missing == {"valid": False}

    # 2. 新注册未满 24h 冷却期 -> valid=False
    mock_db.get_user_by_referral_code = AsyncMock(
        return_value={"id": 10, "is_active": 1, "referral_disabled": 0, "age_seconds": 600}
    )
    assert await svc.check_code_available("COOL1234") == {"valid": False}

    # 3. 已过冷却期且正常 -> 仅返回 {"valid": True}，绝不返回用户信息
    mock_db.get_user_by_referral_code = AsyncMock(
        return_value={"id": 10, "username": "secret_user", "is_active": 1, "referral_disabled": 0, "age_seconds": 90000}
    )
    res_ok = await svc.check_code_available("GOOD1234")
    assert res_ok == {"valid": True}


@pytest.mark.asyncio
async def test_password_register_pending_and_first_login_activation(monkeypatch):
    auth_svc = AuthService()
    mock_db = _make_referral_db()
    inviter = {"id": 10, "is_active": 1, "referral_disabled": 0, "age_seconds": 100000}
    mock_db.get_user_by_referral_code = AsyncMock(return_value=inviter)
    monkeypatch.setattr(AuthService, "_db", property(lambda self: mock_db))
    monkeypatch.setattr(ReferralService, "_db", property(lambda self: mock_db))

    # 1. 手动输入无效推荐码 -> 不消耗短信验证码、不建账号
    mock_db.get_user_by_referral_code = AsyncMock(return_value=None)
    tok_reg_1 = _issue_slider_token("reg_tok_bad")
    r_bad = await auth_svc.register(
        username="13900139001",
        password="Password1",
        phone="13900139001",
        sms_code="654321",
        invite_code="BADCODE1",
        slider_pass_token=tok_reg_1,
        agreed_terms=True,
        ip_address="198.51.100.1",
    )
    assert r_bad["success"] is False
    mock_db.get_and_use_sms_code.assert_not_awaited()
    mock_db.create_user.assert_not_awaited()

    # 2. 有效推荐码注册 -> 写入 pending，不直接发奖
    mock_db.get_user_by_referral_code = AsyncMock(return_value=inviter)
    tok_reg_2 = _issue_slider_token("reg_tok_ok")
    r_reg = await auth_svc.register(
        username="13900139001",
        password="Password1",
        phone="13900139001",
        sms_code="654321",
        invite_code="GOOD1234",
        slider_pass_token=tok_reg_2,
        agreed_terms=True,
        ip_address="198.51.100.1",
    )
    assert r_reg["success"] is True
    mock_db.create_pending_referral_tx.assert_awaited_once()
    mock_db.activate_referral_reward_tx.assert_not_awaited()

    # 3. 首次登录 -> 激活推荐奖励并重新拉取延长后的用户信息
    extended_expire = (datetime.utcnow() + timedelta(days=10)).strftime("%Y-%m-%d %H:%M:%S")
    login_row = {
        "id": 202,
        "username": "13900139001",
        "phone": "13900139001",
        "password_hash": hash_password("Password1"),
        "is_active": 1,
        "vip_level": 0,
        "trial_vip_level": 3,
        "trial_expire_at": extended_expire,
        "trial_claimed": 1,
        "referral_code": "NEWU2345",
    }
    mock_db.get_user_by_login = AsyncMock(return_value=dict(login_row))
    mock_db.get_user_by_username = AsyncMock(return_value=dict(login_row))
    r_login = await auth_svc.login("13900139001", "Password1", ip_address="198.51.100.1")
    assert r_login["success"] is True
    mock_db.activate_referral_reward_tx.assert_awaited_once()
    assert datetime.fromisoformat(r_login["user"]["trial_expire_at"]) == datetime.fromisoformat(extended_expire).replace(tzinfo=UTC)


@pytest.mark.asyncio
@pytest.mark.parametrize("eligible", [False, True])
async def test_password_registration_distinguishes_automatic_referral(monkeypatch, eligible):
    db = _make_referral_db()
    if eligible:
        db.get_user_by_referral_code.return_value = {"id": 11, "is_active": 1, "age_seconds": 100000}
    monkeypatch.setattr(AuthService, "_db", property(lambda self: db))
    monkeypatch.setattr(ReferralService, "_db", property(lambda self: db))
    result = await AuthService().register(
        username="qr_registration", password="Password1", phone="13800000101", sms_code="123456",
        invite_code="CODE2345", invite_source="auto", slider_pass_token=_issue_slider_token("auto_pwd"),
        agreed_terms=True, ip_address="192.0.2.1",
    )
    assert result["success"]
    assert db.create_pending_referral_tx.await_count == int(eligible)


@pytest.mark.asyncio
async def test_sms_auto_register_manual_vs_auto_invite_and_ledger_block(monkeypatch):
    slider_pass_cache.clear()
    auth_svc = AuthService()
    mock_db = _make_referral_db()
    monkeypatch.setattr(AuthService, "_db", property(lambda self: mock_db))
    monkeypatch.setattr(ReferralService, "_db", property(lambda self: mock_db))

    # 1. 手动输入无效推荐码 -> 阻断创建用户
    tok1 = _issue_slider_token("sms_tok_1")
    r_manual_bad = await auth_svc.login_by_sms(
        phone="13800138001",
        code="123456",
        ip_address="198.51.100.2",
        slider_pass_token=tok1,
        invite_code="BADCODE",
        invite_source="manual",
        agreed_terms=True,
    )
    assert r_manual_bad["success"] is False
    mock_db.create_user.assert_not_awaited()

    # 2. URL 自动带入无效推荐码 -> 静默忽略，照常注册登录
    tok2 = _issue_slider_token("sms_tok_2")
    created_user = {
        "id": 202,
        "username": "user_13800138002",
        "phone": "13800138002",
        "password_hash": hash_password("rand"),
        "is_active": 1,
        "vip_level": 0,
        "trial_vip_level": 3,
        "trial_expire_at": (datetime.utcnow() + timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S"),
        "trial_claimed": 1,
    }
    mock_db.get_user_by_phone = AsyncMock(side_effect=[None, created_user])
    r_auto_bad = await auth_svc.login_by_sms(
        phone="13800138002",
        code="123456",
        ip_address="198.51.100.2",
        slider_pass_token=tok2,
        invite_code="STALECODE",
        invite_source="auto",
        agreed_terms=True,
    )
    assert r_auto_bad["success"] is True
    mock_db.create_user.assert_awaited_once()
    mock_db.activate_referral_reward_tx.assert_not_awaited()

    # 3. 历史手机号台账已领取过试用（如换绑释放后的旧号重注）-> 不再发 7 天试用
    mock_db.create_user.reset_mock()
    mock_db.grant_new_user_trial.reset_mock()
    tok3 = _issue_slider_token("sms_tok_3")
    no_trial_user = {
        "id": 203,
        "username": "user_13800138003",
        "phone": "13800138003",
        "password_hash": hash_password("rand"),
        "is_active": 1,
        "vip_level": 0,
        "trial_vip_level": 0,
        "trial_expire_at": None,
        "trial_claimed": 1,
    }
    mock_db.get_user_by_phone = AsyncMock(side_effect=[None, no_trial_user])
    r_reused_phone = await auth_svc.login_by_sms(
        phone="13800138003",
        code="123456",
        ip_address="198.51.100.2",
        slider_pass_token=tok3,
        agreed_terms=True,
    )
    assert r_reused_phone["success"] is True
    mock_db.grant_new_user_trial.assert_awaited_once_with(202)
    assert r_reused_phone["user"]["trial_expire_at"] is None


def test_referral_routes_auth_isolation_and_bind(monkeypatch):
    slider_pass_cache.clear()
    client = TestClient(app)

    # 未登录访问受保护推荐接口 -> 401
    assert client.get("/api/v1/auth/referral/info").status_code == 401
    assert (
        client.post(
            "/api/v1/auth/referral/bind",
            json={"invite_code": "GOOD1234", "slider_pass_token": "tok"},
        ).status_code
        == 401
    )

    mock_db = _make_referral_db()
    current_user = {
        "id": 50,
        "username": "13900001111",
        "phone": "13900001111",
        "phone_verified_at": datetime(2026, 12, 24, 8),
        "vip_level": 0,
        "trial_vip_level": 3,
        "trial_expire_at": (datetime.utcnow() + timedelta(days=7)).strftime("%Y-%m-%d %H:%M:%S"),
        "referral_code": "MYCODE88",
        "invited_by_user_id": None,
        "referral_disabled": 0,
        "age_seconds": 3600,
        "is_active": 1,
        "role": "user",
        "session_id": "sess_50",
    }
    mock_db.get_user_by_username = AsyncMock(return_value=current_user)
    mock_db.get_user_by_id = AsyncMock(return_value=current_user)
    mock_db.get_user_by_referral_code = AsyncMock(
        return_value={"id": 10, "referral_code": "GOOD1234", "is_active": 1}
    )

    monkeypatch.setattr(AuthService, "_db", property(lambda self: mock_db))
    monkeypatch.setattr(ReferralService, "_db", property(lambda self: mock_db))

    token = create_access_token({"sub": "13900001111", "user_id": 50, "session_id": "sess_50"})
    headers = {"Authorization": f"Bearer {token}"}

    # 获取个人推荐汇总，验证脱敏与补填窗口状态
    res_info = client.get("/api/v1/auth/referral/info", headers=headers)
    assert res_info.status_code == 200
    data = res_info.json()["data"]
    assert data["referral_code"] == "MYCODE88"
    assert data["can_bind_referral"] is True
    assert data["records"][0]["invitee_display"] == "139****5678"
    mock_db.list_user_referral_records.side_effect = RuntimeError("isolated DB unavailable")
    assert client.get("/api/v1/auth/referral/info", headers=headers).status_code == 503
    mock_db.list_user_referral_records.side_effect = None

    # 补填无效滑块 -> 400
    res_bad_slider = client.post(
        "/api/v1/auth/referral/bind",
        json={"invite_code": "GOOD1234", "slider_pass_token": "expired_tok"},
        headers=headers,
    )
    assert res_bad_slider.status_code == 400

    # 合法滑块 + 补填成功 -> 200
    tok = _issue_slider_token("bind_tok_ok")
    res_bind = client.post(
        "/api/v1/auth/referral/bind",
        json={"invite_code": "GOOD1234", "slider_pass_token": tok},
        headers=headers,
    )
    assert res_bind.status_code == 200
    assert res_bind.json()["success"] is True


@pytest.mark.asyncio
async def test_gift_vip3_vs_paid_vip3_ai_quota_isolation(monkeypatch):
    VipService.invalidate_gift_quota_cache()
    vip_quotas = {0: 5, 1: 20, 2: 50, 3: 100}
    now = datetime.utcnow()

    mock_db = _make_referral_db()
    monkeypatch.setattr("stock_ai_system.db_manager_async.get_async_db", lambda: mock_db)

    # 1. 新人试用或推荐获赠 VIP3（paid_vip_expire_at 为空）-> 仅享 20 次/天
    gift_user = {
        "id": 1,
        "role": "user",
        "vip_level": 3,
        "original_vip_level": 3,
        "vip_expire_at": now + timedelta(days=7),
        "paid_vip_expire_at": None,
    }
    assert await VipService.resolve_ai_daily_quota(gift_user, 3, vip_quotas) == 20

    # 2. 休市日免费提权的 VIP0 -> 仅享 20 次/天
    holiday_vip0 = {"id": 2, "role": "user", "vip_level": 3, "original_vip_level": 0, "paid_vip_expire_at": None}
    assert await VipService.resolve_ai_daily_quota(holiday_vip0, 3, vip_quotas) == 20

    # 3. 付费/卡密 VIP3（paid_vip_expire_at 未过期）-> 享 100 次/天
    paid_vip3 = {
        "id": 3,
        "role": "user",
        "vip_level": 3,
        "original_vip_level": 3,
        "vip_expire_at": now + timedelta(days=365),
        "paid_vip_expire_at": now + timedelta(days=365),
    }
    assert await VipService.resolve_ai_daily_quota(paid_vip3, 3, vip_quotas) == 100

    # 4. 在期付费 VIP2 休市日/推荐提权到 VIP3 -> 不低于 VIP2 的 50 次/天
    paid_vip2 = {
        "id": 4,
        "role": "user",
        "vip_level": 3,
        "original_vip_level": 2,
        "vip_expire_at": now + timedelta(days=30),
        "paid_vip_expire_at": now + timedelta(days=30),
    }
    assert await VipService.resolve_ai_daily_quota(paid_vip2, 3, vip_quotas) == 50

    # 5. 验证 consume_ai_quota 真实路由使用 20 作为扣减上限
    class _QuotaCursor:
        def __init__(self):
            self.last_params = None
            self.rowcount = 1

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def execute(self, sql, params=None):
            self.last_params = params

    class _QuotaConn:
        def __init__(self):
            self.cur = _QuotaCursor()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        def cursor(self):
            return self.cur

        async def commit(self):
            return None

    conn = _QuotaConn()
    mock_db.pool = MagicMock()
    mock_db.pool.acquire = MagicMock(return_value=conn)

    with patch("services.ai_guard.get_async_db", return_value=mock_db), \
         patch("services.vip_service.VipService.calculate_effective_vip_level", AsyncMock(return_value=3)), \
         patch("services.ai_token_budget.get_effective_ai_runtime_config", AsyncMock(return_value={"vip_quotas": vip_quotas})):
        allowed, limit, _ = await consume_ai_quota(gift_user, scope="global")
    assert allowed is True
    assert limit == 20
    assert conn.cur.last_params[-1] == 20
