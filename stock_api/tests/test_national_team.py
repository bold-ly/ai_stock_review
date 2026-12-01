"""
单元测试：国家队动向（VIP2 鉴权、管理员同步权限、份额拆分异常过滤、KPI与趋势聚合）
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
from services.national_team_service import _compute_net_inflow_yi, _parse_num, national_team_service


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
        # 正常增持：100亿份 -> 110亿份，净值 4.0 -> +40.0 亿元
        self.assertEqual(_compute_net_inflow_yi(110e8, 100e8, 4.0), 40.0)
        # 份额突变超过 50%（拆分/折算）：100亿份 -> 200亿份 -> 过滤为 0.0
        self.assertEqual(_compute_net_inflow_yi(200e8, 100e8, 4.0), 0.0)
        # 无前值：0.0
        self.assertEqual(_compute_net_inflow_yi(100e8, None, 4.0), 0.0)
        # 千分位逗号解析
        self.assertEqual(_parse_num("41,260,000,000"), 41260000000.0)
        self.assertEqual(_parse_num("2.4607"), 2.4607)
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
        import asyncio
        import pandas as pd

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

        df_sina = pd.DataFrame([
            {"date": "2026-11-27", "open": 3595.0, "high": 3610.0, "low": 3590.0, "close": 3606.49, "volume": 1000},
            {"date": "2026-11-30", "open": 3610.0, "high": 3679.93, "low": 3592.76, "close": 3674.49, "volume": 2000},
        ])

        async def _run():
            with patch.object(type(national_team_service), "db", new_callable=lambda: property(lambda self: mock_db)):
                # 1. 目标日期 <= 库内最新日期：跳过外网请求
                with patch("services.national_team_service.ak.stock_zh_index_daily") as mock_ak:
                    saved_skip = await national_team_service.ensure_sh_index_history(target_date="2026-11-27")
                    self.assertEqual(saved_skip, 0)
                    mock_ak.assert_not_called()

                # 2. 目标日期 > 库内最新日期：仅增量写入缺失的新日期（2026-11-30），不覆盖旧日期
                with patch("services.national_team_service.ak.stock_zh_index_daily", return_value=df_sina) as mock_ak:
                    saved_inc = await national_team_service.ensure_sh_index_history(target_date="2026-11-30")
                    self.assertEqual(saved_inc, 1)
                    mock_ak.assert_called_once()
                    saved_items = mock_db.save_sh_index_kline_batch.call_args[0][0]
                    self.assertEqual(len(saved_items), 1)
                    self.assertEqual(saved_items[0]["trade_date"], "2026-11-30")
                    self.assertEqual(saved_items[0]["close_price"], 3674.49)

        asyncio.run(_run())


if __name__ == "__main__":
    unittest.main()
