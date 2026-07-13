# 添加stock_ai_system路径
import os
import sys
from datetime import datetime
from typing import List, Dict, Any
import logging
from fastapi import HTTPException

from stock_ai_system.get_zt_data import get_ztgc_today, get_zbgc_today, get_dtgc_today

current_dir = os.path.dirname(__file__)
stock_ai_system_path = os.path.join(current_dir, '../stock_ai_system')
sys.path.insert(0, os.path.abspath(stock_ai_system_path))

from models.daily_funds import (
    LimitUpRawData,
    BrokenLimitUpRawData,
    LimitDownRawData,
    DailyFundsListItem,
    DailyFundsStockCard,
    format_time
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def check_trading_time() -> None:
    """
    检查指定日期是否为非交易时段。若是，抛出 "非交易时段" 异常。
    （保留旧函数签名以兼容其他调用方，但不再使用）
    """
    now = datetime.now()
    if now.hour < 9 or (now.hour == 9 and now.minute < 25):
        raise HTTPException(status_code=400, detail="非交易时段")


def get_trading_status() -> dict:
    """
    返回交易时段状态，不再抛出异常。
    调用方可据此决定是展示空状态还是正常渲染。
    """
    now = datetime.now()
    is_trading = not (now.hour < 9 or (now.hour == 9 and now.minute < 25))
    return {
        "is_trading": is_trading,
        "error_code": None if is_trading else "NON_TRADING_TIME",
        "message": "" if is_trading else "当前非交易时段，数据将在开盘后更新",
    }


def get_daily_funds_raw_data(type_str: str) -> List[Dict[str, Any]]:
    """
    根据日期和类型获取 AkShare 原始板块数据。如果请求出错或无网，且日期为 20260417，使用保底 mock 数据。
    """
    status = get_trading_status()
    if not status["is_trading"]:
        return []  # 非交易时段返回空数据，由路由层处理友好提示

    try:
        if type_str == 'limit-up':
            df = get_ztgc_today()
        elif type_str == 'crack':
            df = get_zbgc_today()
        elif type_str == 'limit-down':
            df = get_dtgc_today()
        else:
            return []

        if not df:
            return []

        # 转换为记录字典格式
        return df
    except Exception as e:
        logger.exception(f"获取 AkShare {type_str} 数据发生异常: {e}")
        raise HTTPException(status_code=500, detail="网络错误")


def get_daily_sectors(type_str: str) -> List[Dict[str, Any]]:
    """
    获取板块行业统计，用于展示中间面板的行业 tags
    """
    records = get_daily_funds_raw_data(type_str)
    
    # 按所属行业统计数量
    counts = {}
    for r in records:
        ind = r.get("所属行业") or r.get("行业") or "其他"
        counts[ind] = counts.get(ind, 0) + 1

    # 排序，取前 15 个行业
    sorted_industries = sorted(counts.items(), key=lambda x: x[1], reverse=True)[:15]

    # 格式化前端所需 id: '{type}:{industry_name}' (方便无状态地传递 type)
    tags = []
    for idx, (ind, cnt) in enumerate(sorted_industries):
        tags.append({
            "id": f"{type_str}:{ind}",
            "name": ind,
            "count": cnt
        })
    return tags


def get_daily_sector_stocks(sector_id: str) -> List[DailyFundsStockCard]:
    """
    获取某行业下的个股卡片预览
    """
    # 解析 sector_id e.g. "limit-up:光学光电"
    if ":" in sector_id:
        type_str, industry_name = sector_id.split(":", 1)
    else:
        type_str = "limit-up"
        industry_name = sector_id

    records = get_daily_funds_raw_data(type_str)
    
    # 筛选该行业下的个股
    filtered_records = []
    for r in records:
        ind = r.get("所属行业") or r.get("行业") or "其他"
        if ind == industry_name:
            filtered_records.append(r)

    # 映射为 DailyFundsStockCard
    cards = []
    for r in filtered_records:
        code = r.get("代码") or r.get("stock_code") or ""
        name = r.get("名称") or r.get("stock_name") or ""
        
        # 提取时间
        if type_str == 'limit-up':
            time_val = format_time(r.get("最后封板时间") or r.get("首次封板时间"))
        elif type_str == 'crack':
            time_val = format_time(r.get("首次封板时间"))
        else:
            time_val = format_time(r.get("最后封板时间"))

        price_val = f"{r.get('最新价') or 0:.2f}"
        
        circ_cap = r.get("流通市值") or 0
        value_val = f"{circ_cap / 1e8:.2f}亿" if circ_cap else "-"

        cards.append(DailyFundsStockCard(
            id=code,
            code=code,
            name=name,
            time=time_val,
            price=price_val,
            value=value_val
        ))

    return cards


def get_daily_list(type_str: str) -> List[DailyFundsListItem]:
    """
    获取某个类型下全量标准化数据项列表 (支持分页)
    """
    records = get_daily_funds_raw_data(type_str)
    
    items = []
    for idx, r in enumerate(records):
        try:
            if type_str == 'limit-up':
                raw_dto = LimitUpRawData(**r)
                item_dto = DailyFundsListItem.from_limit_up(idx + 1, raw_dto)
            elif type_str == 'crack':
                raw_dto = BrokenLimitUpRawData(**r)
                item_dto = DailyFundsListItem.from_broken_limit_up(idx + 1, raw_dto)
            elif type_str == 'limit-down':
                raw_dto = LimitDownRawData(**r)
                item_dto = DailyFundsListItem.from_limit_down(idx + 1, raw_dto)
            else:
                continue
            items.append(item_dto)
        except Exception as e:
            logger.exception(f"解析 {type_str} 行记录 DTO 失败: {r}, 错误: {e}")
            continue

    return items