"""
单元测试：自选股与站内个股诊断抽屉（鉴权、防越权、VIP配额、诊断聚合）
"""
import os
import sys
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../stock_ai_system")))

from main import app
from core.security import create_access_token
from core.cache_utils import dashboard_cache
from services.watchlist_service import watchlist_service


class TestWatchlistAndDiagnosis(unittest.TestCase):

    def setUp(self):
        app.dependency_overrides.clear()
        watchlist_service._daily_ai_usage.clear()
        dashboard_cache.clear()
        self.client = TestClient(app)

        self.user_a = {
            "id": 101,
            "username": "user_a",
            "vip_level": 0,
            "is_admin": False,
            "role": "user",
            "session_id": "sess_a",
        }
        self.vip1_user = {
            "id": 102,
            "username": "vip1_user",
            "vip_level": 1,
            "is_admin": False,
            "role": "user",
            "session_id": "sess_vip1",
        }
        self.token_a = create_access_token({"sub": "user_a", "user_id": 101, "session_id": "sess_a"})
        self.token_vip1 = create_access_token({"sub": "vip1_user", "user_id": 102, "session_id": "sess_vip1"})

    def tearDown(self):
        app.dependency_overrides.clear()

    def _mock_user_lookup(self, username: str):
        if username == "user_a":
            return self.user_a
        if username == "vip1_user":
            return self.vip1_user
        return None

    def test_unauthenticated_and_stale_session_rejected(self):
        for method, path in [
            ("GET", "/api/v1/watchlist/list"),
            ("GET", "/api/v1/watchlist/search?q=000001"),
            ("POST", "/api/v1/watchlist/add"),
            ("DELETE", "/api/v1/watchlist/000001"),
            ("PUT", "/api/v1/watchlist/000001/group"),
            ("GET", "/api/v1/stock/000001/diagnosis"),
            ("POST", "/api/v1/stock/000001/ai-diagnosis"),
        ]:
            res = self.client.request(method, path)
            self.assertEqual(res.status_code, 401, f"{method} {path} should return 401")

        stale_token = create_access_token({"sub": "user_a", "user_id": 101, "session_id": "expired_sess"})
        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)):
            res_stale = self.client.get("/api/v1/watchlist/list", headers={"Authorization": f"Bearer {stale_token}"})
            self.assertEqual(res_stale.status_code, 401)

    def test_idor_isolation_and_vip0_watchlist_limit(self):
        mock_db = MagicMock()
        # 模拟 user_a 已有 15 只自选股
        fifteen_items = [
            {"id": i, "user_id": 101, "stock_code": f"0000{i:02d}", "code": f"0000{i:02d}", "name": f"股{i}", "groupName": "主线核心", "createdAt": ""}
            for i in range(1, 16)
        ]
        mock_db.get_user_watchlist = AsyncMock(return_value=fifteen_items)
        mock_db.add_user_watchlist = AsyncMock(return_value=True)
        # 模拟删除他人自选时受 user_id 条件限制返回 False
        mock_db.remove_user_watchlist = AsyncMock(return_value=False)

        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)), \
             patch("services.watchlist_service.VipService.calculate_effective_vip_level", AsyncMock(side_effect=lambda u: u["vip_level"])), \
             patch.object(type(watchlist_service), "db", new_callable=lambda: property(lambda self: mock_db)):

            # 1. VIP0 添加第 16 只 -> 403
            res_limit = self.client.post(
                "/api/v1/watchlist/add",
                json={"code": "600519", "name": "贵州茅台", "group_name": "主线核心"},
                headers={"Authorization": f"Bearer {self.token_a}"},
            )
            self.assertEqual(res_limit.status_code, 403)

            # 2. VIP1 添加第 16 只 -> 200，且 DB 严格绑定 user_id=102
            res_vip1 = self.client.post(
                "/api/v1/watchlist/add",
                json={"code": "600519", "name": "贵州茅台", "group_name": "主线核心"},
                headers={"Authorization": f"Bearer {self.token_vip1}"},
            )
            self.assertEqual(res_vip1.status_code, 200)
            mock_db.add_user_watchlist.assert_awaited_with(
                user_id=102, stock_code="600519", stock_name="贵州茅台", group_name="主线核心"
            )

            # 3. 越权删除非本人自选 -> 404，且传入的是 current_user["id"] (101)
            res_del = self.client.delete(
                "/api/v1/watchlist/600519",
                headers={"Authorization": f"Bearer {self.token_a}"},
            )
            self.assertEqual(res_del.status_code, 404)
            mock_db.remove_user_watchlist.assert_awaited_with(101, "600519")

    def test_diagnosis_aggregation_and_ai_quota_with_cache(self):
        mock_db = MagicMock()
        mock_db.get_user_watchlist = AsyncMock(return_value=[{"code": "002872", "name": "天圣制药", "groupName": "主线核心", "createdAt": ""}])
        mock_db.get_limit_up_stocks = AsyncMock(return_value=[{"code": "002872", "name": "天圣制药", "board_count": 2, "latest_price": 7.58, "change_pct": 10.01, "amount": 280000000}])
        mock_db.get_anomaly_monitor_cache = AsyncMock(return_value={"severeMonitor": [{"code": "002872"}], "monitorPool": []})
        mock_db.get_stock_recent_lhb = AsyncMock(return_value=[{"tradeDate": "2026-11-30", "netBuyAmount": 41200000.0, "reason": "涨停"}])

        mock_llm_resp = MagicMock()
        mock_llm_resp.raise_for_status = MagicMock()
        mock_llm_resp.json.return_value = {
            "choices": [{"message": {"content": "【核心看点】2连板。【风险提示】注意分化。"}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20},
        }

        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)), \
             patch("services.watchlist_service.VipService.calculate_effective_vip_level", AsyncMock(side_effect=lambda u: u["vip_level"])), \
             patch.object(type(watchlist_service), "db", new_callable=lambda: property(lambda self: mock_db)), \
             patch.object(watchlist_service, "_get_snapshot_safe", AsyncMock(return_value={"002872": {"name": "天圣制药", "price": 7.58, "changePct": 10.01, "amount": 280000000, "turnoverRate": 8.5}})), \
             patch.object(watchlist_service, "_load_concept_map", return_value={"002872": ["昨日首板", "医药商业"]}), \
             patch.object(watchlist_service.llm, "api_key", "test-key"), \
             patch("httpx.AsyncClient.post", AsyncMock(return_value=mock_llm_resp)):

            # 1. 四段式诊断接口
            res_diag = self.client.get("/api/v1/stock/002872/diagnosis", headers={"Authorization": f"Bearer {self.token_a}"})
            self.assertEqual(res_diag.status_code, 200)
            d = res_diag.json()["data"]
            self.assertTrue(d["inWatchlist"])
            self.assertEqual(d["boardTag"], "2连板")
            self.assertEqual(d["anomaly"]["level"], "warn")
            self.assertEqual(len(d["lhb"]), 1)

            # 2. VIP0 每日 5 次 AI 体检配额 + 缓存命中不扣配额
            for idx in range(5):
                code = f"60000{idx}"
                r = self.client.post(f"/api/v1/stock/{code}/ai-diagnosis", headers={"Authorization": f"Bearer {self.token_a}"})
                self.assertEqual(r.status_code, 200)
                self.assertFalse(r.json()["data"]["fromCache"])

            # 重复请求同一只股票走缓存 -> 仍为 200 且 fromCache=True
            r_cached = self.client.post("/api/v1/stock/600000/ai-diagnosis", headers={"Authorization": f"Bearer {self.token_a}"})
            self.assertEqual(r_cached.status_code, 200)
            self.assertTrue(r_cached.json()["data"]["fromCache"])

            # 请求第 6 只新股票 -> 403 超出配额
            r_quota_exceeded = self.client.post("/api/v1/stock/600099/ai-diagnosis", headers={"Authorization": f"Bearer {self.token_a}"})
            self.assertEqual(r_quota_exceeded.status_code, 403)

            # 3. 命中缓存的股票走 SSE 流式接口 -> 立即返回 delta + done 且不扣配额
            with self.client.stream("POST", "/api/v1/stock/600000/ai-diagnosis/stream", headers={"Authorization": f"Bearer {self.token_a}"}) as r_stream:
                self.assertEqual(r_stream.status_code, 200)
                body = "".join(r_stream.iter_text())
                self.assertIn('"type": "delta"', body)
                self.assertIn('"type": "done"', body)
                self.assertIn('"fromCache": true', body)

    def test_get_watchlist_handles_non_limit_up_stock_without_none_error(self):
        mock_db = MagicMock()
        mock_db.get_user_watchlist = AsyncMock(return_value=[
            {"id": 1, "user_id": 101, "code": "600519", "name": "贵州茅台", "groupName": "主线核心", "createdAt": ""}
        ])
        mock_db.get_limit_up_stocks = AsyncMock(return_value=[])
        mock_db.get_anomaly_monitor_cache = AsyncMock(return_value={})
        mock_db.get_stock_recent_lhb = AsyncMock(return_value=[])

        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)), \
             patch.object(type(watchlist_service), "db", new_callable=lambda: property(lambda self: mock_db)), \
             patch.object(watchlist_service, "_get_snapshot_safe", AsyncMock(return_value={"600519": {"name": "贵州茅台", "price": 1500.0, "changePct": 1.2, "amount": 5e9}})), \
             patch.object(watchlist_service, "_load_concept_map", return_value={}):

            res = self.client.get("/api/v1/watchlist/list", headers={"Authorization": f"Bearer {self.token_a}"})
            self.assertEqual(res.status_code, 200)
            items = res.json()["data"]["items"]
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0]["boardTag"], "")


if __name__ == "__main__":
    unittest.main()
