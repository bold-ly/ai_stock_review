"""
严重异动监控 — 服务层
极速查询数据库缓存，支持最近可用交易日自动回退（Fallback）与后台无阻塞异步构建
"""
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime
import asyncio

from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.get_anomaly_data import build_anomaly_monitor_cache

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

def get_update_time() -> str:
    """获取当前格式化时间"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

_build_task = None
_build_locks: Dict[asyncio.AbstractEventLoop, asyncio.Lock] = {}

def _get_build_lock() -> asyncio.Lock:
    """按事件循环隔离构建锁，防止跨 Loop 冲突"""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = asyncio.get_event_loop()

    lock = _build_locks.get(loop)
    if lock is None or (getattr(lock, "_loop", None) is not None and getattr(lock, "_loop", None) is not loop):
        lock = asyncio.Lock()
        _build_locks[loop] = lock
    return lock

async def _get_cache_or_build(tab_type: str, default_data: Any):
    """
    通用逻辑：
    1. 优先读取今日缓存
    2. 今日未命中时，触发后台异步单例构建（Stale-While-Revalidate 防并发击穿）
    3. 优雅回退：立即返回数据库中最近一个可用交易日的真实归档数据，0ms 秒开无白屏
    4. 彻底杜绝使用写死的模拟假数据
    """
    global _build_task
    db = get_async_db()
    date_str = datetime.now().strftime("%Y-%m-%d")
    
    if db:
        # 1. 尝试读取今日最新缓存
        cached = await db.get_anomaly_cache(date_str, tab_type)
        if cached:
            return cached
            
        logger.info(f"严重异动监控今日缓存未命中: {tab_type} ({date_str})，后台触发异步构建并回退最新可用存档")
        # 2. 触发后台无阻塞单例重构（防重入互斥锁）
        lock = _get_build_lock()
        if not lock.locked():
            async with lock:
                if _build_task is None or _build_task.done():
                    _build_task = asyncio.create_task(build_anomaly_monitor_cache(db))

        # 3. 容灾回退：立即读取数据库中最新一个交易日的真实历史数据
        latest_cached = await db.get_latest_anomaly_cache(tab_type)
        if latest_cached:
            return latest_cached
    
    return default_data

async def get_radar_rank_data() -> Dict[str, Any]:
    """获取密集异动雷达·10日频率榜完整数据（读库 + 历史回溯，透传真实 updateTime）"""
    logger.info("获取异动频率榜数据...")
    cached = await _get_cache_or_build("radar_rank", None)
    if cached and isinstance(cached, dict):
        return {
            "updateTime": cached.get("updateTime") or get_update_time(),
            "list": cached.get("list", []),
        }
    return {
        "updateTime": get_update_time(),
        "list": [],
    }

async def get_radar_rank_list() -> List[Dict[str, Any]]:
    """向后兼容返回列表"""
    data = await get_radar_rank_data()
    return data.get("list", [])

async def get_severe_monitor_cards() -> Dict[str, Any]:
    """获取严重偏离监控卡片数据（读库 + 历史回溯，无Mock假数据）"""
    logger.info("获取严重偏离监控卡片数据...")
    default_empty = {
        "updateTime": get_update_time(),
        "cards": [],
    }
    return await _get_cache_or_build("severe_cards", default_empty)

async def get_monitor_pool() -> Dict[str, Any]:
    """获取重点监控池数据（读库 + 历史回溯）"""
    logger.info("获取重点监控池数据...")
    return await _get_cache_or_build("monitor_pool", {"total": 0, "list": []})
