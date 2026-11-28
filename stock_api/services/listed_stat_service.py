"""
上榜统计 — 服务层
编排数据拉取、聚合、回退逻辑
"""
import asyncio
import logging
import sys
import os
from datetime import datetime
from typing import List, Dict, Any

# 确保 stock_ai_system 可导入
current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, "../stock_ai_system")
if stock_ai_system_path not in sys.path:
    sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.get_listed_stat_data import compute_listed_stat
from stock_ai_system.db_manager_async import get_async_db

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def _is_polluted_chart(data: Any) -> bool:
    """判定图表数据是否为异常污染缓存（如仅包含‘未知板块’）"""
    if not isinstance(data, dict):
        return True
    inst_data = data.get("instData", [])
    hot_data = data.get("hotData", [])
    if not inst_data and not hot_data:
        return False

    inst_names = [item.get("name") for item in inst_data if isinstance(item, dict)]
    hot_names = [item.get("name") for item in hot_data if isinstance(item, dict)]
    all_names = set(inst_names + hot_names)
    if all_names == {"未知板块"}:
        return True
    return False


def _is_polluted_list(data: Any) -> bool:
    """判定列表数据是否被严重污染（如全部个股板块都是未知板块）"""
    if not isinstance(data, list) or len(data) == 0:
        return False
    sectors = [item.get("sector") for item in data if isinstance(item, dict)]
    if sectors and set(sectors) == {"未知板块"}:
        return True
    return False


async def get_listed_stat_charts(date: str, days: int, force_refresh: bool = False) -> Dict[str, Any]:
    """获取上榜统计-板块资金流向环形图数据"""
    logger.info(f"获取上榜统计图表数据: date={date}, days={days}, force_refresh={force_refresh}")
    try:
        db = get_async_db()
        if not force_refresh:
            cached = await db.get_listed_stat_cache(date, days, 'charts')
            if cached:
                if _is_polluted_chart(cached):
                    logger.warning(f"检测到上榜统计图表缓存被污染（全为未知板块），将自动失效并重新计算: {date} {days}日")
                else:
                    logger.info("命中有效上榜统计图表缓存")
                    return cached

        from stock_ai_system.concept_map_cache import load_concept_map, build_concept_map_via_eastmoney
        concept_map = load_concept_map(allow_stale=True)
        if not concept_map:
            await build_concept_map_via_eastmoney()

        # 异步线程池隔离耗时计算，严格防止阻塞主事件循环
        chart_data, list_data = await asyncio.wait_for(
            asyncio.to_thread(compute_listed_stat, date, days),
            timeout=60.0
        )
        
        # 写入缓存前进行质量校验，杜绝脏数据污染
        if not _is_polluted_chart(chart_data) and not _is_polluted_list(list_data):
            await db.save_listed_stat_cache(date, days, 'charts', chart_data)
            await db.save_listed_stat_cache(date, days, 'list', list_data)
        else:
            logger.warning(f"上榜统计计算结果未知板块占比过高，拒绝持久化缓存: {date} {days}日")
        
        return chart_data
    except Exception as e:
        logger.error(f"获取图表数据失败: {e}", exc_info=True)
        return _mock_chart_data()


async def get_listed_stat_list(date: str, days: int, force_refresh: bool = False) -> List[Dict[str, Any]]:
    """获取上榜统计-上榜频次明细表数据"""
    logger.info(f"获取上榜统计列表数据: date={date}, days={days}, force_refresh={force_refresh}")
    try:
        db = get_async_db()
        if not force_refresh:
            cached = await db.get_listed_stat_cache(date, days, 'list')
            if cached:
                if _is_polluted_list(cached):
                    logger.warning(f"检测到上榜统计列表缓存被污染（全为未知板块），将自动失效并重新计算: {date} {days}日")
                else:
                    logger.info("命中有效上榜统计列表缓存")
                    return cached

        from stock_ai_system.concept_map_cache import load_concept_map, build_concept_map_via_eastmoney
        concept_map = load_concept_map(allow_stale=True)
        if not concept_map:
            await build_concept_map_via_eastmoney()

        # 异步线程池隔离耗时计算，严格防止阻塞主事件循环
        chart_data, list_data = await asyncio.wait_for(
            asyncio.to_thread(compute_listed_stat, date, days),
            timeout=60.0
        )
        
        # 写入缓存前进行质量校验，杜绝脏数据污染
        if not _is_polluted_chart(chart_data) and not _is_polluted_list(list_data):
            await db.save_listed_stat_cache(date, days, 'charts', chart_data)
            await db.save_listed_stat_cache(date, days, 'list', list_data)
        else:
            logger.warning(f"上榜统计计算结果未知板块占比过高，拒绝持久化缓存: {date} {days}日")
        
        return list_data
    except Exception as e:
        logger.error(f"获取列表数据失败: {e}", exc_info=True)
        return _mock_list_data()


# ── Mock 回退 ──────────────────────────────────────────────

def _mock_chart_data() -> Dict[str, Any]:
    return {
        "instTotal": "67.78",
        "hotTotal": "67.78",
        "instData": [
            {"name": "PCB板", "value": 45.5},
            {"name": "玻璃基板封装", "value": 20.5},
            {"name": "未知板块", "value": 10.5},
            {"name": "云计算数据中心", "value": 9.5},
            {"name": "液冷服务器", "value": 9.2},
            {"name": "光通信", "value": 8.8},
            {"name": "机器人", "value": 6.5},
            {"name": "锂电池", "value": 4.5},
            {"name": "被动元件", "value": 2.0},
            {"name": "股权转让", "value": 1.0},
        ],
        "hotData": [
            {"name": "PCB板", "value": 45.5},
            {"name": "玻璃基板封装", "value": 20.5},
            {"name": "未知板块", "value": 10.5},
            {"name": "云计算数据中心", "value": 9.5},
            {"name": "液冷服务器", "value": 9.2},
            {"name": "光通信", "value": 8.8},
            {"name": "机器人", "value": 6.5},
            {"name": "锂电池", "value": 4.5},
            {"name": "被动元件", "value": 2.0},
            {"name": "股权转让", "value": 1.0},
        ],
    }


def _mock_list_data() -> List[Dict[str, Any]]:
    return [
        {
            "id": i,
            "stockCode": "000012",
            "stockName": "南玻A",
            "sector": "玻璃基板封装",
            "listCount": 1,
            "instBuyCount": 0,
            "instSellCount": 0,
            "hotBuyCount": 2,
            "hotSellCount": 0,
            "lhbNetAmount": 9083.85,
            "instNetAmount": 0,
            "hotNetAmount": 2205.35,
        }
        for i in range(35)
    ]
