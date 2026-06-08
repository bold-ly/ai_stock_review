"""
龙虎榜数据服务层 — 从 DB 或 AKShare 获取数据
"""
import os
import sys
from datetime import date, datetime
from typing import Optional, List, Dict, Any
import akshare as ak
import logging

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from stock_ai_system.get_lhb_data import save_lhb_data_to_db_async, get_lhb_data_from_db_async

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def get_lhb_data(
    start_date: str = None,
    end_date: str = "",
) -> Optional[List[Dict[str, Any]]]:
    """
    获取龙虎榜数据（先查 DB，无数据则调 AKShare）

    参数:
        start_date: 开始日期 (YYYYMMDD)，默认今天
        end_date:   结束日期 (YYYYMMDD)，为空时等于 start_date

    返回:
        龙虎榜记录列表
    """
    if start_date is None:
        start_date = datetime.now().strftime("%Y%m%d")
    if end_date == "":
        end_date = start_date

    lhb_data = await get_lhb_data_from_db_async(start_date, end_date)
    if not lhb_data:
        logger.info("数据库中无龙虎榜数据，调用 AKShare")
        try:
            df = ak.stock_lhb_detail_em(start_date, end_date)
        except TypeError:
            logger.info("AKShare 数据为空")
            return []
        records = df.to_dict(orient="records")
        await save_lhb_data_to_db_async(records)
        logger.info(f"已存储 {len(records)} 条龙虎榜数据到数据库")
        lhb_data = records

    return lhb_data


if __name__ == '__main__':
    import asyncio
    asyncio.run(get_lhb_data(start_date="20260508", end_date="20260508"))