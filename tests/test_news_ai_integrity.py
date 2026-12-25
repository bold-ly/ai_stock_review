"""AI 新闻分析指标诚实性测试：禁止用模板/公式/名次编造市场事实"""
import asyncio
import json
import sys
from datetime import date, datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "stock_api") not in sys.path:
    sys.path.insert(0, str(ROOT / "stock_api"))
if str(ROOT / "stock_api" / "stock_ai_system") not in sys.path:
    sys.path.insert(0, str(ROOT / "stock_api" / "stock_ai_system"))

from services.news_service import NewsService


def _service():
    return NewsService()


def test_hot_focus_uses_real_mentions_only():
    svc = _service()
    keywords = [{"name": "半导体", "value": 18}, {"name": "机器人", "value": 12}, {"name": "大盘", "value": 7}]
    data = svc._build_hot_focus(keywords, {"positive_pct": 24.3, "negative_pct": 12.3})

    assert data["hotIndustries"] == [
        {"name": "半导体", "heat": None, "mentions": 18, "type": "industry"}
    ]
    assert data["conceptThemes"] == [
        {"name": "机器人", "heat": None, "mentions": 12, "trend": None, "type": "concept"}
    ]
    assert data["styleSectors"] == [
        {"name": "大盘", "performance": None, "mentions": 7, "type": "style"}
    ]
    assert all("轮动加速" not in tag["name"] for tag in data["riskTags"])


def test_event_chain_and_industry_trends_empty_without_ai_report():
    svc = _service()
    chain = svc._build_event_chain({"positive_pct": 24.3, "negative_pct": 12.3})
    assert chain["events"] == []
    assert all(not item["indicators"] for item in chain["deduction"].values())
    assert "allocation" not in chain
    assert "riskAvoidance" not in chain
    assert svc._build_industry_trends([{"name": "机器人", "value": 43}]) == []


def test_cycle_sentiment_has_no_formula_derived_metrics():
    svc = _service()
    data = svc._build_cycle_sentiment(
        {"positive_pct": 24.3, "negative_pct": 12.3, "keywords": [{"name": "增长", "value": 5}]},
        [{"date": "2026-12-24", "total_count": 795}],
    )
    assert data["cyclePhase"] == ""
    assert data["growthMomentum"] is None
    assert data["inflationExpectation"] is None
    assert data["radar"] == []
    assert data["behaviorFeatures"] == []


def test_match_event_evidence_uses_real_publish_time_and_sentiment():
    news = [
        {
            "title": "人形机器人量产提速，板块掀涨停潮",
            "publish_time": "2026-12-24 10:42:00",
            "source": "财联社",
            "url": "https://example.com/1",
            "sentiment": "positive",
        },
        {
            "title": "国际金价续创阶段新高",
            "publish_time": "2026-12-24 11:05:00",
            "source": "新浪财经",
            "url": "https://example.com/2",
            "sentiment": "neutral",
        },
    ]
    events = [
        {"title": "人形机器人量产提速，板块掀涨停潮", "description": "十余股涨停", "category": "产业动态"},
        {"title": "完全不存在的新闻事件标题", "description": "", "category": "宏观数据"},
    ]
    result = NewsService._match_event_evidence(events, news)
    assert result[0]["time"] == "10:42"
    assert result[0]["source"] == "财联社"
    assert result[0]["url"] == "https://example.com/1"
    assert result[0]["impact"] == "positive"
    assert result[1]["time"] == ""
    assert result[1]["source"] == ""
    assert result[1]["url"] == ""
    assert result[1]["impact"] == ""


def test_get_ai_overview_does_not_fabricate_metrics(monkeypatch):
    svc = _service()
    overview = {
        "total_count": 795,
        "positive_pct": 24.3,
        "neutral_pct": 63.4,
        "negative_pct": 12.3,
        "keywords": [{"name": "机器人", "value": 43}, {"name": "半导体", "value": 22}],
        "top_negative": [],
        "trend": [{"date": "2026-12-24", "total_count": 795, "positive_count": 193, "neutral_count": 504, "negative_count": 98, "avg_sentiment_score": 0.1}],
        "update_time": "2026-12-24 11:35:18",
        "ai_analysis_json": {
            "market_characteristics": "成长题材活跃，成交缩量",
            "risk_warning": "警惕高位兑现",
            "hot_labels": {"industry": ["半导体"], "concept": ["机器人"], "style": ["科技成长"]},
            "core_events": [{"title": "人形机器人量产提速", "description": "板块掀涨停潮"}],
            "logical_deduction": {"macro": "政策平稳", "mid": "题材活跃", "micro": "缩量"},
            "cycle_position": {"stage": "复苏分化期", "sentiment": "谨慎乐观"},
        },
    }

    async def fake_overview(**kwargs):
        return overview

    async def fake_change(*args, **kwargs):
        return {"previousDate": "2026-12-23", "previousNewsCount": 2869, "newsCountChange": -2074, "newsCountChangePct": -72.3}

    async def fake_news_list(**kwargs):
        return [
            {
                "title": "人形机器人量产提速",
                "publish_time": "2026-12-24 10:15:00",
                "source": "财联社",
                "url": "https://example.com/robot",
                "sentiment": "positive",
            }
        ]

    monkeypatch.setattr(NewsService, "db_manager", property(lambda self: MagicMock()))
    monkeypatch.setattr(svc, "get_news_overview", fake_overview)
    monkeypatch.setattr(svc, "_calc_news_count_change", fake_change)
    monkeypatch.setattr(svc, "get_news_list", fake_news_list)

    result = asyncio.run(svc.get_ai_overview(trade_date="2026-12-24"))
    assert result["marketProfile"]["conclusion"] == "成长题材活跃，成交缩量"
    assert result["marketProfile"]["riskNote"] == "警惕高位兑现"

    hot = result["hotFocus"]
    assert hot["hotIndustries"][0] == {"name": "半导体", "heat": None, "mentions": 22, "type": "industry"}
    assert hot["conceptThemes"][0]["trend"] is None
    assert hot["conceptThemes"][0]["heat"] is None
    assert hot["styleSectors"][0]["performance"] is None

    events = result["eventChain"]["events"]
    assert len(events) == 1
    assert events[0]["time"] == "10:15"
    assert events[0]["source"] == "财联社"
    assert events[0]["url"] == "https://example.com/robot"
    assert events[0]["impact"] == "positive"
    assert all(not item["indicators"] for item in result["eventChain"]["deduction"].values())

    cycle = result["cycleSentiment"]
    assert cycle["cyclePhase"] == "复苏分化期"
    assert cycle["radar"] == []
    assert cycle["growthMomentum"] is None
    assert cycle["inflationExpectation"] is None
    assert result["sentimentIndex"]["score"] == 66
    assert "不含跨日绝对量差值" in result["sentimentIndex"]["basis"]
    assert result["dataProvenance"]["hasAiReport"] is True
    assert result["dataProvenance"]["reportDate"] == "2026-12-24"


def test_sentiment_index_ignores_incomplete_intraday_count_delta():
    svc = _service()
    # 盘中半日 795 条 vs 昨日全日 2869 条，不能因绝对量差把指数压到 5
    overview = {"positive_pct": 25.5, "neutral_pct": 63.1, "negative_pct": 11.4}
    trend = [
        {"date": "2026-12-23", "total_count": 2869, "positive_count": 900},
        {"date": "2026-12-24", "total_count": 795, "positive_count": 203},
    ]
    assert svc._calc_sentiment_index(overview, trend) == 68
    assert svc._sentiment_trend_direction(trend) == "下降"


def test_sentiment_trend_requires_enough_valid_days():
    assert NewsService._sentiment_trend_direction([]) == ""
    assert NewsService._sentiment_trend_direction([{"total_count": 5, "positive_count": 4}]) == ""
    assert NewsService._sentiment_trend_direction([
        {"total_count": 100, "positive_count": 40},
        {"total_count": 100, "positive_count": 40},
    ]) == "持平"


def test_industry_trends_schema_does_not_force_six_items():
    from models.ai_news import DailyNewsAnalysis

    payload = {
        "market_characteristics": "成长题材活跃",
        "risk_warning": "警惕高位兑现",
        "hot_labels": {"industry": ["半导体"], "concept": ["机器人"], "style": []},
        "core_events": [],
        "logical_deduction": {"macro": "政策平稳", "mid": "题材活跃", "micro": "缩量"},
        "cycle_position": {"stage": "复苏分化期", "sentiment": "谨慎乐观"},
        "industry_trends": [
            {
                "name": "人形机器人",
                "lifecycle": "growth",
                "lifecycleLabel": "成长期",
                "tags": ["机器人"],
                "phaseFeature": "量产提速",
                "insight": "订单落地",
            }
        ],
    }
    assert len(DailyNewsAnalysis.model_validate(payload).industry_trends) == 1


def test_get_ai_overview_fallback_isolates_evidence_to_report_date(monkeypatch):
    svc = _service()
    today_empty = {
        "total_count": 0, "positive_pct": 0, "neutral_pct": 0, "negative_pct": 0,
        "keywords": [], "top_negative": [], "trend": [], "update_time": "2026-12-24 09:00:00",
    }
    historical = {
        "trade_date": "2026-12-23",
        "total_count": 1200, "positive_pct": 40.0, "neutral_pct": 40.0, "negative_pct": 20.0,
        "keywords": [{"name": "机器人", "value": 55}], "top_negative": [],
        "trend": [{"date": "2026-12-23", "total_count": 1200, "positive_count": 480}],
        "update_time": "2026-12-23 15:30:00",
        "ai_analysis_json": {
            "market_characteristics": "昨日机器人板块走强",
            "core_events": [{"title": "人形机器人量产提速", "description": "板块掀涨停潮"}],
        },
    }
    captured = {}

    async def fake_overview(**kwargs):
        return today_empty

    async def fake_change(*args, **kwargs):
        return {}

    async def fake_news_list(**kwargs):
        captured["date"] = kwargs.get("trade_date")
        return [{
            "title": "人形机器人量产提速，板块掀涨停潮",
            "publish_time": "2026-12-23 10:15:00",
            "source": "财联社",
            "url": "https://example.com/yesterday",
            "sentiment": "positive",
        }]

    db = MagicMock()
    db.get_latest_news_overview_with_ai = AsyncMock(return_value=historical)
    monkeypatch.setattr(NewsService, "db_manager", property(lambda self: db))
    monkeypatch.setattr(svc, "get_news_overview", fake_overview)
    monkeypatch.setattr(svc, "_calc_news_count_change", fake_change)
    monkeypatch.setattr(svc, "get_news_list", fake_news_list)

    result = asyncio.run(svc.get_ai_overview())
    assert result["isFallback"] is True
    assert result["dataDate"] == "2026-12-23"
    assert result["marketProfile"]["newsCount"] == 1200
    assert captured["date"] == "2026-12-23"
    assert result["eventChain"]["events"][0]["url"] == "https://example.com/yesterday"
    assert result["dataProvenance"]["isFallback"] is True


def test_ai_report_contract_forbids_investment_advice():
    """系统只做新闻信息展示，模型契约与提示词均不得产出配置/规避建议"""
    from models.ai_news import DailyNewsAnalysis

    assert "investment_directions" not in DailyNewsAnalysis.model_fields
    assert "allocation" not in _service()._build_event_chain({})
    assert "riskAvoidance" not in _service()._build_event_chain({})


def test_match_event_evidence_preserves_related_assets_and_sanitizes_advice():
    events = [
        {"title": "算力需求爆发", "description": "芯片招标", "category": "产业动态", "related_assets": ["算力芯片", "中际旭创"]},
    ]
    matched = NewsService._match_event_evidence(events, [])
    assert matched[0]["relatedAssets"] == ["算力芯片", "中际旭创"]

    sanitized_cfg = NewsService._sanitize_news_ai_text("大基金加持下龙头具备中长期配置价值。")
    assert "配置价值" not in sanitized_cfg
    assert "客观信息参考" in sanitized_cfg

    sanitized_buy = NewsService._sanitize_news_ai_text("建议买入该龙头标的并加仓持有")
    assert "买入" not in sanitized_buy
    assert "不构成任何投资或操作建议" in sanitized_buy

    factual = "A股早盘震荡拉升，人形机器人与半导体板块活跃。"
    assert NewsService._sanitize_news_ai_text(factual) == factual


def test_archived_ai_overview_filters_advice_from_all_display_fields(monkeypatch):
    svc = _service()
    report = {
        "market_characteristics": "成交额缩量。建议投资某股。",
        "risk_warning": "建议适度配置某股。海外政策不确定性仍存。",
        "hot_labels": {"industry": ["半导体", "建议投资某股"], "concept": ["推荐某股"], "style": ["建议关注某股"]},
        "core_events": [
            {"title": "建议投资某股", "description": "需丢弃的事件"},
            {"title": "芯片招标", "category": "建议买入某股", "description": "建议投资某股。招标已公布。",
             "relatedAssets": ["某公司", "建议关注某股"]},
        ],
        "logical_deduction": {"macro": "建议投资某股。", "mid": "国内订单增长。", "micro": "可适当配置某股。"},
        "cycle_position": {"stage": "建议投资某股", "sentiment": "谨慎乐观。建议关注某股。"},
        "industry_trends": [
            {"name": "推荐某股"},
            {"name": "半导体", "lifecycle": "growth", "lifecycleLabel": "建议关注某股",
             "tags": ["芯片", "建议投资某股"], "phaseFeature": "值得配置某股", "insight": "订单增加。建议投资某股。"},
        ],
    }
    monkeypatch.setattr(NewsService, "db_manager", property(lambda self: None))
    monkeypatch.setattr(svc, "get_news_overview", AsyncMock(return_value={"total_count": 3, "ai_analysis_json": report}))
    monkeypatch.setattr(svc, "_calc_news_count_change", AsyncMock(return_value={}))
    result = asyncio.run(svc.get_ai_overview(trade_date="2026-12-22"))

    assert "某股" not in json.dumps(result, ensure_ascii=False)
    assert result["marketProfile"]["conclusion"] == "成交额缩量。"
    assert result["marketProfile"]["riskNote"] == "海外政策不确定性仍存。"
    assert [tag["name"] for tag in result["hotFocus"]["hotIndustries"]] == ["半导体"]
    assert result["hotFocus"]["conceptThemes"] == []
    assert result["hotFocus"]["styleSectors"] == []
    event, = result["eventChain"]["events"]
    assert event["description"] == "招标已公布。"
    assert event["relatedAssets"] == ["某公司"]
    assert event["level"] == "high"
    assert result["cycleSentiment"]["cyclePhase"] == ""
    assert result["cycleSentiment"]["behaviorFeatures"][0]["value"] == "谨慎乐观。"
    trend, = result["industryTrends"]
    assert trend["tags"] == ["芯片"]
    assert trend["insight"] == "订单增加。"


@pytest.mark.parametrize("related_asset, accepted", [
    ("某公司", True),
    ("建议投资某股", False),
    ("建议\u200b关注某股", False),
])
def test_new_ai_report_rejects_advice_before_publication(monkeypatch, related_asset, accepted):
    from services.ai_llm_service import AILLMService

    llm = AILLMService()
    llm.api_key = "fixture-only"
    report = {
        "market_characteristics": "成长题材活跃",
        "risk_warning": "警惕高位兑现",
        "hot_labels": {"industry": ["半导体"], "concept": ["机器人"], "style": []},
        "core_events": [{"title": "芯片招标", "description": "招标已公布", "category": "产业动态", "related_assets": [related_asset]}],
        "logical_deduction": {"macro": "政策平稳", "mid": "海外关注通胀数据", "micro": "缩量"},
        "cycle_position": {"stage": "复苏分化期", "sentiment": "谨慎乐观"},
        "industry_trends": [],
    }
    monkeypatch.setattr(llm, "_request_text", AsyncMock(return_value=json.dumps(report, ensure_ascii=False)))
    result = asyncio.run(llm.analyze_daily_news("芯片招标消息"))
    assert result == (report if accepted else {})


def test_expected_hotspots_requires_catalyst_context_and_future_time(monkeypatch):
    svc = _service()
    target = date(2026, 12, 24)
    db = MagicMock()
    db.list_unified_news_dedup = AsyncMock(return_value=[
        {"title": "12月24日机器人收评", "content": "机器人板块集体爆发，收盘上涨。"},
        {"title": "收到消息", "content": "12月25日消息，机器人板块曾受政策推动，未来将出货。"},
        {"title": "机器人新品12月24日15时发布", "content": "发布会已结束。"},
        {"title": "机器人企业排期", "content": "12月24日发布公告。机器人大会将于12月26日开幕。后续介绍保持完整。"},
        {"title": "机器人展会12月24日20:00开幕", "content": "今晚有预定展会。"},
        {"title": "机器人价格自12月24日24时起调整", "content": "正式调价。"},
        {"title": "机器人新品将于1月5日发布", "content": "新年发布。"},
        {"title": "机器人远期活动定于2027年9月5日举办", "content": "超出观察窗口。"},
    ])
    fetch_changes = AsyncMock(return_value={})
    monkeypatch.setattr(NewsService, "db_manager", property(lambda self: db))
    monkeypatch.setattr("services.news_service.shanghai_now", lambda: datetime(2026, 12, 24, 15, 30))
    monkeypatch.setattr(svc, "_get_hot_sector_change_map", fetch_changes)

    result = asyncio.run(svc.get_expected_hotspots(trade_date=target.isoformat(), days_ahead=60))

    assert [(row["summary"], row["eventDate"]) for row in result] == [
        ("机器人展会12月24日20:00开幕", "2026-12-24"),
        ("机器人价格自12月24日24时起调整", "2026-12-25"),
        ("机器人企业排期", "2026-12-26"),
        ("机器人新品将于1月5日发布", "2027-01-05"),
    ]
    assert result[2]["fullContent"].endswith("后续介绍保持完整。")
    assert result[2]["relatedTheme"] == "机器人"
    fetch_changes.assert_awaited_once_with(target)


def test_analyze_daily_news_extracts_fenced_json_normalizes_and_retries(monkeypatch):
    from services.ai_llm_service import AILLMService

    llm = AILLMService()
    llm.api_key = "fixture-only"
    overlong_payload = {
        "extra_debug_key": "ignored",
        "market_characteristics": "成长题材活跃" * 20,  # > 100 chars
        "risk_warning": "波动加大" * 16,  # > 50 chars
        "hot_labels": {"industry": ["半导体"], "concept": ["机器人"], "style": []},
        "core_events": [
            {
                "title": "芯片招标公告发布",
                "category": "产业动态",
                "description": "多家企业参与招标",
                "related_assets": ["半导体"],
                "unexpected": 1,
            }
        ],
        "logical_deduction": {"macro": "政策平稳", "mid": "需求回暖", "micro": "分化加剧"},
        "cycle_position": {"stage": "复苏分化期", "sentiment": "情绪温和"},
        "industry_trends": [
            {
                "name": "人形机器人",
                "lifecycle": "growth",
                "lifecycleLabel": "错误标签",
                "tags": ["机器人"],
                "phaseFeature": "量产提速并带动核心零部件供应链全面扩产周期释放",  # > 20 chars
                "insight": "订单持续落地",
            }
        ],
    }
    responses = [
        "not valid json at all",
        f"以下是结果：\n```json\n{json.dumps(overlong_payload, ensure_ascii=False)}\n```\n完毕",
    ]
    req_mock = AsyncMock(side_effect=responses)
    monkeypatch.setattr(llm, "_request_text", req_mock)

    result = asyncio.run(llm.analyze_daily_news("芯片招标与机器人消息"))
    assert req_mock.await_count == 2
    assert len(result["market_characteristics"]) == 100
    assert len(result["risk_warning"]) == 50
    assert len(result["industry_trends"][0]["phaseFeature"]) == 20
    assert result["industry_trends"][0]["lifecycleLabel"] == "成长期"
    assert "extra_debug_key" not in result
