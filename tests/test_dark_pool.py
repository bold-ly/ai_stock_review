"""暗盘资金模块单元测试与接口契约校验。"""
import asyncio
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
import sys
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
import httpx
import pytest

ROOT = Path(__file__).resolve().parent.parent
STOCK_API = ROOT / "stock_api"
if str(STOCK_API) not in sys.path:
    sys.path.insert(0, str(STOCK_API))

from api.dependencies import get_effective_vip_level, resolve_force_refresh
from api.routes import dark_pool as dark_pool_route
from services import dark_pool_service as dps


def _sample_stock_raw(
    code="000837",
    name="秦川机床",
    dark=353844329,
    regular=-175086260,
    main=178758069,
    act=0.12219,
    price=15970,
    chg=0.09233,
    t=105024,
    market=0,
    rank=1,
):
    return {
        "3": market,
        "4": code,
        "5": t,
        "6": dark,
        "7": regular,
        "8": main,
        "9": 0,
        "10": 0,
        "11": act,
        "12": 0.0,
        "13": price,
        "14": chg,
        "15": "",
        "16": name,
        "19": 0,
        "20": "",
        "21": rank,
    }


def _sample_board_raw(
    code="BK1207",
    name="计算机",
    dark=6135996382,
    regular=3359359661,
    main=9495356043,
    inflow=339,
    outflow=19,
    act=0.07638,
    inflow_ratio=0.94428,
    idx=7025649,
    chg=0.0343,
    leader_name="中新赛克",
    leader_code="002912",
    leader_market=0,
):
    return {
        "3": 90,
        "4": code,
        "5": 105027,
        "6": dark,
        "7": regular,
        "8": main,
        "9": inflow,
        "10": outflow,
        "11": act,
        "12": inflow_ratio,
        "13": idx,
        "14": chg,
        "15": leader_name,
        "16": name,
        "19": leader_market,
        "20": leader_code,
        "21": 1,
    }


def test_parse_helpers_and_quadrant():
    assert dps.parse_yyyymmdd(20261229) == "2026-12-29"
    assert dps.parse_yyyymmdd("2026-12-28") == "2026-12-28"
    assert dps.parse_yyyymmdd("bad") is None
    assert dps.parse_hhmmss(93005) == "09:30:05"
    assert dps.parse_hhmmss(153442) == "15:34:42"
    assert dps.parse_hhmmss(999999) is None

    assert dps.classify_quadrant(10, 5) == "pp"
    assert dps.classify_quadrant(10, -5) == "pn"
    assert dps.classify_quadrant(-10, 5) == "np"
    assert dps.classify_quadrant(-10, -5) == "nn"
    assert dps.classify_quadrant(0, 5) == "zero"
    assert dps.classify_quadrant(None, 5) == "unknown"


def test_parse_darktrade_item_preserves_leading_zero_and_nulls():
    stock = dps.parse_darktrade_item(_sample_stock_raw(code="837", price=None, act=None), "stock", "2026-12-29")
    assert stock["code"] == "000837"
    assert stock["price"] is None
    assert stock["activity"] is None
    assert stock["darkNet"] == 353844329.0
    assert stock["regularNet"] == -175086260.0
    assert stock["mainNet"] == 178758069.0
    assert stock["changePct"] == pytest.approx(9.233, abs=1e-3)
    assert stock["quadrant"] == "pn"
    assert stock["sourceTime"] == "10:50:24"
    assert stock["inflowCount"] is None

    board = dps.parse_darktrade_item(_sample_board_raw(leader_code="2912"), "industry", "2026-12-29")
    assert board["code"] == "BK1207"
    assert board["price"] == pytest.approx(7025.649, abs=1e-3)
    assert board["activity"] == pytest.approx(7.638, abs=1e-3)
    assert board["inflowCount"] == 339
    assert board["outflowCount"] == 19
    assert board["inflowRatio"] == pytest.approx(94.428, abs=1e-3)
    assert board["leaderCode"] == "002912"
    assert board["quadrant"] == "pp"


def test_parse_darktrade_item_zero_is_not_none():
    item = dps.parse_darktrade_item(_sample_stock_raw(dark=0, regular=0, main=0, act=0.0), "stock", "2026-12-29")
    assert item["darkNet"] == 0.0
    assert item["regularNet"] == 0.0
    assert item["activity"] == 0.0
    assert item["quadrant"] == "zero"


def test_dedupe_prefers_newer_source_time():
    old_item = dps.parse_darktrade_item(_sample_stock_raw(dark=100, t=100000), "stock", "2026-12-29")
    new_item = dps.parse_darktrade_item(_sample_stock_raw(dark=200, t=105000), "stock", "2026-12-29")
    deduped = dps.dedupe_items([old_item, new_item])
    assert len(deduped) == 1
    assert deduped[0]["darkNet"] == 200.0


def test_compute_kpis_stock_vs_board():
    s1 = dps.parse_darktrade_item(_sample_stock_raw(code="000001", dark=2e8, regular=1e8, main=3e8, act=0.12), "stock", "2026-12-29")
    s2 = dps.parse_darktrade_item(_sample_stock_raw(code="000002", dark=-1e8, regular=2e8, main=1e8, act=0.04), "stock", "2026-12-29")
    skpi = dps.compute_kpis([s1, s2], "stock")
    assert skpi["darkSum"] == 1e8
    assert skpi["darkSumYi"] == 1.0
    assert skpi["regularSumYi"] == 3.0
    assert skpi["inflowCount"] == 1
    assert skpi["outflowCount"] == 1
    assert skpi["divergeCount"] == 1
    assert skpi["highActivityCount"] == 1

    b1 = dps.parse_darktrade_item(_sample_board_raw(code="BK001", name="概念A", dark=5e8, regular=2e8), "concept", "2026-12-29")
    b2 = dps.parse_darktrade_item(_sample_board_raw(code="BK002", name="概念B", dark=-3e8, regular=-1e8), "concept", "2026-12-29")
    bkpi = dps.compute_kpis([b1, b2], "concept")
    # 概念板块不做全市场加总
    assert bkpi["darkSum"] is None
    assert bkpi["topInflow"]["name"] == "概念A"
    assert bkpi["topOutflow"]["name"] == "概念B"


def test_compute_scatter_counts_full_and_samples_stock():
    items = [
        dps.parse_darktrade_item(
            _sample_stock_raw(code=f"{i:06d}", dark=(i + 1) * 1e6 * (1 if i % 2 == 0 else -1), regular=1e6),
            "stock",
            "2026-12-29",
        )
        for i in range(250)
    ]
    sc = dps.compute_scatter(items, "stock", scope="top200")
    assert sc["counts"]["pp"] == 125
    assert sc["counts"]["np"] == 125
    assert sc["totalPlottable"] == 250
    assert sc["plottedCount"] == 200
    assert sc["scope"] == "top200"

    sc_all = dps.compute_scatter(items, "stock", scope="all")
    assert sc_all["plottedCount"] == 250


def test_filter_and_sort_missing_last():
    a = dps.parse_darktrade_item(_sample_stock_raw(code="000001", name="甲", dark=1e8, regular=-2e7, act=0.115), "stock", "2026-12-29")
    b = dps.parse_darktrade_item(_sample_stock_raw(code="000002", name="乙", dark=-3e8, regular=1e8, act=0.08), "stock", "2026-12-29")
    c = dps.parse_darktrade_item(_sample_stock_raw(code="000003", name="丙", dark=None, regular=None, act=None), "stock", "2026-12-29")

    assert [x["code"] for x in dps.filter_and_sort_items([c, b, a], sort_by="darkNet", sort_order="desc")] == ["000001", "000002", "000003"]
    assert [x["code"] for x in dps.filter_and_sort_items([c, b, a], dir_filter="diverge")] == ["000001", "000002"]
    assert [x["code"] for x in dps.filter_and_sort_items([c, b, a], dir_filter="active")] == ["000001"]
    assert [x["code"] for x in dps.filter_and_sort_items([c, b, a], quad_filter="np")] == ["000002"]
    assert [x["code"] for x in dps.filter_and_sort_items([c, b, a], q="000002")] == ["000002"]


def test_csv_export_bom_units_and_formula_guard():
    board = dps.parse_darktrade_item(
        _sample_board_raw(name="=CMD()", dark=123456789.5, regular=-500000.0, main=122956789.5),
        "industry",
        "2026-12-29",
    )
    raw_bytes = dps.build_csv_bytes([board], "industry", "2026-12-29", "10:50:27")
    assert raw_bytes.startswith(b"\xef\xbb\xbf")
    text = raw_bytes.decode("utf-8-sig")
    assert "暗盘净额(元)" in text
    assert "123456789.50" in text
    assert "-500000.00" in text
    assert "'=CMD()" in text
    assert "eastmoney_darktrade" in text


def test_factual_summary_avoids_speculation():
    item = dps.parse_darktrade_item(_sample_stock_raw(dark=3e8, regular=-1e8, main=2e8, act=0.125), "stock", "2026-12-29")
    summary = dps.build_factual_summary(item, "stock")
    assert "明暗背离" in summary
    assert "不构成任何投资建议" in summary
    for forbidden in ("吸筹", "出货", "庄家"):
        assert forbidden not in summary


def test_is_snapshot_final():
    assert dps._is_snapshot_final("2026-12-28", "10:00:00", now=datetime(2026, 12, 29, 11, 0)) is False
    assert dps._is_snapshot_final("2026-12-28", "15:30:00", now=datetime(2026, 12, 29, 11, 0)) is True
    assert dps._is_snapshot_final("2026-12-29", "11:20:00", now=datetime(2026, 12, 29, 11, 25)) is False
    assert dps._is_snapshot_final("2026-12-29", "15:35:00", now=datetime(2026, 12, 29, 15, 40)) is True


@pytest.mark.asyncio
async def test_fetch_darktrade_tab_detects_weekend_date_mismatch():
    fake_payload = {
        "errid": 0,
        "errmsg": "success",
        "1": 20261225,
        "2": 1,
        "data": [_sample_stock_raw()],
    }
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json = MagicMock(return_value=fake_payload)
    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=mock_resp)

    with patch.object(dps, "_get_http_client", AsyncMock(return_value=mock_client)):
        result = await dps.fetch_darktrade_tab("stock", target_date="2026-12-27")

    assert result["tradeDate"] == "2026-12-25"
    assert result["dateMismatch"] is True
    assert len(result["items"]) == 1


def test_dark_pool_route_vip_and_export_contract():
    app = FastAPI()
    app.include_router(dark_pool_route.router, prefix="/api/v1/dark-pool")

    # 1. VIP 1 禁止访问
    async def _vip1():
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="VIP_RESTRICTED")

    app.dependency_overrides[get_effective_vip_level] = _vip1
    client = TestClient(app)
    r403 = client.get("/api/v1/dark-pool/dates")
    assert r403.status_code == 403

    # 2. VIP 2 正常访问 & 非管理员 force_refresh 降级为 False
    app.dependency_overrides[get_effective_vip_level] = lambda: 2
    app.dependency_overrides[resolve_force_refresh] = lambda: False

    fake_overview = {
        "tab": "stock",
        "tradeDate": "2026-12-29",
        "sourceTime": "10:50:24",
        "totalSaved": 1,
        "kpis": {},
        "bars": {"mode": "in", "items": []},
        "scatter": {"counts": {}, "points": []},
    }
    with patch.object(dark_pool_route.dark_pool_service, "get_overview", AsyncMock(return_value=fake_overview)) as mock_ov:
        r200 = client.get("/api/v1/dark-pool/overview?tab=stock&force_refresh=true")
        assert r200.status_code == 200
        assert r200.json()["success"] is True
        assert mock_ov.call_args.kwargs["force_refresh"] is False

    # 3. 导出 CSV 返回正确 Content-Type 与 BOM
    csv_bytes = "\ufeff标的类型,交易日\r\n个股,2026-12-29\r\n".encode("utf-8")
    with patch.object(
        dark_pool_route.dark_pool_service,
        "export_csv",
        AsyncMock(return_value=(csv_bytes, "暗盘资金_个股_2026-12-29.csv")),
    ):
        rexp = client.get("/api/v1/dark-pool/export?tab=stock")
        assert rexp.status_code == 200
        assert "text/csv" in rexp.headers["content-type"]
        assert rexp.content.startswith(b"\xef\xbb\xbf")
        assert "attachment" in rexp.headers["content-disposition"]

    # 4. 非法代码校验 422
    r422 = client.get("/api/v1/dark-pool/detail/invalid!code")
    assert r422.status_code == 422

    # 5. 分时接口正常返回契约
    fake_intraday = {
        "tab": "concept",
        "tradeDate": "2026-12-29",
        "code": "BK0800",
        "name": "人工智能",
        "sampleCount": 1,
        "symbols": [],
        "points": [],
        "collectorStatus": {"state": "normal", "effectiveIntervalMin": 1},
    }
    with patch.object(dark_pool_route.dark_pool_service, "get_intraday", AsyncMock(return_value=fake_intraday)):
        r_intra = client.get("/api/v1/dark-pool/intraday?tab=concept&code=BK0800")
        assert r_intra.status_code == 200
        assert r_intra.json()["data"]["code"] == "BK0800"


def test_collector_guard_cooldown_and_adaptive_backoff():
    guard = dps.CollectorGuard("boards", base_interval_min=1)
    t0 = datetime(2026, 12, 29, 10, 0, 0)
    assert guard.snapshot(t0)["state"] == "normal"

    # 单次 429 立即触发 5 分钟冷却 + 降频至 3 分钟
    guard.record_failure(dps.RateLimitError("429"), now=t0)
    st = guard.snapshot(t0)
    assert st["state"] == "cooldown"
    assert st["effectiveIntervalMin"] == 3
    assert st["cooldownUntil"] == "10:05:00"
    assert guard.is_cooling_down(datetime(2026, 12, 29, 10, 4, 0)) is True
    assert guard.is_cooling_down(datetime(2026, 12, 29, 10, 5, 1)) is False

    # 连续成功 5 次后自动恢复至 1 分钟采样
    for i in range(5):
        guard.record_success(0.3, now=datetime(2026, 12, 29, 10, 6 + i, 0))
    st_ok = guard.snapshot(datetime(2026, 12, 29, 10, 12, 0))
    assert st_ok["state"] == "normal"
    assert st_ok["effectiveIntervalMin"] == 1


def test_intraday_session_mapping_and_delta_no_lunch_cross():
    assert dps.resolve_session_and_sample_time("09:35:12") == ("09:35", 0)
    assert dps.resolve_session_and_sample_time("11:32:00") == ("11:30", 0)
    assert dps.resolve_session_and_sample_time("13:01:05") == ("13:01", 1)
    assert dps.resolve_session_and_sample_time("15:35:00") == ("15:00", 1)
    assert dps.resolve_session_and_sample_time("08:50:00") is None

    raw_pts = [
        {"time": "09:30", "session": 0, "darkNet": 1e8, "regularNet": 2e8, "mainNet": 3e8},
        {"time": "09:31", "session": 0, "darkNet": 1.5e8, "regularNet": 1.8e8, "mainNet": 3.3e8},
        {"time": "09:40", "session": 0, "darkNet": 2.5e8, "regularNet": 2.0e8, "mainNet": 4.5e8},
        {"time": "13:00", "session": 1, "darkNet": 3.0e8, "regularNet": 2.2e8, "mainNet": 5.2e8},
        {"time": "13:01", "session": 1, "darkNet": 3.2e8, "regularNet": 2.1e8, "mainNet": 5.3e8},
    ]
    pts = dps.build_intraday_points_with_deltas(raw_pts, expected_interval_min=1)
    # 上午首点无前值
    assert pts[0]["deltaDarkNet"] is None
    assert pts[0]["gapBefore"] is False
    # 连续点正常做差
    assert pts[1]["deltaDarkNet"] == 0.5e8
    assert pts[1]["gapBefore"] is False
    # 跳过 9 分钟 -> 标注 gapBefore=True 且不做区间差值
    assert pts[2]["gapBefore"] is True
    assert pts[2]["deltaDarkNet"] is None
    assert pts[2]["deltaRegularNet"] is None
    assert pts[2]["deltaMainNet"] is None
    # 午后首点绝不跨午休做差
    assert pts[3]["deltaDarkNet"] is None
    assert pts[3]["deltaRegularNet"] is None
    # 午后连续点正常做差
    assert pts[4]["deltaDarkNet"] == 0.2e8


# ── Codex 验收问题回归测试（DP-01 ~ DP-11） ─────────────────────────


def _make_fake_pool(cursor_mock, *, rollback_side_effect=None):
    conn = AsyncMock()
    conn.get_autocommit = MagicMock(return_value=True)
    conn.autocommit = AsyncMock()
    conn.commit = AsyncMock()
    conn.rollback = AsyncMock(side_effect=rollback_side_effect)
    conn.close = MagicMock()

    cur_cm = AsyncMock()
    cur_cm.__aenter__ = AsyncMock(return_value=cursor_mock)
    cur_cm.__aexit__ = AsyncMock(return_value=False)
    conn.cursor = MagicMock(return_value=cur_cm)

    acq_cm = AsyncMock()
    acq_cm.__aenter__ = AsyncMock(return_value=conn)
    acq_cm.__aexit__ = AsyncMock(return_value=False)

    fake_db = MagicMock()
    fake_db.pool.acquire = MagicMock(return_value=acq_cm)
    return fake_db, conn


@pytest.mark.asyncio
async def test_dp01_publish_and_intraday_rollback_on_cancel():
    import asyncio
    from stock_ai_system.dark_pool_repository import DarkPoolRepository

    repo = DarkPoolRepository()
    items = [
        dps.parse_darktrade_item(_sample_stock_raw(code=f"{i:06d}"), "stock", "2026-12-29")
        for i in range(501)
    ]

    # 1. publish_snapshot: 第二批被取消时必须 rollback 且不 commit
    call_count = 0

    async def _cancel_second_batch(_sql, _rows):
        nonlocal call_count
        call_count += 1
        if call_count == 2:
            raise asyncio.CancelledError()

    cur1 = AsyncMock()
    cur1.execute = AsyncMock()
    cur1.fetchone = AsyncMock(return_value=None)
    cur1.executemany = AsyncMock(side_effect=_cancel_second_batch)
    fake_db1, conn1 = _make_fake_pool(cur1)

    with patch("stock_ai_system.dark_pool_repository.get_async_db", return_value=fake_db1):
        with pytest.raises(asyncio.CancelledError):
            await repo.publish_snapshot(
                tab="stock",
                trade_date="2026-12-29",
                version=1,
                items=items,
                source_time="14:00:00",
                fetched_at=datetime(2026, 12, 29, 14, 0, 5),
                total_expected=501,
                is_final=False,
            )
    assert conn1.rollback.await_count == 1
    assert conn1.commit.await_count == 0
    assert conn1.autocommit.await_count == 2  # False + 恢复 True

    # 2. publish_snapshot: 回滚失败时绝不恢复 autocommit=True，必须丢弃连接
    call_count = 0
    cur2 = AsyncMock()
    cur2.execute = AsyncMock()
    cur2.fetchone = AsyncMock(return_value=None)
    cur2.executemany = AsyncMock(side_effect=_cancel_second_batch)
    fake_db2, conn2 = _make_fake_pool(cur2, rollback_side_effect=RuntimeError("conn lost"))

    with patch("stock_ai_system.dark_pool_repository.get_async_db", return_value=fake_db2):
        with pytest.raises(asyncio.CancelledError):
            await repo.publish_snapshot(
                tab="stock",
                trade_date="2026-12-29",
                version=1,
                items=items,
                source_time="14:00:00",
                fetched_at=datetime(2026, 12, 29, 14, 0, 5),
                total_expected=501,
                is_final=False,
            )
    assert conn2.rollback.await_count == 1
    conn2.close.assert_called_once()
    assert conn2.autocommit.await_count == 1  # 仅 autocommit(False)

    # 3. save_intraday_points: 第二批被取消时必须 rollback 且不 commit
    call_count = 0
    cur3 = AsyncMock()
    cur3.executemany = AsyncMock(side_effect=_cancel_second_batch)
    fake_db3, conn3 = _make_fake_pool(cur3)

    with patch("stock_ai_system.dark_pool_repository.get_async_db", return_value=fake_db3):
        with pytest.raises(asyncio.CancelledError):
            await repo.save_intraday_points(
                tab="stock",
                trade_date="2026-12-29",
                sample_time="14:00",
                source_time="14:00:00",
                session=1,
                items=items,
            )
    assert conn3.rollback.await_count == 1
    assert conn3.commit.await_count == 0


@pytest.mark.asyncio
async def test_dp02_get_never_scrapes_and_cooldown_blocks_explicit_date():
    from contextlib import asynccontextmanager

    fake_repo = AsyncMock()
    fake_repo.get_batch = AsyncMock(return_value=None)

    @asynccontextmanager
    async def _acquired(_scope):
        yield True

    fake_repo.collection_lock = _acquired
    svc = dps.DarkPoolService(repository=fake_repo)
    svc.sync_tab = AsyncMock()

    with pytest.raises(LookupError):
        await svc._load_tab_data("stock", trade_date="2026-12-29", force_refresh=False)
    svc.sync_tab.assert_not_called()

    # 恢复真实 sync_tab，验证冷却期间指定日期 force=True 也被拦截
    svc2 = dps.DarkPoolService(repository=fake_repo)
    svc2._guard_for("stock").record_failure(dps.RateLimitError("429"))
    with patch.object(dps, "fetch_darktrade_tab", AsyncMock()) as mock_fetch:
        res = await svc2.sync_tab("stock", target_date="2026-12-28", force=True)
    assert res["published"] is False
    assert res["reason"] == "cooldown"
    mock_fetch.assert_not_called()


@pytest.mark.asyncio
async def test_dp03_pagination_date_mismatch_coverage_and_cancel_siblings():
    import asyncio

    # 1. 后续页日期不一致必须拒绝
    p1 = {
        "errid": 0,
        "errmsg": "success",
        "1": 20261228,
        "2": 101,
        "data": [_sample_stock_raw(code=f"{i:06d}") for i in range(100)],
    }
    p2_bad = {
        "errid": 0,
        "errmsg": "success",
        "1": 20261225,
        "2": 101,
        "data": [_sample_stock_raw(code="999999")],
    }

    async def _get_mismatch(_url, params=None):
        resp = MagicMock()
        resp.status_code = 200
        resp.raise_for_status = MagicMock()
        resp.json = MagicMock(return_value=p1 if params["StartPage"] == 1 else p2_bad)
        return resp

    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=_get_mismatch)
    with patch.object(dps, "_get_http_client", AsyncMock(return_value=mock_client)):
        with patch.object(dps, "PAGE_DELAY_SECONDS", 0):
            with pytest.raises(RuntimeError, match="日期不一致"):
                await dps.fetch_darktrade_tab("stock", target_date="2026-12-28")

    # 2. 90/101 (89.11%) 覆盖率必须拒绝
    p_low = {
        "errid": 0,
        "errmsg": "success",
        "1": 20261228,
        "2": 101,
        "data": [_sample_stock_raw(code=f"{i:06d}") for i in range(90)],
    }
    mock_resp_low = MagicMock()
    mock_resp_low.status_code = 200
    mock_resp_low.raise_for_status = MagicMock()
    mock_resp_low.json = MagicMock(return_value=p_low)
    mock_client_low = AsyncMock()
    mock_client_low.get = AsyncMock(return_value=mock_resp_low)
    with patch.object(dps, "_get_http_client", AsyncMock(return_value=mock_client_low)):
        with pytest.raises(RuntimeError, match="覆盖不足"):
            await dps.fetch_darktrade_tab("stock", target_date="2026-12-28")

    # 3. 某一页触发 RateLimitError 时立即取消其他兄弟页
    sibling_cancelled = False

    async def _get_cancel(_url, params=None):
        nonlocal sibling_cancelled
        pg = params["StartPage"]
        if pg == 1:
            r = MagicMock()
            r.status_code = 200
            r.raise_for_status = MagicMock()
            r.json = MagicMock(return_value={"errid": 0, "errmsg": "success", "1": 20261228, "2": 300, "data": [_sample_stock_raw(code="000001")]})
            return r
        if pg == 2:
            await asyncio.sleep(0.02)
            r = MagicMock()
            r.status_code = 429
            r.raise_for_status = MagicMock()
            return r
        try:
            await asyncio.sleep(5)
        except asyncio.CancelledError:
            sibling_cancelled = True
            raise

    mock_client_cancel = AsyncMock()
    mock_client_cancel.get = AsyncMock(side_effect=_get_cancel)
    with patch.object(dps, "_get_http_client", AsyncMock(return_value=mock_client_cancel)):
        with patch.object(dps, "PAGE_DELAY_SECONDS", 0):
            with pytest.raises(dps.RateLimitError):
                await dps.fetch_darktrade_tab("stock", target_date="2026-12-28")
    assert sibling_cancelled is True


@pytest.mark.asyncio
async def test_dp04_strict_source_time_and_skip_intraday_when_unpublished():
    from contextlib import asynccontextmanager

    assert dps.resolve_session_and_sample_time("") is None
    assert dps.resolve_session_and_sample_time("12:07:51") is None
    assert dps.resolve_session_and_sample_time("11:36:00") is None
    assert dps.resolve_session_and_sample_time("11:35:00") == ("11:30", 0)

    fake_repo = AsyncMock()
    fake_repo.get_batch = AsyncMock(return_value=None)
    fake_repo.publish_snapshot = AsyncMock(return_value=False)
    fake_repo.save_intraday_points = AsyncMock(return_value=0)

    @asynccontextmanager
    async def _acquired(_scope):
        yield True

    fake_repo.collection_lock = _acquired
    svc = dps.DarkPoolService(repository=fake_repo)
    fetched = {
        "tab": "stock",
        "requestedDate": None,
        "tradeDate": "2026-12-29",
        "sourceTime": "14:10:00",
        "totalExpected": 1,
        "items": [dps.parse_darktrade_item(_sample_stock_raw(), "stock", "2026-12-29")],
        "isFinal": False,
        "dateMismatch": False,
    }
    with patch.object(dps, "fetch_darktrade_tab", AsyncMock(return_value=fetched)), \
         patch.object(dps, "shanghai_now", return_value=datetime(2026, 12, 29, 14, 10, 5)), \
         patch.object(dps, "is_trading_day", return_value=True):
        res = await svc.sync_tab("stock")
    assert res["published"] is False
    fake_repo.save_intraday_points.assert_not_awaited()


@pytest.mark.asyncio
async def test_dp05_intraday_uses_effective_interval_when_throttled():
    fake_repo = AsyncMock()
    batch = {
        "tab": "industry",
        "tradeDate": "2026-12-29",
        "activeVersion": 1,
        "sourceTime": "14:10:00",
        "fetchedAt": "2026-12-29 14:10:05",
        "totalExpected": 1,
        "totalSaved": 1,
        "isFinal": False,
        "sourceName": "eastmoney_darktrade",
    }
    item = dps.parse_darktrade_item(_sample_board_raw(code="BK1207", name="计算机"), "industry", "2026-12-29")
    fake_repo.get_batch = AsyncMock(return_value=batch)
    fake_repo.load_snapshot = AsyncMock(return_value=[item])
    fake_repo.count_intraday_samples = AsyncMock(return_value={"pointCount": 2, "firstTime": "14:00", "lastTime": "14:03"})
    fake_repo.get_intraday_series = AsyncMock(return_value=[
        {"time": "14:00", "session": 1, "darkNet": 1e8, "regularNet": 1e8, "mainNet": 2e8},
        {"time": "14:03", "session": 1, "darkNet": 1.3e8, "regularNet": 1.2e8, "mainNet": 2.5e8},
    ])
    svc = dps.DarkPoolService(repository=fake_repo)
    # 触发降频至 3 分钟
    svc._guard_for("industry").record_failure(dps.RateLimitError("429"), now=datetime(2026, 12, 29, 13, 0, 0))
    data = await svc.get_intraday(tab="industry", code="BK1207", trade_date="2026-12-29")
    assert data["expectedIntervalMin"] == 3
    assert data["points"][1]["gapBefore"] is False
    assert data["points"][1]["deltaDarkNet"] == pytest.approx(0.3e8)


@pytest.mark.asyncio
async def test_dp06_repo_rejects_older_source_time_even_if_final():
    from stock_ai_system.dark_pool_repository import DarkPoolRepository

    repo = DarkPoolRepository()
    cur = AsyncMock()
    cur.execute = AsyncMock()
    cur.fetchone = AsyncMock(return_value={"active_version": 1, "source_time": "14:30:00", "is_final": 0, "total_saved": 100})
    fake_db, conn = _make_fake_pool(cur)

    items = [dps.parse_darktrade_item(_sample_stock_raw(), "stock", "2026-12-28")]
    with patch("stock_ai_system.dark_pool_repository.get_async_db", return_value=fake_db):
        published = await repo.publish_snapshot(
            tab="stock",
            trade_date="2026-12-28",
            version=2,
            items=items,
            source_time="10:00:00",
            fetched_at=datetime(2026, 12, 29, 10, 0, 0),
            total_expected=1,
            is_final=True,
        )
    assert published is False
    assert conn.rollback.await_count == 1
    assert conn.commit.await_count == 0


@pytest.mark.asyncio
async def test_dp07_slow_success_resets_recovery_and_boards_round_counts_once():
    guard = dps.CollectorGuard("boards", base_interval_min=1)
    t0 = datetime(2026, 12, 29, 10, 0, 0)
    guard.record_failure(dps.RateLimitError("429"), now=t0)  # -> 3m
    guard.record_failure(dps.RateLimitError("429"), now=t0)  # -> 5m
    assert guard.effective_interval_min == 5

    for i in range(5):
        guard.record_success(6.0, now=datetime(2026, 12, 29, 10, 20 + i, 0))
    assert guard.effective_interval_min == 5
    assert guard.consecutive_successes == 0

    svc = dps.DarkPoolService(repository=AsyncMock())
    svc.sync_tab = AsyncMock(return_value={"published": True})
    res = await svc.sync_boards_intraday(force=True)
    assert res["skipped"] is False
    assert svc.sync_tab.await_count == 2
    assert all(call.kwargs.get("record_guard") is False for call in svc.sync_tab.await_args_list)
    assert svc._guards["boards"].consecutive_successes == 1


def test_dp08_csv_formula_guard_and_route_hides_internal_error():
    assert dps._csv_safe("-1+1") == "'-1+1"
    board = dps.parse_darktrade_item(
        _sample_board_raw(code="-BK001", name="-SUM(A1)", dark=-1234.5),
        "industry",
        "2026-12-29",
    )
    text = dps.build_csv_bytes([board], "industry", "2026-12-29", "14:00:00").decode("utf-8-sig")
    assert "'-BK001" in text
    assert "'-SUM(A1)" in text
    assert "-1234.50" in text

    app = FastAPI()
    app.include_router(dark_pool_route.router, prefix="/api/v1/dark-pool")
    app.dependency_overrides[get_effective_vip_level] = lambda: 2
    client = TestClient(app)
    with patch.object(dark_pool_route.dark_pool_service, "get_overview", AsyncMock(side_effect=ValueError("SECRET_MARKER_XYZ"))):
        r400 = client.get("/api/v1/dark-pool/overview?tab=stock")
    assert r400.status_code == 400
    assert "SECRET_MARKER_XYZ" not in r400.text


@pytest.mark.asyncio
async def test_dp10_get_detail_loads_local_tags_in_thread():
    import asyncio

    fake_repo = AsyncMock()
    batch = {
        "tab": "stock",
        "tradeDate": "2026-12-29",
        "activeVersion": 1,
        "sourceTime": "14:00:00",
        "fetchedAt": "2026-12-29 14:00:05",
        "totalExpected": 1,
        "totalSaved": 1,
        "isFinal": False,
        "sourceName": "eastmoney_darktrade",
    }
    item = dps.parse_darktrade_item(_sample_stock_raw(code="000837"), "stock", "2026-12-29")
    fake_repo.get_batch = AsyncMock(return_value=batch)
    fake_repo.load_snapshot = AsyncMock(return_value=[item])
    fake_repo.get_item_history = AsyncMock(return_value=[item])
    svc = dps.DarkPoolService(repository=fake_repo)

    with patch.object(asyncio, "to_thread", AsyncMock(return_value={"industry": "机械", "concepts": ["机器人"]})) as mock_tt:
        detail = await svc.get_detail(tab="stock", code="000837", trade_date="2026-12-29")
    mock_tt.assert_awaited_once_with(dps._load_local_tags_sync, "000837")
    assert detail["tags"]["industry"] == "机械"


@pytest.mark.asyncio
async def test_dp11_intraday_invalid_and_missing_code():
    fake_repo = AsyncMock()
    batch = {
        "tab": "stock",
        "tradeDate": "2026-12-29",
        "activeVersion": 1,
        "sourceTime": "14:00:00",
        "fetchedAt": "2026-12-29 14:00:05",
        "totalExpected": 1,
        "totalSaved": 1,
        "isFinal": False,
        "sourceName": "eastmoney_darktrade",
    }
    item = dps.parse_darktrade_item(_sample_stock_raw(code="000837"), "stock", "2026-12-29")
    fake_repo.get_batch = AsyncMock(return_value=batch)
    fake_repo.load_snapshot = AsyncMock(return_value=[item])
    fake_repo.count_intraday_samples = AsyncMock(return_value={"pointCount": 0, "firstTime": None, "lastTime": None})
    svc = dps.DarkPoolService(repository=fake_repo)

    # 非法显式代码 -> ValueError (路由返回 400)
    with pytest.raises(ValueError, match="INVALID_CODE"):
        await svc.get_intraday(tab="stock", code="ABCD", trade_date="2026-12-29")
    # 合法但不存在的显式代码 -> LookupError (路由返回 404)
    with pytest.raises(LookupError, match="NOT_FOUND"):
        await svc.get_intraday(tab="stock", code="999999", trade_date="2026-12-29")
    # 省略代码 -> 默认返回排名居首标的
    default_res = await svc.get_intraday(tab="stock", code=None, trade_date="2026-12-29")
    assert default_res["code"] == "000837"

    app = FastAPI()
    app.include_router(dark_pool_route.router, prefix="/api/v1/dark-pool")
    app.dependency_overrides[get_effective_vip_level] = lambda: 2
    client = TestClient(app)
    with patch.object(dark_pool_route.dark_pool_service, "get_intraday", svc.get_intraday):
        assert client.get("/api/v1/dark-pool/intraday?tab=stock&code=ABCD").status_code == 400
        assert client.get("/api/v1/dark-pool/intraday?tab=stock&code=999999").status_code == 404
        assert client.get("/api/v1/dark-pool/intraday?tab=stock").status_code == 200


@pytest.mark.asyncio
async def test_dp03_first_page_shares_semaphore_and_total_timeout():
    import asyncio

    active = 0
    peak = 0

    async def _slow_single_page(_url, params=None):
        nonlocal active, peak
        active += 1
        peak = max(peak, active)
        try:
            await asyncio.sleep(0.04)
            r = MagicMock()
            r.status_code = 200
            r.raise_for_status = MagicMock()
            r.json = MagicMock(
                return_value={
                    "errid": 0,
                    "errmsg": "success",
                    "1": 20261229,
                    "2": 1,
                    "data": [_sample_board_raw()],
                }
            )
            return r
        finally:
            active -= 1

    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=_slow_single_page)
    # 1. 6 个单页任务并发运行时，首屏共用信号量，峰值并发不得超过 FETCH_CONCURRENCY (4)
    with patch.object(dps, "_get_http_client", AsyncMock(return_value=mock_client)):
        dps._shared_fetch_sem = None
        dps._shared_fetch_sem_loop = None
        results = await asyncio.gather(
            *[
                dps.fetch_darktrade_tab(tab, target_date=d)
                for tab in ("industry", "concept")
                for d in ("2026-12-24", "2026-12-25", "2026-12-28")
            ]
        )
    assert len(results) == 6
    assert peak <= dps.FETCH_CONCURRENCY

    # 2. 首屏本身受 total_timeout 约束（10ms 预算下 40ms 首屏必须超时）
    with patch.object(dps, "_get_http_client", AsyncMock(return_value=mock_client)), \
         patch.object(dps, "COLLECTION_TIMEOUT_BOARDS", 0.01):
        dps._shared_fetch_sem = None
        dps._shared_fetch_sem_loop = None
        with pytest.raises((asyncio.TimeoutError, TimeoutError)):
            await dps.fetch_darktrade_tab("industry", target_date="2026-12-29")


@pytest.mark.asyncio
async def test_dp04_intraday_read_queries_apply_consistent_dirty_filter():
    from stock_ai_system import dark_pool_repository as dpr

    repo = dpr.DarkPoolRepository()
    executed_sqls = []

    cur = AsyncMock()

    async def _capture_exec(sql, _params):
        executed_sqls.append(sql)

    cur.execute = AsyncMock(side_effect=_capture_exec)
    cur.fetchall = AsyncMock(return_value=[])
    cur.fetchone = AsyncMock(return_value={"point_count": 0, "first_time": None, "last_time": None})
    fake_db, _conn = _make_fake_pool(cur)

    with patch("stock_ai_system.dark_pool_repository.get_async_db", return_value=fake_db):
        await repo.get_intraday_series(tab="industry", trade_date="2026-12-29", code="BK1207")
        await repo.count_intraday_samples("industry", "2026-12-29")
        await repo.get_intraday_sample_times("industry", "2026-12-29")

    assert len(executed_sqls) == 3
    for sql in executed_sqls:
        assert "sample_time <> '11:30'" in sql
        assert "source_time >= '11:30:00'" in sql
        assert "source_time <= '11:35:59'" in sql
        assert "source_time >= '13:00:00'" in sql


@pytest.mark.asyncio
async def test_dp07_sync_all_tabs_counts_boards_once_and_prioritizes_rate_limit():
    # 1. 全量采集按完整板块轮次计数：5 分钟档连续 3 轮健康成功仍保持 5 分钟（计数=3），第 5 轮才恢复 3 分钟
    svc = dps.DarkPoolService(repository=AsyncMock())
    boards_guard = svc._guards["boards"]
    t0 = datetime(2026, 12, 29, 10, 0, 0)
    boards_guard.record_failure(dps.RateLimitError("429"), now=t0)  # -> 3m
    boards_guard.record_failure(dps.RateLimitError("429"), now=t0)  # -> 5m
    boards_guard.cooldown_until = None
    assert boards_guard.effective_interval_min == 5

    async def _fake_sync_tab(tab, target_date=None, force=False, record_guard=True):
        if record_guard and tab != "stock":
            boards_guard.record_success(0.2)
        return {"tab": tab, "published": True}

    svc.sync_tab = AsyncMock(side_effect=_fake_sync_tab)
    for _ in range(3):
        await svc.sync_all_tabs(target_date=None, force=False)
    assert boards_guard.effective_interval_min == 5
    assert boards_guard.consecutive_successes == 3

    for _ in range(2):
        await svc.sync_all_tabs(target_date=None, force=False)
    assert boards_guard.effective_interval_min == 3
    assert boards_guard.consecutive_successes == 0

    # 2. 行业超时 + 概念 429：优先按 RateLimitError 归因并立即触发冷却
    svc2 = dps.DarkPoolService(repository=AsyncMock())

    async def _timeout_then_429(tab, target_date=None, force=False, record_guard=True):
        if tab == "industry":
            raise TimeoutError("industry timeout")
        if tab == "concept":
            raise dps.RateLimitError("429")
        return {"tab": tab, "published": True}

    svc2.sync_tab = AsyncMock(side_effect=_timeout_then_429)
    res = await svc2.sync_boards_intraday(force=True)
    assert res["status"]["state"] == "cooldown"
    assert res["status"]["lastError"] == "上游限流"
    assert res["status"]["cooldownUntil"] is not None

    svc3 = dps.DarkPoolService(repository=AsyncMock())
    svc3.sync_tab = AsyncMock(side_effect=_timeout_then_429)
    await svc3.sync_all_tabs(target_date=None, force=False)
    st3 = svc3._guards["boards"].snapshot()
    assert st3["state"] == "cooldown"
    assert st3["lastError"] == "上游限流"
    assert st3["cooldownUntil"] is not None


@pytest.mark.asyncio
@pytest.mark.parametrize("limit_status", [None, 429, 403])
async def test_dp07_overlapping_board_jobs_share_one_round(limit_status):
    svc = dps.DarkPoolService(repository=AsyncMock())
    first_board_started = asyncio.Event()
    second_round_joined = asyncio.Event()
    release_board = asyncio.Event()
    calls = Counter()
    round_waiters = 0
    now = dps.shanghai_now()
    sync_board_round = svc._sync_boards_round

    async def observe_board_round(**kwargs):
        nonlocal round_waiters
        round_waiters += 1
        if round_waiters == 2:
            second_round_joined.set()
        return await sync_board_round(**kwargs)

    async def collect_tab(tab, target_date, force, record_guard):
        calls[tab] += 1
        if tab == "industry":
            first_board_started.set()
            await release_board.wait()
            if limit_status is not None:
                raise dps.RateLimitError(str(limit_status))
        return {"tab": tab, "published": True}

    with patch.object(svc, "_sync_boards_round", side_effect=observe_board_round), \
         patch.object(svc, "_do_sync_tab", side_effect=collect_tab), \
         patch.object(dps, "shanghai_now", return_value=now):
        intraday = asyncio.create_task(svc.sync_boards_intraday())
        await asyncio.wait_for(first_board_started.wait(), timeout=2)
        full = asyncio.create_task(svc.sync_all_tabs())
        try:
            await asyncio.wait_for(second_round_joined.wait(), timeout=2)
        finally:
            release_board.set()
        intraday_result, full_result = await asyncio.gather(intraday, full)

    guard = svc._guards["boards"]
    assert intraday_result["results"]["industry"] == full_result["industry"]
    if limit_status is None:
        assert calls == {"industry": 1, "concept": 1, "stock": 1}
        assert guard.consecutive_successes == 1
        assert guard.consecutive_failures == 0
        assert guard.cooldown_until is None
    else:
        assert calls == {"industry": 1, "stock": 1}
        assert guard.consecutive_successes == 0
        assert guard.consecutive_failures == 1
        assert guard.cooldown_until == now + timedelta(minutes=5)
        assert intraday_result["status"]["lastError"] == "上游限流"


@pytest.mark.asyncio
@pytest.mark.parametrize("limit_status", [429, 403])
async def test_dp07_rate_limited_page_stops_before_fallback_errors(limit_status):
    seen = []

    def respond(request):
        status = limit_status if not seen else 500
        seen.append((request.url.params["datetype"], status))
        return httpx.Response(status)

    repository = MagicMock()
    repository.collection_lock.return_value.__aenter__ = AsyncMock(return_value=True)
    repository.publish_snapshot = AsyncMock()
    svc = dps.DarkPoolService(repository=repository)
    now = dps.shanghai_now()

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        with patch.object(dps, "_get_http_client", AsyncMock(return_value=client)), \
             patch.object(dps, "shanghai_now", return_value=now):
            result = await svc.sync_boards_intraday()
            blocked = await svc.sync_boards_intraday(force=True)

    assert seen == [("2", limit_status)]
    assert result["results"]["industry"]["error"] == "RateLimitError"
    assert result["status"]["state"] == "cooldown"
    assert result["status"]["lastError"] == "上游限流"
    assert svc._guards["boards"].cooldown_until == now + timedelta(minutes=5)
    assert blocked["reason"] == "cooldown"
    repository.publish_snapshot.assert_not_awaited()


@pytest.mark.asyncio
async def test_dp07_parallel_pages_prioritize_rate_limit_over_other_failures():
    async def fetch_page(client, tab, page, yyyymmdd):
        if page == 1:
            return {"1": 20261229, "2": 201, "data": [_sample_stock_raw()]}
        if page == 2:
            raise RuntimeError("upstream 500")
        raise dps.RateLimitError("429")

    with patch.object(dps, "_get_http_client", AsyncMock()), \
         patch.object(dps, "_fetch_page", side_effect=fetch_page), \
         patch.object(dps, "PAGE_DELAY_SECONDS", 0):
        with pytest.raises(dps.RateLimitError, match="429"):
            await dps.fetch_darktrade_tab("stock", "2026-12-29")
