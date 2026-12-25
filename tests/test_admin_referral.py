"""
阶段四：管理员推荐拉新配置与风控作废扣回单元测试
"""
import os
import sys
from unittest.mock import AsyncMock, MagicMock

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api", "stock_ai_system")))

from core.security import create_access_token
from main import app
from services.auth_service import AuthService
from services.vip_service import VipService


def test_admin_referral_routes_auth_and_actions(monkeypatch):
    client = TestClient(app)

    # 1. 未登录 -> 401
    assert client.get("/api/v1/admin/referral-config").status_code == 401
    assert client.get("/api/v1/admin/referral-records").status_code == 401

    regular_user = {
        "id": 101,
        "username": "regular_u",
        "is_admin": False,
        "role": "user",
        "session_id": "sess_reg",
    }
    admin_user = {
        "id": 1,
        "username": "admin_u",
        "is_admin": True,
        "role": "admin",
        "session_id": "sess_adm",
    }

    mock_db = MagicMock()
    mock_db.get_user_by_username = AsyncMock(
        side_effect=lambda name: admin_user if name == "admin_u" else regular_user
    )
    mock_db.get_referral_config = AsyncMock(
        return_value={
            "enabled": True,
            "inviter_reward_days": 7,
            "invitee_reward_days": 3,
            "max_rewards_per_user": 12,
            "ip_daily_limit": 2,
            "inviter_cooldown_hours": 24,
            "bind_grace_hours": 24,
            "gift_vip3_daily_quota": 20,
            "updated_by": "system",
            "updated_at": "2026-12-24 12:00:00",
        }
    )
    mock_db.save_referral_config = AsyncMock(
        return_value={
            "enabled": True,
            "inviter_reward_days": 10,
            "invitee_reward_days": 5,
            "max_rewards_per_user": 20,
            "ip_daily_limit": 3,
            "inviter_cooldown_hours": 12,
            "bind_grace_hours": 48,
            "gift_vip3_daily_quota": 30,
            "updated_by": "admin_u",
            "updated_at": "2026-12-24 17:20:00",
        }
    )
    mock_db.list_admin_referral_records = AsyncMock(
        return_value={
            "total": 1,
            "list": [
                {
                    "id": 9,
                    "inviter_user_id": 10,
                    "invitee_user_id": 20,
                    "referral_code": "ABCD2345",
                    "bind_source": "sms",
                    "status": "rewarded",
                    "inviter_reward_days": 7,
                    "invitee_reward_days": 3,
                    "reward_ip": "198.51.100.1",
                    "revoke_reason": "",
                    "created_at": "2026-12-24 10:00:00",
                    "rewarded_at": "2026-12-24 10:00:01",
                    "revoked_at": None,
                }
            ],
        }
    )
    mock_db.revoke_referral_reward_tx = AsyncMock(
        return_value={
            "success": True,
            "inviter_user_id": 10,
            "deducted_days": 604771 / 86400,
            "revocation_details": {
                "legacy_untracked": False,
                "inviter": {"deducted_seconds": 604771},
                "invitee": {"deducted_seconds": 259200},
            },
            "violation_count": 3,
            "referral_disabled": True,
        }
    )

    monkeypatch.setattr(AuthService, "_db", property(lambda self: mock_db))
    monkeypatch.setattr("services.admin_service.get_async_db", lambda: mock_db)

    reg_headers = {
        "Authorization": f"Bearer {create_access_token({'sub': 'regular_u', 'user_id': 101, 'session_id': 'sess_reg'})}"
    }
    adm_headers = {
        "Authorization": f"Bearer {create_access_token({'sub': 'admin_u', 'user_id': 1, 'session_id': 'sess_adm'})}"
    }

    # 2. 普通用户越权 -> 403
    assert client.get("/api/v1/admin/referral-config", headers=reg_headers).status_code == 403
    assert client.put("/api/v1/admin/referral-config", json={}, headers=reg_headers).status_code == 403
    assert client.get("/api/v1/admin/referral-records", headers=reg_headers).status_code == 403
    assert client.post("/api/v1/admin/referral-records/9/revoke", json={"reason": "test"}, headers=reg_headers).status_code == 403

    # 3. 管理员读取与更新配置 -> 200 且立即刷新缓存
    res_get_cfg = client.get("/api/v1/admin/referral-config", headers=adm_headers)
    assert res_get_cfg.status_code == 200
    assert res_get_cfg.json()["data"]["inviter_reward_days"] == 7

    invalid_put = client.put(
        "/api/v1/admin/referral-config",
        json={
            "enabled": True,
            "inviter_reward_days": 10,
            "invitee_reward_days": 5,
            "max_rewards_per_user": 20,
            "ip_daily_limit": 3,
            "inviter_cooldown_hours": 12,
            "bind_grace_hours": 48,
            "gift_vip3_daily_quota": 30,
            "unexpected": 1,
        },
        headers=adm_headers,
    )
    assert invalid_put.status_code == 422

    called_invalidate = []
    monkeypatch.setattr(VipService, "invalidate_gift_quota_cache", classmethod(lambda cls: called_invalidate.append(True)))
    res_put_cfg = client.put(
        "/api/v1/admin/referral-config",
        json={
            "enabled": True,
            "inviter_reward_days": 10,
            "invitee_reward_days": 5,
            "max_rewards_per_user": 20,
            "ip_daily_limit": 3,
            "inviter_cooldown_hours": 12,
            "bind_grace_hours": 48,
            "gift_vip3_daily_quota": 30,
        },
        headers=adm_headers,
    )
    assert res_put_cfg.status_code == 200
    assert res_put_cfg.json()["data"]["gift_vip3_daily_quota"] == 30
    assert len(called_invalidate) == 1

    # 4. 管理员查询推荐流水与作废扣回
    res_list = client.get("/api/v1/admin/referral-records?status=rewarded", headers=adm_headers)
    assert res_list.status_code == 200
    assert res_list.json()["data"]["total"] == 1

    res_revoke = client.post(
        "/api/v1/admin/referral-records/9/revoke",
        json={"reason": "异常批量接码"},
        headers=adm_headers,
    )
    assert res_revoke.status_code == 200
    assert res_revoke.json()["data"]["referral_disabled"] is True
    assert "6 天 23 小时 59 分 31 秒" in res_revoke.json()["message"]
    assert res_revoke.json()["data"]["revocation_details"]["invitee"]["deducted_seconds"] == 259200
    mock_db.revoke_referral_reward_tx.assert_awaited_once_with(9, reason="异常批量接码", operator="admin_u")

    # 重复/无效记录作废 -> 400
    mock_db.revoke_referral_reward_tx = AsyncMock(return_value={"success": False, "reason": "invalid_status"})
    res_revoke_fail = client.post(
        "/api/v1/admin/referral-records/9/revoke",
        json={"reason": "重复操作"},
        headers=adm_headers,
    )
    assert res_revoke_fail.status_code == 400
