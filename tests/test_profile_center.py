"""个人中心升级接口与安全隔离测试：安全日志隔离/脱敏、头像上传校验、资料清除邮箱。"""
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
STOCK_API = ROOT / "stock_api"
if str(STOCK_API) not in sys.path:
    sys.path.insert(0, str(STOCK_API))

from api.routes import auth as auth_route
from api.routes.auth import _get_current_user
from services import auth_service as auth_service_module
from main import app


def test_security_logs_require_auth_and_isolate_by_current_user():
    client = TestClient(app)
    assert client.get("/api/v1/auth/security/logs").status_code == 401

    app.dependency_overrides[_get_current_user] = lambda: {
        "id": 77,
        "username": "u77",
        "last_login_at": "2026-12-25 11:00:00",
    }
    try:
        mock_db = AsyncMock()
        mock_db.get_user_security_logs = AsyncMock(return_value=[
            {
                "id": 1,
                "action_type": "login",
                "ip_address": "192.168.10.25",
                "status": "success",
                "detail": "",
                "created_at": "2026-12-25 11:00:00",
            },
            {
                "id": 2,
                "action_type": "password_update",
                "ip_address": "10.0.0.8",
                "status": "success",
                "detail": "",
                "created_at": "2026-12-25 10:30:00",
            },
        ])
        with patch.object(auth_service_module, "get_async_db", return_value=mock_db):
            resp = client.get("/api/v1/auth/security/logs?limit=10")

        assert resp.status_code == 200
        body = resp.json()
        assert body["success"] is True
        mock_db.get_user_security_logs.assert_awaited_once_with(77, limit=10)
        logs = body["data"]["logs"]
        assert logs[0]["action_label"] == "账号登录"
        assert logs[0]["ip_masked"] == "192.168.*.*"
        assert "192.168.10.25" not in str(body)
        assert logs[1]["action_label"] == "修改登录密码"
    finally:
        app.dependency_overrides.clear()


def test_avatar_upload_rejects_svg_oversized_and_bad_magic_bytes(tmp_path, monkeypatch):
    client = TestClient(app)
    app.dependency_overrides[_get_current_user] = lambda: {"id": 88, "username": "u88"}
    try:
        monkeypatch.chdir(tmp_path)
        svg_resp = client.post(
            "/api/v1/auth/avatar",
            files={"file": ("xss.svg", b"<svg onload=alert(1)/>", "image/svg+xml")},
        )
        assert svg_resp.status_code == 400

        fake_png_resp = client.post(
            "/api/v1/auth/avatar",
            files={"file": ("fake.png", b"not-a-real-png-header", "image/png")},
        )
        assert fake_png_resp.status_code == 400

        big_resp = client.post(
            "/api/v1/auth/avatar",
            files={"file": ("big.png", b"\x89PNG\r\n\x1a\n" + b"0" * (2 * 1024 * 1024 + 10), "image/png")},
        )
        assert big_resp.status_code == 400

        valid_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
        mock_db = AsyncMock()
        mock_db.save_user_avatar = AsyncMock(return_value=True)
        with patch.object(auth_service_module, "get_async_db", return_value=mock_db):
            ok_resp = client.post(
                "/api/v1/auth/avatar",
                files={"file": ("ok.png", valid_png, "image/png")},
            )
        assert ok_resp.status_code == 200
        url = ok_resp.json()["data"]["url"]
        assert url.startswith("/api/v1/auth/avatars/") and url.endswith(".png")
        assert not (tmp_path / "uploads").exists()
        mock_db.save_user_avatar.assert_awaited_once()
        kw = mock_db.save_user_avatar.await_args.kwargs
        assert kw["user_id"] == 88
        assert kw["username"] == "u88"
        assert kw["content_type"] == "image/png"
        assert kw["image_data"] == valid_png
        assert kw["avatar_url"] == url
    finally:
        app.dependency_overrides.clear()


def test_avatar_fetch_from_db_returns_binary_with_security_headers():
    client = TestClient(app)
    avatar_key = "a" * 32 + ".png"
    valid_png = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    mock_db = AsyncMock()
    mock_db.get_user_avatar_by_key = AsyncMock(return_value={
        "content_type": "image/png",
        "image_data": valid_png,
    })

    # 非法 key / 路径穿越直接拦截为 404 或 401
    assert client.get("/api/v1/auth/avatars/not-valid-key.png").status_code == 404
    assert client.get("/api/v1/auth/avatars/../../admin/stats").status_code == 401

    with patch.object(auth_service_module, "get_async_db", return_value=mock_db):
        resp = client.get(f"/api/v1/auth/avatars/{avatar_key}")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"
    assert resp.headers["x-content-type-options"] == "nosniff"
    assert resp.content == valid_png
    mock_db.get_user_avatar_by_key.assert_awaited_once_with(avatar_key)


def test_update_me_supports_clearing_email_and_blocks_direct_phone():
    client = TestClient(app)
    app.dependency_overrides[_get_current_user] = lambda: {"id": 99, "username": "u99"}
    try:
        mock_db = AsyncMock()
        with patch.object(auth_service_module, "get_async_db", return_value=mock_db):
            phone_resp = client.put("/api/v1/auth/me", json={"phone": "13800138000"})
        assert phone_resp.status_code == 400

        with patch.object(auth_route.auth_service, "update_user", AsyncMock(return_value=True)) as mock_upd, \
             patch.object(auth_route.auth_service, "get_current_user", AsyncMock(return_value={
                 "id": 99, "username": "u99", "nickname": "阿宝", "email": None
             })):
            ok_resp = client.put("/api/v1/auth/me", json={"nickname": " 阿宝 ", "email": ""})

        assert ok_resp.status_code == 200
        mock_upd.assert_awaited_once_with("u99", {"nickname": "阿宝", "email": None})
    finally:
        app.dependency_overrides.clear()
