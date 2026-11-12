import unittest
from datetime import datetime

from stock_ai_system.flash_news.fetchers import _parse_xueqiu_hot_items


class XueqiuHotItemsParserTest(unittest.TestCase):
    def test_extracts_content_url_and_stocks(self):
        payload = {
            "items": [
                {
                    "original_status": {
                        "id": 123456,
                        "title": "",
                        "description": (
                            '<a href="https://xueqiu.com/S/SZ300014">'
                            "$亿纬锂能(SZ300014)$</a> 储能需求持续增长"
                        ),
                        "target": "/10001/123456",
                        "created_at": 1794442462000,
                    }
                }
            ]
        }

        items = _parse_xueqiu_hot_items(payload)

        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["source"], "xueqiu")
        self.assertEqual(items[0]["external_id"], "123456")
        self.assertEqual(items[0]["url"], "https://xueqiu.com/10001/123456")
        self.assertTrue(items[0]["title"].startswith("$亿纬锂能"))
        self.assertEqual(items[0]["stocks"], [{"name": "", "code": "SZ300014"}])
        self.assertIsInstance(items[0]["publish_time"], datetime)

    def test_skips_empty_rows(self):
        result = _parse_xueqiu_hot_items({"items": [{"original_status": {"id": 1}}]})
        self.assertEqual(result, [])


if __name__ == "__main__":
    unittest.main()
