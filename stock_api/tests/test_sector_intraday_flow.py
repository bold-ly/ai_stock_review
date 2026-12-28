"""
单元测试：概念板块资金分时流向接口 (capital/sector-intraday-flow)
验证内存 TTL 缓存、Last-Known-Good 降级兜底与交易时间过滤
"""
import sys
import os
import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, patch, MagicMock
import pytest

# 将 stock_api 目录加入 sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from api.routes.capital import sector_intraday_flow, _sector_flow_cache
from api.routes import hot_sectors as hot_sectors_route
from services.hot_sectors_service import HotSectorsService
from stock_ai_system.db_manager_async import AsyncDatabaseManager


@pytest.mark.asyncio
async def test_sector_intraday_flow_normal_and_cache_hit():
    """测试正常查询与缓存命中"""
    _sector_flow_cache.clear()
    test_date = "2026-11-10"
    mock_snapshots = [
        {
            "time": "09:35",
            "data": [
                {"sectorName": "半导体", "sectorCode": "BK001", "mainNetFlow": 5.2, "changePct": 1.5, "leaderStock": "中芯"},
                {"sectorName": "软件开发", "sectorCode": "BK002", "mainNetFlow": -2.1, "changePct": -0.8, "leaderStock": "金山"}
            ]
        },
        {
            "time": "09:40",
            "data": [
                {"sectorName": "半导体", "sectorCode": "BK001", "mainNetFlow": 7.8, "changePct": 2.1, "leaderStock": "中芯"},
                {"sectorName": "软件开发", "sectorCode": "BK002", "mainNetFlow": -1.5, "changePct": -0.4, "leaderStock": "金山"}
            ]
        }
    ]

    mock_db = MagicMock()
    mock_db.get_sector_fund_flow_timeseries = AsyncMock(return_value=mock_snapshots)

    with patch("stock_ai_system.db_manager_async.get_async_db", return_value=mock_db):
        # 1. 第一次调用：查询 DB 并构建缓存
        res1 = await sector_intraday_flow(date=test_date, effective_vip=2)
        assert res1.success is True
        assert res1.message == "获取概念板块资金分时流向成功"
        assert res1.data["times"] == ["09:35", "09:40"]
        assert len(res1.data["series"]) == 2
        assert mock_db.get_sector_fund_flow_timeseries.call_count == 1

        # 2. 第二次调用（在 30s TTL 缓存有效期内）：命中缓存，不应再次查询 DB
        res2 = await sector_intraday_flow(date=test_date, effective_vip=2)
        assert res2.success is True
        assert res2.message == "获取概念板块资金分时流向成功(缓存)"
        assert res2.data["times"] == ["09:35", "09:40"]
        assert mock_db.get_sector_fund_flow_timeseries.call_count == 1


@pytest.mark.asyncio
async def test_sector_intraday_flow_fallback_on_empty_db():
    """测试 DB 瞬时返回空时无缝回退到 Last-Known-Good 缓存快照"""
    _sector_flow_cache.clear()
    test_date = "2026-11-10"
    mock_snapshots = [
        {
            "time": "09:35",
            "data": [
                {"sectorName": "算力", "sectorCode": "BK003", "mainNetFlow": 10.5, "changePct": 3.0, "leaderStock": "浪潮"}
            ]
        }
    ]

    mock_db = MagicMock()
    mock_db.get_sector_fund_flow_timeseries = AsyncMock(return_value=mock_snapshots)

    with patch("stock_ai_system.db_manager_async.get_async_db", return_value=mock_db):
        # 首次查询，建立缓存
        res1 = await sector_intraday_flow(date=test_date, effective_vip=2)
        assert res1.success is True

        # 模拟 30 秒缓存自然过期，并将 DB 返回值篡改为 [] (模拟瞬时空查)
        _sector_flow_cache[test_date]["expire_at"] = 0
        mock_db.get_sector_fund_flow_timeseries = AsyncMock(return_value=[])

        # 再次查询，应触发兜底返回上一次有效快照
        res2 = await sector_intraday_flow(date=test_date, effective_vip=2)
        assert res2.success is True
        assert "兜底" in res2.message
        assert res2.data["times"] == ["09:35"]
        assert res2.data["latest_ranking"][0]["sector_name"] == "算力"


@pytest.mark.asyncio
async def test_sector_intraday_flow_fallback_on_db_exception():
    """测试 DB 查询抛出连接池或锁超时异常时，触发异常降级返回历史快照"""
    _sector_flow_cache.clear()
    test_date = "2026-11-10"
    mock_snapshots = [
        {
            "time": "09:35",
            "data": [
                {"sectorName": "光伏", "sectorCode": "BK004", "mainNetFlow": 3.3, "changePct": 1.2, "leaderStock": "隆基"}
            ]
        }
    ]

    mock_db = MagicMock()
    mock_db.get_sector_fund_flow_timeseries = AsyncMock(return_value=mock_snapshots)

    with patch("stock_ai_system.db_manager_async.get_async_db", return_value=mock_db):
        res1 = await sector_intraday_flow(date=test_date, effective_vip=2)
        assert res1.success is True

        # 缓存过期 + DB 异常
        _sector_flow_cache[test_date]["expire_at"] = 0
        mock_db.get_sector_fund_flow_timeseries = AsyncMock(side_effect=RuntimeError("Connection pool exhausted"))

        res2 = await sector_intraday_flow(date=test_date, effective_vip=2)
        assert res2.success is True
        assert "兜底" in res2.message
        assert res2.data["times"] == ["09:35"]


@pytest.mark.asyncio
async def test_sector_intraday_flow_trading_hours_filtering():
    """测试非交易时间快照过滤（过滤 09:30 前、11:30~13:00、15:00 后的脏数据）"""
    _sector_flow_cache.clear()
    test_date = "2026-11-10"
    mock_snapshots = [
        {"time": "09:15", "data": [{"sectorName": "早盘集合竞价", "mainNetFlow": 1.0}]},
        {"time": "09:30", "data": [{"sectorName": "开盘", "mainNetFlow": 2.0}]},
        {"time": "12:00", "data": [{"sectorName": "午间休市", "mainNetFlow": 3.0}]},
        {"time": "14:55", "data": [{"sectorName": "尾盘", "mainNetFlow": 4.0}]},
        {"time": "15:05", "data": [{"sectorName": "收盘后", "mainNetFlow": 5.0}]},
    ]

    mock_db = MagicMock()
    mock_db.get_sector_fund_flow_timeseries = AsyncMock(return_value=mock_snapshots)

    with patch("stock_ai_system.db_manager_async.get_async_db", return_value=mock_db):
        res = await sector_intraday_flow(date=test_date, effective_vip=2)
        assert res.success is True
        # 仅 09:30 和 14:55 保留
        assert res.data["times"] == ["09:30", "14:55"]


@pytest.mark.asyncio
async def test_sector_intraday_flow_weekend_fallback():
    """测试非交易日自动回退至最近有效交易日"""
    _sector_flow_cache.clear()
    sat_date = "2026-12-26"
    fri_date = "2026-12-25"
    fri_snaps = [
        {"time": "09:35", "data": [{"sectorName": "稀土永磁", "sectorCode": "BK0578", "mainNetFlow": 5.0, "changePct": 1.1, "leaderStock": "盛和资源"}]},
        {"time": "14:55", "data": [{"sectorName": "稀土永磁", "sectorCode": "BK0578", "mainNetFlow": 14.19, "changePct": 1.38, "leaderStock": "盛和资源"}]},
    ]

    mock_db = MagicMock()
    mock_db.get_sector_fund_flow_timeseries = AsyncMock(side_effect=lambda d: fri_snaps if d == fri_date else [])
    mock_db.get_latest_sector_fund_flow_date = AsyncMock(return_value=fri_date)

    with patch("stock_ai_system.db_manager_async.get_async_db", return_value=mock_db):
        res = await sector_intraday_flow(date=sat_date, effective_vip=2)
        assert res.success is True
        assert res.data["isFallback"] is True
        assert res.data["requestedDate"] == sat_date
        assert res.data["tradeDate"] == fri_date
        assert res.data["times"] == ["09:35", "14:55"]
        assert res.data["latest_ranking"][0]["sector_name"] == "稀土永磁"


@pytest.mark.asyncio
async def test_p1_1_saturday_with_dirty_row_still_falls_back():
    """P1-1: 休市日即使实库存在 14:28 残留脏数据，也必须直接回退到上一有效交易日。"""
    _sector_flow_cache.clear()
    sat_date = "2026-10-17"  # 周六
    fri_date = "2026-10-16"  # 周五
    sat_dirty = [{"time": "14:28", "data": [{"sectorName": "脏板块", "mainNetFlow": 99.0}]}]
    fri_valid = [{"time": "10:00", "data": [{"sectorName": "真实板块", "sectorCode": "BK009", "mainNetFlow": 6.6, "changePct": 1.2, "leaderStock": "龙头"}]}]

    async def fake_ts(d):
        return sat_dirty if d == sat_date else (fri_valid if d == fri_date else [])

    mock_db = MagicMock()
    mock_db.get_sector_fund_flow_timeseries = AsyncMock(side_effect=fake_ts)
    mock_db.get_latest_sector_fund_flow_date = AsyncMock(return_value=fri_date)

    with patch("stock_ai_system.db_manager_async.get_async_db", return_value=mock_db):
        res = await sector_intraday_flow(date=sat_date, effective_vip=2)

    assert res.success is True
    assert res.data["isFallback"] is True
    assert res.data["requestedDate"] == sat_date
    assert res.data["tradeDate"] == fri_date
    assert res.data["latest_ranking"][0]["sector_name"] == "真实板块"


@pytest.mark.asyncio
async def test_p1_2_pre_market_dirty_today_falls_back_to_prev_trading_day():
    """P1-2: 当天仅有 08:30 脏帧时，即使最近日期查询返回当天，也必须继续回退上一交易日。"""
    _sector_flow_cache.clear()
    mon_date = "2026-12-28"
    fri_date = "2026-12-25"
    mon_dirty = [{"time": "08:30", "data": [{"sectorName": "盘前脏帧", "mainNetFlow": 1.0}]}]
    fri_valid = [{"time": "14:50", "data": [{"sectorName": "算力", "sectorCode": "BK010", "mainNetFlow": 12.0, "changePct": 2.0, "leaderStock": "中科"}]}]

    async def fake_ts(d):
        if d == mon_date:
            return mon_dirty
        if d == fri_date:
            return fri_valid
        return []

    async def fake_latest(before_date=None):
        # 模拟旧实现返回当天，第二轮传严格前一日时返回周五
        if before_date == mon_date:
            return mon_date
        return fri_date

    mock_db = MagicMock()
    mock_db.get_sector_fund_flow_timeseries = AsyncMock(side_effect=fake_ts)
    mock_db.get_latest_sector_fund_flow_date = AsyncMock(side_effect=fake_latest)

    with patch("stock_ai_system.db_manager_async.get_async_db", return_value=mock_db), \
         patch("stock_ai_system.trading_utils.shanghai_now", return_value=datetime(2026, 12, 28, 8, 30, 0)):
        res = await sector_intraday_flow(date=mon_date, effective_vip=2)

    assert res.success is True
    assert res.data["isFallback"] is True
    assert res.data["tradeDate"] == fri_date
    assert res.data["times"] == ["14:50"]


@pytest.mark.parametrize("seed_future_cache", [False, True])
@pytest.mark.asyncio
async def test_sector_intraday_flow_premarket_future_frame_falls_back(seed_future_cache):
    today = "2026-12-28"
    previous_day = "2026-12-25"
    future_frame = {"time": "10:30", "data": [{"sectorName": "未来帧", "mainNetFlow": 1.0}]}
    archived_frame = {"time": "14:50", "data": [{"sectorName": "归档板块", "mainNetFlow": 2.0}]}
    snapshots = {today: [future_frame], previous_day: [archived_frame]}
    mock_db = MagicMock()
    mock_db.get_sector_fund_flow_timeseries = AsyncMock(side_effect=snapshots.__getitem__)
    mock_db.get_latest_sector_fund_flow_date = AsyncMock(return_value=previous_day)
    _sector_flow_cache.clear()

    with patch("stock_ai_system.db_manager_async.get_async_db", return_value=mock_db), \
         patch("stock_ai_system.trading_utils.shanghai_now") as clock:
        if seed_future_cache:
            clock.return_value = datetime(2026, 12, 28, 10, 30)
            cached = await sector_intraday_flow(date=today, effective_vip=2)
            assert cached.data["times"] == ["10:30"]
        clock.return_value = datetime(2026, 12, 28, 9, 24)
        res = await sector_intraday_flow(date=today, effective_vip=2)

    assert res.success is True
    assert res.data["requestedDate"] == today
    assert res.data["tradeDate"] == previous_day
    assert res.data["isFallback"] is True
    assert res.data["times"] == ["14:50"]
    assert res.data["latest_ranking"][0]["sector_name"] == "归档板块"
    mock_db.get_latest_sector_fund_flow_date.assert_awaited_once_with(before_date=today)


@pytest.mark.asyncio
async def test_p1_3_snapshot_write_guard_rejects_off_hours_clock_and_malformed_time():
    """P1-3: 北京时间 08:30 传 snapshot_time='10:30' 以及畸形 '09:3x' 必须被守卫拒绝写入。"""
    db = AsyncDatabaseManager.__new__(AsyncDatabaseManager)
    fake_cursor = AsyncMock()
    fake_conn = AsyncMock()
    fake_conn.cursor = MagicMock(return_value=AsyncMock(__aenter__=AsyncMock(return_value=fake_cursor), __aexit__=AsyncMock(return_value=False)))
    fake_pool = MagicMock()
    fake_pool.acquire = MagicMock(return_value=AsyncMock(__aenter__=AsyncMock(return_value=fake_conn), __aexit__=AsyncMock(return_value=False)))
    db.pool = fake_pool

    with patch("stock_ai_system.trading_utils.shanghai_now", return_value=datetime(2026, 12, 28, 8, 30, 0)):
        assert await db.save_sector_fund_flow_snapshot("10:30", [{"sectorName": "A"}]) is False
    with patch("stock_ai_system.trading_utils.shanghai_now", return_value=datetime(2026, 12, 28, 10, 30, 0)):
        assert await db.save_sector_fund_flow_snapshot("09:3x", [{"sectorName": "A"}]) is False
        assert await db.save_sector_fund_flow_snapshot("10:30", [{"sectorName": "A"}]) is True
    assert fake_cursor.execute.await_count == 1


@pytest.mark.asyncio
async def test_p1_4_hot_sectors_skips_refresh_for_holiday_and_falls_back_explicit_date():
    """P1-4: 周一 10:00 请求周日 refresh=true 不触发全量分析；显式休市日回退上一交易日归档。"""
    monday_10 = datetime(2026, 12, 28, 10, 0, 0)
    sunday_str = "2026-12-27"
    fri_date = datetime(2026, 12, 25).date()

    svc = HotSectorsService()
    fake_db = MagicMock()
    fake_db.get_concept_board_daily = AsyncMock(side_effect=lambda trade_date, limit=50: (
        [{"sectorCode": "BK1", "sectorName": "半导体", "changePct": 2.5, "tradeDate": "2026-12-25"}]
        if trade_date == fri_date else []
    ))
    fake_db.get_concept_board_snapshot = AsyncMock(return_value=[])
    fake_db.get_concept_board_dates = AsyncMock(return_value=["2026-12-25"])
    fake_db.get_board_leader_stocks = AsyncMock(return_value={})

    with patch("stock_ai_system.trading_utils.shanghai_now", return_value=monday_10), \
         patch.object(hot_sectors_route.hot_sectors_service, "trigger_analysis", new=AsyncMock(return_value=True)) as mock_trigger, \
         patch.object(type(hot_sectors_route.hot_sectors_service), "db_manager", new=property(lambda self: fake_db)):
        res = await hot_sectors_route.get_hot_sectors_analysis(trade_date=sunday_str, limit=50, refresh=True)

    mock_trigger.assert_not_awaited()
    assert res.success is True
    assert len(res.data) == 1
    assert res.data[0]["tradeDate"] == "2026-12-25"


if __name__ == "__main__":
    asyncio.run(test_sector_intraday_flow_normal_and_cache_hit())
    print("[PASS] test_sector_intraday_flow_normal_and_cache_hit")
    asyncio.run(test_sector_intraday_flow_fallback_on_empty_db())
    print("[PASS] test_sector_intraday_flow_fallback_on_empty_db")
    asyncio.run(test_sector_intraday_flow_fallback_on_db_exception())
    print("[PASS] test_sector_intraday_flow_fallback_on_db_exception")
    asyncio.run(test_sector_intraday_flow_trading_hours_filtering())
    print("[PASS] test_sector_intraday_flow_trading_hours_filtering")
    asyncio.run(test_sector_intraday_flow_weekend_fallback())
    print("[PASS] test_sector_intraday_flow_weekend_fallback")
    print("\nALL 5 SECTOR INTRADAY FLOW TESTS PASSED SUCCESSFULLY!")
