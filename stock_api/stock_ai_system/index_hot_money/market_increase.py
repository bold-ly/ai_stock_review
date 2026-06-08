"""
市场总涨幅 — 数据聚合

通过东方财富原生 API 获取行情数据，聚合计算：
- 区间涨幅、累计换手率、累计成交额
- 主力买入/卖出/净额、净流入天数
- 板块映射、龙虎榜上榜标记
"""
import asyncio
import time
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

from stock_ai_system.eastmoney_api import (
    fetch_all_stocks_snapshot,
    fetch_stocks_kline_batch,
    fetch_stocks_fund_flow_batch,
    fetch_lhb_stock_set,
)
from stock_ai_system.concept_map_cache import load_concept_map

logger = logging.getLogger(__name__)


# ── 交易日计算 ────────────────────────────────────────────────


def get_trading_days(base_date_str: str, count: int = 7) -> List[str]:
    """获取基准日期往前（含当前日）的 N 个交易日（排除周末）"""
    try:
        base_date = datetime.strptime(base_date_str, "%Y-%m-%d")
    except ValueError:
        base_date = datetime.now()

    dates = []
    current = base_date
    max_iter = 30
    while len(dates) < count and max_iter > 0:
        if current.weekday() < 5:  # Mon-Fri
            dates.append(current.strftime("%Y-%m-%d"))
        current -= timedelta(days=1)
        max_iter -= 1

    dates.reverse()  # 升序: 最早 → 最新
    return dates


# ── 指标计算 ──────────────────────────────────────────────────


def _calc_interval_metrics(klines: List[dict]) -> dict:
    """
    从 K 线数据计算区间指标

    返回: {increasePct, turnoverRate, volume}
    """
    if not klines:
        return {"increasePct": 0, "turnoverRate": 0, "volume": 0}

    first_close = klines[0]["close"]
    last_close = klines[-1]["close"]
    increase_pct = ((last_close / first_close) - 1) * 100 if first_close else 0
    turnover = sum(d["turnoverRate"] for d in klines)
    volume = sum(d["amount"] for d in klines)

    return {
        "increasePct": round(increase_pct, 2),
        "turnoverRate": round(turnover, 2),
        "volume": volume,
    }


def _calc_fund_flow_metrics(flows: List[dict]) -> dict:
    """
    从资金流向数据计算区间指标

    返回: {mainBuy, mainSell, netAmount, netInflowDays}
    单位: 亿元
    """
    main_buy = 0.0
    main_sell = 0.0
    net_days = 0

    for d in flows:
        net = d["mainNetInflow"]
        if net > 0:
            main_buy += net
            net_days += 1
        else:
            main_sell += net

    return {
        "mainBuy": round(main_buy / 1e8, 2),       # 亿
        "mainSell": round(main_sell / 1e8, 2),      # 亿 (负数)
        "netAmount": round((main_buy + main_sell) / 1e8, 2),
        "netInflowDays": net_days,
    }


# ── 主入口 ────────────────────────────────────────────────────


async def fetch_market_increase_data(
    date: str,
    days: int,
    sub_tab: str,
    db_manager=None,
) -> Dict[str, Any]:
    """
    获取市场总涨幅分析数据

    参数:
        date: 基准日期
        days: 统计周期 (5/10/30)
        sub_tab: 'increase' (市场涨幅) 或 'details' (市场详情)
        db_manager: 数据库管理器（用于板块映射）

    返回:
        {items: [...], dateRange: "start 至 end"}
    """
    start_time = time.time()

    # 1. 计算交易日范围
    trading_days = get_trading_days(date, count=days)
    if not trading_days:
        return {"items": [], "dateRange": date}
    start_date = trading_days[0]
    end_date = trading_days[-1]
    date_range_str = f"{start_date} 至 {end_date}"

    logger.info(f"市场涨幅聚合: date={date}, days={days}, 区间={date_range_str}, sub_tab={sub_tab}")

    # 2. 并行获取基础数据
    #    - 全A股快照
    #    - 龙虎榜上榜集合
    #    - 概念板块映射
    snapshots = await fetch_all_stocks_snapshot()
    lhb_codes = await fetch_lhb_stock_set(start_date, end_date)
    concept_map = load_concept_map()

    if not snapshots:
        logger.error("全A股快照获取失败，无法继续")
        return {"items": [], "dateRange": date_range_str}

    # 3. 筛选候选池: 取当日涨跌幅绝对值 > 1% 的股票，或最近成交活跃的
    #    目的是减少 K 线 API 调用量
    candidates = [
        code for code, info in snapshots.items()
        if abs(info["changePct"]) > 0.5 or info["turnoverRate"] > 3
    ]
    if len(candidates) < 100:
        # 候选太少，放宽条件取全部
        candidates = list(snapshots.keys())
    if len(candidates) > 500:
        # 候选太多，取涨跌幅绝对值前 500 名
        candidates = sorted(
            snapshots.keys(),
            key=lambda c: abs(snapshots[c]["changePct"]),
            reverse=True,
        )[:500]

    logger.info(f"候选池: {len(candidates)} 只 (全市场 {len(snapshots)} 只)")

    # 4. 并发拉取 K 线 → 计算区间指标
    kline_data = await fetch_stocks_kline_batch(candidates, start_date, end_date, max_workers=5)

    stock_metrics = {}
    for code, klines in kline_data.items():
        if not klines:
            continue
        snapshot = snapshots.get(code, {})
        interval = _calc_interval_metrics(klines)
        stock_metrics[code] = {
            "stockCode": code,
            "stockName": snapshot.get("name", ""),
            "increasePct": interval["increasePct"],
            "turnoverRate": interval["turnoverRate"],
            "volume": interval["volume"],
            "circulatingValue": snapshot.get("circulatingValue", 0),
        }

    if not stock_metrics:
        logger.warning("K线数据全部为空，回退到 Mock")
        return {"items": [], "dateRange": date_range_str}

    # 5. 按涨幅降序取 Top 50/100
    sorted_stocks = sorted(
        stock_metrics.values(),
        key=lambda x: x["increasePct"],
        reverse=True,
    )
    top_n = 100 if sub_tab == "details" else 50
    top_stocks = sorted_stocks[:top_n]

    if not top_stocks:
        logger.warning("无有效个股数据，回退到 Mock")
        return {"items": [], "dateRange": date_range_str}

    top_codes = [s["stockCode"] for s in top_stocks]

    logger.info(f"Top {len(top_stocks)} 涨幅个股 (涨幅范围: "
                f"{top_stocks[-1]['increasePct']:.1f}% ~ {top_stocks[0]['increasePct']:.1f}%)")

    # 6. 并发拉取资金流向 (仅 Top N，K线批次完成后稍等再发)
    logger.info("等待 3s 后拉取资金流向...")
    await asyncio.sleep(3)
    fund_flow_data = await fetch_stocks_fund_flow_batch(top_codes, max_workers=5)

    # 7. 组装最终数据
    items = []
    for rank, stock in enumerate(top_stocks, 1):
        code = stock["stockCode"]
        snapshot = snapshots.get(code, {})

        # 资金流指标
        flows = fund_flow_data.get(code, [])
        # 仅保留统计周期内的资金数据
        period_flows = [f for f in flows if start_date <= f["date"] <= end_date]
        ff = _calc_fund_flow_metrics(period_flows)

        # 板块映射
        concepts = concept_map.get(code, [])
        sector_name = concepts[0] if concepts else "其他"

        # 上榜标记
        appearances = "游资" if code in lhb_codes else "-"

        # 流通市值格式化
        circ_val = snapshot.get("circulatingValue", 0)
        circ_str = f"{circ_val / 1e8:.1f}亿" if circ_val else "-"

        # 区间成交格式化
        vol = stock["volume"]
        vol_str = f"{vol / 1e8:.1f}亿" if vol else "-"

        items.append({
            "rank": rank,
            "stockCode": code,
            "stockName": stock["stockName"],
            "sectorName": sector_name,
            "increasePct": f"{stock['increasePct']:+.2f}%",
            "mainBuy": f"{ff['mainBuy']:.1f}亿",
            "mainSell": f"{ff['mainSell']:.1f}亿",
            "netAmount": f"{ff['netAmount']:+.1f}亿",
            "turnoverRate": f"{stock['turnoverRate']:.2f}%",
            "volume": vol_str,
            "circulatingValue": circ_str,
            "appearances": appearances,
            "netInflowDays": ff["netInflowDays"],
        })

    elapsed = time.time() - start_time
    logger.info(f"市场涨幅聚合完成: {len(items)} 条, 耗时 {elapsed:.1f}s")

    return {
        "items": items,
        "dateRange": date_range_str,
    }
