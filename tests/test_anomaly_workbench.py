"""股票异动工作台真实数据源服务单元测试"""
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

STOCK_API_DIR = Path(__file__).resolve().parent.parent / "stock_api"
if str(STOCK_API_DIR) not in sys.path:
    sys.path.insert(0, str(STOCK_API_DIR))

from services.anomaly_workbench_service import (  # noqa: E402
    _changes_cache,
    _compute_real_history_tracking,
    _fetch_em_stock_changes,
    _infer_market,
    _is_limit_up,
    _sanitize_ai_review_payload,
    get_workbench_detail,
    get_workbench_overview,
    validate_stock_code,
)
from stock_ai_system.get_anomaly_data import (  # noqa: E402
    _build_card_redline_fields,
    _calc_stock_metrics_standalone_aligned,
)


def test_code_and_market_validation():
    assert validate_stock_code("sh688256") == "688256"
    assert validate_stock_code("920113.BJ") == "920113"
    assert _infer_market("920113") == "BJ"
    assert _infer_market("600505") == "SH"
    assert _infer_market("000993") == "SZ"
    with pytest.raises(ValueError):
        validate_stock_code("invalid_code")


def test_compute_real_history_tracking():
    # 构造 30 个交易日真实格式日线，第 10 天放量大涨 6%
    rows = []
    price = 10.0
    for i in range(30):
        vol = 1000
        if i == 10:
            price = round(price * 1.06, 2)
            vol = 3500
        else:
            price = round(price * 1.005, 2)
        rows.append({"date": f"2026-11-{i + 1:02d}", "close": price, "volume": vol})

    res = _compute_real_history_tracking(rows, current_pct=5.2, history_tab="similar")
    assert res["similarCount"] == 1
    assert len(res["cases"]) == 1
    assert res["cases"][0]["dayPct"] == 6.0
    assert len(res["chart"]["avgSeries"]) == 6


@pytest.mark.asyncio
async def test_workbench_overview_real_pipeline_mocked():
    sample_changes = [
        {
            "id": "600505-8201-112850",
            "rawTm": 112850,
            "time": "11:28",
            "code": "600505",
            "name": "西昌电力",
            "market": "SH",
            "typeCode": 8201,
            "anomalyType": "火箭发射",
            "anomalyTypeKey": "price",
            "triggerRule": "短时快速拉升",
            "direction": 1,
            "changePct": 5.29,
            "price": 11.94,
        }
    ]
    sample_quotes = {
        "600505": {
            "name": "西昌电力",
            "price": 11.94,
            "changePct": 5.29,
            "chgAmt": 0.60,
            "amountWan": 52300.0,
            "volumeRatio": 2.4,
        }
    }

    with (
        patch("services.anomaly_workbench_service._fetch_em_stock_changes", new=AsyncMock(return_value=sample_changes)),
        patch("services.anomaly_workbench_service.watchlist_service._fetch_tencent_batch_quotes", new=AsyncMock(return_value=sample_quotes)),
        patch("services.anomaly_workbench_service.watchlist_service._load_industry_map", return_value={"600505": "电力行业"}),
    ):
        res = await get_workbench_overview(market="A", quick_filter="pct_gte_5")
        assert res["isPlaceholder"] is False
        assert len(res["events"]) == 1
        assert res["events"][0]["amountYi"] == 5.23
        assert res["events"][0]["sector"] == "电力行业"


@pytest.mark.asyncio
async def test_workbench_detail_parses_fund_flow_mainnet():
    sample_quotes = {
        "603238": {
            "name": "诺邦股份",
            "price": 11.28,
            "preClose": 10.65,
            "changePct": 5.92,
            "chgAmt": 0.63,
            "amountWan": 3400.0,
            "volumeRatio": 1.93,
        }
    }
    with (
        patch("services.anomaly_workbench_service.watchlist_service._fetch_tencent_batch_quotes", new=AsyncMock(return_value=sample_quotes)),
        patch("services.anomaly_workbench_service._fetch_em_stock_changes", new=AsyncMock(return_value=[])),
        patch("services.anomaly_workbench_service.watchlist_service.get_stock_fund_flow", new=AsyncMock(return_value={"code": "603238", "mainNet": 3633830.0, "mainNetPct": 10.74})),
        patch("services.anomaly_workbench_service.stock_workbench_service._fetch_stock_notices", new=AsyncMock(return_value=[])),
        patch("services.anomaly_workbench_service.stock_workbench_service._fetch_stock_news_list", new=AsyncMock(return_value=[])),
        patch("services.anomaly_workbench_service.stock_workbench_service.get_kline_facts", new=AsyncMock(return_value={"bars": []})),
        patch("services.anomaly_workbench_service.watchlist_service._load_industry_map", return_value={"603238": "美容护理"}),
        patch("services.anomaly_workbench_service._fetch_tencent_intraday", new=AsyncMock(return_value={"times": [], "prices": [], "volumes": [], "preClose": 10.65, "markers": []})),
        patch("services.anomaly_workbench_service._build_sector_linkage", new=AsyncMock(return_value={"sectorName": "美容护理", "topSectors": [], "relatedSectors": [], "relatedStocks": []})),
    ):
        detail = await get_workbench_detail("603238")
        cap = detail["reasonAnalysis"]["capitalBehavior"]
        assert cap["mainNetInflowYi"] > 0
        assert cap["mainInflowRatioPct"] == 10.74
        assert "363.38 万元" in cap["largeOrderSummary"]
        assert "363.38 万元" in detail["aiReview"]["coreDrivers"][1]


def test_redline_progress_uses_rolling_10d_deviation():
    # 构造 25 个交易日：第 5 天跳涨 20% 后连续 15 个交易日横盘，指数全程不变
    stock_kl = []
    idx_kl = []
    for i in range(25):
        day = f"2026-11-{i + 1:02d}"
        s_close = 10.0 if i < 5 else 12.0
        stock_kl.append({"day": day, "open": s_close, "close": s_close})
        idx_kl.append({"day": day, "open": 1000.0, "close": 1000.0})

    metrics = _calc_stock_metrics_standalone_aligned(stock_kl, idx_kl, "2026-11-06")
    assert metrics is not None
    assert metrics["rangeDeviation"] == 20.0
    assert metrics["deviation10d"] == 0.0
    redline = _build_card_redline_fields("000001", metrics["deviation10d"])
    assert redline["redlineProgress"] == 0.0


def test_limit_up_rules_by_board_and_new_share():
    assert _is_limit_up("300750", "宁德时代", 12.0) is False
    assert _is_limit_up("688256", "寒武纪", 12.0) is False
    assert _is_limit_up("920113", "北交所股", 12.0) is False
    assert _is_limit_up("603999", "N新股", 12.0) is False
    assert _is_limit_up("301999", "C次新", 12.0) is False
    assert _is_limit_up("600505", "西昌电力", 10.0) is True
    assert _is_limit_up("300750", "宁德时代", 20.0) is True
    assert _is_limit_up("920113", "北交所股", 29.9) is True
    assert _is_limit_up("002306", "*ST东珠", 4.95) is True


@pytest.mark.asyncio
async def test_fetch_em_stock_changes_singleflight_and_partial_failure():
    import asyncio
    _changes_cache.clear()
    call_count = 0

    async def _fail_fetch(client, sem, t, page_size):
        nonlocal call_count
        call_count += 1
        raise RuntimeError("upstream down")

    with patch("services.anomaly_workbench_service._fetch_em_single_type", new=_fail_fetch):
        res_list = await asyncio.gather(
            *[_fetch_em_stock_changes(ttl_seconds=20, change_types="8201,4") for _ in range(5)]
        )
    assert all(r == [] for r in res_list)
    assert call_count == 2  # 仅首轮触发 2 个 type，后续 4 个并发请求命中退避窗口

    # 已有 10 条快照时，部分类型失败且结果 < 50% 不覆盖原快照
    prev_snapshot = [{"rawTm": i, "code": f"60000{i}"} for i in range(10)]
    _changes_cache["8201,4"] = {"ts": 0.0, "fail_ts": 0.0, "data": prev_snapshot, "degraded": False}

    async def _partial_fetch(client, sem, t, page_size):
        if t == "4":
            raise RuntimeError("partial error")
        return [{"rawTm": 100, "code": "600505"}]

    with patch("services.anomaly_workbench_service._fetch_em_single_type", new=_partial_fetch):
        kept = await _fetch_em_stock_changes(ttl_seconds=20, change_types="8201,4")
    assert len(kept) == 10
    assert _changes_cache["8201,4"]["degraded"] is True


def test_sanitize_ai_review_payload_type_and_compliance():
    base = {
        "generatedAt": "2026-12-14 15:00:00",
        "isDeepAi": False,
        "summary": "基准客观总结",
        "coreDrivers": ["基准驱动1"],
        "riskWarnings": ["基准风险1"],
        "operationNotes": ["基准观察1"],
        "disclaimer": "免责声明",
    }
    with pytest.raises(ValueError):
        _sanitize_ai_review_payload(
            {
                "summary": "建议立即满仓买入该股",
                "coreDrivers": "不是列表的字符串",
            },
            base,
        )
    sanitized = _sanitize_ai_review_payload(
        {
            "summary": "盘中放量突破，资金净流入明显。",
            "coreDrivers": ["量价配合良好"],
            "riskWarnings": ["注意高位分歧风险"],
            "operationNotes": ["明日逢低买入", "关注量能与承接变化"],
        },
        base,
    )
    assert sanitized["summary"] == "盘中放量突破，资金净流入明显。"
    assert sanitized["operationNotes"] == ["关注量能与承接变化"]


@pytest.mark.asyncio
async def test_news_driven_filters_by_real_news_evidence(monkeypatch):
    from services import anomaly_workbench_service as wb

    events = [
        {
            "id": "600776-1",
            "rawTm": 140000,
            "time": "14:00",
            "code": "600776",
            "name": "东方通信",
            "market": "SH",
            "typeCode": 8201,
            "anomalyType": "火箭发射",
            "anomalyTypeKey": "price",
            "triggerRule": "短时快速拉升",
            "direction": 1,
            "changePct": 5.2,
            "price": 12.0,
        },
        {
            "id": "600001-1",
            "rawTm": 140000,
            "time": "14:00",
            "code": "600001",
            "name": "无消息样本",
            "market": "SH",
            "typeCode": 8193,
            "anomalyType": "大笔买入",
            "anomalyTypeKey": "capital",
            "triggerRule": "大单主动买入",
            "direction": 1,
            "changePct": 3.1,
            "price": 8.0,
        },
    ]

    async def fake_changes(**kwargs):
        return [dict(e) for e in events]

    async def fake_news_map(**kwargs):
        return {"600776": "公告: 东方通信股份有限公司董事会决议公告"}

    async def fake_quotes(codes, include_fund_flow=False):
        return {c: {"price": 12.0, "changePct": 5.2, "amountYi": 2.0, "volRatio": 1.8} for c in codes}

    monkeypatch.setattr(wb, "_fetch_em_stock_changes", fake_changes)
    monkeypatch.setattr(wb, "_fetch_market_news_evidence_map", fake_news_map)
    monkeypatch.setattr(wb.watchlist_service, "_load_industry_map", lambda: {})
    monkeypatch.setattr(wb.watchlist_service, "_fetch_tencent_batch_quotes", fake_quotes)

    res = await wb.get_workbench_overview(quick_filter="news_driven")
    assert [row["code"] for row in res["events"]] == ["600776"]
    assert res["events"][0]["hasNews"] is True
    assert "公告:" in res["events"][0]["newsEvidence"]
