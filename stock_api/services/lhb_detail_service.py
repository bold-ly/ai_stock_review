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

import asyncio
import json

from stock_ai_system.get_lhb_data import save_lhb_data_to_db_async, get_lhb_data_from_db_async

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def fetch_seats_for_record(record: Dict[str, Any], date_str: str) -> Dict[str, Any]:
    """获取单只股票的买卖营业部席位和最大买入金额"""
    symbol = str(record.get('代码', '')).zfill(6)
    if not symbol:
        return record

    buy_seats = []
    sell_seats = []
    max_buy_amount = 0.0

    try:
        # 获取买入席位
        buy_df = await asyncio.to_thread(
            ak.stock_lhb_stock_detail_em, symbol=symbol, date=date_str, flag='买入'
        )
        if buy_df is not None and not buy_df.empty:
            # 买入席位取前5
            buy_records = buy_df.head(5).to_dict(orient="records")
            buy_seats_raw = [r.get('买入营业部名称', r.get('营业部名称', r.get('交易营业部名称', ''))) for r in buy_records]
            buy_seats = list(dict.fromkeys([s for s in buy_seats_raw if s]))
            # 计算最大买入金额
            amounts = [float(r.get('买入金额', 0)) for r in buy_records if r.get('买入金额')]
            if amounts:
                max_buy_amount = max(amounts)

        # 获取卖出席位
        sell_df = await asyncio.to_thread(
            ak.stock_lhb_stock_detail_em, symbol=symbol, date=date_str, flag='卖出'
        )
        if sell_df is not None and not sell_df.empty:
            # 卖出席位取前5
            sell_records = sell_df.head(5).to_dict(orient="records")
            sell_seats_raw = [r.get('卖出营业部名称', r.get('营业部名称', r.get('交易营业部名称', ''))) for r in sell_records]
            sell_seats = list(dict.fromkeys([s for s in sell_seats_raw if s]))

    except Exception as e:
        logger.warning(f"获取 {symbol} 席位数据失败: {e}")

    # 将其加入到 record 中
    record['buy_seats'] = json.dumps(buy_seats, ensure_ascii=False) if buy_seats else '[]'
    record['sell_seats'] = json.dumps(sell_seats, ensure_ascii=False) if sell_seats else '[]'
    record['max_buy_amount'] = max_buy_amount
    return record


async def force_refresh_lhb_data(
    start_date: str,
    end_date: str = ""
) -> List[Dict[str, Any]]:
    """强制从 AKShare 获取最新的龙虎榜数据并存入数据库"""
    if end_date == "":
        end_date = start_date
        
    logger.info(f"强制拉取 {start_date} 至 {end_date} 龙虎榜数据")
    try:
        df = await asyncio.to_thread(ak.stock_lhb_detail_em, start_date, end_date)
    except TypeError:
        logger.info("AKShare 数据为空")
        return []
    except Exception as e:
        logger.error(f"AKShare 接口调用失败: {e}")
        return []
        
    if df is None or df.empty:
        logger.info("AKShare 数据为空")
        return []
        
    records = df.to_dict(orient="records")
    
    # 批量获取所有上榜股票的席位信息
    date_str = start_date.replace("-", "")
    tasks = [fetch_seats_for_record(rec, date_str) for rec in records]
    if tasks:
        records = await asyncio.gather(*tasks)

    await save_lhb_data_to_db_async(records)
    logger.info(f"已强制拉取并存储 {len(records)} 条龙虎榜数据到数据库")
    return records


async def get_lhb_data(
    start_date: str = None,
    end_date: str = "",
    force_refresh: bool = False
) -> Optional[List[Dict[str, Any]]]:
    """
    获取龙虎榜数据

    参数:
        start_date: 开始日期 (YYYYMMDD)，默认今天
        end_date:   结束日期 (YYYYMMDD)，为空时等于 start_date
        force_refresh: 是否强制从 AKShare 获取并覆盖本地数据库

    返回:
        龙虎榜记录列表
    """
    if start_date is None:
        start_date = datetime.now().strftime("%Y%m%d")
    if end_date == "":
        end_date = start_date

    from core.cache_utils import dashboard_cache
    cache_key = f"lhb_dedup_data_{start_date}_{end_date}"
    if not force_refresh:
        cached = dashboard_cache.get(cache_key)
        if cached is not None:
            return cached

    if force_refresh:
        lhb_data = await force_refresh_lhb_data(start_date, end_date)
    else:
        lhb_data = await get_lhb_data_from_db_async(start_date, end_date)
        if not lhb_data:
            logger.info("数据库中无龙虎榜数据，自动尝试从源头抓取")
            lhb_data = await force_refresh_lhb_data(start_date, end_date)

    # 去重处理，同一天的同一只股票只保留一行
    dedup_lhb_data = []
    seen_codes = set()
    for item in lhb_data:
        code = str(item.get('代码', ''))
        if code not in seen_codes:
            seen_codes.add(code)
            dedup_lhb_data.append(item)

    dashboard_cache.set(cache_key, dedup_lhb_data, ttl_seconds=30)
    return dedup_lhb_data


if __name__ == '__main__':
    import asyncio
    asyncio.run(get_lhb_data(start_date="20260508", end_date="20260508"))