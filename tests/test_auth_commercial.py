"""商业化登录注册闭环单元测试：图形验证码、用途校验、注册短信核验、找回密码、换绑手机与服务端登出。"""
import os
import sys
from unittest.mock import AsyncMock, MagicMock

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api", "stock_ai_system")))

from core.auth_middleware import _is_whitelisted
from core.cache_utils import captcha_cache, login_fail_cache
from core.security import hash_password, verify_password
from services.auth_service import AuthService


def _make_mock_db():
    db = MagicMock()
    db.get_user_by_username = AsyncMock(return_value=None)
    db.get_user_by_phone = AsyncMock(return_value=None)
    db.get_user_by_email = AsyncMock(return_value=None)
    db.get_user_by_login = AsyncMock(return_value=None)
    db.create_user = AsyncMock(return_value=101)
    db.grant_new_user_trial = AsyncMock(return_value={})
    db.update_user = AsyncMock(return_value=True)
    db.record_login = AsyncMock(return_value=True)
    db.record_password_failure = AsyncMock(return_value=True)
    db.log_user_activity = AsyncMock(return_value=True)
    db.reserve_sms_challenge = AsyncMock(return_value=("ok", 1))
    db.finish_sms_challenge = AsyncMock(return_value=True)
    db.get_and_use_sms_code = AsyncMock(return_value="ok")
    db.revoke_user_session = AsyncMock(return_value=True)
    return db


def test_public_whitelist_includes_captcha_and_reset_not_logout():
    assert _is_whitelisted("/api/v1/auth/captcha", "GET") is True
    assert _is_whitelisted("/api/v1/auth/reset-password", "POST") is True
    assert _is_whitelisted("/api/v1/auth/logout", "POST") is False
    assert _is_whitelisted("/api/v1/auth/bind-phone", "POST") is False


def test_svg_captcha_is_single_use():
    captcha_cache.clear()
    cap = AuthService.generate_captcha()
    assert cap["image"].startswith("data:image/svg+xml;base64,")
    expected = captcha_cache.get(f"cap_{cap['captcha_id']}")
    assert expected and len(expected) == 4
    assert AuthService.verify_captcha(cap["captcha_id"], expected.lower()) is True
    # 第二次复用必须失效
    assert AuthService.verify_captcha(cap["captcha_id"], expected) is False


@pytest.mark.asyncio
async def test_login_triggers_captcha_after_two_failures(monkeypatch):
    login_fail_cache.clear()
    captcha_cache.clear()
    svc = AuthService()
    mock_db = _make_mock_db()
    mock_db.get_user_by_login = AsyncMock(
        return_value={
            "id": 1,
            "username": "13800138000",
            "password_hash": hash_password("Abc12345"),
            "is_active": 1,
            "failed_attempts": 0,
            "vip_level": 0,
        }
    )
    monkeypatch.setattr(AuthService, "_db", property(lambda self: mock_db))

    r1 = await svc.login("13800138000", "wrong1", ip_address="10.0.0.1")
    assert r1["success"] is False and r1.get("require_captcha") is False

    r2 = await svc.login("13800138000", "wrong2", ip_address="10.0.0.1")
    assert r2["success"] is False and r2.get("require_captcha") is True

    # 第3次即使密码正确，未传图形验证码也必须拦截
    r3 = await svc.login("13800138000", "Abc12345", ip_address="10.0.0.1")
    assert r3["success"] is False and r3.get("require_captcha") is True

    cap = AuthService.generate_captcha()
    cap_code = captcha_cache.get(f"cap_{cap['captcha_id']}")
    r4 = await svc.login(
        "13800138000",
        "Abc12345",
        ip_address="10.0.0.1",
        captcha_id=cap["captcha_id"],
        captcha_code=cap_code,
    )
    assert r4["success"] is True


@pytest.mark.asyncio
async def test_register_requires_terms_and_sms_code(monkeypatch):
    from core.cache_utils import slider_pass_cache

    svc = AuthService()
    mock_db = _make_mock_db()
    monkeypatch.setattr(AuthService, "_db", property(lambda self: mock_db))
    slider_pass_cache.clear()

    r_no_terms = await svc.register(
        username="13900139000",
        password="Password1",
        phone="13900139000",
        sms_code="654321",
        agreed_terms=False,
    )
    assert r_no_terms["success"] is False
    mock_db.create_user.assert_not_awaited()

    # 缺少滑块凭证必须拦截
    r_no_slider = await svc.register(
        username="13900139000",
        password="Password1",
        phone="13900139000",
        sms_code="654321",
        agreed_terms=True,
    )
    assert r_no_slider["success"] is False
    mock_db.create_user.assert_not_awaited()

    slider_pass_cache.set("sp_reg_tok_1", True, ttl_seconds=120)
    mock_db.get_and_use_sms_code = AsyncMock(return_value="invalid")
    r_bad_sms = await svc.register(
        username="13900139000",
        password="Password1",
        phone="13900139000",
        sms_code="000000",
        slider_pass_token="reg_tok_1",
        agreed_terms=True,
    )
    assert r_bad_sms["success"] is False
    mock_db.create_user.assert_not_awaited()

    slider_pass_cache.set("sp_reg_tok_2", True, ttl_seconds=120)
    mock_db.get_and_use_sms_code = AsyncMock(return_value="ok")
    r_ok = await svc.register(
        username="13900139000",
        password="Password1",
        phone="13900139000",
        sms_code="654321",
        slider_pass_token="reg_tok_2",
        agreed_terms=True,
    )
    assert r_ok["success"] is True
    mock_db.create_user.assert_awaited_once()


@pytest.mark.asyncio
async def test_send_sms_purpose_checks_and_captcha(monkeypatch):
    from core.config import settings

    captcha_cache.clear()
    svc = AuthService()
    mock_db = _make_mock_db()
    monkeypatch.setattr(AuthService, "_db", property(lambda self: mock_db))
    monkeypatch.setenv("DEBUG", "true")
    monkeypatch.delenv("SMS_USER", raising=False)
    monkeypatch.delenv("SMS_KEY", raising=False)
    monkeypatch.delenv("SMS_TEMPLATE_ID", raising=False)
    monkeypatch.setattr(settings, "SMS_USER", "")
    monkeypatch.setattr(settings, "SMS_KEY", "")
    monkeypatch.setattr(settings, "SMS_TEMPLATE_ID", "")

    # 图形验证码错误直接拦截
    r_bad_cap = await svc.send_sms("13800138000", purpose="register", captcha_id="bad", captcha_code="1234")
    assert r_bad_cap["success"] is False

    # 找回密码时未注册手机号被拒绝
    cap = AuthService.generate_captcha()
    code = captcha_cache.get(f"cap_{cap['captcha_id']}")
    r_reset_unreg = await svc.send_sms(
        "13800138000", purpose="reset_password", captcha_id=cap["captcha_id"], captcha_code=code
    )
    assert r_reset_unreg["success"] is False

    # 注册用途（未注册手机号 + DEBUG 模式无密钥）成功
    cap2 = AuthService.generate_captcha()
    code2 = captcha_cache.get(f"cap_{cap2['captcha_id']}")
    r_reg_ok = await svc.send_sms(
        "13800138000", purpose="register", captcha_id=cap2["captcha_id"], captcha_code=code2
    )
    assert r_reg_ok["success"] is False
    mock_db.reserve_sms_challenge.assert_not_awaited()


@pytest.mark.asyncio
async def test_reset_password_bind_phone_and_logout(monkeypatch):
    svc = AuthService()
    mock_db = _make_mock_db()
    user_row = {
        "id": 7,
        "username": "13800138000",
        "phone": "13800138000",
        "password_hash": hash_password("OldPass123"),
        "session_id": "sess_active_7",
    }
    mock_db.get_user_by_phone = AsyncMock(return_value=user_row)
    mock_db.get_user_by_username = AsyncMock(return_value=user_row)
    monkeypatch.setattr(AuthService, "_db", property(lambda self: mock_db))

    r_reset = await svc.reset_password("13800138000", "888888", "NewPass456")
    assert r_reset["success"] is True
    updated_payload = mock_db.update_user.await_args.args[1]
    assert verify_password("NewPass456", updated_payload["password_hash"]) is True
    assert updated_payload["session_id"] == ""

    # 换绑新手机号
    mock_db.get_user_by_phone = AsyncMock(return_value=None)
    r_bind = await svc.bind_phone("13800138000", "13911112222", "888888")
    assert r_bind["success"] is True and r_bind["phone"] == "13911112222"
    assert mock_db.update_user.await_args.args[1]["phone_verified_at"] is not None

    # 服务端主动登出吊销 session
    r_logout = await svc.logout("13800138000", session_id="sess_active_7")
    assert r_logout["success"] is True
    mock_db.revoke_user_session.assert_awaited_once_with("13800138000", "sess_active_7")


@pytest.mark.asyncio
async def test_send_sms_uses_sendcloud_md5_signature(monkeypatch):
    import hashlib
    import json
    import httpx
    from core.config import settings

    captcha_cache.clear()
    svc = AuthService()
    mock_db = _make_mock_db()
    monkeypatch.setattr(AuthService, "_db", property(lambda self: mock_db))
    monkeypatch.setenv("SMS_USER", "test_user")
    monkeypatch.setenv("SMS_KEY", "test_secret_key")
    monkeypatch.setenv("SMS_TEMPLATE_ID", "943090")
    monkeypatch.setattr(settings, "SMS_USER", "test_user")
    monkeypatch.setattr(settings, "SMS_KEY", "test_secret_key")
    monkeypatch.setattr(settings, "SMS_TEMPLATE_ID", "943090")

    captured = {}

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            return {"result": True, "statusCode": 200, "message": "请求成功"}

    class FakeAsyncClient:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, url, data=None, timeout=None):
            captured["url"] = url
            captured["data"] = dict(data or {})
            return FakeResponse()

    monkeypatch.setattr(httpx, "AsyncClient", FakeAsyncClient)

    cap = AuthService.generate_captcha()
    cap_code = captcha_cache.get(f"cap_{cap['captcha_id']}")
    res = await svc.send_sms(
        "15070557429",
        purpose="login",
        captcha_id=cap["captcha_id"],
        captcha_code=cap_code,
    )
    assert res["success"] is True
    sent = captured["data"]
    assert "smsKey" not in sent
    assert sent["templateId"] == "943090"
    sig = sent.pop("signature")
    expected_str = "test_secret_key&" + "&".join(f"{k}={sent[k]}" for k in sorted(sent.keys())) + "&test_secret_key"
    assert sig == hashlib.md5(expected_str.encode("utf-8")).hexdigest()
    assert json.loads(sent["vars"])["%code%"].isdigit()

    mock_db.finish_sms_challenge.assert_awaited_once_with(1, True)
    digest = mock_db.reserve_sms_challenge.await_args.args[3]
    assert digest == svc._sms_digest("15070557429", "login", "", json.loads(sent["vars"])["%code%"])


@pytest.mark.asyncio
async def test_sms_fails_closed_without_quota_reservation(monkeypatch):
    from core.config import settings

    mock_db = _make_mock_db()
    mock_db.reserve_sms_challenge.return_value = ("unavailable", None)
    monkeypatch.setattr(AuthService, "_db", property(lambda self: mock_db))
    monkeypatch.setattr(settings, "SMS_USER", "mock")
    monkeypatch.setattr(settings, "SMS_KEY", "mock")
    monkeypatch.setattr(settings, "SMS_TEMPLATE_ID", "123")
    gateway = MagicMock()
    monkeypatch.setattr("services.auth_service.httpx.AsyncClient", gateway)
    challenge = AuthService.generate_captcha()
    code = captcha_cache.get(f"cap_{challenge['captcha_id']}")
    assert not (await AuthService().send_sms("13000000000", "login", challenge["captcha_id"], code))["success"]
    gateway.assert_not_called()


@pytest.mark.asyncio
async def test_login_and_logout_require_session_write(monkeypatch):
    mock_db = _make_mock_db()
    mock_db.get_user_by_login.return_value = {"id": 1, "username": "qa", "password_hash": hash_password("Correct1")}
    mock_db.record_login.return_value = False
    mock_db.revoke_user_session.return_value = False
    monkeypatch.setattr(AuthService, "_db", property(lambda self: mock_db))
    service = AuthService()
    result = await service.login("qa", "Correct1")
    assert not result["success"] and result["unavailable"] and "token" not in result
    assert not (await service.logout("qa", "previous"))["success"]


@pytest.mark.asyncio
async def test_session_revocation_uses_db_state_and_login_contract(monkeypatch):
    from fastapi.testclient import TestClient
    from core.security import create_access_token, create_refresh_token
    from main import app

    mock_db = _make_mock_db()
    row = {"id": 1, "username": "qa", "session_id": "active"}
    mock_db.get_user_by_username.side_effect = lambda _: dict(row)
    mock_db.revoke_user_session.side_effect = lambda *_: row.update(session_id="") or True
    monkeypatch.setattr(AuthService, "_db", property(lambda self: mock_db))
    payload = {"sub": "qa", "user_id": 1, "session_id": "active"}
    refresh = {"refresh_token": create_refresh_token(payload)}
    headers = {"Authorization": f"Bearer {create_access_token(payload)}"}
    client = TestClient(app)
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200 and "session_id" not in me.json()["data"]
    assert client.post("/api/v1/auth/logout", headers=headers).status_code == 200
    for sid in ("", None, "new-device"):
        row["session_id"] = sid
        assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
        assert client.post("/api/v1/auth/refresh", json=refresh).status_code == 401

    monkeypatch.setattr(AuthService, "login", AsyncMock(return_value={
        "success": False, "require_captcha": True, "message": "用户名或密码错误",
    }))
    response = client.post("/api/v1/auth/login", json={"username": "qa", "password": "Wrong1"})
    assert response.status_code == 401
    assert response.json()["data"]["require_captcha"] is True


@pytest.mark.asyncio
async def test_sms_login_requires_explicit_agreement_before_consuming_code(monkeypatch):
    mock_db = _make_mock_db()
    monkeypatch.setattr(AuthService, "_db", property(lambda self: mock_db))
    assert not (await AuthService().login_by_sms("13000000000", "123456"))["success"]
    mock_db.get_and_use_sms_code.assert_not_awaited()


def test_slider_captcha_verify_and_single_use_pass_token():
    from core.cache_utils import slider_challenge_cache, slider_pass_cache

    slider_challenge_cache.clear()
    slider_pass_cache.clear()
    assert _is_whitelisted("/api/v1/auth/slider-captcha", "GET") is True
    assert _is_whitelisted("/api/v1/auth/slider-verify", "POST") is True

    cap = AuthService.generate_slider_captcha()
    assert cap["bg_image"].startswith("data:image/svg+xml;base64,")
    assert cap["piece_image"].startswith("data:image/svg+xml;base64,")
    challenge = slider_challenge_cache.get(f"sl_{cap['slider_id']}")
    assert challenge is not None
    target_x = challenge["target_x"]

    # 1. 瞬移耗时过短必须拒绝
    bad_speed = AuthService.verify_slider_captcha(cap["slider_id"], target_x, 30, [{"x": 0}, {"x": 20}, {"x": target_x}])
    assert bad_speed["success"] is False

    # 2. 重新生成并正常拖动通过
    cap2 = AuthService.generate_slider_captcha()
    target_x2 = slider_challenge_cache.get(f"sl_{cap2['slider_id']}")["target_x"]
    ok = AuthService.verify_slider_captcha(
        cap2["slider_id"],
        target_x2 + 2,
        450,
        [{"x": 0}, {"x": 30}, {"x": target_x2 + 2}],
    )
    assert ok["success"] is True and ok["pass_token"]

    # 3. 一次性凭证只能消费一次
    assert AuthService.consume_slider_pass_token(ok["pass_token"]) is True
    assert AuthService.consume_slider_pass_token(ok["pass_token"]) is False


def test_slider_captcha_multi_themes_and_shapes():
    import base64
    import random
    import xml.etree.ElementTree as ET
    from services.slider_svg_builder import (
        PIECE_SHAPES,
        build_slider_svg_pair,
        list_available_scenes,
    )

    scenes = list_available_scenes()
    assert len(scenes) >= 3
    assert len(PIECE_SHAPES) >= 8

    # 验证真实动物/风景图库与异形轮廓组合均可生成合法 SVG，且拼图块包含 clipPath 与 image
    seen_scenes = set()
    seen_shapes = set()
    for _ in range(36):
        cap = AuthService.generate_slider_captcha()
        seen_scenes.add(cap["scene"])
        seen_shapes.add(cap["shape"])
        bg_xml = base64.b64decode(cap["bg_image"].split(",", 1)[1]).decode("utf-8")
        piece_xml = base64.b64decode(cap["piece_image"].split(",", 1)[1]).decode("utf-8")
        assert "<clipPath" in piece_xml
        assert "data:image/jpeg;base64," in bg_xml
        assert "data:image/jpeg;base64," in piece_xml
        ET.fromstring(bg_xml)
        ET.fromstring(piece_xml)

    assert len(seen_scenes) >= 3
    assert len(seen_shapes) >= 3

    bg_uri, piece_uri, _, _ = build_slider_svg_pair(140, 50, rng=random.Random(42))
    assert bg_uri.startswith("data:image/svg+xml;base64,")
    assert piece_uri.startswith("data:image/svg+xml;base64,")
