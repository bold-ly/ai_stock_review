"""
单元测试：个股详情抽屉异动状态（三张监控表定级 + 量化指标 + 今日盘口异动摘要）
"""
import os
import sys
import unittest
from datetime import datetime
from unittest.mock import AsyncMock, patch
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "stock_api", "stock_ai_system")))

from services import anomaly_workbench_service as wb_svc
from services.watchlist_service import WatchlistService


SH_TZ = ZoneInfo("Asia/Shanghai")


class _FakeDB:
    def __init__(self, cache_map):
        self._cache_map = cache_map

    async def get_anomaly_cache(self, trade_date: str, tab_type: str):
        return self._cache_map.get(tab_type)

    async def get_latest_anomaly_cache(self, tab_type: str):
        return self._cache_map.get(tab_type)

    async def get_limit_up_stocks(self, trade_date=None):
        return []

    async def get_stock_recent_lhb(self, code: str, days: int = 10):
        return []

    async def get_user_watchlist(self, user_id: int):
        return []


class TestStockDiagnosisAnomaly(unittest.IsolatedAsyncioTestCase):
    def _build_cache(self):
        return {
            "severe_cards": {
                "cards": [
                    {
                        "code": "300001",
                        "status": "临界",
                        "deviation10d": 86.4,
                        "distanceToRedline": 13.6,
                        "redlinePct": 100.0,
                        "benchmarkName": "创业板综",
                        "rangeDeviation": 182.1,
                        "window": "30日周期",
                        "threshold": "30日偏离值200%",
                        "noticeDate": "2026-12-16",
                        "reason": "严重异常波动",
                    },
                    {
                        "code": "000001",
                        "status": "临界",
                        "deviation10d": 82.5,
                        "distanceToRedline": 17.5,
                        "redlinePct": 100.0,
                        "benchmarkName": "深证A指",
                    },
                ]
            },
            "monitor_pool": {
                "list": [
                    {
                        "code": "300001",
                        "startDate": "2026-12-10",
                        "endDate": "2099-12-31",
                        "noticeDate": "2026-12-10",
                        "reason": "交易所重点监控证券",
                        "status": "严重异常波动",
                    },
                    {
                        "code": "000002",
                        "startDate": "2020-01-01",
                        "endDate": "2020-01-15",
                        "noticeDate": "2020-01-01",
                        "reason": "已过期历史监控",
                        "status": "严重异常波动",
                    },
                ]
            },
            "radar_rank": {
                "list": [
                    {
                        "code": "600001",
                        "abnormalCount": 4,
                        "maxDeviation": 35.8,
                        "statDays": 10,
                    },
                ]
            },
        }

    async def test_three_tier_anomaly_classification_and_metrics(self):
        svc = WatchlistService()
        fake_db = _FakeDB(self._build_cache())

        with patch("services.watchlist_service.get_async_db", return_value=fake_db), \
             patch.object(svc, "_load_concept_map", return_value={"300001": ["AI算力"]}), \
             patch.object(svc, "_fetch_tencent_batch_quotes", AsyncMock(return_value={
                 "300001": {"name": "特锐德", "price": 25.0, "changePct": 5.2, "amountWan": 120000},
                 "000001": {"name": "平安银行", "price": 12.0, "changePct": 1.1, "amountWan": 50000},
                 "600001": {"name": "示例股", "price": 9.8, "changePct": 3.4, "amountWan": 30000},
                 "000002": {"name": "万科A", "price": 8.2, "changePct": 0.5, "amountWan": 40000},
             })), \
             patch(
                 "services.anomaly_workbench_service.get_stock_intraday_anomaly_summary",
                 AsyncMock(return_value={
                     "status": "available",
                     "count": 4,
                     "events": [
                         {"time": "10:18", "type": "封涨停板", "direction": 1, "changePct": 10.0},
                         {"time": "10:15", "type": "火箭发射", "direction": 1, "changePct": 6.5},
                         {"time": "09:42", "type": "大笔买入", "direction": 1, "changePct": 2.3},
                     ],
                 }),
             ):
            # 1) 重点监控期内 -> danger，且透传完整量化指标与今日盘口异动
            diag_danger = await svc.get_stock_diagnosis(1, "300001")
            anom_d = diag_danger["anomaly"]
            self.assertEqual(anom_d["level"], "danger")
            self.assertEqual(anom_d["metrics"]["deviation10d"], 86.4)
            self.assertEqual(anom_d["metrics"]["distanceToRedline"], 13.6)
            self.assertEqual(anom_d["metrics"]["benchmarkName"], "创业板综")
            self.assertEqual(anom_d["metrics"]["monitorPeriod"], "2026-12-10 ~ 2099-12-31")
            self.assertEqual(anom_d["intraday"]["count"], 4)
            self.assertEqual(len(anom_d["intraday"]["events"]), 3)

            # 2) severe_cards 临界状态 -> warn（不再误标 danger）
            diag_warn_severe = await svc.get_stock_diagnosis(1, "000001")
            self.assertEqual(diag_warn_severe["anomaly"]["level"], "warn")
            self.assertEqual(diag_warn_severe["anomaly"]["title"], "接近严重异动偏离红线")

            # 3) radar_rank 10日上榜 -> warn，带 abnormalCount10d
            diag_warn_radar = await svc.get_stock_diagnosis(1, "600001")
            self.assertEqual(diag_warn_radar["anomaly"]["level"], "warn")
            self.assertEqual(diag_warn_radar["anomaly"]["metrics"]["abnormalCount10d"], 4)

            # 4) 重点监控期已过期 + 无其他异动 -> safe，且即使有盘口异动也不升级监管定级
            diag_safe = await svc.get_stock_diagnosis(1, "000002")
            self.assertEqual(diag_safe["anomaly"]["level"], "safe")
            self.assertIsNone(diag_safe["anomaly"]["metrics"]["monitorPeriod"])
            self.assertEqual(diag_safe["anomaly"]["intraday"]["status"], "available")

    async def test_intraday_summary_outside_session_and_dedup(self):
        with patch("services.anomaly_workbench_service.is_a_share_session", return_value=False):
            res = await wb_svc.get_stock_intraday_anomaly_summary("002384")
            self.assertEqual(res["status"], "outside_session")
            self.assertEqual(res["events"], [])

        trading_dt = datetime(2026, 12, 17, 10, 30, 0, tzinfo=SH_TZ)
        fake_events = [
            {"code": "002384", "rawTm": 101500, "time": "10:15", "typeCode": 8201, "anomalyType": "火箭发射", "direction": 1, "changePct": 4.2},
            {"code": "002384", "rawTm": 101500, "time": "10:15", "typeCode": 8201, "anomalyType": "火箭发射", "direction": 1, "changePct": 4.2},
            {"code": "002384", "rawTm": 102000, "time": "10:20", "typeCode": 4, "anomalyType": "封涨停板", "direction": 1, "changePct": 10.0},
            {"code": "600000", "rawTm": 102100, "time": "10:21", "typeCode": 8201, "anomalyType": "火箭发射", "direction": 1, "changePct": 3.1},
        ]
        with patch("services.anomaly_workbench_service.is_a_share_session", return_value=True), \
             patch("services.anomaly_workbench_service.datetime") as mock_dt, \
             patch("services.anomaly_workbench_service._fetch_em_stock_changes", AsyncMock(return_value=fake_events)):
            mock_dt.now.return_value = trading_dt
            res = await wb_svc.get_stock_intraday_anomaly_summary("002384", timeout_seconds=1.0)
            self.assertEqual(res["status"], "available")
            self.assertEqual(res["count"], 2)
            self.assertEqual(res["events"][0]["type"], "封涨停板")
            self.assertEqual(res["events"][1]["type"], "火箭发射")

        with patch("services.anomaly_workbench_service.is_a_share_session", return_value=True), \
             patch("services.anomaly_workbench_service.datetime") as mock_dt, \
             patch("services.anomaly_workbench_service._fetch_em_stock_changes", AsyncMock(side_effect=TimeoutError)):
            mock_dt.now.return_value = trading_dt
            res = await wb_svc.get_stock_intraday_anomaly_summary("002384", timeout_seconds=0.1)
            self.assertEqual(res["status"], "unavailable")
            self.assertEqual(res["events"], [])


if __name__ == "__main__":
    unittest.main()
