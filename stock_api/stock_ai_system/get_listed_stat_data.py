"""
上榜统计数据获取与聚合模块

数据源:
  - stock_lhb_detail_em(start, end)  → 龙虎榜个股明细
  - stock_lhb_hyyyb_em(start, end)   → 活跃营业部 (机构/游资判别)

聚合输出: chart_data (板块环形图) + list_data (上榜频次明细表)
"""
import os
import sys
import logging
from datetime import datetime, timedelta
from collections import defaultdict
from typing import List, Dict, Any, Optional, Tuple

import akshare as ak

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)


# ── 交易日工具 ──────────────────────────────────────────────

_trade_calendar_cache: Optional[set] = None


def _get_trade_calendar() -> set:
    """获取 A 股交易日历 (缓存)"""
    global _trade_calendar_cache
    if _trade_calendar_cache is not None:
        return _trade_calendar_cache
    try:
        df = ak.tool_trade_date_hist_sina()
        _trade_calendar_cache = set(df["trade_date"].astype(str).tolist())
        logger.info(f"交易日历加载完成, {len(_trade_calendar_cache)} 个交易日")
    except Exception as e:
        logger.warning(f"交易日历加载失败: {e}, 使用日历天数估算")
        _trade_calendar_cache = set()
    return _trade_calendar_cache


def get_trade_dates_before(end_date: str, days: int) -> Tuple[str, str]:
    """
    计算统计周期的起止日期

    end_date: "YYYY-MM-DD" 或 "YYYYMMDD"
    days: 统计天数 (向前推 days 个交易日)

    返回: (start_date, end_date) 均为 "YYYYMMDD" 格式
    """
    end_str = end_date.replace("-", "").replace("/", "").strip()
    end_dt = datetime.strptime(end_str, "%Y%m%d")

    if days == 30:
        start_dt = end_dt - timedelta(days=35)
        return start_dt.strftime("%Y%m%d"), end_str

    calendar = _get_trade_calendar()
    if calendar:
        trade_dates = sorted(
            [d for d in calendar if d <= end_str],
            reverse=True
        )
        if len(trade_dates) >= days:
            return trade_dates[days - 1], end_str
        elif trade_dates:
            return trade_dates[-1], end_str

    calendar_days = int(days * 1.4) + 2
    start_dt = end_dt - timedelta(days=calendar_days)
    return start_dt.strftime("%Y%m%d"), end_str


# ── 数据拉取 ────────────────────────────────────────────────

def fetch_lhb_daily_detail(start_date: str, end_date: str) -> List[Dict[str, Any]]:
    """
    拉取龙虎榜个股明细

    调用: ak.stock_lhb_detail_em(start_date, end_date)
    返回: [{代码, 名称, 龙虎榜净买额, 上榜原因, ...}, ...]
    """
    logger.info(f"拉取龙虎榜明细: {start_date} ~ {end_date}")
    try:
        df = ak.stock_lhb_detail_em(start_date=start_date, end_date=end_date)
        if df is None or df.empty:
            logger.warning("龙虎榜明细为空")
            return []
        records = df.to_dict(orient="records")
        logger.info(f"龙虎榜明细: {len(records)} 条")
        return records
    except Exception as e:
        logger.error(f"拉取龙虎榜明细失败: {e}")
        return []


def fetch_yyb_list(start_date: str, end_date: str) -> List[Dict[str, Any]]:
    """
    拉取活跃营业部列表

    调用: ak.stock_lhb_hyyyb_em(start_date, end_date)
    返回: [{营业部名称, 上榜日, 买入个股数, 卖出个股数,
            买入总金额, 卖出总金额, 总买卖净额, 买入股票}, ...]
    """
    logger.info(f"拉取营业部列表: {start_date} ~ {end_date}")
    try:
        df = ak.stock_lhb_hyyyb_em(start_date=start_date, end_date=end_date)
        if df is None or df.empty:
            logger.warning("营业部列表为空")
            return []
        records = df.to_dict(orient="records")
        logger.info(f"营业部列表: {len(records)} 条")
        return records
    except Exception as e:
        logger.error(f"拉取营业部列表失败: {e}")
        return []


# ── 分类工具 ────────────────────────────────────────────────

def is_institution(yyb_name: str) -> bool:
    """判断营业部是否为机构席位"""
    return "机构专用" in str(yyb_name)


def build_name_code_map(detail_records: List[Dict]) -> Dict[str, str]:
    """从龙虎榜明细建立 股票名称→代码 映射"""
    mapping = {}
    for r in detail_records:
        name = str(r.get("名称", "")).strip()
        code = str(r.get("代码", "")).strip()
        if name and code:
            if name not in mapping:
                mapping[name] = code
    return mapping


# ── 板块映射 ────────────────────────────────────────────────

def get_stock_sector(code: str) -> str:
    """查询个股所属概念板块, 返回第一个匹配的概念名"""
    try:
        from db_manager import DatabaseManager
        db = DatabaseManager()
        concepts = db.get_stock_concept_map(code)
        if concepts:
            return list(concepts)[0]
    except Exception as e:
        logger.warning(f"板块映射查询失败 code={code}: {e}")
    return "未知板块"


# ── 核心聚合 ────────────────────────────────────────────────

def _aggregate_yyb_to_stocks(
    yyb_records: List[Dict],
    name_code_map: Dict[str, str],
) -> Dict[str, Dict[str, float]]:
    """
    将营业部数据拆解到个股

    返回: {stock_code: {"inst_net": float, "hot_net": float}}
    """
    stock_amounts: Dict[str, Dict[str, float]] = defaultdict(
        lambda: {"inst_net": 0.0, "hot_net": 0.0}
    )

    for row in yyb_records:
        yyb_name = str(row.get("营业部名称", ""))
        inst_flag = is_institution(yyb_name)
        key = "inst_net" if inst_flag else "hot_net"

        buy_stocks_str = str(row.get("买入股票", ""))
        buy_count = float(row.get("买入个股数", 0) or 0)
        sell_count = float(row.get("卖出个股数", 0) or 0)
        net_amount = float(row.get("总买卖净额", 0) or 0)
        buy_amount = float(row.get("买入总金额", 0) or 0)
        sell_amount = float(row.get("卖出总金额", 0) or 0)

        total_count = buy_count + sell_count
        if total_count <= 0 or net_amount == 0:
            continue

        buy_names = [n.strip() for n in buy_stocks_str.split() if n.strip()]

        per_stock_net = net_amount / total_count

        for sname in buy_names:
            code = name_code_map.get(sname)
            if code:
                stock_amounts[code][key] += per_stock_net

    return dict(stock_amounts)


def _aggregate_chart_data(
    stock_amounts: Dict[str, Dict[str, float]],
    code_sector_map: Dict[str, str],
) -> Dict[str, Any]:
    """
    按板块聚合环形图数据

    返回: {instTotal, hotTotal, instData: [{name, value}], hotData: [{name, value}]}
    """
    sector_inst: Dict[str, float] = defaultdict(float)
    sector_hot: Dict[str, float] = defaultdict(float)

    for code, amounts in stock_amounts.items():
        sector = code_sector_map.get(code, "未知板块")
        sector_inst[sector] += amounts.get("inst_net", 0)
        sector_hot[sector] += amounts.get("hot_net", 0)

    YI = 100_000_000

    def to_chart_data(sector_map: Dict[str, float]) -> tuple:
        total = sum(abs(v) for v in sector_map.values()) / YI
        data = sorted(
            [{"name": k, "value": round(v / YI, 2)} for k, v in sector_map.items() if abs(v) > 0],
            key=lambda x: abs(x["value"]),
            reverse=True,
        )
        return round(total, 2), data

    inst_total, inst_data = to_chart_data(sector_inst)
    hot_total, hot_data = to_chart_data(sector_hot)

    return {
        "instTotal": f"{inst_total:.2f}",
        "hotTotal": f"{hot_total:.2f}",
        "instData": inst_data,
        "hotData": hot_data,
    }


def _aggregate_list_data(
    detail_records: List[Dict],
    stock_amounts: Dict[str, Dict[str, float]],
    code_sector_map: Dict[str, str],
) -> List[Dict[str, Any]]:
    """
    聚合上榜频次明细表

    返回: [{id, stockCode, stockName, sector, listCount,
            instBuyCount, instSellCount, hotBuyCount, hotSellCount,
            lhbNetAmount, instNetAmount, hotNetAmount}, ...]
    """
    stock_info: Dict[str, Dict] = {}
    WAN = 10_000

    for row in detail_records:
        code = str(row.get("代码", "")).strip()
        name = str(row.get("名称", "")).strip()
        if not code:
            continue
        net_buy = float(row.get("龙虎榜净买额", 0) or 0)

        if code not in stock_info:
            stock_info[code] = {"name": name, "list_count": 0, "lhb_net": 0.0}
        stock_info[code]["list_count"] += 1
        stock_info[code]["lhb_net"] += net_buy

    result = []
    for idx, (code, info) in enumerate(stock_info.items()):
        amounts = stock_amounts.get(code, {"inst_net": 0.0, "hot_net": 0.0})
        inst_net = amounts.get("inst_net", 0)
        hot_net = amounts.get("hot_net", 0)

        sector = code_sector_map.get(code, "未知板块")

        inst_buy = 1 if inst_net > 0 else 0
        inst_sell = 1 if inst_net < 0 else 0
        hot_buy = 1 if hot_net > 0 else 0
        hot_sell = 1 if hot_net < 0 else 0

        result.append({
            "id": idx + 1,
            "stockCode": code,
            "stockName": info["name"],
            "sector": sector,
            "listCount": info["list_count"],
            "instBuyCount": inst_buy,
            "instSellCount": inst_sell,
            "hotBuyCount": hot_buy,
            "hotSellCount": hot_sell,
            "lhbNetAmount": round(info["lhb_net"] / WAN, 2),
            "instNetAmount": round(inst_net / WAN, 2),
            "hotNetAmount": round(hot_net / WAN, 2),
        })

    result.sort(key=lambda x: abs(x["lhbNetAmount"]), reverse=True)
    return result


# ── 主编排 ──────────────────────────────────────────────────

def compute_listed_stat(
    end_date: str,
    days: int,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    计算上榜统计全部数据

    参数:
        end_date: 截止日期 "YYYY-MM-DD" 或 "YYYYMMDD"
        days: 统计周期天数 (5, 10, 30)

    返回: (chart_data, list_data)
    """
    start_date, end_date_clean = get_trade_dates_before(end_date, days)
    logger.info(f"上榜统计计算: {start_date} ~ {end_date_clean} ({days}日)")

    detail = fetch_lhb_daily_detail(start_date, end_date_clean)
    yyb_list = fetch_yyb_list(start_date, end_date_clean)

    if not detail:
        logger.warning("龙虎榜明细为空, 返回空数据")
        return _empty_chart_data(), []

    name_code_map = build_name_code_map(detail)
    code_sector_map = {}
    for r in detail:
        code = str(r.get("代码", "")).strip()
        if code and code not in code_sector_map:
            code_sector_map[code] = get_stock_sector(code)

    stock_amounts = _aggregate_yyb_to_stocks(yyb_list, name_code_map)

    chart_data = _aggregate_chart_data(stock_amounts, code_sector_map)
    list_data = _aggregate_list_data(detail, stock_amounts, code_sector_map)

    logger.info(
        f"上榜统计完成: chart板块数 inst={len(chart_data['instData'])} "
        f"hot={len(chart_data['hotData'])}, list个股数={len(list_data)}"
    )
    return chart_data, list_data


def _empty_chart_data() -> Dict[str, Any]:
    return {
        "instTotal": "0.00",
        "hotTotal": "0.00",
        "instData": [],
        "hotData": [],
    }
