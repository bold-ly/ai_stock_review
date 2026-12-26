from datetime import datetime
from typing import Optional, List, Dict, Any

import akshare as ak
import httpx
import logging

try:
    from stock_ai_system.trading_utils import is_trading_day, shanghai_now
except ImportError:
    from trading_utils import is_trading_day, shanghai_now

logger = logging.getLogger(__name__)


def fetch_em_zt_pool_qdate(date_str: str, timeout: float = 2.5) -> Optional[str]:
    """探测东方财富涨停池接口实际返回的交易日 qdate（YYYYMMDD），失败返回 None。"""
    try:
        resp = httpx.get(
            "https://push2ex.eastmoney.com/getTopicZTPool",
            params={
                "ut": "7eea3edcaed734bea9cbfc24409ed989",
                "dpt": "wz.ztzt",
                "Pageindex": "0",
                "pagesize": "1",
                "sort": "fbt:asc",
                "date": date_str,
            },
            timeout=timeout,
            trust_env=False,
        )
        if resp.status_code != 200:
            return None
        data = (resp.json() or {}).get("data") or {}
        qdate = data.get("qdate")
        return str(qdate).strip() if qdate else None
    except Exception as e:
        logger.debug(f"探测东财涨停池 qdate 跳过({date_str}): {e}")
        return None


def _is_valid_pool_date(date_str: str) -> bool:
    try:
        d = datetime.strptime(date_str, "%Y%m%d").date()
    except ValueError:
        return False
    return is_trading_day(d)


def get_ztgc_today(date: str = None, *, raise_on_error: bool = False) -> List[Dict[str, Any]]:
    """
    获取涨停股池数据

    参数:
        date: 交易日期，格式 YYYYMMDD，默认今日
        raise_on_error: 当 SDK 无法解析响应或未返回数据对象时抛出异常
    返回:
        涨停股票列表，每项为 dict
    """
    if date is None:
        date = shanghai_now().strftime('%Y%m%d')
    if not _is_valid_pool_date(date):
        logger.info(f"非交易日跳过涨停股池拉取: {date}")
        return []
    try:
        df = ak.stock_zt_pool_em(date=date)
    except TypeError:
        if raise_on_error:
            raise
        return []

    if df is None and raise_on_error:
        raise ValueError("东财涨停池未返回数据对象")
    if df is None or df.empty:
        logger.info(f"涨停股池为空: {date}")
        return []

    record = df.to_dict(orient="records")
    logger.info(f"涨停股池: {len(record)} 只 ({date})")
    return record


def get_dtgc_today(date: str = None, *, raise_on_error: bool = False) -> List[Dict[str, Any]]:
    """
    获取跌停股池数据

    参数:
        date: 交易日期，格式 YYYYMMDD，默认今日
        raise_on_error: 当 SDK 无法解析响应或未返回数据对象时抛出异常
    """
    if date is None:
        date = shanghai_now().strftime('%Y%m%d')
    if not _is_valid_pool_date(date):
        logger.info(f"非交易日跳过跌停股池拉取: {date}")
        return []
    try:
        df = ak.stock_zt_pool_dtgc_em(date=date)
    except TypeError:
        if raise_on_error:
            raise
        return []

    if df is None and raise_on_error:
        raise ValueError("东财跌停池未返回数据对象")
    if df is None or df.empty:
        return []

    record = df.to_dict(orient="records")
    logger.info(f"跌停股池: {len(record)} 只 ({date})")
    return record


def get_zbgc_today(date: str = None, *, raise_on_error: bool = False) -> List[Dict[str, Any]]:
    """
    获取炸板股池数据

    参数:
        date: 交易日期，格式 YYYYMMDD，默认今日
        raise_on_error: 当 SDK 无法解析响应或未返回数据对象时抛出异常
    """
    if date is None:
        date = shanghai_now().strftime('%Y%m%d')
    if not _is_valid_pool_date(date):
        logger.info(f"非交易日跳过炸板股池拉取: {date}")
        return []
    try:
        df = ak.stock_zt_pool_zbgc_em(date=date)
    except TypeError:
        if raise_on_error:
            raise
        return []

    if df is None and raise_on_error:
        raise ValueError("东财炸板池未返回数据对象")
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
