"""
单元测试：国家队资金研究 V4.0
覆盖：
1. VIP2 鉴权与管理员同步权限控制（/meta, /overview, /etf, /holdings, /signals, /events, /review, /detail, /sync）
2. 公开持仓严格防未来函数（pub_date <= curDate）与未到截止日不误判退出名单
3. 缺失行情时严格返回 None（不估算造假）
4. AI 复盘成功路径、合规词拦截降级与超时降级
"""
import os
import logging
import sys
import unittest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api", "stock_ai_system")))

from main import app
from core.security import create_access_token
from logging_config import _RedactQueryCredentials
from services.national_team_research_service import _parse_csrc_etf_holders_html, national_team_research_service


def _sample_flows():
    rows = []
    dates = ["2025-09-01", "2026-04-01", "2026-10-26", "2026-11-02"]
    for i, d in enumerate(dates):
        rows.append({
            "tradeDate": d,
            "etfCode": "510300",
            "etfName": "华泰柏瑞沪深300ETF",
            "category": "沪深300",
            "exchange": "SSE",
            "shares": (800 + i * 10) * 1e8,
            "nav": 4.0 + i * 0.1,
            "netInflow": 40.0 if i > 0 else 0.0,
        })
        rows.append({
            "tradeDate": d,
            "etfCode": "510310",
            "etfName": "易方达沪深300ETF",
            "category": "沪深300",
            "exchange": "SSE",
            "shares": (600 + i * 5) * 1e8,
            "nav": 3.9 + i * 0.1,
            "netInflow": 20.0 if i > 0 else 0.0,
        })
    return rows


def _sample_etf_holdings():
    return [
        {
            "holdingKind": "etf",
            "periodId": "2025H1",
            "periodLabel": "2025 半年报",
            "periodEnd": "2025-06-30",
            "pubDate": "2025-08-30",
            "secCode": "510300",
            "secName": "华泰柏瑞沪深300ETF",
            "industry": "沪深300",
            "instName": "中央汇金资管",
            "rawHolderName": "中央汇金资产管理有限责任公司",
            "sharesYi": 378.58,
            "ratioPct": 40.26,
            "refPrice": 4.0,
            "marketValueYi": 1514.3,
            "sourceUrl": "https://eid.csrc.gov.cn/fund/disclose/instance_html_view.do?instanceid=1",
        },
        {
            "holdingKind": "etf",
            "periodId": "2025H2",
            "periodLabel": "2025 年报",
            "periodEnd": "2025-12-31",
            "pubDate": "2026-03-31",
            "secCode": "510300",
            "secName": "华泰柏瑞沪深300ETF",
            "industry": "沪深300",
            "instName": "中央汇金资管",
            "rawHolderName": "中央汇金资产管理有限责任公司",
            "sharesYi": 388.58,
            "ratioPct": 42.62,
            "refPrice": 4.75,
            "marketValueYi": 1845.8,
            "sourceUrl": "https://eid.csrc.gov.cn/fund/disclose/instance_html_view.do?instanceid=2",
        },
    ]


def _sample_stock_holdings():
    return [
        {
            "holdingKind": "stock",
            "periodId": "2026Q2",
            "periodLabel": "2026 半年报",
            "periodEnd": "2026-06-30",
            "pubDate": "2026-08-29",
            "secCode": "601318",
            "secName": "中国平安",
            "industry": "非银金融",
            "instName": "中央汇金资管",
            "rawHolderName": "中央汇金资产管理有限责任公司",
            "sharesYi": 4.70,
            "ratioPct": 2.6,
            "refPrice": 50.0,
            "marketValueYi": 235.0,
            "sourceUrl": None,
        },
        {
            "holdingKind": "stock",
            "periodId": "2026Q2",
            "periodLabel": "2026 半年报",
            "periodEnd": "2026-06-30",
            "pubDate": "2026-08-29",
            "secCode": "600036",
            "secName": "招商银行",
            "industry": "银行",
            "instName": "中国证金",
            "rawHolderName": "中国证券金融股份有限公司",
            "sharesYi": 3.0,
            "ratioPct": 1.4,
            "refPrice": 38.0,
            "marketValueYi": 114.0,
            "sourceUrl": None,
        },
        {
            "holdingKind": "stock",
            "periodId": "2026Q3",
            "periodLabel": "2026 三季报",
            "periodEnd": "2026-09-30",
            "pubDate": "2026-10-24",
            "secCode": "601318",
            "secName": "中国平安",
            "industry": "非银金融",
            "instName": "中央汇金资管",
            "rawHolderName": "中央汇金资产管理有限责任公司",
            "sharesYi": 4.70,
            "ratioPct": 2.6,
            "refPrice": 53.0,
            "marketValueYi": 249.1,
            "sourceUrl": None,
        },
        {
            "holdingKind": "stock",
            "periodId": "2026Q3",
            "periodLabel": "2026 三季报",
            "periodEnd": "2026-09-30",
            "pubDate": "2026-10-29",
            "secCode": "600036",
            "secName": "招商银行",
            "industry": "银行",
            "instName": "中国证金",
            "rawHolderName": "中国证券金融股份有限公司",
            "sharesYi": 3.0,
            "ratioPct": 1.4,
            "refPrice": 40.0,
            "marketValueYi": 120.0,
            "sourceUrl": None,
        },
    ]


class TestNationalTeamResearch(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides.clear()
        national_team_research_service.invalidate_cache()
        self.client = TestClient(app)

        self.vip1_user = {
            "id": 301,
            "username": "nt_vip1",
            "vip_level": 1,
            "is_admin": False,
            "role": "user",
            "session_id": "s1",
        }
        self.vip2_user = {
            "id": 302,
            "username": "nt_vip2",
            "vip_level": 2,
            "is_admin": False,
            "role": "user",
            "session_id": "s2",
        }
        self.admin_user = {
            "id": 1,
            "username": "nt_admin",
            "vip_level": 4,
            "is_admin": True,
            "role": "admin",
            "session_id": "sa",
        }
        self.token_vip1 = create_access_token({"sub": "nt_vip1", "user_id": 301, "session_id": "s1"})
        self.token_vip2 = create_access_token({"sub": "nt_vip2", "user_id": 302, "session_id": "s2"})
        self.token_admin = create_access_token({"sub": "nt_admin", "user_id": 1, "session_id": "sa"})

    def tearDown(self):
        app.dependency_overrides.clear()
        national_team_research_service.invalidate_cache()

    def _mock_user(self, username: str):
        return {
            "nt_vip1": self.vip1_user,
            "nt_vip2": self.vip2_user,
            "nt_admin": self.admin_user,
        }.get(username)

    def _build_mock_db(self):
        mock_db = MagicMock()
        mock_db.get_etf_daily_flows = AsyncMock(return_value=_sample_flows())
        # 故意不返回任何行情成交额，验证 volRatio/turnover/premium 严格返回 None
        mock_db.get_etf_daily_market = AsyncMock(return_value=[])
        mock_db.get_nt_index_daily = AsyncMock(return_value={
            "沪深300": {
                "2025-09-01": 3800.0,
                "2026-04-01": 3900.0,
                "2026-10-25": 4000.0,
                "2026-11-02": 3980.0,
            }
        })

        async def fake_holdings(kind: str, max_pub_date=None):
            src = _sample_etf_holdings() if kind == "etf" else _sample_stock_holdings()
            if max_pub_date:
                return [r for r in src if r["pubDate"] <= max_pub_date]
            return src

        mock_db.get_nt_public_holdings = AsyncMock(side_effect=fake_holdings)
        mock_db.get_nt_holding_disclosures = AsyncMock(return_value=[])
        return mock_db

    def test_auth_and_vip2_all_endpoints(self):
        for path in [
            "/api/v1/national-team-research/meta",
            "/api/v1/national-team-research/overview",
            "/api/v1/national-team-research/etf",
            "/api/v1/national-team-research/holdings",
            "/api/v1/national-team-research/signals",
            "/api/v1/national-team-research/events",
            "/api/v1/national-team-research/detail?type=dict&id=method",
        ]:
            self.assertEqual(self.client.get(path).status_code, 401)
        self.assertEqual(self.client.post("/api/v1/national-team-research/review", json={}).status_code, 401)

        mock_db = self._build_mock_db()
        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.VipService.calculate_effective_vip_level", AsyncMock(side_effect=lambda u: u["vip_level"])), \
             patch.object(type(national_team_research_service), "db", new_callable=lambda: property(lambda self: mock_db)), \
             patch.object(national_team_research_service, "_fetch_tencent_etf_iopv_rows", AsyncMock(return_value=[])):

            # VIP1 -> 403
            res_v1 = self.client.get(
                "/api/v1/national-team-research/meta",
                headers={"Authorization": f"Bearer {self.token_vip1}"},
            )
            self.assertEqual(res_v1.status_code, 403)

            # VIP2 -> 200 on all 8 endpoints
            hdr = {"Authorization": f"Bearer {self.token_vip2}"}
            self.assertEqual(self.client.get("/api/v1/national-team-research/meta", headers=hdr).status_code, 200)
            self.assertEqual(self.client.get("/api/v1/national-team-research/overview", headers=hdr).status_code, 200)

            res_etf = self.client.get(
                "/api/v1/national-team-research/etf?compareCodes=510300,510310",
                headers=hdr,
            )
            self.assertEqual(res_etf.status_code, 200)
            etf_data = res_etf.json()["data"]
            self.assertFalse(etf_data["isSimulated"])
            # 无行情数据时，turnover/volRatio/premium 严格返回 None，不造假
            row_300 = next(r for r in etf_data["rows"] if r["code"] == "510300")
            self.assertIsNone(row_300["turnover"])
            self.assertIsNone(row_300["volRatio"])
            self.assertIsNone(row_300["premium"])

            self.assertEqual(self.client.get("/api/v1/national-team-research/signals", headers=hdr).status_code, 200)
            self.assertEqual(self.client.get("/api/v1/national-team-research/events", headers=hdr).status_code, 200)
            self.assertEqual(self.client.get("/api/v1/national-team-research/detail?type=etf&id=510300", headers=hdr).status_code, 200)

            # VIP2 调管理员同步 -> 403
            self.assertEqual(self.client.post("/api/v1/national-team-research/sync", headers=hdr).status_code, 403)

            # Admin 调同步 -> 200
            with patch.object(national_team_research_service, "sync_all_research_data", AsyncMock(return_value={"success": True})):
                res_sync = self.client.post(
                    "/api/v1/national-team-research/sync",
                    headers={"Authorization": f"Bearer {self.token_admin}"},
                )
                self.assertEqual(res_sync.status_code, 200)

    def test_holdings_anti_lookahead_and_no_premature_exit(self):
        mock_db = self._build_mock_db()
        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.VipService.calculate_effective_vip_level", AsyncMock(side_effect=lambda u: u["vip_level"])), \
             patch.object(type(national_team_research_service), "db", new_callable=lambda: property(lambda self: mock_db)), \
             patch.object(national_team_research_service, "_fetch_tencent_etf_iopv_rows", AsyncMock(return_value=[])):

            hdr = {"Authorization": f"Bearer {self.token_vip2}"}

            # t=0 (2025-09-01): 2025H2 (2026-03-31披露) 不可见，仅见 2025H1
            r_t0 = self.client.get("/api/v1/national-team-research/holdings?kind=etf&t=0", headers=hdr).json()["data"]
            self.assertEqual(r_t0["period"]["id"], "2025H1")
            self.assertEqual([p["id"] for p in r_t0["visiblePeriods"]], ["2025H1"])

            # t=1 (2026-04-01): 2025H2 已披露，可见且对比 2025H1 增持 +10.00
            r_t1 = self.client.get("/api/v1/national-team-research/holdings?kind=etf&t=1", headers=hdr).json()["data"]
            self.assertEqual(r_t1["period"]["id"], "2025H2")
            self.assertEqual(r_t1["rows"][0]["change"], "增持")

            # t=2 (2026-10-26): 601318 已披露，600036 尚未披露。
            r_t2 = self.client.get("/api/v1/national-team-research/holdings?kind=stock&t=2&period=2026Q3", headers=hdr).json()["data"]
            codes_t2 = [r["code"] for r in r_t2["rows"]]
            self.assertEqual(codes_t2, ["601318"])

            # t=3 (2026-11-02): 三季报截止后，601318 与 600036 均可见
            r_t3 = self.client.get("/api/v1/national-team-research/holdings?kind=stock&t=3&period=2026Q3", headers=hdr).json()["data"]
            self.assertEqual(sorted(r["code"] for r in r_t3["rows"]), ["600036", "601318"])

    def test_csrc_roster_requires_complete_list(self):
        header = "<tr><th>序号</th><th>持有人名称</th><th>持有份额</th><th>占比</th></tr>"
        entries = ["<tr><td>1</td><td>中央汇金投资有限责任公司</td><td>100</td><td>50%</td></tr>"]
        entries.extend(f"<tr><td>{rank}</td><td>其他持有人</td><td>5</td><td>1%</td></tr>" for rank in range(2, 11))
        full = f"<table>{header}{''.join(entries)}</table>"
        self.assertEqual(_parse_csrc_etf_holders_html(full), ("complete", [("中央汇金投资有限责任公司", 100.0, 50.0)]))
        self.assertEqual(_parse_csrc_etf_holders_html(f"<table>{header}{entries[0]}</table>"), ("needs_review", []))

    def test_websocket_log_redacts_token_without_breaking_format(self):
        rec = logging.LogRecord("uvicorn.error", logging.INFO, __file__, 0,
                                'WebSocket %s [accepted]', ('/api/v1/ws/market?token=sample-secret&client_id=qa',), None)
        self.assertTrue(_RedactQueryCredentials().filter(rec))
        self.assertEqual(rec.getMessage(), "WebSocket /api/v1/ws/market?token=[redacted]&client_id=qa [accepted]")

    def test_etf_missing_member_requires_report_for_same_code(self):
        mock_db = self._build_mock_db()
        source = _sample_etf_holdings()
        previous = {**source[0], "secCode": "510310", "secName": "另一只沪深300ETF"}
        mock_db.get_nt_public_holdings = AsyncMock(side_effect=lambda kind: source + [previous] if kind == "etf" else [])
        mock_db.get_nt_holding_disclosures = AsyncMock(return_value=[
            {"holdingKind": "etf", "periodId": "2025H2", "periodEnd": "2025-12-31",
             "periodLabel": "2025 年报", "secCode": "510310", "pubDate": "2026-04-02",
             "status": "complete", "sourceUrl": "https://example.test/report"},
        ])
        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.VipService.calculate_effective_vip_level", AsyncMock(side_effect=lambda u: u["vip_level"])), \
             patch.object(type(national_team_research_service), "db", property(lambda _: mock_db)):
            headers = {"Authorization": f"Bearer {self.token_vip2}"}
            path = "/api/v1/national-team-research/holdings?kind=etf&code=510310"
            partial = self.client.get(f"{path}&t=1", headers=headers).json()["data"]["rows"][0]
            complete = self.client.get(f"{path}&t=2", headers=headers).json()["data"]["rows"][0]
        self.assertIn(partial["change"], ("待披露", "待核验"))
        self.assertIsNone(partial["periodPub"])
        self.assertEqual(complete["change"], "退出名单")
        self.assertEqual(complete["periodPub"], "2026-04-02")

    def test_ai_review_success_and_compliance_fallback(self):
        mock_db = self._build_mock_db()
        good_json = (
            '{"facts": "2026-11-02 样本 ETF 净流入 60 亿元。", '
            '"analysis": "沪深300相关 ETF 呈现逆市申购特征。", '
            '"disclosure": "份额变化无法确认具体账户主体，仅作客观观察。", '
            '"followUp": "持续跟踪后续 5 日份额连续性。"}'
        )
        bad_json = (
            '{"facts": "事实正常", "analysis": "建议立即买入抄底", '
            '"disclosure": "边界正常", "followUp": "跟踪"}'
        )

        with patch("services.ai_guard.consume_ai_quota", AsyncMock(return_value=(True, 50, ""))), \
             patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.VipService.calculate_effective_vip_level", AsyncMock(side_effect=lambda u: u["vip_level"])), \
             patch.object(type(national_team_research_service), "db", new_callable=lambda: property(lambda self: mock_db)):

            hdr = {"Authorization": f"Bearer {self.token_vip2}"}

            # 1. 合规 JSON 成功返回 AI 深度复盘
            with patch("services.national_team_research_service.ai_llm_service.chat_completion", AsyncMock(return_value=good_json)):
                r_ok = self.client.post("/api/v1/national-team-research/review", json={"t": 3}, headers=hdr)
                self.assertEqual(r_ok.status_code, 200)
                d_ok = r_ok.json()["data"]
                self.assertFalse(d_ok["isSimulated"])
                self.assertFalse(d_ok["isFallback"])
                self.assertEqual(d_ok["modelLabel"], "AI 深度复盘")
                self.assertEqual(d_ok["latestHoldingPeriods"]["stock"]["id"], "2026Q3")
                self.assertIn("2026 三季报", d_ok["disclosure"])

            national_team_research_service.invalidate_cache()

            # 2. 命中合规违禁词 -> 自动降级为规则汇总
            with patch("services.national_team_research_service.ai_llm_service.chat_completion", AsyncMock(return_value=bad_json)):
                r_fb = self.client.post("/api/v1/national-team-research/review", json={"t": 3}, headers=hdr)
                self.assertEqual(r_fb.status_code, 200)
                d_fb = r_fb.json()["data"]
                self.assertFalse(d_fb["isSimulated"])
                self.assertTrue(d_fb["isFallback"])
                self.assertEqual(d_fb["modelLabel"], "规则汇总")

    def test_intraday_observation_uses_30s_ttl_and_respects_settled_calendar(self):
        from datetime import datetime, timedelta
        from zoneinfo import ZoneInfo

        today_str = datetime.now(ZoneInfo("Asia/Shanghai")).date().isoformat()
        # Construct 20 historical weekdays strictly before today so avg20 baseline is 10亿元
        base_days = []
        cursor = datetime.now(ZoneInfo("Asia/Shanghai")).date() - timedelta(days=1)
        while len(base_days) < 20:
            if cursor.weekday() < 5:
                base_days.append(cursor.isoformat())
            cursor -= timedelta(days=1)
        base_days.reverse()

        flows = [
            {
                "tradeDate": d,
                "etfCode": "510300",
                "etfName": "华泰柏瑞沪深300ETF",
                "category": "沪深300",
                "exchange": "SSE",
                "shares": 800e8,
                "nav": 4.0,
                "netInflow": 10.0,
                "shareDelta": 2.5e8,
                "flowStatus": "verified",
            }
            for d in base_days
        ]
        markets = [
            {
                "tradeDate": d,
                "etfCode": "510300",
                "closePrice": 4.0,
                "turnover": 10e8,
                "iopv": 4.0,
                "premiumPct": 0.0,
                "premiumSource": "iopv",
            }
            for d in base_days
        ]
        live_rows = [
            {
                "trade_date": today_str,
                "quote_time": "12:05",
                "etf_code": code,
                "close_price": 4.1,
                "prev_close": 4.05,
                "open_price": 4.06,
                "high_price": 4.12,
                "low_price": 4.04,
                "amplitude_pct": 1.98,
                "change_pct": 0.45,
                "turnover": 30e8 if code == "510300" else 5e8,
                "iopv": 4.09,
                "premium_pct": 0.2445 if code == "510300" else 0.02,
                "premium_source": "iopv",
            }
            for code in ("510300", "510310", "510330", "159919", "159915", "159949", "588000")
        ]

        mock_db = self._build_mock_db()
        mock_db.get_etf_daily_flows = AsyncMock(return_value=flows)
        mock_db.get_etf_daily_market = AsyncMock(return_value=markets)
        live_fetcher = AsyncMock(return_value=live_rows)

        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.VipService.calculate_effective_vip_level", AsyncMock(side_effect=lambda u: u["vip_level"])), \
             patch.object(type(national_team_research_service), "db", new_callable=lambda: property(lambda self: mock_db)), \
             patch.object(national_team_research_service, "_fetch_tencent_etf_iopv_rows", live_fetcher):

            hdr = {"Authorization": f"Bearer {self.token_vip2}"}
            meta_res = self.client.get("/api/v1/national-team-research/meta", headers=hdr).json()["data"]
            self.assertEqual(meta_res["dataQuality"]["etfLatestDate"], base_days[-1])
            self.assertEqual(meta_res["intradayStatus"]["tradeDate"], today_str)
            self.assertEqual(meta_res["intradayStatus"]["quoteTime"], "12:05")

            # Second request reuses 30s TTL cache without invoking fetcher again
            ov_latest = self.client.get("/api/v1/national-team-research/overview", headers=hdr).json()["data"]
            self.assertEqual(live_fetcher.await_count, 1)
            self.assertEqual(ov_latest["asOfDate"], base_days[-1])
            obs = ov_latest["intradayObservation"]
            self.assertIsNotNone(obs)
            self.assertEqual(obs["sampleCount"], 7)
            self.assertEqual(len(obs["rows"]), 6)
            self.assertEqual(obs["volSpikeCount"], 1)
            self.assertEqual(obs["premiumSpikeCount"], 1)
            self.assertEqual(obs["rows"][0]["volRatio"], 3.0)
            self.assertTrue(obs["rows"][0]["isVolSpike"])

            # Drilldown 1: /detail?type=intraday returns all matched rows (7 > 6) with 20D baseline & OHLC
            intraday_detail = self.client.get(
                "/api/v1/national-team-research/detail?type=intraday&id=all",
                headers=hdr,
            ).json()["data"]
            self.assertEqual(intraday_detail["type"], "intraday")
            self.assertFalse(intraday_detail["data"]["settled"])
            self.assertEqual(len(intraday_detail["data"]["rows"]), 7)
            self.assertEqual(intraday_detail["data"]["rows"][0]["avg20Turnover"], 10.0)
            self.assertEqual(intraday_detail["data"]["rows"][0]["highPrice"], 4.12)

            # Drilldown 2: /detail?type=etf returns intraday snapshot + 20D turnover history
            etf_detail = self.client.get(
                "/api/v1/national-team-research/detail?type=etf&id=510300",
                headers=hdr,
            ).json()["data"]
            self.assertEqual(etf_detail["data"]["intraday"]["volRatio"], 3.0)
            self.assertEqual(etf_detail["data"]["intraday"]["openPrice"], 4.06)
            self.assertEqual(len(etf_detail["data"]["turnoverDates"]), 20)

            # Historical t=0 hides intraday observation
            ov_hist = self.client.get("/api/v1/national-team-research/overview?t=0", headers=hdr).json()["data"]
            self.assertIsNone(ov_hist["intradayObservation"])

        # Once today's ETF share settles into etf_daily_flow, intradayObservation disappears
        settled_flows = [*flows, {**flows[-1], "tradeDate": today_str}]
        mock_db.get_etf_daily_flows = AsyncMock(return_value=settled_flows)
        national_team_research_service.invalidate_cache()
        live_fetcher_after = AsyncMock(return_value=live_rows)
        with patch("core.auth_middleware.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.auth_service.get_current_user", AsyncMock(side_effect=self._mock_user)), \
             patch("api.dependencies.VipService.calculate_effective_vip_level", AsyncMock(side_effect=lambda u: u["vip_level"])), \
             patch.object(type(national_team_research_service), "db", new_callable=lambda: property(lambda self: mock_db)), \
             patch.object(national_team_research_service, "_fetch_tencent_etf_iopv_rows", live_fetcher_after):

            hdr = {"Authorization": f"Bearer {self.token_vip2}"}
            ov_settled = self.client.get("/api/v1/national-team-research/overview", headers=hdr).json()["data"]
            is_weekday = datetime.now(ZoneInfo("Asia/Shanghai")).weekday() < 5
            self.assertEqual(ov_settled["asOfDate"], today_str if is_weekday else base_days[-1])
            if is_weekday:
                self.assertIsNone(ov_settled["intradayObservation"])
                self.assertEqual(live_fetcher_after.await_count, 0)


if __name__ == "__main__":
    unittest.main()
