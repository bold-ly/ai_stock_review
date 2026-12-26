"""针对三项缺陷修复及 WinError 10048 限速的回归测试（全 Mock，无真实外网/写库/LLM）。"""
import sys
from contextlib import ExitStack
from datetime import date, datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
API_DIR = ROOT / "stock_api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))
if str(API_DIR / "stock_ai_system") not in sys.path:
    sys.path.insert(0, str(API_DIR / "stock_ai_system"))

from core.security import create_access_token
from main import app


def _make_users():
    return {
        "u_vip0": {"id": 950, "username": "u_vip0", "vip_level": 0, "is_active": True, "role": "user", "is_admin": False, "session_id": "sv0"},
        "u_vip1": {"id": 951, "username": "u_vip1", "vip_level": 1, "is_active": True, "role": "user", "is_admin": False, "session_id": "sv1"},
        "u_admin": {"id": 959, "username": "u_admin", "vip_level": 0, "is_active": True, "role": "admin", "is_admin": True, "session_id": "sa9"},
    }


def test_core_leader_force_refresh_permissions_and_auth():
    users = _make_users()
    tokens = {
        k: create_access_token({"sub": k, "user_id": u["id"], "session_id": u["session_id"]})
        for k, u in users.items()
    }

    async def _get_user(username):
        return users.get(username)

    client = TestClient(app)
    mock_analysis = AsyncMock(return_value={"leaders": [], "review": "", "total_limit_up": 0, "update_time": ""})
    mock_history = AsyncMock(return_value=[])

    with ExitStack() as stack:
        stack.enter_context(patch("api.dependencies.auth_service.get_current_user", side_effect=_get_user))
        stack.enter_context(patch("api.dependencies.matches_active_session", return_value=True))
        stack.enter_context(patch("services.vip_service.VipService.is_trading_day_cached", AsyncMock(return_value=True)))
        stack.enter_context(patch("core.limiter.limiter.enabled", False))
        stack.enter_context(patch("api.routes.core_leader.core_leader_service.get_analysis", mock_analysis))
        stack.enter_context(patch("api.routes.core_leader.core_leader_service.get_history_analysis", mock_history))

        # 鉴权门槛保持不变
        assert client.get("/api/v1/core-leader/analysis").status_code == 401
        assert client.get("/api/v1/core-leader/history").status_code == 401
        assert client.get(
            "/api/v1/core-leader/history",
            headers={"Authorization": f"Bearer {tokens['u_vip0']}"},
        ).status_code == 403

        # /analysis: 普通用户传 true -> 降级为 False
        r = client.get(
            "/api/v1/core-leader/analysis?force_refresh=true",
            headers={"Authorization": f"Bearer {tokens['u_vip0']}"},
        )
        assert r.status_code == 200
        assert mock_analysis.await_args.kwargs["force_refresh"] is False

        # /analysis: 管理员传 true -> 保留 True
        r = client.get(
            "/api/v1/core-leader/analysis?force_refresh=true",
            headers={"Authorization": f"Bearer {tokens['u_admin']}"},
        )
        assert r.status_code == 200
        assert mock_analysis.await_args.kwargs["force_refresh"] is True

        # /analysis: 管理员默认读取 -> False
        r = client.get(
            "/api/v1/core-leader/analysis",
            headers={"Authorization": f"Bearer {tokens['u_admin']}"},
        )
        assert r.status_code == 200
        assert mock_analysis.await_args.kwargs["force_refresh"] is False

        # /history: VIP1 传 true -> 降级为 False
        r = client.get(
            "/api/v1/core-leader/history?end_date=2026-12-23&days=5&force_refresh=true",
            headers={"Authorization": f"Bearer {tokens['u_vip1']}"},
        )
        assert r.status_code == 200
        assert mock_history.await_args.kwargs["force_refresh"] is False

        # /history: 管理员传 true -> 保留 True
        r = client.get(
            "/api/v1/core-leader/history?end_date=2026-12-23&days=5&force_refresh=true",
            headers={"Authorization": f"Bearer {tokens['u_admin']}"},
        )
        assert r.status_code == 200
        assert mock_history.await_args.kwargs["force_refresh"] is True

        # /history: 管理员默认读取 -> False
        r = client.get(
            "/api/v1/core-leader/history?end_date=2026-12-23&days=5",
            headers={"Authorization": f"Bearer {tokens['u_admin']}"},
        )
        assert r.status_code == 200
        assert mock_history.await_args.kwargs["force_refresh"] is False


def test_hot_sectors_realtime_from_db_is_strictly_read_only():
    today_str = datetime.now().strftime("%Y-%m-%d")
    users = _make_users()
    token = create_access_token({"sub": "u_vip1", "user_id": 951, "session_id": "sv1"})

    async def _get_user(username):
        return users.get(username)

    client = TestClient(app)
    headers = {"Authorization": f"Bearer {token}"}

    # 1. 今日 DB 命中 + from_db=true -> 不回源
    mock_hist_hit = AsyncMock(return_value={
        "items": [{"sectorCode": "BK0001", "sectorName": "AI算力"}],
        "total": 1,
        "tradeDate": today_str,
        "cachedAt": f"{today_str} 10:00:00",
    })
    mock_rt = AsyncMock(return_value={"items": [{"sectorCode": "BK9999"}], "total": 1, "tradeDate": today_str})
    with ExitStack() as stack:
        stack.enter_context(patch("api.dependencies.auth_service.get_current_user", side_effect=_get_user))
        stack.enter_context(patch("api.dependencies.matches_active_session", return_value=True))
        stack.enter_context(patch("services.vip_service.VipService.is_trading_day_cached", AsyncMock(return_value=True)))
        stack.enter_context(patch("api.routes.hot_sectors.hot_sectors_service.get_concept_board_history", mock_hist_hit))
        stack.enter_context(patch("api.routes.hot_sectors.hot_sectors_service.get_concept_board_realtime", mock_rt))

        r = client.get(f"/api/v1/hot-sectors/realtime?trade_date={today_str}&from_db=true", headers=headers)
        assert r.status_code == 200
        body = r.json()["data"]
        assert body["fromCache"] is True
        assert body["total"] == 1
        assert len(body["items"]) == 1
        mock_rt.assert_not_awaited()

    # 2. 今日 DB 未命中 + from_db=true -> 返回空结果契约，绝不回源写库
    mock_hist_miss = AsyncMock(return_value={
        "items": [],
        "total": 0,
        "tradeDate": today_str,
        "cachedAt": "",
    })
    mock_rt2 = AsyncMock()
    with ExitStack() as stack:
        stack.enter_context(patch("api.dependencies.auth_service.get_current_user", side_effect=_get_user))
        stack.enter_context(patch("api.dependencies.matches_active_session", return_value=True))
        stack.enter_context(patch("services.vip_service.VipService.is_trading_day_cached", AsyncMock(return_value=True)))
        stack.enter_context(patch("api.routes.hot_sectors.hot_sectors_service.get_concept_board_history", mock_hist_miss))
        stack.enter_context(patch("api.routes.hot_sectors.hot_sectors_service.get_concept_board_realtime", mock_rt2))

        r = client.get(f"/api/v1/hot-sectors/realtime?trade_date={today_str}&from_db=true", headers=headers)
        assert r.status_code == 200
        body = r.json()["data"]
        assert body["items"] == []
        assert body["total"] == 0
        assert body["tradeDate"] == today_str
        assert body["fromCache"] is True
        mock_rt2.assert_not_awaited()

    # 3. 交易日今日 DB 未命中 + from_db=false -> 保留现有回源分支
    mock_rt3 = AsyncMock(return_value={
        "items": [{"sectorCode": "BK0002", "sectorName": "机器人"}],
        "total": 1,
        "tradeDate": today_str,
        "cachedAt": f"{today_str} 10:05:00",
    })
    with ExitStack() as stack:
        stack.enter_context(patch("api.dependencies.auth_service.get_current_user", side_effect=_get_user))
        stack.enter_context(patch("api.dependencies.matches_active_session", return_value=True))
        stack.enter_context(patch("services.vip_service.VipService.is_trading_day_cached", AsyncMock(return_value=True)))
        stack.enter_context(patch("stock_ai_system.trading_utils.is_a_share_session", return_value=True))
        stack.enter_context(patch("api.routes.hot_sectors.hot_sectors_service.get_concept_board_history", mock_hist_miss))
        stack.enter_context(patch("api.routes.hot_sectors.hot_sectors_service.get_concept_board_realtime", mock_rt3))

        r = client.get(f"/api/v1/hot-sectors/realtime?trade_date={today_str}&from_db=false", headers=headers)
        assert r.status_code == 200
        body = r.json()["data"]
        assert body["fromCache"] is False
        assert body["isFallback"] is False
        assert body["total"] == 1
        mock_rt3.assert_awaited_once_with(page=1, page_size=1000, save_to_db=True)

    # 4. 非交易日今日 DB 未命中 + from_db=false -> 回退最近交易日 DB，绝不触发实时全量抓 576 板块
    prev_day = "2026-12-25"
    mock_latest = AsyncMock(return_value={
        "items": [{"sectorCode": "BK0003", "sectorName": "芯片"}],
        "total": 1,
        "tradeDate": prev_day,
        "cachedAt": f"{prev_day} 15:00:00",
    })
    mock_rt4 = AsyncMock()
    with ExitStack() as stack:
        stack.enter_context(patch("api.dependencies.auth_service.get_current_user", side_effect=_get_user))
        stack.enter_context(patch("api.dependencies.matches_active_session", return_value=True))
        stack.enter_context(patch("services.vip_service.VipService.is_trading_day_cached", AsyncMock(return_value=False)))
        stack.enter_context(patch("stock_ai_system.trading_utils.is_a_share_session", return_value=False))
        stack.enter_context(patch("api.routes.hot_sectors.hot_sectors_service.get_concept_board_history", mock_hist_miss))
        stack.enter_context(patch("api.routes.hot_sectors.hot_sectors_service.get_latest_concept_board_history", mock_latest))
        stack.enter_context(patch("api.routes.hot_sectors.hot_sectors_service.get_concept_board_realtime", mock_rt4))

        r = client.get(f"/api/v1/hot-sectors/realtime?trade_date={today_str}&from_db=false", headers=headers)
        assert r.status_code == 200
        body = r.json()["data"]
        assert body["fromCache"] is True
        assert body["isFallback"] is True
        assert body["tradeDate"] == prev_day
        assert body["requestedDate"] == today_str
        assert body["total"] == 1
        mock_latest.assert_awaited_once_with(before_date=today_str, window="今日", limit=1000)
        mock_rt4.assert_not_awaited()


@pytest.mark.asyncio
async def test_news_cycle_scheduler_job_persists_once_and_keeps_last_valid_on_failure(caplog):
    import logging
    from core.scheduler import _job_news_cycle_classify
    from services.news_cycle_service import NewsCycleService

    target_dt = date(2026, 12, 23)
    prev_dt = date(2026, 12, 22)
    fake_now = datetime(2026, 12, 23, 10, 30, 0)
    svc = NewsCycleService()
    prev_valid = {"trade_date": "2026-12-23", "topics": [{"id": "old", "title": "旧题材"}], "summary": {}}
    svc._daily_cache["2026-12-23"] = {"data": prev_valid, "expire_at": 9999999999.0}

    mock_save = AsyncMock(return_value=True)
    mock_db = MagicMock()
    mock_db.save_news_cycle_data = mock_save
    mock_db.get_news_cycle_data = AsyncMock(return_value={})

    class _FakeCursor:
        def __init__(self, *, missing_today=False):
            self.step = 0
            self.missing_today = missing_today

        async def execute(self, sql, params=None):
            self.step += 1

        async def fetchall(self):
            if self.missing_today:
                if self.step == 1:
                    return []
                if self.step == 3:
                    return [{"news_id": "n_prev", "date": prev_dt, "time": "10:00:00", "title": "旧闻算力", "content": "算力", "heat": 100, "fires": 1, "source": "cls", "stock_list": "[]"}]
                if self.step == 4:
                    return [{"code": "000001", "name": "算力股", "board_count": 2, "reason": "算力", "industry": "算力"}]
                if self.step == 5:
                    return [{"sector_code": "BK1", "sector_name": "算力", "change_pct": 5.0, "limit_up_count": 2, "leader_stock": "算力股", "leader_code": "000001", "leader_change": 10.0}]
                return [{"sector_name": "算力", "trade_date": prev_dt}]
            if self.step == 1:
                return [{"news_id": "n1", "date": target_dt, "time": "10:00:00", "title": "算力爆发", "content": "算力", "heat": 100, "fires": 1, "source": "cls", "stock_list": "[]"}]
            if self.step == 2:
                return [{"code": "000001", "name": "算力股", "board_count": 2, "reason": "算力", "industry": "算力"}]
            if self.step == 3:
                return [{"sector_code": "BK1", "sector_name": "算力", "change_pct": 5.0, "limit_up_count": 2, "leader_stock": "算力股", "leader_code": "000001", "leader_change": 10.0}]
            return [{"sector_name": "算力", "trade_date": target_dt}]

        async def fetchone(self):
            if self.missing_today and self.step == 2:
                return {"date": prev_dt}
            return None

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    class _FakeConn:
        def __init__(self, *, missing_today=False):
            self.missing_today = missing_today

        def cursor(self, *args, **kwargs):
            return _FakeCursor(missing_today=self.missing_today)

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

    mock_db.pool = MagicMock()
    mock_db.pool.acquire = MagicMock(side_effect=lambda: _FakeConn(missing_today=False))
    svc._concepts_loaded = True
    svc._valid_concepts = ["算力"]
    svc._stock_to_concepts = {"000001": ["算力"]}
    svc._concept_to_stocks = {"算力": ["000001"]}

    # 1. 成功路径：执行协程本身，验证目标交易日传递、仅持久化 1 次且日志记录「分类完成」
    caplog.clear()
    with caplog.at_level(logging.INFO):
        with (
            patch("stock_ai_system.trading_utils.shanghai_now", return_value=fake_now),
            patch("core.scheduler.is_a_share_session", return_value=True),
            patch("core.scheduler._is_extended_hours", return_value=True),
            patch("services.news_cycle_service.news_cycle_service", svc),
            patch("services.news_cycle_service.get_async_db", return_value=mock_db),
        ):
            await _job_news_cycle_classify()

    assert mock_save.await_count == 1
    assert mock_save.await_args.args[0] == target_dt
    assert svc._daily_cache["2026-12-23"]["data"]["topics"][0]["title"] == "算力"
    assert "分类完成" in caplog.text

    # 2. 落库失败分支：不得覆盖上次有效缓存，且调度日志不得误报「分类完成」
    valid_snapshot = svc._daily_cache["2026-12-23"]["data"]
    mock_save_fail = AsyncMock(return_value=False)
    mock_db.save_news_cycle_data = mock_save_fail
    caplog.clear()
    with caplog.at_level(logging.INFO):
        with (
            patch("stock_ai_system.trading_utils.shanghai_now", return_value=fake_now),
            patch("core.scheduler.is_a_share_session", return_value=True),
            patch("core.scheduler._is_extended_hours", return_value=True),
            patch("services.news_cycle_service.news_cycle_service", svc),
            patch("services.news_cycle_service.get_async_db", return_value=mock_db),
        ):
            await _job_news_cycle_classify()
    assert mock_save_fail.await_count == 1
    assert svc._daily_cache["2026-12-23"]["data"] is valid_snapshot
    assert "分类完成" not in caplog.text
    assert "入库失败" in caplog.text

    # 3. 跨日回退分支：2026-12-23 无新闻、仅 2026-12-22 有数据时，跳过写库且不覆盖 23 日有效缓存
    mock_save_mismatch = AsyncMock(return_value=True)
    mock_db.save_news_cycle_data = mock_save_mismatch
    mock_db.pool.acquire = MagicMock(side_effect=lambda: _FakeConn(missing_today=True))
    caplog.clear()
    with caplog.at_level(logging.INFO):
        with (
            patch("stock_ai_system.trading_utils.shanghai_now", return_value=fake_now),
            patch("core.scheduler.is_a_share_session", return_value=True),
            patch("core.scheduler._is_extended_hours", return_value=True),
            patch("services.news_cycle_service.news_cycle_service", svc),
            patch("services.news_cycle_service.get_async_db", return_value=mock_db),
        ):
            await _job_news_cycle_classify()
    assert mock_save_mismatch.await_count == 0
    assert svc._daily_cache["2026-12-23"]["data"] is valid_snapshot
    assert "分类完成" not in caplog.text
    assert "跳过入库" in caplog.text

    # 4. 服务异常分支：定时任务吞掉并记录错误，保留上次有效缓存
    caplog.clear()
    with caplog.at_level(logging.INFO):
        with (
            patch("stock_ai_system.trading_utils.shanghai_now", return_value=fake_now),
            patch("core.scheduler.is_a_share_session", return_value=True),
            patch("core.scheduler._is_extended_hours", return_value=True),
            patch("services.news_cycle_service.news_cycle_service.refresh_daily_cycle", AsyncMock(side_effect=RuntimeError("boom"))),
        ):
            await _job_news_cycle_classify()
    assert svc._daily_cache["2026-12-23"]["data"] is valid_snapshot
    assert "分类完成" not in caplog.text
    assert "失败" in caplog.text

    # 5. 非交易日跳过
    mock_refresh = AsyncMock()
    with (
        patch("stock_ai_system.trading_utils.shanghai_now", return_value=fake_now),
        patch("core.scheduler.is_a_share_session", return_value=False),
        patch("core.scheduler._is_extended_hours", return_value=True),
        patch("services.news_cycle_service.news_cycle_service.refresh_daily_cycle", mock_refresh),
    ):
        await _job_news_cycle_classify()
    mock_refresh.assert_not_awaited()


@pytest.mark.asyncio
async def test_kline_sync_pacing_and_10048_backoff():
    from services import stock_kline_sync_service as sync_mod
    from services.sh_index_service import ShIndexService

    assert sync_mod.SYNC_CONCURRENCY == 2
    assert sync_mod.SYNC_STOCK_INTERVAL_SECONDS == 0.25

    svc = ShIndexService()
    sleep_mock = AsyncMock()
    call_mock = AsyncMock(side_effect=[RuntimeError("[WinError 10048] port exhausted"), None, None])
    with (
        patch.object(svc, "_call_ak", call_mock),
        patch("services.sh_index_service.asyncio.sleep", sleep_mock),
    ):
        rows = await svc._fetch_stock_kline_external("000001", "2026-12-17", "2026-12-23")

    assert rows == []
    sleep_mock.assert_awaited_once_with(0.5)
    # 三源共享同一请求预算：后续数据源收到的 timeout 应严格递减且 <= 12.0s
    timeouts = [c.kwargs["timeout"] for c in call_mock.await_args_list]
    assert len(timeouts) == 3
    assert timeouts[0] <= 12.0
    assert timeouts[2] <= timeouts[1] <= timeouts[0]


@pytest.mark.asyncio
async def test_kline_timeout_bounds_live_threads_and_stops_fallback():
    import asyncio
    import threading
    import time
    from services import sh_index_service as sh_mod
    from services import stock_kline_sync_service as sync_mod

    release_evt = threading.Event()
    state_lock = threading.Lock()
    active_threads = 0
    peak_threads = 0
    tx_calls = 0
    em_calls = 0
    sina_calls = 0

    def _blocking_tx(**kwargs):
        nonlocal active_threads, peak_threads, tx_calls
        with state_lock:
            tx_calls += 1
            active_threads += 1
            if active_threads > peak_threads:
                peak_threads = active_threads
        try:
            release_evt.wait(timeout=5.0)
            return None
        finally:
            with state_lock:
                active_threads -= 1

    def _unexpected_em(**kwargs):
        nonlocal em_calls
        em_calls += 1
        return None

    def _unexpected_sina(**kwargs):
        nonlocal sina_calls
        sina_calls += 1
        return None

    sync_svc = sync_mod.StockKlineSyncService()
    sh_svc = sh_mod.ShIndexService()
    slot_sem = sh_mod._get_kline_slot_sem()
    orig_fetch = sh_svc._fetch_stock_kline_external

    async def _short_budget_fetch(symbol, start_date, end_date):
        return await orig_fetch(symbol, start_date, end_date, budget_seconds=0.35)

    try:
        with (
            patch.object(sync_svc, "_load_all_stock_codes", return_value=["000001", "000002", "000003"]),
            patch.object(sync_mod, "SYNC_STOCK_INTERVAL_SECONDS", 0.0),
            patch.object(sync_mod, "sh_index_service", sh_svc),
            patch.object(sh_svc, "_fetch_stock_kline_external", side_effect=_short_budget_fetch),
            patch.object(sh_mod.ak, "stock_zh_a_hist_tx", side_effect=_blocking_tx),
            patch.object(sh_mod.ak, "stock_zh_a_hist", side_effect=_unexpected_em),
            patch.object(sh_mod.ak, "stock_zh_a_daily", side_effect=_unexpected_sina),
            patch.object(sync_mod, "get_async_db", return_value=None),
        ):
            stats = await sync_svc.sync_all_stocks(end_date="2026-12-23")

        assert stats["total"] == 3
        assert stats["empty"] == 3
        assert stats["failed"] == 0
        # 严格限制真实在途底层线程 <= 2，超时后绝不切源放大到 6 线程
        assert peak_threads <= 2
        assert tx_calls == 2
        assert em_calls == 0
        assert sina_calls == 0
        # 底层线程尚未结束前，并发名额不得提前释放
        assert slot_sem._value == 0
    finally:
        release_evt.set()
        deadline = time.monotonic() + 5.0
        while time.monotonic() < deadline:
            with state_lock:
                if active_threads == 0:
                    break
            await asyncio.sleep(0.02)
        # 给事件循环回调留出释放信号量的 tick
        await asyncio.sleep(0.05)

    assert active_threads == 0
    assert slot_sem._value == sh_mod._KLINE_MAX_WORKERS


@pytest.mark.asyncio
async def test_kline_budget_exhausted_stops_source_switch():
    import asyncio
    import time
    from services.sh_index_service import ShIndexService

    svc = ShIndexService()

    async def _slow_fail(*args, **kwargs):
        await asyncio.sleep(0.25)
        raise RuntimeError("tx failed")

    call_mock = AsyncMock(side_effect=_slow_fail)
    start = time.monotonic()
    with patch.object(svc, "_call_ak", call_mock):
        rows = await svc._fetch_stock_kline_external(
            "000001", "2026-12-17", "2026-12-23", budget_seconds=0.35
        )
    elapsed = time.monotonic() - start
    assert rows == []
    # 预算耗尽后停止切换 EM/Sina
    assert call_mock.await_count == 1
    assert elapsed < 1.0


@pytest.mark.asyncio
async def test_kline_slot_wait_and_execution_share_single_deadline():
    """复现验收场景：总预算 0.35s，先等名额约 0.24s，执行耗时更久时必须在总预算附近返回，不得叠加两次 timeout。"""
    import asyncio
    import threading
    import time
    from services import sh_index_service as sh_mod

    release_slow = threading.Event()
    sdk_started = threading.Event()
    slot_sem = sh_mod._get_kline_slot_sem()
    sh_svc = sh_mod.ShIndexService()

    # 预先占满 2 个名额
    await slot_sem.acquire()
    await slot_sem.acquire()

    async def _release_one_after_wait():
        await asyncio.sleep(0.24)
        slot_sem.release()

    def _slow_sdk(**kwargs):
        sdk_started.set()
        release_slow.wait(timeout=3.0)
        return None

    releaser = asyncio.create_task(_release_one_after_wait())
    em_mock = MagicMock(return_value=None)
    sina_mock = MagicMock(return_value=None)
    try:
        start = time.monotonic()
        with (
            patch.object(sh_mod.ak, "stock_zh_a_hist_tx", side_effect=_slow_sdk),
            patch.object(sh_mod.ak, "stock_zh_a_hist", em_mock),
            patch.object(sh_mod.ak, "stock_zh_a_daily", sina_mock),
        ):
            rows = await sh_svc._fetch_stock_kline_external(
                "000001", "2026-12-17", "2026-12-23", budget_seconds=0.35
            )
        elapsed = time.monotonic() - start
        await releaser

        assert rows == []
        assert sdk_started.is_set()
        # 若两段分别用完整 0.35s，耗时约为 0.24 + 0.35 = 0.59s；共享 deadline 应在 ~0.35s 返回
        assert elapsed < 0.48, f"端到端耗时超出单次预算: {elapsed:.3f}s"
        assert em_mock.call_count == 0
        assert sina_mock.call_count == 0
    finally:
        release_slow.set()
        # 等待慢线程真正退出并释放回调
        await asyncio.sleep(0.08)
        # 归还测试中预先占用的另一个名额
        slot_sem.release()

    assert slot_sem._value == sh_mod._KLINE_MAX_WORKERS
