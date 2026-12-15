"""
单元测试：板块涨停聚合分析一致性校验与真实性兜底
"""
import asyncio
import os
import sys
import unittest
from datetime import date, timedelta
from unittest.mock import AsyncMock, MagicMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../stock_ai_system")))

from services.sector_limit_up_service import SectorLimitUpService


class TestSectorLimitUpConsistency(unittest.IsolatedAsyncioTestCase):

    def setUp(self):
        SectorLimitUpService._last_fingerprint.clear()
        SectorLimitUpService._build_locks.clear()

    async def test_consistent_fingerprint_skips_rebuild(self):
        svc = SectorLimitUpService()
        today = date.today()
        zt_rows = [{"code": "002872"}, {"code": "002565"}]
        db_rows = [{"sector_name": "东方财富热股", "limit_up_count": 2}]

        mock_db = MagicMock()
        mock_db.get_sector_limit_up_analysis = AsyncMock(return_value=db_rows)
        mock_db.get_limit_up_stocks = AsyncMock(return_value=zt_rows)

        # 预先写入一致指纹
        SectorLimitUpService._last_fingerprint[today] = (2, hash(frozenset({"002872", "002565"})), 1234.0)

        with patch.object(SectorLimitUpService, "db_manager", new_callable=lambda: property(lambda self: mock_db)), \
             patch.object(svc, "_get_concept_map_mtime", return_value=1234.0), \
             patch.object(svc, "build_analysis", AsyncMock()) as mock_build:

            res = await svc.get_sector_stats(trade_date=today.strftime("%Y-%m-%d"))
            self.assertEqual(res["source"], "database")
            self.assertEqual(res["items"][0]["limit_up_count"], 2)
            mock_build.assert_not_called()

    async def test_stale_fingerprint_triggers_single_flight_rebuild(self):
        svc = SectorLimitUpService()
        today = date.today()
        stale_rows = [{"sector_name": "东方财富热股", "limit_up_count": 36}]
        fresh_rows = [{"sector_name": "东方财富热股", "limit_up_count": 2}]
        zt_rows = [{"code": "002872"}, {"code": "002565"}]

        mock_db = MagicMock()
        mock_db.get_limit_up_stocks = AsyncMock(return_value=zt_rows)
        # 初始读库返回旧数据，重算后读库返回新数据
        rebuilt = {"done": False}

        async def fake_get_analysis(**kwargs):
            return fresh_rows if rebuilt["done"] else stale_rows

        mock_db.get_sector_limit_up_analysis = AsyncMock(side_effect=fake_get_analysis)

        async def fake_build(target_date=None):
            await asyncio.sleep(0.05)
            rebuilt["done"] = True
            SectorLimitUpService._last_fingerprint[target_date] = (
                2,
                hash(frozenset({"002872", "002565"})),
                2000.0,
            )
            return {"success": True, "count": 1}

        with patch.object(SectorLimitUpService, "db_manager", new_callable=lambda: property(lambda self: mock_db)), \
             patch.object(svc, "_get_concept_map_mtime", return_value=2000.0), \
             patch.object(svc, "build_analysis", side_effect=fake_build) as mock_build:

            # 并发发起 5 次请求，仅允许触发 1 次重算
            results = await asyncio.gather(*[
                svc.get_sector_stats(trade_date=today.strftime("%Y-%m-%d"))
                for _ in range(5)
            ])
            self.assertEqual(mock_build.call_count, 1)
            for r in results:
                self.assertEqual(r["items"][0]["limit_up_count"], 2)

    async def test_authenticity_preserves_db_rows_when_rebuild_fails(self):
        svc = SectorLimitUpService()
        today = date.today()
        existing_rows = [{"sector_name": "东方财富热股", "limit_up_count": 5}]
        zt_rows = [{"code": "002872"}]

        mock_db = MagicMock()
        mock_db.get_sector_limit_up_analysis = AsyncMock(return_value=existing_rows)
        mock_db.get_limit_up_stocks = AsyncMock(return_value=zt_rows)

        with patch.object(SectorLimitUpService, "db_manager", new_callable=lambda: property(lambda self: mock_db)), \
             patch.object(svc, "_get_concept_map_mtime", return_value=3000.0), \
             patch.object(svc, "build_analysis", AsyncMock(return_value={"success": False, "message": "板块行情数据为空"})):

            res = await svc.get_sector_stats(trade_date=today.strftime("%Y-%m-%d"))
            self.assertEqual(res["source"], "database")
            self.assertEqual(res["items"], existing_rows)

    async def test_historical_date_with_data_does_not_rebuild(self):
        svc = SectorLimitUpService()
        yesterday = date.today() - timedelta(days=1)
        hist_rows = [{"sector_name": "人工智能", "limit_up_count": 8}]

        mock_db = MagicMock()
        mock_db.get_sector_limit_up_analysis = AsyncMock(return_value=hist_rows)

        with patch.object(SectorLimitUpService, "db_manager", new_callable=lambda: property(lambda self: mock_db)), \
             patch.object(svc, "build_analysis", AsyncMock()) as mock_build:

            res = await svc.get_sector_stats(trade_date=yesterday.strftime("%Y-%m-%d"))
            self.assertEqual(res["source"], "database")
            self.assertEqual(res["items"], hist_rows)
            mock_build.assert_not_called()

    async def test_pre_market_empty_falls_back_to_latest_valid_trade_date(self):
        svc = SectorLimitUpService()
        today = date.today()
        prev_day = today - timedelta(days=1)
        prev_rows = [{"sector_name": "人形机器人", "limit_up_count": 6}]

        mock_db = MagicMock()
        mock_db.get_sector_limit_up_analysis = AsyncMock(side_effect=[[], prev_rows])
        mock_db.get_limit_up_stocks = AsyncMock(return_value=[])

        with patch.object(SectorLimitUpService, "db_manager", new_callable=lambda: property(lambda self: mock_db)), \
             patch.object(svc, "build_analysis", AsyncMock(return_value={"success": False})), \
             patch.object(svc, "_find_latest_valid_trade_date", AsyncMock(return_value=prev_day)):

            res = await svc.get_sector_stats(trade_date=today.strftime("%Y-%m-%d"))
            self.assertTrue(res["isFallback"])
            self.assertEqual(res["tradeDate"], prev_day.strftime("%Y-%m-%d"))
            self.assertEqual(res["requestedDate"], today.strftime("%Y-%m-%d"))
            self.assertEqual(res["source"], "database_fallback")
            self.assertEqual(res["items"], prev_rows)


if __name__ == "__main__":
    unittest.main()
