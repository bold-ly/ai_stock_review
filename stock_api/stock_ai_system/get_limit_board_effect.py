"""
获取打板效应数据（异步版）
数据来源: AKShare(昨日涨停池) + QMT(今日实时行情)
"""
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List

import akshare as ak
import pandas as pd

from db_manager_async import get_async_db

logger = logging.getLogger(__name__)

# QMT symbol 转换: 6位代码 → xtdata 格式
try:
    from xtquant import xtdata
except ImportError:
    xtdata = None


def _ak_code_to_qmt(code: str) -> str:
    """将 AKShare 6位代码转为 QMT symbol 格式"""
    code = str(code).zfill(6)
    if code.startswith("8") or code.startswith("4"):
        return f"{code}.BJ"
    elif code.startswith("6") or code.startswith("11"):
        return f"{code}.SH"
    else:
        return f"{code}.SZ"


def _is_trading_time() -> bool:
    """判断当前是否在 A 股连续竞价时段（9:30-15:00）"""
    now = datetime.now()
    if now.weekday() >= 5:
        return False
    minutes = now.hour * 60 + now.minute
    return 570 <= minutes <= 900  # 9:30 ~ 15:00


async def _fetch_yesterday_limit_up_pool(retry_count: int = 3) -> List[str]:
    """
    获取昨日非一字涨停股票代码列表（优先读 DB，无则调 AKShare）
    """
    db = get_async_db()
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")

    # 1. 尝试从 limit_up_stocks 表读取昨日涨停股（board_count=1, 非一字）
    from dateutil.parser import parse as parse_date
    try:
        yesterday_date = (datetime.now() - timedelta(days=1)).date()
        stocks = await db.get_limit_up_stocks(trade_date=yesterday_date)
        if stocks:
            # 过滤一字板: 首次涨停时间=09:25 且开盘即涨停 → 排除
            codes = []
            for s in stocks:
                first_time = str(s.get("first_limit_time", ""))
                if first_time != "09:25:00":
                    codes.append(str(s.get("code", "")))
            if codes:
                logger.info(f"从 DB 读取昨日非一字涨停: {len(codes)} 只")
                return codes
    except Exception as e:
        logger.warning(f"从 DB 读取昨日涨停股失败: {e}")

    # 2. DB 无数据，调用 AKShare
    logger.info("AKShare 拉取昨日涨停池...")
    for attempt in range(retry_count):
        try:
            df = ak.stock_zt_pool_previous_em(date=yesterday)
            if df is not None and not df.empty:
                # 排除一字板: 首次涨停时间 == '09:25:00'
                if "首次涨停时间" in df.columns:
                    df = df[df["首次涨停时间"] != "09:25:00"]
                codes = df["代码"].astype(str).tolist()
                logger.info(f"AKShare 昨日非一字涨停: {len(codes)} 只")
                return codes
        except Exception as e:
            if attempt < retry_count - 1:
                import asyncio
                await asyncio.sleep(2 * (attempt + 1))
            else:
                logger.error(f"AKShare 获取昨日涨停池失败: {e}")

    return []


async def get_limit_board_effect(retry_count: int = 3) -> Optional[Dict[str, Any]]:
    """
    获取打板效应数据（异步版）
    - 昨日涨停池: AKShare（全天不变，DB 缓存优先）
    - 今日行情: QMT xtdata.get_full_tick（本地实时）
    - 保存: db_manager_async
    """
    db = get_async_db()

    # ── Step 1: 盘前不拉今日行情 ──────────────────────────
    if not _is_trading_time():
        logger.info("非交易时段，从 DB 读取最新打板效应数据")
        return await db.get_limit_board_effect()

    # ── Step 2: 获取昨日非一字涨停股票代码 ──────────────────
    yesterday_codes = await _fetch_yesterday_limit_up_pool(retry_count)
    if not yesterday_codes:
        logger.warning("未获取到昨日涨停股票列表，回退到 DB 历史数据")
        return await db.get_limit_board_effect()

    # ── Step 3: 通过 QMT 获取今日实时行情 ───────────────────
    if xtdata is None:
        logger.error("xtquant 不可用，回退到 DB 历史数据")
        return await db.get_limit_board_effect()

    qmt_symbols = [_ak_code_to_qmt(c) for c in yesterday_codes]
    logger.info(f"QMT 获取 {len(qmt_symbols)} 只股票的今日行情...")

    try:
        ticks = xtdata.get_full_tick(qmt_symbols)
    except Exception as e:
        logger.error(f"QMT get_full_tick 失败: {e}")
        return await db.get_limit_board_effect()

    if not ticks:
        logger.warning("QMT 返回空数据")
        return await db.get_limit_board_effect()

    # ── Step 4: 计算涨跌幅并生成分布 ────────────────────────
    today = datetime.now().strftime("%Y%m%d")

    performance_list = []
    for code in yesterday_codes:
        symbol = _ak_code_to_qmt(code)
        tick = ticks.get(symbol)
        if not tick:
            continue
        last_price = tick.get("lastPrice", 0)
        pre_close = tick.get("lastClose", 0)
        if pre_close <= 0:
            continue
        change_pct = (last_price - pre_close) / pre_close * 100
        performance_list.append({"code": code, "change_pct": change_pct})

    if not performance_list:
        logger.warning("QMT 数据中未找到昨日涨停股")
        return await db.get_limit_board_effect()

    df_perf = pd.DataFrame(performance_list)

    # ── Step 5: 统计分析 ────────────────────────────────────
    non_yizi_count = len(yesterday_codes)

    # 分布区间
    distribution = {
        "down_10": 0, "down_8": 0, "down_6": 0, "down_4": 0, "down_2": 0,
        "flat": 0,
        "up_2": 0, "up_4": 0, "up_6": 0, "up_8": 0, "up_10": 0,
    }

    for _, row in df_perf.iterrows():
        chg = row["change_pct"]
        if chg < -10:
            distribution["down_10"] += 1
        elif chg < -8:
            distribution["down_8"] += 1
        elif chg < -6:
            distribution["down_6"] += 1
        elif chg < -4:
            distribution["down_4"] += 1
        elif chg < -2:
            distribution["down_2"] += 1
        elif chg < 0:
            distribution["flat"] += 1
        elif chg < 2:
            distribution["up_2"] += 1
        elif chg < 4:
            distribution["up_4"] += 1
        elif chg < 6:
            distribution["up_6"] += 1
        elif chg < 8:
            distribution["up_8"] += 1
        else:
            distribution["up_10"] += 1

    # 成功率（今日上涨的比例）
    success_count = int((df_perf["change_pct"] > 0).sum())
    total_count = len(df_perf)
    success_rate = (success_count / total_count * 100) if total_count > 0 else 0

    # 盈利率（平均涨跌幅）
    profit_rate = float(df_perf["change_pct"].mean())

    # 综合评分: 成功率 * 0.6 + (盈利率/10 * 100) * 0.4
    comprehensive_score = success_rate * 0.6 + (profit_rate / 10 * 100) * 0.4
    comprehensive_score = max(0.0, min(100.0, comprehensive_score))

    logger.info(
        f"打板效应: 昨日非一字涨停={non_yizi_count}, "
        f"成功率={success_rate:.2f}%, 盈利率={profit_rate:.2f}%, 评分={comprehensive_score:.1f}"
    )

    # ── Step 6: 构造结果并异步入库 ──────────────────────────
    result = {
        "non_yizi_count": non_yizi_count,
        "success_rate": round(success_rate, 2),
        "profit_rate": round(profit_rate, 2),
        "comprehensive_score": round(comprehensive_score, 1),
        "dist_down_10": distribution["down_10"],
        "dist_down_8": distribution["down_8"],
        "dist_down_6": distribution["down_6"],
        "dist_down_4": distribution["down_4"],
        "dist_down_2": distribution["down_2"],
        "dist_flat": distribution["flat"],
        "dist_up_2": distribution["up_2"],
        "dist_up_4": distribution["up_4"],
        "dist_up_6": distribution["up_6"],
        "dist_up_8": distribution["up_8"],
        "dist_up_10": distribution["up_10"],
        "success_count": success_count,
        "total_count": total_count,
        "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "data_source": "QMT+AKShare",
    }

    try:
        await db.save_limit_board_effect(result)
        logger.info("打板效应数据已异步保存到数据库")
    except Exception as e:
        logger.warning(f"保存打板效应数据失败: {e}")

    return result
