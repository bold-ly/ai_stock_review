import os
import sys
import unittest
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "stock_ai_system"))

from core import scheduler as scheduler_module


class FlashNewsScheduleTest(unittest.TestCase):
    def setUp(self):
        for source in scheduler_module._flash_news_last_run:
            scheduler_module._flash_news_last_run[source] = None

    def test_source_tiers_follow_30_90_180_second_cadence(self):
        start = datetime(2026, 11, 12, 10, 0, 0)

        self.assertEqual(
            scheduler_module._select_flash_news_sources(start),
            ["jin10", "cls", "wscn", "sina", "xueqiu", "kr36"],
        )
        self.assertEqual(
            scheduler_module._select_flash_news_sources(start + timedelta(seconds=30)),
            ["jin10", "cls", "wscn", "sina"],
        )
        self.assertEqual(
            scheduler_module._select_flash_news_sources(start + timedelta(seconds=90)),
            ["jin10", "cls", "wscn", "sina", "xueqiu"],
        )
        self.assertEqual(
            scheduler_module._select_flash_news_sources(start + timedelta(seconds=180)),
            ["jin10", "cls", "wscn", "sina", "xueqiu", "kr36"],
        )


if __name__ == "__main__":
    unittest.main()
