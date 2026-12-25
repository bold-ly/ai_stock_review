import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "stock_api"))

from services.news_service import (
    NEGATIVE_WORDS,
    POSITIVE_WORDS,
    STOPWORDS,
    classify_sentiment,
    extract_keywords,
)


def test_sentiment_dictionaries_have_no_duplicates():
    assert len(POSITIVE_WORDS) == len(set(POSITIVE_WORDS))
    assert len(NEGATIVE_WORDS) == len(set(NEGATIVE_WORDS))


def test_classify_sentiment_avoids_st_english_substring_false_positive():
    assert classify_sentiment("FIRST INVEST POST STOCK FAST") == {
        "sentiment": "neutral",
        "score": 0.0,
    }
    assert classify_sentiment("25.31亿元重整投资款到账，*ST易录重整或迎来进展")["sentiment"] == "negative"
    assert classify_sentiment("ST康乐发布公告")["sentiment"] == "negative"


def test_classify_sentiment_does_not_double_count_duplicate_words():
    # 利好(1) vs 亏损(1) 应抵消为中性，而非因重复词偏向消极
    res = classify_sentiment("公司迎来利好，但历史亏损仍待消化")
    assert res["sentiment"] == "neutral"
    assert res["score"] == 0.0


def test_classify_sentiment_mitigates_risk_defense_phrases():
    text = (
        "两大银行补充资本金2600亿元，服务实体经济能力进一步增强。"
        "进一步增强了两家银行的资本实力，为服务实体经济、增强风险抵御能力和实现高质量发展提供了坚实支撑。"
    )
    res = classify_sentiment(text)
    assert res["sentiment"] == "neutral"
    assert res["score"] == 0.0

    # 真实提示风险仍判为消极
    risk_res = classify_sentiment("人气股提示风险：尚无相关业务收入")
    assert risk_res["sentiment"] == "negative"


def test_extract_keywords_filters_expanded_stopwords():
    for w in ("发生", "预期", "继续", "本周", "周四", "不会", "超过", "关注", "引发", "采取", "造成", "年内", "明年", "前值", "累计", "多地", "我国"):
        assert w in STOPWORDS
    kws = extract_keywords([{"title": "本周周四多地预期继续发生AI机器人突破"}], top_n=20)
    names = {k["name"] for k in kws}
    assert "AI" in names or "机器人" in names
    assert names.isdisjoint({"本周", "周四", "多地", "预期", "继续", "发生"})


def test_get_sentiment_trend_anchors_days_to_shanghai_today(monkeypatch):
    import asyncio
    from datetime import date
    from unittest.mock import AsyncMock
    import services.news_service as ns

    fake_today = date(2026, 12, 25)
    monkeypatch.setattr(ns, "shanghai_now", lambda: type("DT", (), {"date": staticmethod(lambda: fake_today)})())

    svc = ns.NewsService()
    fake_db = AsyncMock()
    fake_db.get_unified_daily_sentiment_stats = AsyncMock(side_effect=lambda d, include_in_stats=1: {
        "total_count": 100,
        "positive_count": 20,
        "neutral_count": 70,
        "negative_count": 10,
        "avg_sentiment_score": 0.1,
    })
    monkeypatch.setattr(ns, "get_async_db", lambda: fake_db)

    trend_7 = asyncio.run(svc.get_sentiment_trend(days=7))
    assert len(trend_7) == 7
    # 2026-12-25 为周五；应跳过周六/周日 (12-19, 12-20)
    assert trend_7[-1]["date"] == "2026-12-25"
    assert trend_7[0]["date"] == "2026-12-17"
    assert {r["date"] for r in trend_7}.isdisjoint({"2026-12-19", "2026-12-20"})
    for r in trend_7:
        assert date.fromisoformat(r["date"]).weekday() < 5

    trend_14 = asyncio.run(svc.get_sentiment_trend(days=14))
    assert len(trend_14) == 14
    assert trend_14[-1]["date"] == "2026-12-25"
    assert {r["date"] for r in trend_14}.isdisjoint({"2026-12-12", "2026-12-13", "2026-12-19", "2026-12-20"})
    for r in trend_14:
        assert date.fromisoformat(r["date"]).weekday() < 5
