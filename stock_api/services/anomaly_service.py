"""
严重异动监控 — 服务层
负责数据获取逻辑：优先从数据库读取，数据库无数据时实时调用东方财富接口
"""
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime

from stock_ai_system.get_anomaly_data import (
    fetch_radar_rank_from_api,
    transform_radar_rank,
    save_radar_rank_to_db,
    get_radar_rank_from_db,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def get_radar_rank_list(use_cache: bool = True) -> List[Dict[str, Any]]:
    """
    获取密集异动雷达·10日频率榜数据

    优先级: 数据库缓存 > 实时API调用
    """
    if use_cache:
        records = get_radar_rank_from_db()
        if records:
            logger.info(f"从数据库缓存获取异动频率榜: {len(records)} 条")
            return records

    logger.info("数据库无缓存，实时调用东方财富接口...")
    api_data = fetch_radar_rank_from_api()
    if not api_data:
        logger.warning("实时调用东方财富接口失败")
        return []

    records = transform_radar_rank(api_data)
    if records:
        try:
            save_radar_rank_to_db(records)
        except Exception as e:
            logger.warning(f"缓存异动频率榜到数据库失败: {e}")

    return records


def get_update_time() -> str:
    """获取当前格式化时间"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ---- 以下为严重偏离监控卡片 & 重点监控池的占位逻辑，待后续补充 ----

def get_severe_monitor_cards() -> Dict[str, Any]:
    """
    获取严重偏离监控卡片数据（暂用模拟，待后续交易所公告爬虫补充）

    返回:
        dict: { updateTime, cards: [...] }
    """
    return {
        "updateTime": get_update_time(),
        "cards": [
            {"name": "立方数科", "code": "300044", "status": "雷炸", "todayChange": 3.45, "rangeDeviation": -46.70, "window": "7日周期", "abnormalGain": 10.13, "threshold": "收盘涨幅达5.50%"},
            {"name": "法尔胜", "code": "000890", "status": "雷炸", "todayChange": -2.18, "rangeDeviation": 23.50, "window": "5日周期", "abnormalGain": -5.67, "threshold": "区间偏离超20%"},
            {"name": "津药药业", "code": "600488", "status": "雷炸", "todayChange": 1.23, "rangeDeviation": -15.80, "window": "10日周期", "abnormalGain": 8.92, "threshold": "收盘涨幅达7.00%"},
            {"name": "中毅达", "code": "600610", "status": "雷炸", "todayChange": 5.67, "rangeDeviation": 12.30, "window": "7日周期", "abnormalGain": 3.45, "threshold": "异动频率达3次"},
            {"name": "河化股份", "code": "000953", "status": "雷炸", "todayChange": -0.89, "rangeDeviation": -32.10, "window": "5日周期", "abnormalGain": 15.20, "threshold": "区间偏离超30%"},
            {"name": "华钰矿业", "code": "601020", "status": "雷炸", "todayChange": -3.21, "rangeDeviation": 18.60, "window": "10日周期", "abnormalGain": -7.89, "threshold": "异动频率达5次"},
            {"name": "大西洋", "code": "600558", "status": "已触发", "todayChange": 8.90, "rangeDeviation": -52.40, "window": "7日周期", "abnormalGain": 21.30, "threshold": "收盘涨幅达5.50%"},
            {"name": "金牛化工", "code": "600722", "status": "雷炸", "todayChange": 2.56, "rangeDeviation": -8.90, "window": "5日周期", "abnormalGain": 4.78, "threshold": "区间偏离超15%"},
        ],
    }


def get_monitor_pool() -> Dict[str, Any]:
    """
    获取重点监控池数据（暂用模拟，待后续交易所公告爬虫补充）

    返回:
        dict: { total, list: [...] }
    """
    return {
        "total": 5,
        "list": [
            {"code": "000890", "name": "法尔胜", "startDate": "2026-04-08", "endDate": "2026-04-21", "status": "动态发布"},
            {"code": "600302", "name": "标准股份", "startDate": "2026-04-10", "endDate": "2026-04-23", "status": "动态发布"},
            {"code": "600468", "name": "百利电气", "startDate": "2026-04-12", "endDate": "2026-04-25", "status": "动态发布"},
            {"code": "603789", "name": "星光农机", "startDate": "2026-04-15", "endDate": "2026-04-28", "status": "动态发布"},
            {"code": "603949", "name": "雪龙集团", "startDate": "2026-04-18", "endDate": "2026-05-01", "status": "动态发布"},
        ],
    }
