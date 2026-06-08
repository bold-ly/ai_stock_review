from datetime import datetime
from typing import Optional, List, Dict, Any

import akshare as ak
import logging

logger = logging.getLogger(__name__)


def get_ztgc_today(date: str = None) -> Optional[List[Dict[str, Any]]]:
    """
    获取涨停股池数据

    参数:
        date: 交易日期，格式 YYYYMMDD，默认今日
    返回:
        涨停股票列表，每项为 dict
    """
    if date is None:
        date = datetime.today().strftime('%Y%m%d')
    try:
        df = ak.stock_zt_pool_em(date=date)
    except TypeError:
        return []

    if df is None or df.empty:
        logger.info(f"涨停股池为空: {date}")
        return []

    record = df.to_dict(orient="records")
    logger.info(f"涨停股池: {len(record)} 只 ({date})")
    return record


def get_dtgc_today(date: str = None) -> Optional[List[Dict[str, Any]]]:
    """
    获取跌停股池数据

    参数:
        date: 交易日期，格式 YYYYMMDD，默认今日
    """
    if date is None:
        date = datetime.today().strftime('%Y%m%d')
    try:
        df = ak.stock_zt_pool_dtgc_em(date=date)
    except TypeError:
        return []

    if df is None or df.empty:
        return []

    record = df.to_dict(orient="records")
    logger.info(f"跌停股池: {len(record)} 只 ({date})")
    return record


def get_zbgc_today(date: str = None) -> Optional[List[Dict[str, Any]]]:
    """
    获取炸板股池数据

    参数:
        date: 交易日期，格式 YYYYMMDD，默认今日
    """
    if date is None:
        date = datetime.today().strftime('%Y%m%d')
    try:
        df = ak.stock_zt_pool_zbgc_em(date=date)
    except TypeError:
        return []

    if df is None or df.empty:
        return []

    record = df.to_dict(orient="records")
    logger.info(f"炸板股池: {len(record)} 只 ({date})")
    return record


if __name__ == '__main__':
    print("测试涨停股:")
    print(get_ztgc_today())
    print("————————————")
    print("测试炸板股：")
    print(get_zbgc_today())
    print("————————————")
    print("测试跌停股：")
    print(get_dtgc_today())
    print("————————————")