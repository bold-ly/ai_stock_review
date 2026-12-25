"""阶段 2 历史新闻回填映射逻辑单元测试。"""
import json
import sys
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "stock_api"))
sys.path.insert(0, str(ROOT / "stock_api" / "stock_ai_system"))

from stock_ai_system.news_engine.backfill import (
    map_flash_news_row,
    map_hot_tomorrow_row,
    map_news_list_row,
)


def test_map_flash_news_prefixes_wscn_and_flags_ugc_hot_rank():
    wscn_row = map_flash_news_row({
        "source": "wscn",
        "external_id": "998877",
        "title": "美联储讲话",
        "content": "降息预期升温",
        "url": "https://wallstreetcn.com/lives/998877",
        "publish_time": datetime(2026, 12, 20, 9, 30, 0),
        "stocks_json": "[]",
        "extra_json": "{}",
    })
    assert wscn_row is not None
    assert wscn_row[0] == "wscn"
    assert wscn_row[3] == 1  # include_in_stats
    assert wscn_row[4] == "live-998877"
    assert wscn_row[14] == "positive"

    xq_row = map_flash_news_row({
        "source": "xueqiu",
        "external_id": "111",
        "title": "讨论",
        "content": "跌停",
        "url": "https://xueqiu.com/1/111",
        "publish_time": datetime(2026, 12, 20, 9, 30, 0),
    })
    assert xq_row is not None
    assert xq_row[2] == "ugc"
    assert xq_row[3] == 0  # include_in_stats=0


def test_map_hot_tomorrow_preserves_heat_fires_stocks():
    row = map_hot_tomorrow_row({
        "news_id": "222333",
        "date": date(2026, 12, 18),
        "time": datetime(2026, 12, 18, 14, 5, 0),
        "title": "固态电池利好",
        "content": "重大突破",
        "heat": 15.6,
        "fires": 3,
        "stock_list": json.dumps([{"name": "宁德时代", "StockID": "SZ300750"}], ensure_ascii=False),
    })
    assert row is not None
    assert row[0] == "cls"
    assert row[4] == "222333"
    assert row[8] == "https://www.cls.cn/detail/222333"
    assert row[10] == date(2026, 12, 18)
    assert row[11] == 15.6
    assert row[12] == 3
    assert json.loads(row[13]) == [{"name": "宁德时代", "code": "SZ300750"}]


def test_map_news_list_canonical_sources_and_legacy_fallback():
    wscn = map_news_list_row({
        "source": "华尔街见闻·快讯",
        "trade_date": date(2026, 12, 1),
        "title": "测试快讯",
        "content": "正文",
        "publish_time": "2026-12-01 10:00:00",
        "url": "https://wallstreetcn.com/lives/456789",
    })
    assert wscn is not None
    assert wscn[0] == "wscn"
    assert wscn[4] == "live-456789"

    em = map_news_list_row({
        "source": "东方财富",
        "trade_date": date(2026, 12, 1),
        "title": "东财快讯",
        "content": "增强风险抵御能力",
        "publish_time": "2026-12-01 11:00:00",
        "url": "https://finance.eastmoney.com/a/123.html",
    })
    assert em is not None
    assert em[0] == "em"
    assert em[4].startswith("em-")
    # 验证用新情绪规则重算，不再误判风险抵御为消极
    assert em[14] == "neutral"

    legacy = map_news_list_row({
        "source": "证券时报网",
        "trade_date": date(2026, 5, 10),
        "title": "早期新闻",
        "content": "摘要",
        "publish_time": "2026-05-10 08:00:00",
        "url": "https://example.com/1",
    })
    assert legacy is not None
    assert legacy[0] == "legacy"
    assert json.loads(legacy[16])["original_source"] == "证券时报网"


def test_backfill_uses_verified_publication_time_or_archived_date():
    sample = {"source": "东方财富", "title": "样本", "trade_date": date(2026, 12, 24)}
    zoned = map_news_list_row({**sample, "publish_time": "2026-12-24T18:05:00Z"})
    assert zoned[9:11] == (datetime(2026, 12, 25, 2, 5), date(2026, 12, 25))

    date_only = map_news_list_row({**sample, "publish_time": "invalid"})
    assert date_only[9:11] == (datetime(2026, 12, 24), date(2026, 12, 24))
    assert json.loads(date_only[16])["publish_time_precision"] == "date"

    assert map_news_list_row({**sample, "trade_date": None}) is None
    assert map_flash_news_row({
        "source": "cls", "external_id": "10", "title": "样本", "fetched_at": datetime(2026, 12, 25),
    }) is None
