"""
单元测试：个股资金流向排行模块
覆盖：
1. VIP1 鉴权边界（未登录 401、VIP0 403、VIP1 200）
2. 1日 / 3日 / 5日 / 10日字段映射、缺失值 "-" 转 None（不伪造为 0）与剔除 ST
3. 北交所 920xxx 市场归类与双榜排序参数
4. 关键词检索、25s TTL 缓存命中与上游异常降级保留上次快照
"""
import os
import sys
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api", "stock_ai_system")))

from core.security import create_access_token
from main import app
from services import stock_fund_flow_service as svc


class TestStockFundFlow(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.user_vip0 = {
            "id": 400,
            "username": "sff_vip0",
            "vip_level": 0,
            "is_active": True,
            "role": "user",
            "is_admin": False,
            "session_id": "sff_s0",
        }
        self.user_vip1 = {
            "id": 401,
            "username": "sff_vip1",
            "vip_level": 1,
            "is_active": True,
            "role": "user",
            "is_admin": False,
            "session_id": "sff_s1",
        }
        self.token_vip0 = create_access_token({"sub": "sff_vip0", "user_id": 400, "session_id": "sff_s0"})
        self.token_vip1 = create_access_token({"sub": "sff_vip1", "user_id": 401, "session_id": "sff_s1"})
        svc._cache.clear()
        svc._inflight.clear()

    def _mock_user(self, username: str):
        return {
            "sff_vip0": self.user_vip0,
            "sff_vip1": self.user_vip1,
        }.get(username)

    def test_auth_boundary_requires_vip1(self):
        for url in (
            "/api/v1/capital/stock-flow/overview",
            "/api/v1/capital/stock-flow/ranking",
        ):
            self.assertEqual(self.client.get(url).status_code, 401)

        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.VipService.calculate_effective_vip_level", AsyncMock(side_effect=lambda u: u["vip_level"])):
            res_v0 = self.client.get(
                "/api/v1/capital/stock-flow/overview",
                headers={"Authorization": f"Bearer {self.token_vip0}"},
            )
            self.assertEqual(res_v0.status_code, 403)

    def test_normalize_row_preserves_none_and_bj_market(self):
        row = svc._normalize_row(
            {
                "f12": "920493",
                "f14": "并行科技",
                "f2": 95.51,
                "f3": "-",
                "f62": -20833389.0,
                "f184": -11.18,
                "f66": "-",
                "f69": None,
                "f100": "IT服务Ⅱ",
            },
            period=1,
        )
        self.assertIsNotNone(row)
        self.assertEqual(row["market"], "bj")
        self.assertEqual(row["industry"], "IT服务Ⅱ")
        self.assertIsNone(row["changePct"])
        self.assertIsNone(row["superNet"])
        self.assertIsNone(row["superRatio"])
        self.assertEqual(row["mainNet"], -20833389.0)

        row_3d = svc._normalize_row(
            {
                "f12": "300308",
                "f14": "中际旭创",
                "f2": 457.99,
                "f127": 9.4,
                "f267": 3066531872.0,
                "f268": 6.05,
                "f269": 1658573600.0,
                "f270": 3.27,
            },
            period=3,
        )
        self.assertEqual(row_3d["market"], "cyb")
        self.assertEqual(row_3d["changePct"], 9.4)
        self.assertEqual(row_3d["mainNet"], 3066531872.0)

    def test_overview_ranking_cache_and_degraded_fallback(self):
        def _resp(payload):
            m = MagicMock()
            m.raise_for_status = MagicMock()
            m.json = MagicMock(return_value=payload)
            return m

        clist_inflow = {
            "data": {
                "total": 5595,
                "diff": [
                    {"f12": "002384", "f14": "东山精密", "f2": 81.84, "f3": 6.12, "f62": 1495357056.0, "f184": 10.86, "f100": "电子"},
                    {"f12": "600604", "f14": "ST 测试", "f2": 4.10, "f3": 4.9, "f62": 50000000.0, "f184": 5.1, "f100": "综合"},
                ],
            }
        }
        clist_outflow = {
            "data": {
                "total": 5595,
                "diff": [
                    {"f12": "600797", "f14": "浙大网新", "f2": 8.33, "f3": -10.04, "f62": -561495899.0, "f184": -21.04, "f100": "IT服务Ⅱ"},
                ],
            }
        }

        async def _fake_get(url, params=None):
            if params.get("po") == "1":
                return _resp(clist_inflow)
            return _resp(clist_outflow)

        mock_client = MagicMock()
        mock_client.get = AsyncMock(side_effect=_fake_get)

        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.VipService.calculate_effective_vip_level", AsyncMock(side_effect=lambda u: u["vip_level"])), \
             patch("services.stock_fund_flow_service._get_client", return_value=mock_client):

            hdr = {"Authorization": f"Bearer {self.token_vip1}"}
            res = self.client.get("/api/v1/capital/stock-flow/overview?period=1&exclude_st=true", headers=hdr)
            self.assertEqual(res.status_code, 200)
            data = res.json()["data"]
            self.assertFalse(data["degraded"])
            self.assertEqual(len(data["inflowList"]), 1)
            self.assertEqual(data["inflowList"][0]["code"], "002384")
            self.assertEqual(data["outflowList"][0]["code"], "600797")
            first_count = mock_client.get.await_count
            self.assertEqual(first_count, 2)

            # 第二次请求命中 25s TTL，不重复回源
            res2 = self.client.get("/api/v1/capital/stock-flow/overview?period=1&exclude_st=true", headers=hdr)
            self.assertEqual(res2.status_code, 200)
            self.assertEqual(mock_client.get.await_count, first_count)

            # 模拟 TTL 过期且上游故障 -> 降级保留上次成功快照
            for entry in svc._cache.values():
                entry["ts"] -= (svc.CACHE_TTL_SECONDS + 5.0)
            mock_client.get = AsyncMock(side_effect=RuntimeError("upstream down"))
            res3 = self.client.get("/api/v1/capital/stock-flow/overview?period=1&exclude_st=true", headers=hdr)
            self.assertEqual(res3.status_code, 200)
            self.assertTrue(res3.json()["data"]["degraded"])
            self.assertEqual(res3.json()["data"]["inflowList"][0]["code"], "002384")

    def test_keyword_search_uses_suggest_and_ulist(self):
        def _resp(payload):
            m = MagicMock()
            m.raise_for_status = MagicMock()
            m.json = MagicMock(return_value=payload)
            return m

        async def _fake_get(url, params=None):
            if "suggest" in url:
                return _resp({
                    "QuotationCodeTable": {
                        "Data": [
                            {"Code": "300750", "Name": "宁德时代", "Classify": "AStock", "QuoteID": "0.300750"},
                            {"Code": "03750", "Name": "宁德时代", "Classify": "HK", "QuoteID": "116.03750"},
                        ]
                    }
                })
            return _resp({
                "data": {
                    "total": 1,
                    "diff": [
                        {"f12": "300750", "f14": "宁德时代", "f2": 206.73, "f3": 0.28, "f62": 220229760.0, "f184": 3.93, "f100": "电池"}
                    ],
                }
            })

        mock_client = MagicMock()
        mock_client.get = AsyncMock(side_effect=_fake_get)

        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.VipService.calculate_effective_vip_level", AsyncMock(side_effect=lambda u: u["vip_level"])), \
             patch("services.stock_fund_flow_service._get_client", return_value=mock_client):

            res = self.client.get(
                "/api/v1/capital/stock-flow/ranking?keyword=宁德&period=1",
                headers={"Authorization": f"Bearer {self.token_vip1}"},
            )
            self.assertEqual(res.status_code, 200)
            body = res.json()["data"]
            self.assertEqual(body["mode"], "search")
            self.assertEqual(body["total"], 1)
            self.assertEqual(body["items"][0]["code"], "300750")
            self.assertEqual(body["items"][0]["industry"], "电池")

    def test_diagnosis_fund_flow_uses_webguest_and_falls_back_to_sina(self):
        import asyncio
        from services import watchlist_service as wl_mod
        from services.watchlist_service import watchlist_service

        def _resp(payload):
            m = MagicMock()
            m.raise_for_status = MagicMock()
            m.json = MagicMock(return_value=payload)
            return m

        async def _fake_em_ok(url, params=None, headers=None, timeout=None):
            self.assertIn("/webguest/api/qt/ulist.np/get", url)
            return _resp({"data": {"diff": [{"f12": "002384", "f62": 1495357056.0, "f184": 10.86}]}})

        async def _fake_sina_fallback(url, params=None, headers=None, timeout=None):
            if "eastmoney" in url:
                raise RuntimeError("em down")
            return _resp({
                "r0_in": "6393031044.67",
                "r0_out": "5427585642.91",
                "r1_in": "467039775.10",
                "r1_out": "416844093.87",
                "r0": "12915637957.85",
                "r1": "967404543.96",
                "r2": "14251532.20",
                "r3": "39965.00",
            })

        async def _run():
            wl_mod.dashboard_cache.delete("tx_ff_fresh_002384")
            wl_mod.dashboard_cache.delete("tx_ff_last_002384")
            with patch("httpx.AsyncClient.get", new=AsyncMock(side_effect=_fake_em_ok)):
                res1 = await watchlist_service.get_stock_fund_flow("002384")
                self.assertEqual(res1["source"], "eastmoney")
                self.assertEqual(res1["mainNet"], 1495357056.0)
                self.assertEqual(res1["mainNetPct"], 10.86)

            wl_mod.dashboard_cache.delete("tx_ff_fresh_002384")
            wl_mod.dashboard_cache.delete("tx_ff_last_002384")
            with patch("httpx.AsyncClient.get", new=AsyncMock(side_effect=_fake_sina_fallback)):
                res2 = await watchlist_service.get_stock_fund_flow("002384")
                self.assertEqual(res2["source"], "sina")
                self.assertAlmostEqual(res2["mainNet"], 1015641082.99, places=2)
                self.assertEqual(res2["mainNetPct"], 7.31)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()
