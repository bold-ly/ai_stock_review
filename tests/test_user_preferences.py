"""用户个性化偏好持久化单元测试：鉴权拦截、参数校验、用户隔离与局部合并更新。"""
import os
import sys
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import ValidationError

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api", "stock_ai_system")))

from core.auth_middleware import _is_whitelisted
from models.user import UserPreferencesUpdateRequest
from services.auth_service import AuthService


def test_preferences_endpoints_require_auth():
    assert _is_whitelisted("/api/v1/auth/preferences", "GET") is False
    assert _is_whitelisted("/api/v1/auth/preferences", "PUT") is False


def test_preferences_request_validation_and_normalization():
    req = UserPreferencesUpdateRequest(
        favorite_menus=["/dashboard", "invalid-path", "/watchlist", "/dashboard", "  /macro-data  "],
        recent_stocks=[
            {"code": "sh600519", "name": "贵州茅台"},
            {"code": "600519.SH", "name": "重复应去重"},
            {"code": "000001.SZ", "name": "平安银行"},
        ],
    )
    assert req.favorite_menus == ["/dashboard", "/watchlist", "/macro-data"]
    assert [(s.code, s.name) for s in req.recent_stocks] == [
        ("600519", "贵州茅台"),
        ("000001", "平安银行"),
    ]

    with pytest.raises(ValidationError):
        UserPreferencesUpdateRequest(recent_stocks=[{"code": "bad", "name": "无效"}])


@pytest.mark.asyncio
async def test_preferences_user_isolation_and_partial_merge(monkeypatch):
    store = {}

    async def fake_get(user_id: int):
        return store.get(int(user_id))

    async def fake_upsert(user_id: int, prefs: dict):
        store[int(user_id)] = prefs
        return True

    mock_db = MagicMock()
    mock_db.get_user_preferences = AsyncMock(side_effect=fake_get)
    mock_db.upsert_user_preferences = AsyncMock(side_effect=fake_upsert)
    monkeypatch.setattr(AuthService, "_db", property(lambda self: mock_db))

    svc = AuthService()

    # 用户 1 初始无记录
    init_u1 = await svc.get_user_preferences(1)
    assert init_u1 == {
        "has_record": False,
        "favorite_menus": [],
        "recent_stocks": [],
        "extra": {},
    }

    # 用户 1 保存常用直达与最近个股
    res_u1 = await svc.update_user_preferences(
        1,
        {
            "favorite_menus": ["/watchlist", "/leader-echelon"],
            "recent_stocks": [{"code": "600519", "name": "贵州茅台"}],
        },
    )
    assert res_u1["success"] is True
    assert res_u1["data"]["has_record"] is True
    assert res_u1["data"]["favorite_menus"] == ["/watchlist", "/leader-echelon"]

    # 用户 2 完全隔离，不受用户 1 影响
    init_u2 = await svc.get_user_preferences(2)
    assert init_u2["has_record"] is False
    assert init_u2["favorite_menus"] == []

    # 用户 1 仅更新 favorite_menus 时，保留既有 recent_stocks
    res_u1_partial = await svc.update_user_preferences(1, {"favorite_menus": ["/dashboard"]})
    assert res_u1_partial["success"] is True
    assert res_u1_partial["data"]["favorite_menus"] == ["/dashboard"]
    assert res_u1_partial["data"]["recent_stocks"] == [{"code": "600519", "name": "贵州茅台"}]
