"""
严重异动监控 — 服务层
直接调用东方财富接口获取当天数据
"""
import logging
from typing import List, Dict, Any
from datetime import datetime

from stock_ai_system.get_anomaly_data import (
    fetch_radar_rank_from_api,
    transform_radar_rank,
    fetch_monitor_pool_from_api,
    transform_monitor_pool,
    fetch_severe_cards_data,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


def get_radar_rank_list() -> List[Dict[str, Any]]:
    """
    获取密集异动雷达·10日频率榜数据
    直接调用东方财富接口获取当天数据
    """
    logger.info("调用东方财富异动频率榜接口...")
    api_data = fetch_radar_rank_from_api()
    if not api_data:
        logger.warning("调用东方财富接口失败")
        return []

    records = transform_radar_rank(api_data)
    logger.info(f"获取异动频率榜: {len(records)} 条")
    return records


def get_update_time() -> str:
    """获取当前格式化时间"""
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# ---- 以下为严重偏离监控卡片 & 重点监控池的占位逻辑，待后续补充 ----

def get_severe_monitor_cards() -> Dict[str, Any]:
    """
    获取严重偏离监控卡片数据
    从东方财富监控池获取名单 → 用 akshare 逐只计算偏离值
    失败时回退模拟数据
    """
    logger.info("计算严重偏离监控卡片数据...")
    try:
        result = fetch_severe_cards_data()
        if result and result.get("cards"):
            logger.info(f"严重偏离卡片计算完成: {len(result['cards'])} 张")
            return result
    except Exception as e:
        logger.error(f"计算严重偏离卡片失败: {e}")

    # 回退模拟数据
    logger.warning("严重偏离卡片回退使用模拟数据")
    return {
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


def get_monitor_pool() -> Dict[str, Any]:
    """
    获取重点监控池数据
    调用东方财富重点监控证券接口
    """
    logger.info("调用东方财富重点监控池接口...")
    api_data = fetch_monitor_pool_from_api()
    if not api_data:
        logger.warning("调用重点监控池接口失败")
        return {"total": 0, "list": []}

    result = transform_monitor_pool(api_data)
    logger.info(f"获取重点监控池: {result['total']} 条")
    return result
