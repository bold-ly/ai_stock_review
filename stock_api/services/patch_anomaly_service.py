import os
import re

path = r'e:\ai_stock\stock_api\services\anomaly_service.py'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

new_content = '''"""
严重异动监控 — 服务层
极速查询数据库缓存，如果缓存未命中则回退模拟数据或触发异步构建
"""
import logging
from typing import List, Dict, Any
from datetime import datetime
import asyncio

from stock_ai_system.db_manager_async import get_async_db
from stock_ai_system.get_anomaly_data import build_anomaly_monitor_cache

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

def get_update_time() -> str:
    """获取当前格式化时间"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

async def _get_cache_or_build(tab_type: str, mock_data: Any):
    """通用逻辑：读取缓存，读不到则触发构建并返回Mock"""
    db = get_async_db()
    date_str = datetime.now().strftime("%Y-%m-%d")
    
    if db:
        cached = await db.get_anomaly_cache(date_str, tab_type)
        if cached:
            return cached
            
        logger.warning(f"严重异动监控缓存未命中: {tab_type}，正在后台触发重构并回退数据")
        # 触发后台强制重构（不阻塞）
        asyncio.create_task(build_anomaly_monitor_cache(db))
    
    return mock_data

async def get_radar_rank_list() -> List[Dict[str, Any]]:
    """获取密集异动雷达·10日频率榜数据（读库）"""
    logger.info("获取异动频率榜数据...")
    cached = await _get_cache_or_build("radar_rank", None)
    if cached and "list" in cached:
        return cached["list"]
    return []

async def get_severe_monitor_cards() -> Dict[str, Any]:
    """获取严重偏离监控卡片数据（读库）"""
    logger.info("获取严重偏离监控卡片数据...")
    
    mock_cards = {
        "updateTime": get_update_time(),
        "cards": [
            {"name": "立方数科", "code": "300044", "status": "临界", "todayChange": 3.45, "rangeDeviation": -46.70, "window": "7日周期", "abnormalGain": 10.13, "threshold": "收盘涨幅偏离值达5.50%"},
            {"name": "法尔胜", "code": "000890", "status": "临界", "todayChange": -2.18, "rangeDeviation": 23.50, "window": "5日周期", "abnormalGain": -5.67, "threshold": "区间偏离超20%"},
            {"name": "津药药业", "code": "600488", "status": "临界", "todayChange": 1.23, "rangeDeviation": -15.80, "window": "10日周期", "abnormalGain": 8.92, "threshold": "收盘涨幅偏离值达7.00%"},
            {"name": "中毅达", "code": "600610", "status": "临界", "todayChange": 5.67, "rangeDeviation": 12.30, "window": "7日周期", "abnormalGain": 3.45, "threshold": "异动频率达3次"},
            {"name": "河化股份", "code": "000953", "status": "临界", "todayChange": -0.89, "rangeDeviation": -32.10, "window": "5日周期", "abnormalGain": 15.20, "threshold": "区间偏离超30%"},
            {"name": "华钰矿业", "code": "601020", "status": "临界", "todayChange": -3.21, "rangeDeviation": 18.60, "window": "10日周期", "abnormalGain": -7.89, "threshold": "异动频率达5次"},
            {"name": "大西洋", "code": "600558", "status": "已触发", "todayChange": 8.90, "rangeDeviation": -52.40, "window": "7日周期", "abnormalGain": 21.30, "threshold": "收盘涨幅偏离值达5.50%"},
            {"name": "金牛化工", "code": "600722", "status": "临界", "todayChange": 2.56, "rangeDeviation": -8.90, "window": "5日周期", "abnormalGain": 4.78, "threshold": "区间偏离超15%"},
        ],
    }
    
    return await _get_cache_or_build("severe_cards", mock_cards)

async def get_monitor_pool() -> Dict[str, Any]:
    """获取重点监控池数据（读库）"""
    logger.info("获取重点监控池数据...")
    return await _get_cache_or_build("monitor_pool", {"total": 0, "list": []})
'''

with open(path, 'w', encoding='utf-8') as f:
    f.write(new_content)
print('Patched anomaly_service.py successfully!')
