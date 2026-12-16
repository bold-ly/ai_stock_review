"""
单元测试：国家队持仓（VIP2 鉴权、管理员同步权限、份额拆分异常过滤、KPI与趋势聚合）
"""
import os
import sys
import unittest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../stock_ai_system")))

from main import app
from core.security import create_access_token
from core.cache_utils import dashboard_cache
from services.national_team_service import NationalTeamService, _build_flow_row, _parse_num, national_team_service


class TestNationalTeam(unittest.TestCase):

    def setUp(self):
        app.dependency_overrides.clear()
        dashboard_cache.clear()
        self.client = TestClient(app)

        self.vip1_user = {
            "id": 201,
            "username": "vip1_user",
            "vip_level": 1,
            "is_admin": False,
            "role": "user",
            "session_id": "s_vip1",
        }
        self.vip2_user = {
            "id": 202,
            "username": "vip2_user",
            "vip_level": 2,
            "is_admin": False,
            "role": "user",
            "session_id": "s_vip2",
        }
        self.admin_user = {
            "id": 1,
            "username": "admin_user",
            "vip_level": 4,
            "is_admin": True,
            "role": "admin",
            "session_id": "s_admin",
        }
        self.token_vip1 = create_access_token({"sub": "vip1_user", "user_id": 201, "session_id": "s_vip1"})
        self.token_vip2 = create_access_token({"sub": "vip2_user", "user_id": 202, "session_id": "s_vip2"})
        self.token_admin = create_access_token({"sub": "admin_user", "user_id": 1, "session_id": "s_admin"})

    def tearDown(self):
        app.dependency_overrides.clear()

    def _mock_user(self, username: str):
        return {
            "vip1_user": self.vip1_user,
            "vip2_user": self.vip2_user,
            "admin_user": self.admin_user,
        }.get(username)

    def test_split_jump_filter_and_inflow_calculation(self):
        def flow(shares, previous, nav, split_factor=None):
            return _build_flow_row("2024-02-08", "563300", shares, previous, nav, split_factor)

        self.assertEqual(flow(110e8, 100e8, 4.0)["net_inflow"], 40.0)
        self.assertIsNone(flow(200e8, 100e8, 4.0)["net_inflow"])
        self.assertEqual(flow(200e8, 100e8, 4.0)["flow_status"], "needs_review")
        self.assertEqual(flow(200e8, 100e8, 4.0, split_factor=2)["net_inflow"], 0.0)
        self.assertEqual(flow(8466174000, 1553674000, 0.7752, split_factor=1)["net_inflow"], 53.5857)
        self.assertIsNone(flow(100e8, None, 4.0)["net_inflow"])
        self.assertIsNone(flow(110e8, 100e8, None)["net_inflow"])
        self.assertEqual(flow(100e8, 100e8, 4.0)["net_inflow"], 0.0)
        # 千分位逗号解析
        self.assertEqual(_parse_num("41,260,000,000"), 41260000000.0)
        self.assertEqual(_parse_num("2.4607"), 2.4607)

    def test_historical_scale_never_uses_next_day_nav(self):
        service = NationalTeamService()
        db = MagicMock()
        db.get_etf_previous_session_shares = AsyncMock(return_value={"510300": 1e9})
        db.save_etf_daily_flows = AsyncMock(side_effect=len)
        navs = {"2026-12-15": 1.5678}
        with patch.object(NationalTeamService, "db", property(lambda _: db)), \
             patch.object(service, "_fetch_etf_nav_history", AsyncMock(return_value=navs)):
            saved = asyncio.run(service._save_scale({
                "2026-12-14": {"510300": 1.1e9},
                "2026-12-15": {"510300": 1.1e9},
            }))
        self.assertEqual(saved, 2)
        first = db.save_etf_daily_flows.await_args_list[0].args[0][0]
        second = db.save_etf_daily_flows.await_args_list[1].args[0][0]
        self.assertEqual(first["flow_status"], "missing_nav")
        self.assertIsNone(first["nav"])
        self.assertIsNone(first["net_inflow"])
        self.assertEqual(second["net_inflow"], 1.5678)
        self.assertEqual(_parse_num("--"), 0.0)

    def test_auth_and_vip2_access_control(self):
        # 1. 未登录 -> 401
        for path in [
            "/api/v1/national-team/overview",
            "/api/v1/national-team/trend",
            "/api/v1/national-team/structure",
        ]:
            self.assertEqual(self.client.get(path).status_code, 401)
        self.assertEqual(self.client.post("/api/v1/national-team/sync").status_code, 401)

        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.VipService.calculate_effective_vip_level", AsyncMock(side_effect=lambda u: u["vip_level"])):

            # 2. VIP1 访问 -> 403
            res_vip1 = self.client.get(
                "/api/v1/national-team/overview",
                headers={"Authorization": f"Bearer {self.token_vip1}"},
            )
            self.assertEqual(res_vip1.status_code, 403)

            # 3. VIP2 访问数据接口 -> 200；但调用 /sync -> 403
            all_rows = [
                {
                    "tradeDate": "2024-10-08",
                    "etfCode": "510300",
                    "etfName": "华泰柏瑞沪深300ETF",
                    "category": "沪深300",
                    "exchange": "SSE",
                    "shares": 800e8,
                    "nav": 4.0,
                    "netInflow": 5000.0,
                },
                {
                    "tradeDate": "2026-07-03",
                    "etfCode": "588000",
                    "etfName": "华夏科创50ETF",
                    "category": "科创50",
                    "exchange": "SSE",
                    "shares": 900e8,
                    "nav": 1.1,
                    "netInflow": 1200.0,
                },
            ]

            async def fake_get_flows(start_date=None, end_date=None):
                return [
                    r for r in all_rows
                    if (not start_date or r["tradeDate"] >= start_date)
                    and (not end_date or r["tradeDate"] <= end_date)
                ]

            mock_db = MagicMock()
            mock_db.get_etf_daily_flows = AsyncMock(side_effect=fake_get_flows)
            mock_db.get_sh_index_close_map = AsyncMock(return_value={"2024-10-08": 3489.0, "2026-07-03": 3600.0})

            with patch.object(type(national_team_service), "db", new_callable=lambda: property(lambda self: mock_db)):
                res_ov = self.client.get(
                    "/api/v1/national-team/overview",
                    headers={"Authorization": f"Bearer {self.token_vip2}"},
                )
                self.assertEqual(res_ov.status_code, 200)
                kpis = res_ov.json()["data"]["kpis"]
                self.assertEqual(kpis["round1PeakWanYi"], 0.5)
                self.assertEqual(kpis["round2InflowYi"], 1200.0)

                res_tr = self.client.get(
                    "/api/v1/national-team/trend",
                    headers={"Authorization": f"Bearer {self.token_vip2}"},
                )
                self.assertEqual(res_tr.status_code, 200)
                self.assertEqual(len(res_tr.json()["data"]["dates"]), 2)

                res_st = self.client.get(
                    "/api/v1/national-team/structure?period=round2",
                    headers={"Authorization": f"Bearer {self.token_vip2}"},
                )
                self.assertEqual(res_st.status_code, 200)
                self.assertEqual(res_st.json()["data"]["categories"][0]["category"], "科创50")

            # VIP2 调管理员同步 -> 403
            res_sync_denied = self.client.post(
                "/api/v1/national-team/sync",
                headers={"Authorization": f"Bearer {self.token_vip2}"},
            )
            self.assertEqual(res_sync_denied.status_code, 403)

            # 4. 管理员调同步 -> 200
            with patch.object(national_team_service, "sync_latest_day", AsyncMock(return_value={"success": True, "saved": 18})):
                res_sync_ok = self.client.post(
                    "/api/v1/national-team/sync",
                    headers={"Authorization": f"Bearer {self.token_admin}"},
                )
                self.assertEqual(res_sync_ok.status_code, 200)

    def test_ensure_sh_index_history_incremental_sync(self):
        # 构造已有 >= 800 条历史记录且最新日期停留在 2026-11-27 的模拟数据
        existing_map = {f"2023-01-{i:02d}": 3200.0 for i in range(1, 30)}
        existing_map.update({f"2024-{m:02d}-{d:02d}": 3300.0 for m in range(1, 13) for d in range(1, 29)})
        existing_map.update({f"2025-{m:02d}-{d:02d}": 3400.0 for m in range(1, 13) for d in range(1, 29)})
        existing_map.update({f"2026-{m:02d}-{d:02d}": 3600.0 for m in range(1, 11) for d in range(1, 28)})
        existing_map["2026-11-27"] = 3606.49
        self.assertGreaterEqual(len(existing_map), 800)

        mock_db = MagicMock()
        mock_db.get_sh_index_close_map = AsyncMock(return_value=existing_map)
        mock_db.save_sh_index_kline_batch = AsyncMock(return_value=1)

        sina_rows = [
            {"date": "2026-11-27", "open": 3595.0, "high": 3610.0, "low": 3590.0, "close": 3606.49, "volume": 1000},
            {"date": "2026-11-30", "open": 3610.0, "high": 3679.93, "low": 3592.76, "close": 3674.49, "volume": 2000},
        ]

        async def _run():
            with patch.object(type(national_team_service), "db", new_callable=lambda: property(lambda self: mock_db)):
                # 1. 目标日期 <= 库内最新日期：跳过外网请求
                with patch("services.national_team_service.fetch_sina_daily_rows", new_callable=AsyncMock) as fetch:
                    saved_skip = await national_team_service.ensure_sh_index_history(target_date="2026-11-27")
                    self.assertEqual(saved_skip, 0)
                    fetch.assert_not_awaited()

                # 2. 目标日期 > 库内最新日期：仅增量写入缺失的新日期（2026-11-30），不覆盖旧日期
                with patch("services.national_team_service.fetch_sina_daily_rows", AsyncMock(return_value=sina_rows)) as fetch:
                    saved_inc = await national_team_service.ensure_sh_index_history(target_date="2026-11-30")
                    self.assertEqual(saved_inc, 1)
                    fetch.assert_awaited_once_with("sh000001")
                    saved_items = mock_db.save_sh_index_kline_batch.call_args[0][0]
                    self.assertEqual(len(saved_items), 1)
                    self.assertEqual(saved_items[0]["trade_date"], "2026-11-30")
                    self.assertEqual(saved_items[0]["close_price"], 3674.49)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()
