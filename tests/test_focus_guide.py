import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "stock_api") not in sys.path:
    sys.path.insert(0, str(ROOT / "stock_api"))
if str(ROOT / "stock_api" / "stock_ai_system") not in sys.path:
    sys.path.insert(0, str(ROOT / "stock_api" / "stock_ai_system"))

from core.cache_utils import dashboard_cache
from services.focus_guide_service import FocusGuideService, _CACHE_KEY_RAW


def _make_fake_db():
    db = MagicMock()
    db.get_market_analysis_cache = AsyncMock(
        return_value=[
            {
                "date": "2026-12-21",
                "limitUp": 86,
                "limitDown": 10,
                "maxBoard": 4,
                "hasFund8": True,
                "topStock": "国光电器",
                "topStocks": [{"code": "002045", "name": "国光电器"}],
                "addPos": {"c": 19, "a": 2.83},
                "newIn": {"c": 113, "a": 46.98},
                "turnBuy": {"c": 7, "a": 1.25},
                "cover": {"c": 6, "a": 5.09},
                "reducePos": {"c": 85, "a": -14.72},
                "turnSell": {"c": 23, "a": -6.97},
                "contSell": {"c": 17, "a": -2.16},
                "exit": {"c": 126, "a": -20.97},
            }
        ]
    )
    db.get_industry_panorama_cache = AsyncMock(
        return_value={
            "updatedAt": "2026-12-21 15:20:00",
            "aSectors": [
                {"name": "半导体", "pct": 3.12, "flow": 12.5, "leader": "中芯国际"},
                {"name": "软件开发", "pct": 6.93, "flow": 65.93, "leader": "高伟达"},
                {"name": "白酒", "pct": -1.2, "flow": -8.1, "leader": "贵州茅台"},
            ],
        }
    )
    db.get_latest_news_overview_with_ai = AsyncMock(
        return_value={
            "trade_date": "2026-12-21",
            "update_time": "2026-12-21 18:00:00",
            "total_count": 2814,
            "positive_pct": 23.2,
            "negative_pct": 14.8,
            "ai_analysis_json": json.dumps(
                {
                    "cycle_position": {"stage": "复苏过渡期"},
                    "market_characteristics": "机密AI结论：能源与军工防御走强",
                },
                ensure_ascii=False,
            ),
        }
    )
    db.list_unified_cls_news_grouped = AsyncMock(
        return_value=[
            {
                "date": "2026-12-22",
                "items": [
                    {"rank": 1, "title": "机密明日热点A", "heat": 39.4, "fires": 3, "time": "2026-12-22 07:56:40"},
                    {"rank": 2, "title": "机密明日热点B", "heat": 28.1, "fires": 2, "time": "2026-12-22 07:30:00"},
                ],
            }
        ]
    )

    async def _anomaly_cache(date_str, tab_type):
        return None

    async def _latest_anomaly(tab_type):
        if tab_type == "severe_cards":
            return {
                "updateTime": "2026-12-21 21:00:16",
                "cards": [
                    {"code": "000926", "name": "福星股份", "status": "临界", "redlineProgress": 80.4, "deviation10d": -40.2},
                    {"code": "600123", "name": "示例触发", "status": "已触发", "redlineProgress": 102.0, "deviation10d": 102.0},
                ],
            }
        if tab_type == "monitor_pool":
            return {"total": 14, "list": []}
        return None

    db.get_anomaly_cache = AsyncMock(side_effect=_anomaly_cache)
    db.get_latest_anomaly_cache = AsyncMock(side_effect=_latest_anomaly)
    return db


def test_vip0_does_not_leak_locked_summaries():
    dashboard_cache.delete(_CACHE_KEY_RAW)
    dashboard_cache.delete("industry_panorama:overview_v3")
    svc = FocusGuideService()
    fake_db = _make_fake_db()

    with patch("services.focus_guide_service.get_async_db", return_value=fake_db):
        res = asyncio.run(svc.get_focus_guide(effective_vip=0))

    assert res["effectiveVip"] == 0
    by_id = {m["id"]: m for m in res["modules"]}
    assert [m["id"] for m in res["modules"]] == [
        "market_analysis",
        "industry_panorama",
        "news_analysis",
        "hot_tomorrow",
        "anomaly_monitor",
    ]

    for locked_id in ("market_analysis", "industry_panorama", "news_analysis", "hot_tomorrow"):
        assert by_id[locked_id]["unlocked"] is False
        assert by_id[locked_id]["summary"] is None
        assert by_id[locked_id]["lockedHint"]
        assert "机密" not in json.dumps(by_id[locked_id], ensure_ascii=False)

    anom = by_id["anomaly_monitor"]
    assert anom["unlocked"] is True
    assert anom["summary"]["triggeredCount"] == 1
    assert anom["summary"]["warningCount"] == 1
    assert anom["summary"]["poolTotal"] == 14
    assert anom["summary"]["stocks"][0]["code"] == "600123"


def test_vip3_gets_all_summaries_and_reuses_raw_cache():
    dashboard_cache.delete(_CACHE_KEY_RAW)
    dashboard_cache.delete("industry_panorama:overview_v3")
    svc = FocusGuideService()
    fake_db = _make_fake_db()

    with patch("services.focus_guide_service.get_async_db", return_value=fake_db):
        res_vip0 = asyncio.run(svc.get_focus_guide(effective_vip=0))
        res_vip3 = asyncio.run(svc.get_focus_guide(effective_vip=3))

    assert fake_db.get_market_analysis_cache.await_count == 1

    # Ensure VIP0 result was not mutated by VIP3 call
    vip0_hot = next(m for m in res_vip0["modules"] if m["id"] == "hot_tomorrow")
    assert vip0_hot["summary"] is None

    by_id = {m["id"]: m for m in res_vip3["modules"]}
    assert all(m["unlocked"] is True for m in by_id.values())

    ma = by_id["market_analysis"]["summary"]
    assert ma["limitUp"] == 86
    assert ma["maxBoard"] == 4
    # 145 / (145 + 251) = 36.616... -> 36.6
    assert ma["attackRatio"] == 36.6
    assert ma["stocks"][0]["code"] == "002045"

    ip = by_id["industry_panorama"]["summary"]
    assert ip["sectorCount"] == 3
    assert ip["topSectors"][0]["name"] == "软件开发"
    assert ip["topSectors"][1]["name"] == "半导体"

    nw = by_id["news_analysis"]["summary"]
    assert nw["cycleStage"] == "复苏过渡期"
    assert "机密AI结论" in nw["headline"]
    assert nw["isAiGenerated"] is True

    ht = by_id["hot_tomorrow"]["summary"]
    assert ht["totalCount"] == 2
    assert ht["items"][0]["title"] == "机密明日热点A"


def test_partial_db_failure_degrades_gracefully():
    dashboard_cache.delete(_CACHE_KEY_RAW)
    dashboard_cache.delete("industry_panorama:overview_v3")
    svc = FocusGuideService()
    fake_db = _make_fake_db()
    fake_db.get_market_analysis_cache = AsyncMock(side_effect=RuntimeError("boom"))
    fake_db.list_unified_cls_news_grouped = AsyncMock(return_value=[])

    with patch("services.focus_guide_service.get_async_db", return_value=fake_db):
        res = asyncio.run(svc.get_focus_guide(effective_vip=99))

    by_id = {m["id"]: m for m in res["modules"]}
    assert by_id["market_analysis"]["hasData"] is False
    assert by_id["market_analysis"]["summary"] is None
    assert by_id["hot_tomorrow"]["hasData"] is False
    assert by_id["anomaly_monitor"]["hasData"] is True


def test_focus_guide_copy_avoids_advisory_wording():
    svc = FocusGuideService()
    fake_db = _make_fake_db()
    with patch("services.focus_guide_service.get_async_db", return_value=fake_db):
        res = asyncio.run(svc.get_focus_guide(effective_vip=3))
    serialized = json.dumps(res["modules"], ensure_ascii=False)
    for forbidden in ("避风险", "重点关注", "提前锁定", "明天炒什么", "看明天", "查看明日预期", "次日预期"):
        assert forbidden not in serialized
    by_id = {m["id"]: m for m in res["modules"]}
    assert by_id["anomaly_monitor"]["phase"] == "看异动"
    assert by_id["hot_tomorrow"]["phase"] == "看热点"
    assert by_id["hot_tomorrow"]["title"] == "热点追踪"
    assert by_id["hot_tomorrow"]["cta"] == "查看热点追踪"
