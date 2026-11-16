"""
单元测试：严重异动监控服务与数据计算引擎
测试覆盖：
1. 偏离值计算与起止交易日严格对齐（解决停牌导致的区间错位）
2. 缓存分级回退（今日缓存命中 -> 最新历史归档回退 -> 默认空数据）
3. 真实时间戳透传（防止当前时间覆盖历史归档时间）
"""
import unittest
import sys
import os

# 确保路径能够导入 stock_api 内部模块
current_dir = os.path.dirname(os.path.abspath(__file__))
stock_api_dir = os.path.dirname(current_dir)
if stock_api_dir not in sys.path:
    sys.path.insert(0, stock_api_dir)
stock_ai_dir = os.path.join(stock_api_dir, "stock_ai_system")
if stock_ai_dir not in sys.path:
    sys.path.insert(0, stock_ai_dir)

from unittest.mock import AsyncMock, patch, MagicMock

from stock_ai_system.get_anomaly_data import _calc_stock_metrics_standalone_aligned
from services.anomaly_service import _get_cache_or_build, get_severe_monitor_cards, get_radar_rank_data


class TestAnomalyService(unittest.IsolatedAsyncioTestCase):

    def test_calc_stock_metrics_aligned_normal(self):
        """测试常规个股与指数严格对齐计算"""
        stock_kl = [
            {"day": "2026-11-10", "open": "10.00", "close": "10.50"},
            {"day": "2026-11-11", "open": "10.50", "close": "11.00"},
            {"day": "2026-11-12", "open": "11.00", "close": "11.50"},
        ]
        idx_kl = [
            {"day": "2026-11-10", "open": "3000.00", "close": "3030.00"},
            {"day": "2026-11-11", "open": "3030.00", "close": "3060.00"},
            {"day": "2026-11-12", "open": "3060.00", "close": "3090.00"},
        ]
        metrics = _calc_stock_metrics_standalone_aligned(stock_kl, idx_kl, "2026-11-10")
        self.assertIsNotNone(metrics)
        self.assertEqual(metrics["abnormalGain"], 15.0)
        self.assertEqual(metrics["rangeDeviation"], 12.0)
        self.assertEqual(metrics["todayChange"], 4.55)

    def test_calc_stock_metrics_aligned_with_suspension(self):
        """测试停牌场景：个股中间停牌，指数持续交易，必须按个股首日对齐"""
        stock_kl = [
            {"day": "2026-11-11", "open": "10.00", "close": "10.50"},
            {"day": "2026-11-12", "open": "10.50", "close": "11.00"},
        ]
        idx_kl = [
            {"day": "2026-11-05", "open": "2800.00", "close": "2850.00"},
            {"day": "2026-11-10", "open": "2900.00", "close": "2950.00"},
            {"day": "2026-11-11", "open": "3000.00", "close": "3050.00"},
            {"day": "2026-11-12", "open": "3050.00", "close": "3100.00"},
        ]
        metrics = _calc_stock_metrics_standalone_aligned(stock_kl, idx_kl, "2026-11-05")
        self.assertIsNotNone(metrics)
        self.assertEqual(metrics["abnormalGain"], 10.0)
        self.assertEqual(metrics["rangeDeviation"], 6.67)

    def test_calc_stock_metrics_aligned_with_pre_close(self):
        """测试 P1：异动区间严格以前一交易日收盘价为基数（覆盖首日跳空涨停场景）"""
        stock_kl = [
            {"day": "2026-11-09", "open": "9.50", "close": "10.00"},  # 起始日前一交易日收盘 10.00
            {"day": "2026-11-10", "open": "11.00", "close": "11.00"}, # 起始日首日跳空涨停 +10%
            {"day": "2026-11-11", "open": "11.00", "close": "12.10"}, # 次日继续涨停 +10%
        ]
        idx_kl = [
            {"day": "2026-11-09", "open": "3000.00", "close": "3000.00"},
            {"day": "2026-11-10", "open": "3000.00", "close": "3030.00"},
            {"day": "2026-11-11", "open": "3030.00", "close": "3060.00"},
        ]
        metrics = _calc_stock_metrics_standalone_aligned(stock_kl, idx_kl, "2026-11-10")
        self.assertIsNotNone(metrics)
        # 个股收益率 = (12.10 / 10.00 - 1) * 100 = 21.0% (首日跳空完整计入)
        self.assertEqual(metrics["abnormalGain"], 21.0)
        # 指数收益率 = (3060 / 3000 - 1) * 100 = 2.0%
        # 偏离值 = 21.0 - 2.0 = 19.0%
        self.assertEqual(metrics["rangeDeviation"], 19.0)

    def test_calc_stock_metrics_insufficient_data(self):
        """测试K线为空的异常边界"""
        metrics = _calc_stock_metrics_standalone_aligned([], [], "2026-11-12")
        self.assertIsNone(metrics)

    def test_calc_stock_metrics_start_date_future_returns_none(self):
        """测试边界：当 start_date 晚于所有 K 线日期时，应正确返回 None"""
        stock_kl = [
            {"day": "2026-11-10", "open": "10.00", "close": "10.50"},
            {"day": "2026-11-11", "open": "10.50", "close": "11.00"},
        ]
        idx_kl = [
            {"day": "2026-11-10", "open": "3000.00", "close": "3030.00"},
            {"day": "2026-11-11", "open": "3030.00", "close": "3060.00"},
        ]
        # start_date 晚于所有已有日K（未来日期或无有效数据）
        metrics = _calc_stock_metrics_standalone_aligned(stock_kl, idx_kl, "2026-11-20")
        self.assertIsNone(metrics)

    async def test_cache_or_build_today_hit(self):
        """测试场景1：今日缓存直接命中"""
        mock_db = MagicMock()
        mock_db.get_anomaly_cache = AsyncMock(return_value={"cards": [{"code": "002021"}]})
        mock_db.get_latest_anomaly_cache = AsyncMock()

        with patch("services.anomaly_service.get_async_db", return_value=mock_db):
            res = await _get_cache_or_build("severe_cards", {"cards": []})
            self.assertEqual(res, {"cards": [{"code": "002021"}]})
            mock_db.get_latest_anomaly_cache.assert_not_called()

    async def test_cache_or_build_fallback_latest(self):
        """测试场景2：今日无缓存，自动容灾回溯最近可用交易日归档"""
        mock_db = MagicMock()
        mock_db.get_anomaly_cache = AsyncMock(return_value=None)
        mock_db.get_latest_anomaly_cache = AsyncMock(return_value={"updateTime": "2026-11-12 15:00:00", "cards": [{"code": "600228"}]})

        with patch("services.anomaly_service.get_async_db", return_value=mock_db), \
             patch("services.anomaly_service.build_anomaly_monitor_cache", new_callable=AsyncMock):
            res = await _get_cache_or_build("severe_cards", {"cards": []})
            self.assertEqual(res["updateTime"], "2026-11-12 15:00:00")
            self.assertEqual(res["cards"][0]["code"], "600228")
            mock_db.get_latest_anomaly_cache.assert_called_once_with("severe_cards")

    async def test_radar_rank_data_time_transparency(self):
        """测试场景3：频率榜接口真实透传历史 updateTime，不被当前时间覆盖"""
        mock_db = MagicMock()
        mock_db.get_anomaly_cache = AsyncMock(return_value=None)
        mock_db.get_latest_anomaly_cache = AsyncMock(return_value={"updateTime": "2026-11-12 15:00:00", "list": [{"code": "000001"}]})

        with patch("services.anomaly_service.get_async_db", return_value=mock_db), \
             patch("services.anomaly_service.build_anomaly_monitor_cache", new_callable=AsyncMock):
            res = await get_radar_rank_data()
            self.assertEqual(res["updateTime"], "2026-11-12 15:00:00")
            self.assertEqual(len(res["list"]), 1)

    async def test_concurrent_build_mutex_protection(self):
        """测试场景4 (P2)：并发多请求到达时，后台构建 Task 受到锁保护，绝不重复创建"""
        import asyncio
        import services.anomaly_service as anomaly_mod
        anomaly_mod._build_task = None

        mock_db = MagicMock()
        mock_db.get_anomaly_cache = AsyncMock(return_value=None)
        mock_db.get_latest_anomaly_cache = AsyncMock(return_value={"cards": []})

        async def fake_build(db):
            await asyncio.sleep(0.05)

        with patch("services.anomaly_service.get_async_db", return_value=mock_db), \
             patch("services.anomaly_service.build_anomaly_monitor_cache", side_effect=fake_build) as mock_builder:
            # 模拟前端同时发起 3 个接口请求
            tasks = [
                _get_cache_or_build("severe_cards", {"cards": []}),
                _get_cache_or_build("radar_rank", {"list": []}),
                _get_cache_or_build("monitor_pool", {"pool": []}),
            ]
            results = await asyncio.gather(*tasks)
            self.assertEqual(len(results), 3)
            # 验证构建任务仅被触发一次
            mock_builder.assert_called_once()


if __name__ == "__main__":
    unittest.main()
