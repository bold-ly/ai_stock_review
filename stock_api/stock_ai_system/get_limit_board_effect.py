"""
获取打板效应数据（异步版）
数据来源: AKShare(昨日涨停池) + 东方财富全市场快照(今日行情)
"""
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List

import akshare as ak
import pandas as pd

from stock_ai_system.db_manager_async import get_async_db

logger = logging.getLogger(__name__)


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
            df = await asyncio.wait_for(
                asyncio.to_thread(ak.stock_zt_pool_previous_em, date=yesterday),
                timeout=10.0
            )
            if df is not None and not df.empty:
                # 排除一字板: 首次涨停时间 == '09:25:00'
                if "首次涨停时间" in df.columns:
                    df = df[df["首次涨停时间"] != "09:25:00"]
                codes = df["代码"].astype(str).tolist()
                logger.info(f"AKShare 昨日非一字涨停: {len(codes)} 只")
                return codes
        except Exception as e:
            if attempt < retry_count - 1:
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
    from trading_utils import is_trading_day, get_latest_closed_trading_day, shanghai_now
    now = shanghai_now()
    if not is_trading_day(now.date()):
        logger.info(f"当前 {now.date()} 非交易日，跳过实时打板效应拉取，回退最近交易日")
        return await db.get_limit_board_effect(
            trade_date=get_latest_closed_trading_day(now, cutoff_hour=9, cutoff_minute=25)
        )

    # ── Step 1: 获取昨日非一字涨停股票代码 ──────────────────
    yesterday_codes = await _fetch_yesterday_limit_up_pool(retry_count)
    if not yesterday_codes:
        logger.warning("未获取到昨日涨停股票列表，回退到 DB 历史数据")
        return await db.get_limit_board_effect()

    # ── Step 3: 通过东方财富全市场快照获取今日行情（替代 QMT）──
    from stock_ai_system.eastmoney_api import fetch_all_stocks_snapshot_cached
    snapshots = await fetch_all_stocks_snapshot_cached()
    if not snapshots:
        logger.error("全市场快照不可用，回退到 DB 历史数据")
        return await db.get_limit_board_effect()

    logger.info(f"全市场快照获取 {len(yesterday_codes)} 只昨日涨停股今日行情...")

    # ── Step 4: 计算涨跌幅并生成分布 ────────────────────────
    performance_list = []
    for code in yesterday_codes:
        snap = snapshots.get(code)
        if not snap:
            continue
        change_pct = snap.get("changePct", 0)
        # 如果是计算"今日开盘涨幅分布"，优先使用开盘价与昨收价计算
        open_p = snap.get("open", 0)
        pre_close = snap.get("preClose", 0)
        if open_p and pre_close:
            change_pct = (open_p - pre_close) / pre_close * 100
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
        if chg <= -10:
            distribution["down_10"] += 1
        elif chg <= -8:
            distribution["down_8"] += 1
        elif chg <= -6:
            distribution["down_6"] += 1
        elif chg <= -4:
            distribution["down_4"] += 1
        elif chg < 0:
            distribution["down_2"] += 1
        elif chg == 0:
            distribution["flat"] += 1
        elif chg <= 2:
            distribution["up_2"] += 1
        elif chg <= 4:
            distribution["up_4"] += 1
        elif chg <= 6:
            distribution["up_6"] += 1
        elif chg <= 8:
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
        "data_source": "东方财富+AKShare",
    }

    try:
        await db.save_limit_board_effect(result)
        logger.info("打板效应数据已异步保存到数据库")
    except Exception as e:
        logger.warning(f"保存打板效应数据失败: {e}")

    return result
