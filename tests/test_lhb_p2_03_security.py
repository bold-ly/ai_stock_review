"""Regression tests for P2-03 legacy YYB route hardening (auth, refresh, timeout, redaction)."""
import asyncio
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1] / "stock_api"
sys.path[:0] = [str(ROOT), str(ROOT / "stock_ai_system")]

from core.cache_utils import dashboard_cache
from core.security import create_access_token
from main import app
from api.routes import lhb_yyb as yyb_route
from services.lhb_yyb_service import LhbYybService


class TestLhbYybLegacyHardening(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        dashboard_cache.clear()
        self.users = {
            "u_vip1": {"id": 911, "username": "u_vip1", "vip_level": 1, "is_active": True, "role": "user", "is_admin": False, "session_id": "s1"},
            "u_vip3": {"id": 913, "username": "u_vip3", "vip_level": 3, "is_active": True, "role": "user", "is_admin": False, "session_id": "s3"},
            "u_admin": {"id": 919, "username": "u_admin", "vip_level": 3, "is_active": True, "role": "admin", "is_admin": True, "session_id": "sa"},
        }
        self.tokens = {
            k: create_access_token({"sub": k, "user_id": u["id"], "session_id": u["session_id"]})
            for k, u in self.users.items()
        }

    def tearDown(self):
        dashboard_cache.clear()

    def _auth_patches(self):
        async def _get_user(username):
            return self.users.get(username)

        return (
            patch("api.dependencies.auth_service.get_current_user", side_effect=_get_user),
            patch("api.dependencies.matches_active_session", return_value=True),
            patch("api.dependencies.VipService.calculate_effective_vip_level", AsyncMock(side_effect=lambda u: int(u.get("vip_level") or 0))),
            patch("core.limiter.limiter.enabled", False),
        )

    def test_vip3_auth_and_yyb_code_validation(self):
        p1, p2, p3, p4 = self._auth_patches()
        h1 = {"Authorization": f"Bearer {self.tokens['u_vip1']}"}
        h3 = {"Authorization": f"Bearer {self.tokens['u_vip3']}"}
        with p1, p2, p3, p4:
            for u in [
                "/api/v1/lhb/hot-money/list?date=2026-12-18",
                "/api/v1/lhb/hot-money/detail?date=2026-12-18&yyb_code=10485107",
                "/api/v1/lhb/hot-money-stat/list?date=2026-12-18&days=1",
                "/api/v1/lhb/hot-money-stat/stats?date=2026-12-18&days=1&yybCode=10485107",
                "/api/v1/lhb/hot-money-stat/detail?date=2026-12-18&days=1&yybCode=10485107",
            ]:
                self.assertEqual(self.client.get(u).status_code, 401, u)
                self.assertEqual(self.client.get(u, headers=h1).status_code, 403, u)

            # 非数字 yybCode 必须被 422 拒绝
            for bad in ["abc", "10485107' OR 1=1", "1" * 51]:
                self.assertEqual(
                    self.client.get(f"/api/v1/lhb/hot-money-stat/stats?date=2026-12-18&days=1&yybCode={bad}", headers=h3).status_code,
                    422,
                )
                self.assertEqual(
                    self.client.get(f"/api/v1/lhb/hot-money-stat/detail?date=2026-12-18&days=1&yybCode={bad}", headers=h3).status_code,
                    422,
                )

    def test_refresh_param_restricted_to_admin_only(self):
        p1, p2, p3, p4 = self._auth_patches()
        h3 = {"Authorization": f"Bearer {self.tokens['u_vip3']}"}
        ha = {"Authorization": f"Bearer {self.tokens['u_admin']}"}
        mock_list = AsyncMock(return_value=[{"id": 1, "yybCode": "10485107", "name": "测试", "netBuy": "+1.00", "buyAmount": "1.00", "sellAmount": "0.00"}])
        mock_detail = AsyncMock(return_value={"status": "ready", "summary": {"buy": "1.00千万", "sell": "0.00千万", "net": "+1.00千万"}, "list": [{"id": 1}], "total": 1})
        with p1, p2, p3, p4, \
             patch.object(yyb_route.lhb_yyb_service, "get_hot_money_list", mock_list), \
             patch.object(yyb_route.lhb_yyb_service, "get_hot_money_detail", mock_detail):
            # 普通 VIP3 传 refresh=true 必须降级为 False
            self.assertEqual(self.client.get("/api/v1/lhb/hot-money/list?date=2026-12-18&refresh=true", headers=h3).status_code, 200)
            self.assertEqual(mock_list.call_args.args[2], False)
            self.assertEqual(self.client.get("/api/v1/lhb/hot-money/detail?date=2026-12-18&yyb_code=10485107&refresh=true", headers=h3).status_code, 200)
            self.assertEqual(mock_detail.call_args.args[4], False)

            # 管理员传 refresh=true 允许强制刷新
            self.assertEqual(self.client.get("/api/v1/lhb/hot-money/list?date=2026-12-18&refresh=true", headers=ha).status_code, 200)
            self.assertEqual(mock_list.call_args.args[2], True)
            self.assertEqual(self.client.get("/api/v1/lhb/hot-money/detail?date=2026-12-18&yyb_code=10485107&refresh=true", headers=ha).status_code, 200)
            self.assertEqual(mock_detail.call_args.args[4], True)

    def test_stat_endpoints_redact_internal_exception_details(self):
        p1, p2, p3, p4 = self._auth_patches()
        h3 = {"Authorization": f"Bearer {self.tokens['u_vip3']}"}
        secret = "secret-db-password-xyz"
        with p1, p2, p3, p4, \
             patch("stock_ai_system.db_manager_async.get_async_db", return_value=None), \
             patch.object(yyb_route.lhb_yyb_service, "get_hot_money_stat_list", AsyncMock(side_effect=RuntimeError(secret))), \
             patch.object(yyb_route.lhb_yyb_service, "get_hot_money_stat_stats", AsyncMock(side_effect=RuntimeError(secret))), \
             patch.object(yyb_route.lhb_yyb_service, "get_hot_money_stat_detail", AsyncMock(side_effect=RuntimeError(secret))):
            for url in [
                "/api/v1/lhb/hot-money-stat/list?date=2026-12-18&days=1",
                "/api/v1/lhb/hot-money-stat/stats?date=2026-12-18&days=1&yybCode=10485107",
                "/api/v1/lhb/hot-money-stat/detail?date=2026-12-18&days=1&yybCode=10485107",
            ]:
                resp = self.client.get(url, headers=h3)
                self.assertEqual(resp.status_code, 500, url)
                self.assertNotIn(secret, resp.text, url)

    def test_detail_timeout_preserves_archived_rows_and_marks_degraded(self):
        svc = LhbYybService()
        archived = [{"股票代码": "000001", "股票名称": "平安银行", "买入金额": 10000000, "卖出金额": 0, "净额": 10000000, "上榜原因": "日涨幅偏离值达7%", "涨跌幅": 5.0}]

        async def _run():
            with patch("stock_ai_system.get_lhb_yyb.get_yyb_detail_from_db_async", AsyncMock(return_value=archived)), \
                 patch("stock_ai_system.eastmoney_lhb_client.datacenter_fetch_all_pages", AsyncMock(side_effect=TimeoutError("upstream timeout"))), \
                 patch.object(svc, "_get_snapshot_with_cache", AsyncMock(return_value={})), \
                 patch("stock_ai_system.concept_map_cache.load_concept_map", return_value={}):
                res = await svc.get_hot_money_detail("2026-12-18", "10485107", page=1, page_size=10, force_refresh=True)
                self.assertEqual(res["status"], "degraded")
                self.assertEqual(res["total"], 1)
                self.assertEqual(res["list"][0]["stockCode"], "000001")

        asyncio.run(_run())
