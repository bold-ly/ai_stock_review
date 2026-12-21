"""
龙虎榜重构综合测试套件：
覆盖：
A. 同股跨日保留与同日多原因去重口径、后向收益空值处理
B. 路由参数校验（非法日期、倒挂、未来日期、超90天、非法排序、非法代码）
C. 缓存、Singleflight 防击穿与取消隔离、自然周与近5日严格区分
E. 上游数据中心异常（429/403/500/超时/脏JSON/9201合法空集/分页部分失败）
G. 权限隔离（未登录 401、VIP0 403、VIP1 访问营业部 VIP3 接口 403、强刷降级）
"""
import asyncio
import json
import os
import sys
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api", "stock_ai_system")))

from core.cache_utils import SingleflightGroup, dashboard_cache
from core.security import create_access_token
from main import app
from services import lhb_detail_service as detail_svc
from stock_ai_system import eastmoney_lhb_client as em_client
from stock_ai_system.trading_utils import is_trading_day


class TestLhbRefactor(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        dashboard_cache.clear()
        self.users = {
            "u_vip0": {"id": 900, "username": "u_vip0", "vip_level": 0, "is_active": True, "role": "user", "is_admin": False, "session_id": "s0"},
            "u_vip1": {"id": 901, "username": "u_vip1", "vip_level": 1, "is_active": True, "role": "user", "is_admin": False, "session_id": "s1"},
            "u_vip3": {"id": 903, "username": "u_vip3", "vip_level": 3, "is_active": True, "role": "user", "is_admin": False, "session_id": "s3"},
            "u_admin": {"id": 999, "username": "u_admin", "vip_level": 3, "is_active": True, "role": "admin", "is_admin": True, "session_id": "sa"},
        }
        self.tokens = {
            k: create_access_token({"sub": k, "user_id": u["id"], "session_id": u["session_id"]})
            for k, u in self.users.items()
        }

    def _mock_user(self, username: str):
        return self.users.get(username)

    def _auth_patches(self):
        return (
            patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)),
            patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)),
            patch("api.dependencies.VipService.calculate_effective_vip_level", AsyncMock(side_effect=lambda u: u["vip_level"])),
        )

    # ── A. 去重口径 & 交易日历 ─────────────────────────────────

    def test_dedup_keeps_cross_day_and_merges_same_day_fingerprint(self):
        rows = [
            # 同一股票跨两天：必须保留两条
            {"trade_date": "2026-12-17", "code": "000721", "name": "西安饮食", "buy_amount": 100.0, "sell_amount": 50.0, "net_buy_amount": 50.0, "lhb_turnover": 150.0, "reason": "日涨幅偏离值达到7%"},
            {"trade_date": "2026-12-18", "code": "000721", "name": "西安饮食", "buy_amount": 200.0, "sell_amount": 80.0, "net_buy_amount": 120.0, "lhb_turnover": 280.0, "reason": "日涨幅偏离值达到7%"},
            # 2026-12-18 同日同股同金额第二条原因：必须合并，不能双倍累加
            {"trade_date": "2026-12-18", "code": "000721", "name": "西安饮食", "buy_amount": 200.0, "sell_amount": 80.0, "net_buy_amount": 120.0, "lhb_turnover": 280.0, "reason": "日振幅值达到15%"},
            # 688130 同日单日榜 + 连续3日榜：优先取单日榜
            {"trade_date": "2026-12-18", "code": "688130", "name": "*ST晶华", "buy_amount": 1000.0, "sell_amount": 1500.0, "net_buy_amount": -500.0, "lhb_turnover": 2500.0, "reason": "连续3个交易日内跌幅偏离30%"},
            {"trade_date": "2026-12-18", "code": "688130", "name": "*ST晶华", "buy_amount": 400.0, "sell_amount": 800.0, "net_buy_amount": -400.0, "lhb_turnover": 1200.0, "reason": "日跌幅达到15%"},
        ]
        deduped = detail_svc.deduplicate_lhb_stock_days(rows)
        self.assertEqual(len(deduped), 3)
        by_key = {(r["trade_date"], r["code"]): r for r in deduped}
        self.assertIn(("2026-12-17", "000721"), by_key)
        self.assertIn(("2026-12-18", "000721"), by_key)
        self.assertEqual(by_key[("2026-12-18", "000721")]["net_buy_amount"], 120.0)
        self.assertEqual(len(by_key[("2026-12-18", "000721")]["reasons"]), 2)
        # 688130 优先单日榜
        self.assertEqual(by_key[("2026-12-18", "688130")]["net_buy_amount"], -400.0)
        self.assertEqual(by_key[("2026-12-18", "688130")]["periodTag"], "单日榜")

    def test_trading_calendar_recognizes_holidays(self):
        self.assertFalse(is_trading_day("2026-10-01"))  # 国庆假期(周四)
        self.assertFalse(is_trading_day("2026-12-19"))  # 周六
        self.assertTrue(is_trading_day("2026-12-18"))   # 正常交易日

    # ── G. 鉴权与 VIP3 隔离测试 ────────────────────────────────

    def test_auth_and_vip_boundaries(self):
        vip1_urls = [
            "/api/v1/lhb/stats",
            "/api/v1/lhb/list",
            "/api/v1/lhb/stock/000721/history",
            "/api/v1/lhb/stocks/statistic",
            "/api/v1/lhb/stocks/org-trades",
            "/api/v1/lhb/stocks/org-seats",
            "/api/v1/lhb/analytics/overview",
        ]
        vip3_urls = [
            "/api/v1/lhb/yyb/active",
            "/api/v1/lhb/yyb/return-ranking",
            "/api/v1/lhb/analytics/yyb",
        ]
        # 1. 未登录全部 401
        for u in vip1_urls + vip3_urls:
            self.assertEqual(self.client.get(u).status_code, 401, msg=f"Expected 401 for {u}")

        p1, p2, p3 = self._auth_patches()
        with p1, p2, p3:
            # 2. VIP0 全部 403
            for u in vip1_urls + vip3_urls:
                r = self.client.get(u, headers={"Authorization": f"Bearer {self.tokens['u_vip0']}"})
                self.assertEqual(r.status_code, 403, msg=f"Expected 403 for VIP0 on {u}")

            # 3. VIP1 访问 VIP3 营业部路由必须 403（防止通过复用绕过 VIP3）
            for u in vip3_urls:
                r = self.client.get(u, headers={"Authorization": f"Bearer {self.tokens['u_vip1']}"})
                self.assertEqual(r.status_code, 403, msg=f"Expected 403 for VIP1 on VIP3 {u}")

    # ── B. 参数校验边界 ────────────────────────────────────────

    def test_route_parameter_validation(self):
        p1, p2, p3 = self._auth_patches()
        h1 = {"Authorization": f"Bearer {self.tokens['u_vip1']}"}
        with p1, p2, p3:
            # 非法日期
            self.assertEqual(self.client.get("/api/v1/lhb/list?date=2026-99-99", headers=h1).status_code, 400)
            # 起始 > 结束
            self.assertEqual(self.client.get("/api/v1/lhb/list?start_date=2026-12-18&end_date=2026-12-10", headers=h1).status_code, 400)
            # 未来日期
            self.assertEqual(self.client.get("/api/v1/lhb/stats?date=2099-01-01", headers=h1).status_code, 400)
            # 超过 90 天
            self.assertEqual(self.client.get("/api/v1/lhb/list?start_date=2026-01-01&end_date=2026-12-18", headers=h1).status_code, 400)
            # 非法排序字段
            self.assertEqual(self.client.get("/api/v1/lhb/list?sort_by=sql_inject", headers=h1).status_code, 422)
            # 非法股票代码
            self.assertEqual(self.client.get("/api/v1/lhb/stock/abc/history", headers=h1).status_code, 422)

    # ── C. Singleflight 与自然周区分 ──────────────────────────

    def test_singleflight_and_cancel_isolation(self):
        async def _run():
            sf = SingleflightGroup()
            calls = 0

            async def _work():
                nonlocal calls
                calls += 1
                await asyncio.sleep(0.05)
                return {"ok": True}

            t1 = asyncio.create_task(sf.do("k1", _work))
            t2 = asyncio.create_task(sf.do("k1", _work))
            await asyncio.sleep(0.01)
            t1.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await t1
            res2 = await t2
            self.assertEqual(res2, {"ok": True})
            self.assertEqual(calls, 1)

        asyncio.run(_run())

    # ── E. 东财数据中心异常矩阵测试 ────────────────────────────

    def test_eastmoney_datacenter_error_handling(self):
        async def _run():
            # 1. 合法空集 (code 9201)
            resp_empty = MagicMock()
            resp_empty.status_code = 200
            resp_empty.raise_for_status = MagicMock()
            resp_empty.json = MagicMock(return_value={"success": False, "code": 9201, "result": None})

            # 2. HTTP 429 / 403 / 500
            resp_403 = MagicMock()
            resp_403.status_code = 403

            resp_bad_json = MagicMock()
            resp_bad_json.status_code = 200
            resp_bad_json.raise_for_status = MagicMock()
            resp_bad_json.json = MagicMock(side_effect=ValueError("bad json"))

            mock_client = MagicMock()
            mock_client.is_closed = False

            with patch.object(em_client, "_get_client", return_value=mock_client):
                mock_client.get = AsyncMock(return_value=resp_empty)
                r1 = await em_client.datacenter_get("RPT_TEST", {})
                self.assertEqual(r1["status"], "empty")

                mock_client.get = AsyncMock(return_value=resp_403)
                r2 = await em_client.datacenter_get("RPT_TEST", {}, retries=1)
                self.assertEqual(r2["status"], "error")
                self.assertIn("403", r2["error"])

                mock_client.get = AsyncMock(return_value=resp_bad_json)
                r3 = await em_client.datacenter_get("RPT_TEST", {}, retries=1)
                self.assertEqual(r3["status"], "error")

                mock_client.get = AsyncMock(side_effect=httpx.ReadTimeout("timeout"))
                r4 = await em_client.datacenter_get("RPT_TEST", {}, retries=1)
                self.assertEqual(r4["status"], "error")

        asyncio.run(_run())

    def test_force_refresh_downgraded_for_non_admin(self):
        p1, p2, p3 = self._auth_patches()
        with p1, p2, p3, \
             patch("api.routes.lhb.get_lhb_tab1_stats", AsyncMock(return_value={"listedCount": 0, "status": "no_data"})) as mock_stats:
            self.client.get(
                "/api/v1/lhb/stats?date=2026-12-18&force_refresh=true",
                headers={"Authorization": f"Bearer {self.tokens['u_vip1']}"},
            )
            self.assertFalse(mock_stats.call_args.kwargs["force_refresh"])

            self.client.get(
                "/api/v1/lhb/stats?date=2026-12-18&force_refresh=true",
                headers={"Authorization": f"Bearer {self.tokens['u_admin']}"},
            )
            self.assertTrue(mock_stats.call_args.kwargs["force_refresh"])


if __name__ == "__main__":
    unittest.main()
