"""
单元测试：概念板块资金分时流向接口 (capital/sector-intraday-flow)
验证内存 TTL 缓存、Last-Known-Good 降级兜底与交易时间过滤
"""
import sys
import os
import asyncio
from unittest.mock import AsyncMock, patch, MagicMock

# 将 stock_api 目录加入 sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from api.routes.capital import sector_intraday_flow, _sector_flow_cache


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
