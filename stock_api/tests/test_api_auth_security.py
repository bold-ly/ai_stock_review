"""
一期接口鉴权与安全加固单元测试
覆盖：
1. 全局默认拒绝中间件（未提供 Token / 无效 Token / 单点登录踢下线 401）
2. 公开白名单与路径穿越/前缀混淆防护（normpath 防绕过）
3. 高危写操作与内部接口权限收口（管理员 403/200、QMT/CoreLeader/News/Intraday 401/200）
4. force_refresh=True 防穿透降级（普通用户自动降级为 False，管理员保留 True）
5. X-Forwarded-For 伪造防护与生产文档关闭
"""
import os
import sys
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../stock_ai_system")))

from main import app
from core.security import create_access_token
from core.auth_middleware import _is_whitelisted
from api.routes.auth import get_client_ip


class TestApiAuthSecurity(unittest.TestCase):

    def setUp(self):
        app.dependency_overrides.clear()
        self.client = TestClient(app)
        self.regular_user = {
            "id": 101,
            "username": "normal_user",
            "vip_level": 0,
            "is_admin": False,
            "role": "user",
            "session_id": "sess_normal_1",
        }
        self.admin_user = {
            "id": 1,
            "username": "admin_user",
            "vip_level": 4,
            "is_admin": True,
            "role": "admin",
            "session_id": "sess_admin_1",
        }
        self.regular_token = create_access_token(
            {"sub": "normal_user", "user_id": 101, "session_id": "sess_normal_1"}
        )
        self.admin_token = create_access_token(
            {"sub": "admin_user", "user_id": 1, "session_id": "sess_admin_1"}
        )

    def tearDown(self):
        app.dependency_overrides.clear()

    def _mock_user_lookup(self, username: str):
        if username == "normal_user":
            return self.regular_user
        if username == "admin_user":
            return self.admin_user
        return None

    # ── 1. 公开白名单与路径穿越/混淆边界 ────────────────────

    def test_public_endpoints_and_traversal_protection(self):
        res_health = self.client.get("/health")
        self.assertEqual(res_health.status_code, 200)

        # 路径穿越尝试绕过白名单必须被 normpath 归一化并拦截为 401
        res_traversal = self.client.get("/api/v1/uploads/avatars/../../admin/stats")
        self.assertEqual(res_traversal.status_code, 401)

        # 阶段二已清空过渡白名单，所有行情业务路径均不再匿名放行
        self.assertFalse(_is_whitelisted("/api/v1/theme/search", "GET"))
        self.assertFalse(_is_whitelisted("/api/v1/theme/echelon/stats", "GET"))
        self.assertFalse(_is_whitelisted("/api/v1/market/", "GET"))
        self.assertFalse(_is_whitelisted("/api/v1/macro/sync", "POST"))
        self.assertFalse(_is_whitelisted("/api/v1/popularity/build-concept-map", "POST"))

        for path in [
            "/api/v1/theme/echelon/stats",
            "/api/v1/theme/search",
            "/api/v1/market/",
            "/api/v1/limit-board/",
            "/api/v1/sentiment/",
            "/api/v1/volume/",
        ]:
            res = self.client.get(path)
            self.assertEqual(res.status_code, 401, f"{path} should return 401 after Phase 2")

    def test_docs_controlled_by_debug_setting(self):
        from core.config import settings
        expected_status = 200 if settings.DEBUG else 401
        self.assertEqual(self.client.get("/docs").status_code, expected_status)
        self.assertEqual(self.client.get("/redoc").status_code, expected_status)
        self.assertEqual(self.client.get("/openapi.json").status_code, expected_status)

    def test_docs_whitelist_closed_when_debug_false(self):
        with patch("core.auth_middleware.settings") as mock_settings:
            mock_settings.DEBUG = False
            self.assertFalse(_is_whitelisted("/docs", "GET"))
            self.assertFalse(_is_whitelisted("/redoc", "GET"))
            self.assertFalse(_is_whitelisted("/openapi.json", "GET"))
            mock_settings.DEBUG = True
            self.assertTrue(_is_whitelisted("/docs", "GET"))
            self.assertTrue(_is_whitelisted("/openapi.json", "GET"))

    # ── 2. 未授权与单点登录踢下线拦截 ──────────────────────

    def test_unauthenticated_and_invalid_tokens_rejected(self):
        protected_endpoints = [
            ("POST", "/api/v1/macro/sync"),
            ("POST", "/api/v1/popularity/build-concept-map"),
            ("GET", "/api/v1/ws/status"),
            ("GET", "/api/v1/qmt/"),
            ("GET", "/api/v1/qmt_market/metrics"),
            ("GET", "/api/v1/core-leader/analysis"),
            ("GET", "/api/v1/news/overview"),
            ("GET", "/api/v1/intraday/"),
            ("POST", "/api/v1/intraday/batch"),
        ]
        for method, path in protected_endpoints:
            res = self.client.request(method, path)
            self.assertEqual(res.status_code, 401, f"{method} {path} should return 401")

        # 伪造/损坏 Token -> 401
        res_bad = self.client.get(
            "/api/v1/qmt/",
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )
        self.assertEqual(res_bad.status_code, 401)

        # 单点登录 session_id 不匹配 -> 401
        stale_token = create_access_token(
            {"sub": "normal_user", "user_id": 101, "session_id": "old_session"}
        )
        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)):
            res_stale = self.client.get(
                "/api/v1/qmt/",
                headers={"Authorization": f"Bearer {stale_token}"},
            )
            self.assertEqual(res_stale.status_code, 401)

    # ── 3. 管理员与普通用户越权校验 ──────────────────────────

    def test_admin_endpoints_reject_regular_user_and_allow_admin(self):
        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)):

            # 普通用户访问管理员接口 -> 403
            for method, path in [
                ("POST", "/api/v1/macro/sync"),
                ("POST", "/api/v1/popularity/build-concept-map"),
                ("GET", "/api/v1/ws/status"),
            ]:
                res = self.client.request(
                    method,
                    path,
                    headers={"Authorization": f"Bearer {self.regular_token}"},
                )
                self.assertEqual(res.status_code, 403, f"Regular user on {method} {path} should be 403")

            res_cdk_forbidden = self.client.post(
                "/api/v1/auth/admin/generate-cdk",
                json={"count": 1, "vip_level": 1, "duration_days": 30},
                headers={"Authorization": f"Bearer {self.regular_token}"},
            )
            self.assertEqual(res_cdk_forbidden.status_code, 403)

            # 管理员正常访问 -> 200
            res_ws = self.client.get(
                "/api/v1/ws/status",
                headers={"Authorization": f"Bearer {self.admin_token}"},
            )
            self.assertEqual(res_ws.status_code, 200)
            self.assertTrue(res_ws.json()["success"])

            with patch("api.routes.macro.macro_service.schedule_sync", AsyncMock(return_value=True)):
                res_macro = self.client.post(
                    "/api/v1/macro/sync?background=true",
                    headers={"Authorization": f"Bearer {self.admin_token}"},
                )
                self.assertEqual(res_macro.status_code, 200)

    # ── 4. 普通用户可访问登录态行情接口 ──────────────────────

    def test_regular_user_can_access_authenticated_market_routes(self):
        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)):

            res_qmt = self.client.get(
                "/api/v1/qmt/",
                headers={"Authorization": f"Bearer {self.regular_token}"},
            )
            self.assertEqual(res_qmt.status_code, 200)

            with patch("api.routes.core_leader.core_leader_service.get_analysis", AsyncMock(return_value=None)):
                res_leader = self.client.get(
                    "/api/v1/core-leader/analysis",
                    headers={"Authorization": f"Bearer {self.regular_token}"},
                )
                self.assertEqual(res_leader.status_code, 200)

            with patch("api.routes.news.news_service.get_news_overview", AsyncMock(return_value=None)):
                res_news = self.client.get(
                    "/api/v1/news/overview",
                    headers={"Authorization": f"Bearer {self.regular_token}"},
                )
                self.assertEqual(res_news.status_code, 200)

    # ── 5. force_refresh 防穿透降级 ──────────────────────────

    def test_force_refresh_downgraded_for_non_admin(self):
        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)), \
             patch("api.routes.qmt_market.qmt_market_service.get_full_market_metrics", AsyncMock(return_value={"success": True, "data": {}})) as mock_metrics:

            # 普通用户传 force_refresh=true -> 被强制降级为 False
            res_user = self.client.get(
                "/api/v1/qmt_market/metrics?force_refresh=true",
                headers={"Authorization": f"Bearer {self.regular_token}"},
            )
            self.assertEqual(res_user.status_code, 200)
            mock_metrics.assert_awaited_with(force_refresh=False)

            # 管理员传 force_refresh=true -> 保留 True
            res_admin = self.client.get(
                "/api/v1/qmt_market/metrics?force_refresh=true",
                headers={"Authorization": f"Bearer {self.admin_token}"},
            )
            self.assertEqual(res_admin.status_code, 200)
            mock_metrics.assert_awaited_with(force_refresh=True)

    # ── 6. X-Forwarded-For 伪造防护与真实 IP 限流 ─────────────

    def test_get_client_ip_only_trusts_configured_proxies(self):
        from core.limiter import limiter
        from core.config import settings

        self.assertIs(limiter._key_func, get_client_ip)

        untrusted_req = MagicMock()
        untrusted_req.client.host = "203.0.113.5"
        untrusted_req.headers = {"X-Forwarded-For": "1.2.3.4"}
        self.assertEqual(get_client_ip(untrusted_req), "203.0.113.5")

        trusted_req = MagicMock()
        trusted_req.client.host = "127.0.0.1"
        trusted_req.headers = {"X-Forwarded-For": "198.51.100.9, 127.0.0.1"}
        with patch.object(settings, "TRUSTED_PROXY_IPS", []):
            self.assertEqual(get_client_ip(trusted_req), "127.0.0.1")

        # 客户端伪造左侧 X-Forwarded-For 时，右侧剥离受信任代理后仍取真实对端 IP
        spoofed_req = MagicMock()
        spoofed_req.client.host = "127.0.0.1"
        spoofed_req.headers = {"X-Forwarded-For": "9.9.9.9, 198.51.100.9, 127.0.0.1"}

        # 未带 XFF 时回退 X-Real-IP
        real_ip_req = MagicMock()
        real_ip_req.client.host = "127.0.0.1"
        real_ip_req.headers = {"X-Real-IP": "198.51.100.12"}
        with patch.object(settings, "TRUSTED_PROXY_IPS", ["127.0.0.1"]):
            self.assertEqual(get_client_ip(trusted_req), "198.51.100.9")
            self.assertEqual(get_client_ip(spoofed_req), "198.51.100.9")
            self.assertEqual(get_client_ip(real_ip_req), "198.51.100.12")
            trusted_req.headers = {"X-Forwarded-For": "::ffff:198.51.100.9"}
            self.assertEqual(get_client_ip(trusted_req), "198.51.100.9")
            trusted_req.headers = {"X-Forwarded-For": "invalid"}
            self.assertEqual(get_client_ip(trusted_req), "unknown")

    def test_referral_whitelist_boundaries(self):
        self.assertTrue(_is_whitelisted("/api/v1/auth/referral/check", "GET"))
        self.assertFalse(_is_whitelisted("/api/v1/auth/referral/info", "GET"))

    def test_referral_http_limiter_keys_by_forwarded_client_of_configured_proxy(self):
        from core.config import settings

        client = TestClient(app, client=("127.0.0.1", 50000))
        endpoint = "/api/v1/auth/referral/check?code=CODE2345"
        with patch.object(settings, "TRUSTED_PROXY_IPS", ["127.0.0.1"]), patch(
            "api.routes.auth.referral_service.check_code_available", new=AsyncMock(return_value={"valid": False}),
        ):
            first = {"X-Forwarded-For": "192.0.2.171"}
            self.assertEqual([client.get(endpoint, headers=first).status_code for _ in range(10)], [200] * 10)
            self.assertEqual(client.get(endpoint, headers=first).status_code, 429)
            self.assertEqual(client.get(endpoint, headers={"X-Forwarded-For": "192.0.2.172"}).status_code, 200)
        self.assertFalse(_is_whitelisted("/api/v1/auth/referral/bind", "POST"))

    # ── 7. WebSocket 握手鉴权与单点登录校验 ──────────────────

    def test_websocket_auth_protection(self):
        from core.websocket_manager import ws_manager

        # 1. 未传 Token -> 先 accept 再以 1008 关闭，且不登记在线连接
        with self.assertRaises(WebSocketDisconnect) as ctx_no_token:
            with self.client.websocket_connect("/api/v1/ws/market") as ws:
                ws.receive_text()
        self.assertEqual(ctx_no_token.exception.code, 1008)
        self.assertEqual(len(ws_manager.active_connections), 0)

        # 2. 无效 Token -> 关闭并报 1008
        with self.assertRaises(WebSocketDisconnect) as ctx_bad_token:
            with self.client.websocket_connect("/api/v1/ws/market?token=invalid.jwt.token") as ws:
                ws.receive_text()
        self.assertEqual(ctx_bad_token.exception.code, 1008)

        # 3. 单点登录 session_id 过期 -> 关闭并报 1008
        stale_token = create_access_token(
            {"sub": "normal_user", "user_id": 101, "session_id": "old_session"}
        )
        with patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)):
            with self.assertRaises(WebSocketDisconnect) as ctx_stale:
                with self.client.websocket_connect(f"/api/v1/ws/market?token={stale_token}") as ws:
                    ws.receive_text()
            self.assertEqual(ctx_stale.exception.code, 1008)
            self.assertEqual(len(ws_manager.active_connections), 0)

            # 4. 合法 Token -> 握手成功并收到欢迎报文
            with self.client.websocket_connect(f"/api/v1/ws/market?token={self.regular_token}") as ws:
                msg = ws.receive_json()
                self.assertEqual(msg["type"], "system")
                self.assertEqual(msg["event"], "connected")

    def test_volume_trade_date_from_db_date(self):
        from datetime import date
        from decimal import Decimal

        payload = {
            "sh_volume": Decimal("1.25"),
            "sz_volume": Decimal("2.50"),
            "total_volume": Decimal("3.75"),
            "yesterday_volume": Decimal("3.00"),
            "volume_change": Decimal("0.75"),
            "volume_change_pct": Decimal("25"),
            "trade_date": date(2026, 11, 30),
        }
        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)), \
             patch("api.routes.volume.volume_service.analyze_market_volume", AsyncMock(return_value=payload)):
            res = self.client.get(
                "/api/v1/volume/volume",
                headers={"Authorization": f"Bearer {self.regular_token}"},
            )
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()["data"]["trade_date"], "2026-11-30")
        self.assertEqual(res.json()["data"]["total_volume"], 3.75)


if __name__ == "__main__":
    unittest.main()
