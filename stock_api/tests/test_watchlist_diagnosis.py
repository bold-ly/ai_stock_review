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
        mock_db.get_anomaly_cache = AsyncMock(return_value={"cards": [{"code": "002872"}]})
        mock_db.get_latest_anomaly_cache = AsyncMock(return_value=None)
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
            self.assertEqual(d["anomaly"]["level"], "danger")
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
        mock_db.get_anomaly_cache = AsyncMock(return_value=None)
        mock_db.get_latest_anomaly_cache = AsyncMock(return_value=None)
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

    def test_batch_add_dual_pool_caps_and_dedupe(self):
        mock_db = MagicMock()
        mock_db.get_user_watchlist = AsyncMock(return_value=[
            {"id": i, "user_id": 101, "code": f"30000{i}", "name": "", "groupName": "chance", "createdAt": ""}
            for i in range(9)
        ])
        mock_db.batch_add_user_watchlist = AsyncMock(return_value=1)

        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)), \
             patch.object(type(watchlist_service), "db", new_callable=lambda: property(lambda self: mock_db)), \
             patch.object(watchlist_service, "_get_snapshot_safe", AsyncMock(return_value={"600519": {"name": "贵州茅台"}})):

            # 1. 格式错误（列出前3个）
            r_bad = self.client.post(
                "/api/v1/watchlist/batch-add",
                json={"pool": "chance", "codes_text": "abc 12345 999"},
                headers={"Authorization": f"Bearer {self.token_a}"},
            )
            self.assertEqual(r_bad.status_code, 400)
            self.assertIn("abc", r_bad.json().get("message", r_bad.json().get("detail", "")))

            # 2. 组内重复 & 跨池重复拦截
            r_dupe = self.client.post(
                "/api/v1/watchlist/batch-add",
                json={"pool": "chance", "codes_text": "300000"},
                headers={"Authorization": f"Bearer {self.token_a}"},
            )
            self.assertEqual(r_dupe.status_code, 400)
            self.assertIn("已存在", r_dupe.json().get("message", r_dupe.json().get("detail", "")))

            r_cross = self.client.post(
                "/api/v1/watchlist/batch-add",
                json={"pool": "hold", "codes_text": "300000"},
                headers={"Authorization": f"Bearer {self.token_a}"},
            )
            self.assertEqual(r_cross.status_code, 400)
            self.assertIn("已在机会池中", r_cross.json().get("message", r_cross.json().get("detail", "")))

            # 3. 机会池上限 10（已有9个，再加3个应拦截并提示可加1个）
            r_cap = self.client.post(
                "/api/v1/watchlist/batch-add",
                json={"pool": "chance", "codes_text": "600519 600000 600036"},
                headers={"Authorization": f"Bearer {self.token_a}"},
            )
            self.assertEqual(r_cap.status_code, 400)
            self.assertIn("可加 1 个", r_cap.json().get("message", r_cap.json().get("detail", "")))

            # 4. 加1个合法新代码成功
            r_ok = self.client.post(
                "/api/v1/watchlist/batch-add",
                json={"pool": "chance", "codes_text": "600519"},
                headers={"Authorization": f"Bearer {self.token_a}"},
            )
            self.assertEqual(r_ok.status_code, 200)
            self.assertEqual(r_ok.json()["data"]["added"], 1)

    def test_8dim_ai_compliance_filter_and_null_handling(self):
        import json
        from services.stock_workbench_service import stock_workbench_service, check_compliance_forbidden_words

        # 放行客观事实词（净买入/买入评级/不构成买入建议），仅拦截真违规词
        self.assertIsNone(check_compliance_forbidden_words('{"fact": "近10日龙虎榜净买入4120万元，机构买入评级，不构成买入或卖出建议"}'))
        self.assertEqual(check_compliance_forbidden_words('{"one_line_summary": "建议买入，目标价250元"}'), "买入")

        bad_llm_resp = MagicMock()
        bad_llm_resp.raise_for_status = MagicMock()
        bad_llm_resp.json.return_value = {
            "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150},
            "choices": [{"message": {"content": json.dumps({
                "meta": {"code": "300033", "name": "同花顺", "as_of": "2026-12-02", "engine": "KB-AI-Diagnosis v1.0"},
                "overall": {"weighted_score": 70, "logic_status": "震荡均衡", "confidence": "mid", "one_line_summary": "建议逢低买入，目标价220元"},
                "dimensions": [{"id": "D1", "name": "基本面质量", "score": 72, "inference": "增长平稳", "falsifier": "连续两季转负"}],
                "decision_mapping": {"theme_fit": "金融科技", "watch_points": ["关注MA20支撑", "建议立即加仓"]},
            }, ensure_ascii=False)}}],
        }
        mock_http_client = MagicMock()
        mock_http_client.__aenter__ = AsyncMock(return_value=mock_http_client)
        mock_http_client.__aexit__ = AsyncMock(return_value=False)
        mock_http_client.post = AsyncMock(return_value=bad_llm_resp)

        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user_lookup)), \
             patch("api.dependencies.VipService.calculate_effective_vip_level", AsyncMock(return_value=1)), \
             patch.object(watchlist_service, "_fetch_tencent_batch_quotes", AsyncMock(return_value={"300033": {"name": "同花顺", "price": 200.0, "changePct": 1.0, "pe": 37.6}})), \
             patch.object(watchlist_service, "get_stock_diagnosis", AsyncMock(return_value={"code": "300033", "name": "同花顺", "price": 200.0, "changePct": 1.0, "concepts": ["金融科技"], "boardTag": "", "anomaly": {"title": "正常"}, "lhb": []})), \
             patch.object(stock_workbench_service, "get_kline_facts", AsyncMock(return_value={"bars": [{"date": "2026-12-01", "open": 198, "high": 202, "low": 197, "close": 200, "volume": 1000}], "indicators": {"ma20": [195.0]}, "chips": {"profitRatio": 65.0}})), \
             patch.object(stock_workbench_service, "get_financial_summary", AsyncMock(return_value={})), \
             patch.object(stock_workbench_service, "get_materials", AsyncMock(return_value={"items": []})), \
             patch("services.stock_workbench_service.httpx.AsyncClient", return_value=mock_http_client):

            watchlist_service.llm.api_key = "test-key"
            r_sanitized = self.client.post(
                "/api/v1/stock/300033/ai-diagnosis/v2",
                headers={"Authorization": f"Bearer {self.token_a}"},
            )
            self.assertEqual(r_sanitized.status_code, 200)
            self.assertTrue(r_sanitized.json()["success"])
            rpt = r_sanitized.json()["data"]["report"]
            self.assertNotIn("买入", rpt["overall"]["one_line_summary"])
            self.assertNotIn("加仓", "".join(rpt["decision_mapping"]["watch_points"]))
            self.assertEqual(rpt["dimensions"][0]["score"], 72)

            # 再次点击同一只股票，直接命中缓存，不再重复打大模型
            r_cached = self.client.post(
                "/api/v1/stock/300033/ai-diagnosis/v2",
                headers={"Authorization": f"Bearer {self.token_a}"},
            )
            self.assertEqual(r_cached.status_code, 200)
            self.assertTrue(r_cached.json()["data"]["fromCache"])
            self.assertEqual(mock_http_client.post.await_count, 1)


if __name__ == "__main__":
    unittest.main()
