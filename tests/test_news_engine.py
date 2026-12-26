"""统一新闻数据源引擎（阶段1）单元测试。"""
import asyncio
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path
from threading import Event
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
STOCK_API = ROOT / "stock_api"
if str(STOCK_API) not in sys.path:
    sys.path.insert(0, str(STOCK_API))
STOCK_AI = STOCK_API / "stock_ai_system"
if str(STOCK_AI) not in sys.path:
    sys.path.insert(0, str(STOCK_AI))

from core import scheduler as scheduler_module
from services import news_cycle_service as news_cycle_module
from services import news_service as news_service_module
from stock_ai_system.news_engine import (
    ADAPTER_REGISTRY,
    build_unified_item,
    classify_sentiment,
    enrich_batch,
    normalize_stocks,
    normalize_title_hash,
    parse_shanghai_dt,
    sentiment as sentiment_module,
)
from stock_ai_system.news_engine import pipeline as pipeline_module
from stock_ai_system.news_engine.adapters import akshare_sources
from stock_ai_system.news_engine.adapters.akshare_sources import is_futu_flash_url
from stock_ai_system.news_engine.adapters.cls import parse_cls_payload
from stock_ai_system.news_engine.adapters.jin10 import parse_jin10_payload
from stock_ai_system.news_engine.adapters.kr36 import parse_kr36_payload
from stock_ai_system.news_engine.adapters.sina import parse_sina_payload
from stock_ai_system.news_engine.adapters.wscn import (
    parse_wscn_articles_payload,
    parse_wscn_lives_payload,
)
from stock_ai_system.news_engine.adapters.xueqiu import parse_xueqiu_hot_items


@pytest.mark.asyncio
async def test_historical_overview_recomputes_full_snapshot_and_keeps_archived_ai(monkeypatch):
    day = date(2026, 12, 10)
    report = {"market_characteristics": "归档研报"}
    db = AsyncMock()
    db.get_news_overview.return_value = {"total_count": 12, "ai_analysis_json": report}
    rows = [{"title": f"样本{i}", "sentiment": "neutral"} for i in range(3000)]
    rows.append({"title": "截断位置之后的新闻", "sentiment": "negative", "sentiment_score": -3})
    db.list_unified_news_dedup.return_value = rows
    monkeypatch.setattr(news_service_module, "get_async_db", lambda: db)
    monkeypatch.setattr(news_service_module, "shanghai_now", lambda: datetime(2026, 12, 25, 10))
    monkeypatch.setattr(news_service_module, "extract_keywords", lambda news: [news[-1]["title"]])
    svc = news_service_module.NewsService()
    monkeypatch.setattr(svc, "_get_sentiment_trend", AsyncMock(return_value=[]))

    result = await svc.get_news_overview(trade_date=day.isoformat())

    assert result["total_count"] == 3001
    assert result["neutral_count"] == 3000
    assert result["negative_count"] == 1
    assert result["keywords"] == [rows[-1]["title"]]
    assert result["top_negative"][0]["title"] == rows[-1]["title"]
    assert result["ai_analysis_json"] == report
    assert result["from_cache"] is False
    db.list_unified_news_dedup.assert_awaited_once_with(trade_date=day, include_in_stats=1, limit=None)
    db.save_news_overview.assert_not_awaited()

    db.list_unified_news_dedup.return_value = []
    fallback = await svc.get_news_overview(trade_date="2026-12-09")
    assert fallback == {"total_count": 12, "ai_analysis_json": report, "from_cache": True}


def test_missing_publication_time_cannot_enter_formal_news():
    missing = build_unified_item(source="cls", external_id="bad", title="样本", content="测试")
    valid = build_unified_item(
        source="cls", external_id="good", title="样本", content="测试", publish_time="2026-12-24T18:05:00Z"
    )
    valid["trade_date"] = date(2026, 12, 24)
    assert parse_shanghai_dt("invalid-date") is None
    assert parse_shanghai_dt(0) is None
    assert missing["publish_time"] is None and missing["trade_date"] is None
    assert [row["trade_date"] for row in enrich_batch([missing, valid])] == [date(2026, 12, 25)]


def test_caixin_date_only_publication_is_preserved(monkeypatch):
    import pandas as pd

    rows = pd.DataFrame([
        {"tag": "有日期", "summary": "摘要", "url": "https://database.caixin.com/2026-12-24/101.html"},
        {"tag": "无日期", "summary": "摘要", "url": "https://database.caixin.com/102.html"},
        {"tag": "非官网日期", "summary": "摘要", "url": "https://example.com/2026-12-25/103.html"},
    ])
    monkeypatch.setattr(akshare_sources.ak, "stock_news_main_cx", lambda: rows)
    items = enrich_batch(akshare_sources._sync_fetch_cx())
    assert [item["trade_date"] for item in items] == [date(2026, 12, 24)]
    assert items[0]["extra"]["publish_time_precision"] == "date"
    item = {**items[0], "extra_json": items[0]["extra"]}
    assert news_service_module._normalize_unified_news_rows([item])[0]["publish_time"] == "2026-12-24"


@pytest.mark.asyncio
@pytest.mark.parametrize("shanghai_day,extended", [(25, True), (26, False)])
async def test_unified_news_schedule_uses_shanghai_clock(monkeypatch, shanghai_day, extended):
    venue_now = datetime(2026, 12, shanghai_day, 10, 0)
    local_clock = MagicMock()
    local_clock.now.return_value = datetime(2026, 12, shanghai_day, 2, 0)
    select = MagicMock(return_value=["cls"])
    sync = AsyncMock()
    monkeypatch.setenv("UNIFIED_NEWS_SYNC_ENABLED", "1")
    monkeypatch.setattr(scheduler_module, "datetime", local_clock)
    monkeypatch.setattr(scheduler_module, "shanghai_now", lambda: venue_now)
    monkeypatch.setattr(scheduler_module, "_select_unified_news_adapters", select)
    monkeypatch.setattr(pipeline_module, "run_unified_news_sync", sync)

    await scheduler_module._job_unified_news_sync()

    select.assert_called_once_with(venue_now, extended_hours=extended)
    sync.assert_awaited_once_with(only=["cls"])


@pytest.mark.asyncio
@pytest.mark.parametrize("entrypoint", ["get_summary", "get_topic_list", "get_topic_detail"])
async def test_news_cycle_historical_get_never_persists(monkeypatch, entrypoint):
    day = date(2026, 12, 10)
    svc = news_cycle_module.NewsCycleService()
    svc._concepts_loaded = True
    svc._valid_concepts = ["固态电池"]
    db = MagicMock()
    db.get_news_cycle_data = AsyncMock(return_value=None)
    db.save_news_cycle_data = AsyncMock(return_value=True)
    cursor = AsyncMock()
    cursor.fetchall.side_effect = [[{
        "news_id": "8", "source": "jin10", "title": "固态电池进展", "date": day,
    }], [], [], []]
    cursor.fetchone.return_value = None
    connection = MagicMock()
    connection.cursor.return_value.__aenter__.return_value = cursor
    db.pool.acquire.return_value.__aenter__.return_value = connection
    monkeypatch.setattr(news_cycle_module, "get_async_db", lambda: db)
    monkeypatch.setattr(news_cycle_module, "shanghai_now", lambda: datetime(2026, 12, 25, 10))
    args = ("固态电池", day.isoformat()) if entrypoint == "get_topic_detail" else (day.isoformat(),)

    assert await getattr(svc, entrypoint)(*args)
    db.get_news_cycle_data.assert_awaited_once_with(day)
    db.save_news_cycle_data.assert_not_awaited()


@pytest.mark.asyncio
async def test_news_cycle_archived_ids_resolve_the_archived_source(monkeypatch):
    day = date(2026, 12, 10)
    svc = news_cycle_module.NewsCycleService()
    svc._concepts_loaded = True
    archive = {"topics": [{"title": "固态电池", "newsList": [{"id": "123", "source": "新浪财经"}]}]}
    db = MagicMock()
    db.get_news_cycle_data = AsyncMock(return_value=archive)
    cursor = AsyncMock()
    cursor.fetchone.return_value = {"stock_list": [{"code": "600001", "name": "样本股"}]}
    cursor.fetchall.return_value = []
    connection = MagicMock()
    connection.cursor.return_value.__aenter__.return_value = cursor
    db.pool.acquire.return_value.__aenter__.return_value = connection
    monkeypatch.setattr(news_cycle_module, "get_async_db", lambda: db)
    monkeypatch.setattr(news_cycle_module, "shanghai_now", lambda: datetime(2026, 12, 25, 10))

    items = await svc.get_topic_stocks("固态电池", day.isoformat(), "123")
    assert cursor.execute.await_args_list[0].args[1] == ("sina", "123")
    assert [item["code"] for item in items] == ["600001"]
    topics = await svc.get_topic_list(day.isoformat())
    assert topics[0]["newsList"][0]["id"] == "sina:123"

    cursor.reset_mock()
    db.get_news_cycle_data.return_value = None
    cursor.fetchall.side_effect = [[
        {"stock_list": [{"code": "600001"}]}, {"stock_list": [{"code": "600002"}]},
    ], [], []]
    cursor.fetchone.return_value = None
    assert await svc.get_topic_stocks("固态电池", day.isoformat(), "123") == []
    sql, params = cursor.execute.await_args_list[0].args
    assert "trade_date = %s" in sql and "LIMIT 2" in sql and params == (day, "123")


@pytest.mark.asyncio
async def test_akshare_wait_timeout_keeps_same_worker_until_thread_exits(monkeypatch):
    release = Event()
    started = []

    def slow_worker():
        started.append(1)
        release.wait(3)
        return [{"source": "ak-test"}]

    with ThreadPoolExecutor(max_workers=2) as executor:
        monkeypatch.setattr(akshare_sources, "_AK_EXECUTOR", executor)
        monkeypatch.setattr(akshare_sources, "_AK_IN_FLIGHT", {})
        try:
            for _ in range(2):
                with pytest.raises(asyncio.TimeoutError):
                    await asyncio.wait_for(akshare_sources._run_in_ak_pool(slow_worker), timeout=0.05)
            work = akshare_sources._AK_IN_FLIGHT[slow_worker]
            assert work.running()
            assert len(started) == 1
        finally:
            release.set()
        await asyncio.wait_for(asyncio.wrap_future(work), timeout=1)
        assert await akshare_sources._run_in_ak_pool(slow_worker) == [{"source": "ak-test"}]
        assert len(started) == 2


def test_sentiment_reexport_single_source_of_truth():
    assert news_service_module.classify_sentiment is sentiment_module.classify_sentiment
    assert news_service_module.POSITIVE_WORDS is sentiment_module.POSITIVE_WORDS
    assert news_service_module.NEGATIVE_WORDS is sentiment_module.NEGATIVE_WORDS


def test_normalize_title_hash_matches_across_punctuation_and_case():
    h1 = normalize_title_hash("【重磅】AI 算力需求爆发！")
    h2 = normalize_title_hash("重磅 AI算力需求爆发")
    assert h1 == h2
    assert len(h1) == 32


def test_parse_shanghai_dt_handles_epoch_ms_and_iso():
    dt = parse_shanghai_dt(1794442462000)
    assert isinstance(dt, datetime)
    assert dt.tzinfo is None

    dt_iso = parse_shanghai_dt("2026-12-25T09:30:15")
    assert dt_iso == datetime(2026, 12, 25, 9, 30, 15)


def test_normalize_stocks_deduplicates_and_standardizes():
    stocks = normalize_stocks([
        {"name": "宁德时代", "StockID": "sz300750"},
        {"stock_name": "宁德时代", "stock_code": "SZ300750"},
        {"name": "比亚迪", "code": "002594"},
        "600519",
        {},
    ])
    assert stocks == [
        {"name": "宁德时代", "code": "SZ300750"},
        {"name": "比亚迪", "code": "002594"},
        {"name": "", "code": "600519"},
    ]


def test_cls_parser_merges_heat_fires_stocks_without_fabricating_missing_heat():
    payload = {
        "data": {
            "roll_data": [
                {
                    "id": 1001,
                    "title": "固态电池突破",
                    "content": "行业迎重要利好突破",
                    "ctime": 1794442462,
                    "reading_num": 125000,
                    "stock_list": [{"name": "宁德时代", "StockID": "SZ300750"}],
                },
                {
                    "id": 1002,
                    "title": "无阅读数快讯",
                    "content": "内容测试",
                    "ctime": 1794442500,
                },
            ]
        }
    }
    items = parse_cls_payload(payload)
    assert len(items) == 2
    assert items[0]["source"] == "cls"
    assert items[0]["external_id"] == "1001"
    assert items[0]["heat"] == 12.5
    assert items[0]["fires"] == 3
    assert items[0]["stocks"] == [{"name": "宁德时代", "code": "SZ300750"}]
    assert items[0]["include_in_stats"] is True
    # 缺失 reading_num 必须保持 None，禁止伪造为 0.0
    assert items[1]["heat"] is None
    assert items[1]["fires"] is None


def test_other_adapters_parse_correctly_and_flag_stats_exclusion():
    jin10 = parse_jin10_payload({
        "data": [{"id": "202612250930001", "data": {"title": "金十快讯", "content": "<p>测试</p>"}}]
    })
    assert jin10[0]["url"] == "https://flash.jin10.com/detail/202612250930001"
    assert jin10[0]["include_in_stats"] is True

    wscn_lives = parse_wscn_lives_payload({
        "data": {"items": [{"id": 55, "content_text": "华尔街快讯", "display_time": 1794442462}]}
    }, channel="a-stock-channel")
    assert wscn_lives[0]["external_id"] == "live-55"
    assert wscn_lives[0]["include_in_stats"] is True

    wscn_articles = parse_wscn_articles_payload({
        "data": {"items": [{"id": 88, "title": "深度资讯", "content_short": "摘要", "uri": "https://wallstreetcn.com/articles/88"}]}
    }, category="shares")
    assert wscn_articles[0]["external_id"] == "article-88"
    assert wscn_articles[0]["content_type"] == "article"
    assert wscn_articles[0]["include_in_stats"] is True

    sina = parse_sina_payload({
        "result": {"data": {"feed": {"list": [{"id": 7, "rich_text": "<b>新浪</b>快讯", "create_time": "2026-12-25 10:00:00"}]}}}
    })
    assert sina[0]["source"] == "sina"
    assert sina[0]["title"] == "新浪快讯"

    xq = parse_xueqiu_hot_items({
        "items": [{"original_status": {"id": 9, "description": '<a href="https://xueqiu.com/S/SH600519">$茅台$</a>', "target": "/1/9"}}]
    })
    assert xq[0]["content_type"] == "ugc"
    assert xq[0]["include_in_stats"] is False
    assert xq[0]["stocks"] == [{"name": "", "code": "SH600519"}]

    kr = parse_kr36_payload({
        "data": {"hotRankList": [{"itemId": 42, "templateMaterial": {"widgetTitle": "热榜测试"}}]}
    })
    assert kr[0]["content_type"] == "hot_rank"
    assert kr[0]["include_in_stats"] is False


def test_futu_url_validation():
    assert is_futu_flash_url("https://news.futunn.com/flash/123456/test") is True
    assert is_futu_flash_url("https://evil.example/flash/123456") is False
    assert is_futu_flash_url("http://news.futunn.com/flash/123456") is False


def test_enrich_batch_filters_invalid_dedups_and_classifies_sentiment():
    published = datetime(2026, 12, 25, 10)
    items = [
        build_unified_item(source="cls", external_id="1", title="公司回购增持利好", content="业绩大涨", publish_time=published),
        build_unified_item(source="cls", external_id="1", title="重复ID", content="应被去重", publish_time=published),
        build_unified_item(source="cls", external_id="", title="无ID", content="应被过滤", publish_time=published),
        build_unified_item(source="cls", external_id="2", title="", content="", publish_time=published),
        build_unified_item(source="xueqiu", external_id="3", title="用户讨论", content="跌停", publish_time=published),
    ]
    enriched = enrich_batch(items)
    assert len(enriched) == 2
    assert enriched[0]["sentiment"] == "positive"
    assert enriched[0]["sentiment_score"] > 0
    assert enriched[0]["include_in_stats"] is True
    assert isinstance(enriched[0]["trade_date"], date)
    assert enriched[1]["source"] == "xueqiu"
    assert enriched[1]["sentiment"] == "negative"
    assert enriched[1]["include_in_stats"] is False


def test_pipeline_isolates_failure_and_applies_jitter_tolerance():
    async def _run():
        mock_db = AsyncMock()
        mock_db.list_news_source_states = AsyncMock(return_value={
            "jin10": {
                "status": "ok",
                "last_ok_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        })
        mock_db.upsert_unified_news_items = AsyncMock(return_value={"saved": True, "affected": 1})
        mock_db.upsert_news_source_state = AsyncMock(return_value=True)

        async def _ok_cls():
            return [build_unified_item(
                source="cls", external_id="c1", title="利好", content="突破", publish_time="2026-12-25 10:00:00"
            )]

        async def _fail_jin10():
            raise RuntimeError("network timeout")

        async def _fail_sina():
            raise RuntimeError("502 bad gateway")

        fake_registry = {
            "cls": ("cls", _ok_cls, 5.0),
            "jin10": ("jin10", _fail_jin10, 5.0),
            "sina": ("sina", _fail_sina, 5.0),
        }
        with patch.object(pipeline_module, "get_async_db", return_value=mock_db), \
             patch.object(pipeline_module, "ADAPTER_REGISTRY", fake_registry):
            pipeline_module._consecutive_failures.clear()
            res = await pipeline_module.run_unified_news_sync(rebuild_overview=False)

        by_adapter = {r["adapter"]: r["status"] for r in res["results"]}
        assert by_adapter == {
            "cls": "ok",
            "jin10": "degraded_ok",  # 5分钟内曾成功 -> 暂不标红
            "sina": "error",         # 无近期成功记录 -> 标红
        }
        assert mock_db.upsert_unified_news_items.await_count == 1
        # jin10 不应被覆写为 error
        state_calls = [call.args[0] for call in mock_db.upsert_news_source_state.await_args_list]
        assert "cls" in state_calls
        assert "sina" in state_calls
        assert "jin10" not in state_calls

    asyncio.run(_run())


def test_scheduler_unified_news_tiers():
    for k in scheduler_module._unified_news_last_run:
        scheduler_module._unified_news_last_run[k] = None
    start = datetime(2026, 12, 25, 10, 0, 0)

    first = scheduler_module._select_unified_news_adapters(start, extended_hours=True)
    assert set(first) == set(ADAPTER_REGISTRY.keys())

    at_30 = scheduler_module._select_unified_news_adapters(start + timedelta(seconds=30), extended_hours=True)
    assert at_30 == ["jin10", "cls", "wscn_live", "sina"]

    at_90 = scheduler_module._select_unified_news_adapters(start + timedelta(seconds=90), extended_hours=True)
    assert at_90 == ["jin10", "cls", "wscn_live", "sina", "xueqiu"]

    at_180 = scheduler_module._select_unified_news_adapters(start + timedelta(seconds=180), extended_hours=True)
    assert at_180 == ["jin10", "cls", "wscn_live", "sina", "xueqiu", "kr36", "wscn_article"]

    at_300_ext = scheduler_module._select_unified_news_adapters(start + timedelta(seconds=300), extended_hours=True)
    assert {"futu", "ths", "em", "cx"}.issubset(set(at_300_ext))

    # 非交易时段应为 900s：距离 300s 过去 600s 仍不应重跑 akshare
    at_900_off = scheduler_module._select_unified_news_adapters(start + timedelta(seconds=900), extended_hours=False)
    assert set(at_900_off).isdisjoint({"futu", "ths", "em", "cx"})

    at_1200_off = scheduler_module._select_unified_news_adapters(start + timedelta(seconds=1200), extended_hours=False)
    assert {"futu", "ths", "em", "cx"}.issubset(set(at_1200_off))


def test_stage3_news_service_get_news_list_is_pure_read_only():
    async def _run():
        mock_db = AsyncMock()
        mock_db.list_unified_news_dedup = AsyncMock(return_value=[
            {
                "source": "cls",
                "title": "财联社快讯",
                "content": "内容",
                "publish_time": "2026-12-25 10:00:00",
                "url": "https://www.cls.cn/detail/1",
                "sentiment": "positive",
                "sentiment_score": 0.5,
                "extra_json": {},
            },
            {
                "source": "legacy",
                "title": "历史新闻",
                "content": "摘要",
                "publish_time": "2026-05-10 08:00:00",
                "url": "",
                "sentiment": "neutral",
                "sentiment_score": 0.0,
                "extra_json": {"original_source": "证券时报网"},
            },
        ])
        svc = news_service_module.NewsService()
        with patch.object(news_service_module, "get_async_db", return_value=mock_db), \
             patch.object(news_service_module, "fetch_all_news", AsyncMock(side_effect=AssertionError("must not fetch live"))):
            rows = await svc.get_news_list()

        assert len(rows) == 2
        assert rows[0]["source"] == "财联社"
        assert rows[1]["source"] == "证券时报网"
        mock_db.list_unified_news_dedup.assert_awaited_once()

    asyncio.run(_run())


def test_stage3_flash_news_service_reads_unified_repo_and_wscn_live_state():
    from services import flash_news_service as fn_module

    async def _run():
        fake_repo = AsyncMock()
        fake_repo.list_source_states = AsyncMock(return_value={
            "cls": {"status": "ok", "last_ok_at": "2026-12-25 10:30:00", "last_error": "", "last_count": 20},
            "wscn_live": {"status": "ok", "last_ok_at": "2026-12-25 10:30:00", "last_error": "", "last_count": 43},
            "wscn_article": {"status": "error", "last_ok_at": "", "last_error": "boom", "last_count": 0},
        })
        fake_repo.list_by_source = AsyncMock(side_effect=lambda src, limit=40, content_type=None: [
            {
                "external_id": f"{src}-1",
                "title": f"{src}标题",
                "content": "内容",
                "url": "https://example.com",
                "publish_time": "2026-12-25 10:30:00",
                "stocks_json": [],
            }
        ])
        with patch.object(fn_module, "unified_news_repo", fake_repo):
            board = await fn_module.FlashNewsService().get_board()

        by_id = {c["id"]: c for c in board["columns"]}
        assert len(by_id) == 6
        assert by_id["wscn"]["status"] == "ok"
        assert by_id["wscn"]["last_count"] == 43
        assert by_id["cls"]["items"][0]["id"] == "cls-1"
        # 验证 wscn 列严格只查 flash
        wscn_call = [c for c in fake_repo.list_by_source.await_args_list if c.args[0] == "wscn"][0]
        assert wscn_call.kwargs.get("content_type") == "flash"

    asyncio.run(_run())


def test_stage4_extract_keywords_filters_pure_digits():
    kws = news_service_module.extract_keywords([
        {"title": "12月25日人工智能与机器人概念集体大涨2026"}
    ])
    names = {k["name"] for k in kws}
    assert "12" not in names
    assert "25" not in names
    assert "2026" not in names
    assert "人工智能" in names or "机器人" in names


def test_stage4_scheduler_retires_legacy_news_jobs():
    scheduler_path = STOCK_API / "core" / "scheduler.py"
    source_text = scheduler_path.read_text(encoding="utf-8")
    assert "id='job_unified_news_sync'" in source_text
    assert 'id="news_fetch"' not in source_text
    assert "id='job_fetch_telegraph_news'" not in source_text
    assert "id='job_flash_news_sync'" not in source_text


def test_p0_1_overview_cold_read_never_writes_and_persist_failure_returns_none():
    async def _run():
        mock_db = AsyncMock()
        mock_db.get_news_overview = AsyncMock(return_value=None)
        mock_db.get_unified_daily_sentiment_stats = AsyncMock(return_value={
            "total_count": 2, "positive_count": 1, "neutral_count": 1, "negative_count": 0,
            "positive_pct": 50.0, "neutral_pct": 50.0, "negative_pct": 0.0,
        })
        mock_db.list_unified_news_dedup = AsyncMock(return_value=[
            {"source": "cls", "title": "半导体大涨", "content": "利好", "sentiment": "positive", "sentiment_score": 1.0},
            {"source": "jin10", "title": "市场平稳", "content": "", "sentiment": "neutral", "sentiment_score": 0.0},
        ])
        mock_db.save_news_overview = AsyncMock(return_value=False)

        svc = news_service_module.NewsService()
        with patch.object(news_service_module, "get_async_db", return_value=mock_db):
            cold = await svc.get_news_overview()
            assert cold is not None
            assert cold["total_count"] == 2
            # GET 冷读零写库
            mock_db.save_news_overview.assert_not_awaited()
            # 确认读取全量（limit=None）
            assert mock_db.list_unified_news_dedup.await_args.kwargs["limit"] is None

            # 后台物化 persist=True 且写入失败时必须返回 None
            persisted_fail = await svc._build_overview_from_db(date(2026, 12, 25), persist=True)
            assert persisted_fail is None
            mock_db.save_news_overview.assert_awaited_once()

    asyncio.run(_run())


def test_p0_2_dedup_sql_shares_order_and_filters_outer():
    import inspect
    from stock_ai_system import db_manager_async as dma

    list_src = inspect.getsource(dma.AsyncDatabaseManager.list_unified_news_dedup)
    stat_src = inspect.getsource(dma.AsyncDatabaseManager.get_unified_daily_sentiment_stats)
    assert "_UNIFIED_DEDUP_ORDER_BY" in list_src
    assert "_UNIFIED_DEDUP_ORDER_BY" in stat_src
    # sentiment/keyword 只能出现在外层 outer_clauses 中
    inner_block = list_src.split("outer_clauses")[0]
    assert "sentiment = %s" not in inner_block
    assert "LIKE %s" not in inner_block


def test_p0_3_concurrent_sync_coalesces_fetch_and_serializes_write():
    async def _run():
        fetch_count = 0
        write_count = 0
        active_writers = 0
        peak_writers = 0

        mock_db = AsyncMock()
        mock_db.list_news_source_states = AsyncMock(return_value={})
        mock_db.upsert_news_source_state = AsyncMock(return_value=True)

        async def _fake_upsert(items):
            nonlocal write_count, active_writers, peak_writers
            write_count += 1
            active_writers += 1
            peak_writers = max(peak_writers, active_writers)
            await asyncio.sleep(0.05)
            active_writers -= 1
            return {"saved": True, "affected": len(items)}

        mock_db.upsert_unified_news_items = AsyncMock(side_effect=_fake_upsert)

        async def _slow_fetch():
            nonlocal fetch_count
            fetch_count += 1
            await asyncio.sleep(0.05)
            return [build_unified_item(
                source="cls", external_id="same-1", title="利好", content="突破", publish_time="2026-12-25 10:00:00"
            )]

        fake_registry = {"cls": ("cls", _slow_fetch, 5.0)}
        with patch.object(pipeline_module, "get_async_db", return_value=mock_db), \
             patch.object(pipeline_module, "ADAPTER_REGISTRY", fake_registry):
            r1, r2 = await asyncio.gather(
                pipeline_module.run_unified_news_sync(only=["cls"], rebuild_overview=False),
                pipeline_module.run_unified_news_sync(only=["cls"], rebuild_overview=False),
            )

        assert fetch_count == 1
        assert write_count == 1
        assert peak_writers == 1
        assert r1["results"][0]["status"] == "ok"
        assert r2["results"][0]["status"] == "ok"

    asyncio.run(_run())


def test_p0_4_parse_shanghai_dt_converts_utc_z_and_yyyymmdd():
    # UTC 18:05 == Asia/Shanghai 次日 02:05
    assert parse_shanghai_dt("2026-12-24T18:05:00Z") == datetime(2026, 12, 25, 2, 5, 0)
    assert parse_shanghai_dt("2026-12-24T18:05:00+00:00") == datetime(2026, 12, 25, 2, 5, 0)
    assert parse_shanghai_dt("2026-12-25T09:30:00+08:00") == datetime(2026, 12, 25, 9, 30, 0)
    assert parse_shanghai_dt("20260509") == datetime(2026, 5, 9, 0, 0, 0)
    # 无法解析时应返回显式 default（而非当前时间）
    fallback = datetime(2026, 5, 14, 0, 0, 0)
    assert parse_shanghai_dt("invalid-date", default=fallback) == fallback


def test_p0_5_ai_keywords_refine_route_and_service_restored():
    from fastapi.testclient import TestClient
    from main import app
    from api.routes.auth import _get_current_user
    from services.ai_llm_service import ai_llm_service

    assert hasattr(news_service_module.NewsService, "refine_keywords_sentiment_by_ai")
    assert hasattr(ai_llm_service, "refine_keywords_sentiment")

    client = TestClient(app)
    assert client.get("/api/v1/news/ai-keywords-refine").status_code == 401

    app.dependency_overrides[_get_current_user] = lambda: {"id": 9, "username": "u", "vip_level": 1, "is_admin": 0}
    try:
        with patch("api.dependencies.VipService.calculate_effective_vip_level", AsyncMock(side_effect=lambda u: int(u.get("vip_level") or 0))):
            assert client.get("/api/v1/news/ai-keywords-refine").status_code == 403
    finally:
        app.dependency_overrides.clear()


def test_p1_1_news_cycle_composite_id_and_unique_index_sql():
    import inspect
    from services.news_cycle_service import NewsCycleService

    svc = NewsCycleService()
    svc._valid_concepts = ["固态电池"]
    svc._stock_to_concepts = {}
    svc._concept_to_stocks = {}
    res = svc._group_and_score_topics_sync(
        trade_date=date(2026, 12, 25),
        effective_date_str="2026-12-25",
        news_rows=[{
            "news_id": "999",
            "date": date(2026, 12, 25),
            "time": datetime(2026, 12, 25, 10, 0, 0),
            "title": "固态电池突破",
            "content": "重要进展",
            "heat": None,
            "fires": None,
            "source": "jin10",
            "stock_list": "[]",
            "extra_json": "{}",
        }],
        limit_up_rows=[],
        concept_board_rows=[],
        recent_concept_history=[],
    )
    assert res["topics"][0]["newsList"][0]["id"] == "jin10:999"
    assert res["topics"][0]["newsList"][0]["heat"] is None

    stocks_src = inspect.getsource(NewsCycleService.get_topic_stocks)
    assert "WHERE source = %s AND external_id = %s AND include_in_stats = 1" in stocks_src


def test_p1_2_timeout_records_message_and_stops_masking_consecutive_failures():
    async def _run():
        mock_db = AsyncMock()
        mock_db.list_news_source_states = AsyncMock(return_value={
            "jin10": {
                "status": "ok",
                "last_ok_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }
        })
        mock_db.upsert_news_source_state = AsyncMock(return_value=True)
        mock_db.upsert_unified_news_items = AsyncMock(return_value={"saved": True, "affected": 0})

        async def _timeout_fetch():
            await asyncio.sleep(0.5)
            return []

        fake_registry = {"jin10": ("jin10", _timeout_fetch, 0.05)}
        with patch.object(pipeline_module, "get_async_db", return_value=mock_db), \
             patch.object(pipeline_module, "ADAPTER_REGISTRY", fake_registry):
            pipeline_module._consecutive_failures.clear()
            r1 = await pipeline_module.run_unified_news_sync(only=["jin10"], rebuild_overview=False)
            assert r1["results"][0]["status"] == "degraded_ok"
            # 第 2 次连续超时立即标红且 error 文案非空
            r2 = await pipeline_module.run_unified_news_sync(only=["jin10"], rebuild_overview=False)
            assert r2["results"][0]["status"] == "error"
            recorded_err = mock_db.upsert_news_source_state.await_args.args[3]
            assert "timeout" in recorded_err.lower()

    asyncio.run(_run())


def test_p1_3_flash_news_sanitizes_raw_error():
    from services.flash_news_service import _sanitize_public_error

    assert _sanitize_public_error("ok", "should hide") == ""
    assert "secret" not in _sanitize_public_error("error", "ConnectError https://secret-host/token=abc")
    assert _sanitize_public_error("error", "timeout after 15s") == "数据源抓取超时"
    assert _sanitize_public_error("error", "MySQL lock wait timeout") == "数据源抓取超时"
    assert _sanitize_public_error("error", "写入失败") == "数据入库暂异常"


def test_potential_news_3tier_matching_and_overseas_filter():
    from services.news_service import _extract_a_share_code

    assert _extract_a_share_code("SH600584") == "600584"
    assert _extract_a_share_code("300750.SZ") == "300750"
    assert _extract_a_share_code("920001") == "920001"
    assert _extract_a_share_code("00700.HK") == ""
    assert _extract_a_share_code("AAPL") == ""

    async def _run():
        mock_db = AsyncMock()
        mock_db.list_unified_news_dedup = AsyncMock(return_value=[
            {
                "source": "wscn",
                "title": "中概指数收涨2%，禾赛涨5.7%，联想ADR涨约3.8%，日月光半导体跌约1.8%",
                "content": "外盘收盘汇总",
                "publish_time": "2026-12-25 02:00:02",
                "sentiment": "positive",
                "sentiment_score": 1.0,
                "stocks_json": [],
            },
            {
                "source": "cls",
                "title": "投资日历：周五资本市场大事提醒",
                "content": "机器人展会",
                "publish_time": "2026-12-25 07:00:00",
                "sentiment": "positive",
                "sentiment_score": 1.0,
                "stocks_json": [],
            },
            {
                "source": "cls",
                "title": "固态电池产业链迎重要突破，订单加速落地",
                "content": "相关标的景气度提升",
                "publish_time": "2026-12-25 09:35:00",
                "sentiment": "positive",
                "sentiment_score": 0.9,
                "stocks_json": [{"code": "SZ300750", "name": "宁德时代"}, {"code": "00700.HK", "name": "腾讯"}],
            },
        ])
        svc = news_service_module.NewsService()
        fake_ctx = {
            "candidates": [{
                "code": "002101", "name": "广东鸿图", "change_pct": 10.01,
                "rank": 1, "concept": "固态电池 汽车", "reason": "固态电池",
                "match_reason": "涨停先锋", "tier_weight": 2.4,
            }],
            "quote_by_code": {"002101": 10.01},
            "name_by_code": {"300750": "宁德时代", "002101": "广东鸿图"},
            "concept_to_codes": {},
        }
        with patch.object(news_service_module, "get_async_db", return_value=mock_db), \
             patch.object(svc, "_build_potential_matching_context", AsyncMock(return_value=fake_ctx)):
            cards = await svc.get_potential_news(trade_date="2026-12-25", limit=3, stocks_per_news=3)

        # 纯外盘 ADR 和投资日历被过滤，仅保留有真实 A 股关联的固态电池催化卡
        assert len(cards) == 1
        assert cards[0]["tag"] == "固态电池"
        stocks = cards[0]["stocks"]
        # 港股代码被过滤；宁德时代来自新闻提及且无真实涨跌幅 -> change 为空串（不伪造 +0.00%）
        assert stocks[0] == {"name": "宁德时代", "code": "300750", "change": "", "matchReason": "新闻提及"}
        assert stocks[1] == {"name": "广东鸿图", "code": "002101", "change": "+10.01%", "matchReason": "涨停先锋"}

        # 验证农业银行不会误触发“农业”标签
        assert svc._find_intel_concept_words("红利低波ETF重仓农业银行") == []
        assert svc._find_intel_concept_words("农业农村部发布种业利好") == ["农业"]

    asyncio.run(_run())


def test_potential_news_deduplicates_same_theme_tag():
    async def _run():
        mock_db = AsyncMock()
        mock_db.list_unified_news_dedup = AsyncMock(return_value=[
            {
                "source": "ths", "title": "固态电池涨停潮A", "content": "突破",
                "publish_time": "2026-12-25 10:00:00", "sentiment": "positive", "sentiment_score": 1.0,
                "stocks_json": [{"code": "SZ300750", "name": "宁德时代"}],
            },
            {
                "source": "cls", "title": "固态电池涨停潮B", "content": "利好",
                "publish_time": "2026-12-25 09:50:00", "sentiment": "positive", "sentiment_score": 1.0,
                "stocks_json": [{"code": "SH600152", "name": "维科技术"}],
            },
            {
                "source": "cls", "title": "AI算力订单爆发", "content": "大涨",
                "publish_time": "2026-12-25 09:40:00", "sentiment": "positive", "sentiment_score": 0.9,
                "stocks_json": [{"code": "SH688815", "name": "羲禾科技"}],
            },
        ])
        svc = news_service_module.NewsService()
        fake_ctx = {"candidates": [], "quote_by_code": {}, "name_by_code": {}, "concept_to_codes": {}}
        with patch.object(news_service_module, "get_async_db", return_value=mock_db), \
             patch.object(svc, "_build_potential_matching_context", AsyncMock(return_value=fake_ctx)):
            cards = await svc.get_potential_news(trade_date="2026-12-25", limit=4, stocks_per_news=3)

        assert [c["tag"] for c in cards] == ["固态电池", "AI"]

    asyncio.run(_run())


def test_p1_potential_fixes_tier3_dict_board_noise_and_roundup_guard(monkeypatch):
    from stock_ai_system import concept_map_cache

    async def _run():
        svc = news_service_module.NewsService()

        # 1) 验证“证券”反误触发：机构研报/媒体引用不触发，真实券商股拉升可触发
        assert svc._find_intel_concept_words("银行板块震荡拉升 消息面上中信证券银行板块策略指出") == []
        assert svc._find_intel_concept_words("证券时报：中央证券托管结算拓展") == []
        assert svc._find_intel_concept_words("中银证券逼近涨停 长江证券跟涨") == ["证券"]

        # 2) 验证汇总/精选类即使带 stocks_json 也被过滤，而【盘中宝】带 stocks_json 保留
        mock_db = AsyncMock()
        mock_db.get_limit_up_stocks = AsyncMock(return_value=[])
        mock_db.get_concept_board_daily = AsyncMock(return_value=[
            {
                "sectorName": "券商重仓",
                "leaderCode": "301662",
                "leaderStock": "宏工科技",
                "leaderChange": 9.01,
            },
            {
                "sectorName": "CAR-T细胞疗法",
                "leaderCode": "301080",
                "leaderStock": "百普赛斯",
                "leaderChange": 4.2,
            },
        ])
        mock_db.get_core_leader = AsyncMock(return_value={})
        mock_db.list_unified_news_dedup = AsyncMock(return_value=[
            {
                "source": "cls",
                "title": "财联社12月24日晚间新闻精选",
                "content": "芯片概念活跃",
                "publish_time": "2026-12-24 21:53:09",
                "sentiment": "positive",
                "sentiment_score": 1.0,
                "stocks_json": [{"code": "002104", "name": "恒宝股份"}],
            },
            {
                "source": "cls",
                "title": "【盘中宝】AI算力需求持续释放",
                "content": "算力硬件",
                "publish_time": "2026-12-25 10:00:00",
                "sentiment": "positive",
                "sentiment_score": 1.0,
                "stocks_json": [{"code": "300474", "name": "景嘉微"}],
            },
            {
                "source": "cls",
                "title": "A股券商概念迎并购催化",
                "content": "行业整合加速",
                "publish_time": "2026-12-25 10:05:00",
                "sentiment": "positive",
                "sentiment_score": 0.8,
                "stocks_json": [],
            },
            {
                "source": "cls",
                "title": "AR智能眼镜新品密集发布",
                "content": "光学模组升级",
                "publish_time": "2026-12-25 10:02:00",
                "sentiment": "positive",
                "sentiment_score": 0.7,
                "stocks_json": [],
            },
        ])

        class _FakeCursor:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            async def execute(self, sql, params=None):
                self._sql = sql

            async def fetchall(self):
                if "popularity_rank" in self._sql:
                    return []
                if "stock_code_dict" in self._sql:
                    return [
                        {"code": "600030", "name": "中信证券"},
                        {"code": "688083", "name": "中望软件"},
                        {"code": "000002", "name": "万  科Ａ"},
                    ]
                return []

        class _FakeConn:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *args):
                return False

            def cursor(self, *args, **kwargs):
                return _FakeCursor()

        class _FakePool:
            def acquire(self):
                return _FakeConn()

        mock_db.pool = _FakePool()
        monkeypatch.setattr(
            concept_map_cache,
            "load_concept_map",
            lambda: {
                "600030": ["券商概念", "券商重仓"],
                "688083": ["AR眼镜", "CAR-T细胞疗法"],
                "301662": ["券商重仓", "锂电池"],
            },
        )
        with patch.object(news_service_module, "get_async_db", return_value=mock_db):
            cards = await svc.get_potential_news(trade_date="2026-12-25", limit=4, stocks_per_news=3)

        titles = [c["title"] for c in cards]
        assert "财联社12月24日晚间新闻精选" not in titles
        assert "【盘中宝】AI算力需求持续释放" in titles

        by_tag = {c["tag"]: c for c in cards}
        # 301662（券商重仓）不再误匹配“券商”；600030 通过 stock_code_dict + 概念库第三层“题材核心”命中
        assert by_tag["券商"]["stocks"] == [
            {"name": "中信证券", "code": "600030", "change": "", "matchReason": "题材核心"}
        ]
        # 301080（CAR-T细胞疗法）不再误匹配“AR”；688083 通过“AR眼镜”第三层“题材核心”命中
        assert by_tag["AR"]["stocks"] == [
            {"name": "中望软件", "code": "688083", "change": "", "matchReason": "题材核心"}
        ]

    asyncio.run(_run())
