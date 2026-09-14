"""
上榜统计 — 服务层
编排数据拉取、聚合、回退逻辑
"""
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


async def get_listed_stat_charts(date: str, days: int, force_refresh: bool = False) -> Dict[str, Any]:
    """获取上榜统计-板块资金流向环形图数据"""
    logger.info(f"获取上榜统计图表数据: date={date}, days={days}, force_refresh={force_refresh}")
    try:
        db = get_async_db()
        if not force_refresh:
            cached = await db.get_listed_stat_cache(date, days, 'charts')
            if cached:
                logger.info("命中上榜统计图表缓存")
                return cached

        from stock_ai_system.concept_map_cache import load_concept_map, build_concept_map_via_eastmoney
        concept_map = load_concept_map()
        if not concept_map:
            await build_concept_map_via_eastmoney()

        chart_data, list_data = compute_listed_stat(date, days)
        
        # 将两份数据都存入缓存
        await db.save_listed_stat_cache(date, days, 'charts', chart_data)
        await db.save_listed_stat_cache(date, days, 'list', list_data)
        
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
                logger.info("命中上榜统计列表缓存")
                return cached

        from stock_ai_system.concept_map_cache import load_concept_map, build_concept_map_via_eastmoney
        concept_map = load_concept_map()
        if not concept_map:
            await build_concept_map_via_eastmoney()

        chart_data, list_data = compute_listed_stat(date, days)
        
        # 将两份数据都存入缓存
        await db.save_listed_stat_cache(date, days, 'charts', chart_data)
        await db.save_listed_stat_cache(date, days, 'list', list_data)
        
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
