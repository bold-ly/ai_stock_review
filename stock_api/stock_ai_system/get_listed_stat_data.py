"""
上榜统计数据获取与聚合模块

数据源:
  - stock_lhb_detail_em(start, end)        → 龙虎榜个股明细 (总量)
  - stock_lhb_jgstatistic_em(symbol)       → 机构席位追踪 (机构净买额/次数)

聚合输出: chart_data (板块环形图) + list_data (上榜频次明细表)
"""
import os
import json
import logging
from datetime import datetime, timedelta
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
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
        _trade_calendar_cache = set(
            d.replace("-", "").replace("/", "").strip()
            for d in df["trade_date"].astype(str).tolist()
        )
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


def fetch_institution_data() -> Dict[str, Dict[str, float]]:
    """
    拉取机构席位追踪数据

    调用: ak.stock_lhb_jgstatistic_em(symbol="近一月")
    返回: {股票代码: {"inst_net": 机构净买额, "inst_buy": 机构买入次数, "inst_sell": 机构卖出次数}}
    """
    logger.info("拉取机构席位追踪数据 (近一月)")
    try:
        df = ak.stock_lhb_jgstatistic_em(symbol="近一月")
        if df is None or df.empty:
            logger.warning("机构席位追踪数据为空")
            return {}
        result = {}
        for _, row in df.iterrows():
            code = str(row.get("代码", "")).strip()
            if not code:
                continue
            result[code] = {
                "inst_net": float(row.get("机构净买额", 0) or 0),
                "inst_buy": int(row.get("机构买入次数", 0) or 0),
                "inst_sell": int(row.get("机构卖出次数", 0) or 0),
            }
        logger.info(f"机构席位追踪: {len(result)} 只股票")
        return result
    except Exception as e:
        logger.error(f"拉取机构席位追踪数据失败: {e}")
        return {}


# ── 板块映射 ────────────────────────────────────────────────

_sector_cache: Optional[Dict[str, str]] = None
_industry_cache: Optional[Dict[str, str]] = None

# 杂质/宽泛概念（属于交易统计、宽基指数、风格指数、资金持仓标签，非实质产业板块）
JUNK_CONCEPTS = {
    "融资融券", "深股通", "沪股通", "昨日涨停", "昨日触板", "富时罗素", "MSCI中国",
    "标普道琼斯A股", "转债标的", "破净股", "微盘股", "低价股", "证金持股", "央企国企改革",
    "国企改革", "地方国企改革", "预盈预增", "预亏预减", "股权激励", "机构重仓", "社保重仓",
    "QFII重仓", "基金重仓", "百元股", "次新股", "注册制次新股", "送转填权", "昨日连板",
    "昨日连板_含一字", "连板池", "创业成份", "深成500", "沪深300", "中证500", "上证180",
    "上证380", "科创50", "科创100", "北证50", "标准普尔", "中字头", "AH股", "一带一路",
    "最近多板", "昨日打二板以上表现", "昨日首板表现", "昨日涨停_含一字", "昨日换手连板",
    "基金减仓", "基金增仓", "保险新进", "社保新进", "高股息", "微盘股", "中特估",
    "北京板块", "广东板块", "浙江板块", "江苏板块", "上海板块", "山东板块", "深圳特区",
    "创业板综", "深证综指", "上证综指", "大盘成长", "大盘价值", "中盘成长", "中盘价值",
    "小盘成长", "小盘价值", "茅指数", "宁组合", "核心资产", "2026中报预增", "2026年报预增",
    "2026三季报预增", "2026一季报预增"
}


def _load_industry_map() -> Dict[str, str]:
    """加载行业映射缓存 (东财行业分类)"""
    global _industry_cache
    if _industry_cache is not None:
        return _industry_cache
    cache_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "cache", "stock_industry_map.json")
    if os.path.exists(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            _industry_cache = data.get("map", {})
            return _industry_cache
        except Exception as e:
            logger.warning(f"加载行业映射缓存失败: {e}")
    return {}


def _load_sector_map() -> Dict[str, str]:
    """全量加载股票→板块映射 (融合实质概念 + 行业兜底)"""
    global _sector_cache
    if _sector_cache is not None and len(_sector_cache) > 0:
        return _sector_cache
    try:
        from stock_ai_system.concept_map_cache import load_concept_map
        raw_concepts = load_concept_map(allow_stale=True)
        industry_map = _load_industry_map()

        _sector_cache = {}
        all_codes = set(raw_concepts.keys()) | set(industry_map.keys())
        for code in all_codes:
            concepts = raw_concepts.get(code, [])
            chosen_concept = None
            if concepts:
                for c in concepts:
                    if c not in JUNK_CONCEPTS:
                        chosen_concept = c
                        break

            # 优先级: 实质概念 > 官方行业分类 > 首个概念标签 > 未知板块
            if chosen_concept:
                _sector_cache[code] = chosen_concept
            elif code in industry_map:
                _sector_cache[code] = industry_map[code]
            elif concepts:
                _sector_cache[code] = concepts[0]
            else:
                _sector_cache[code] = "未知板块"

        logger.info(
            f"板块映射加载完成: {_sector_cache and len(_sector_cache)} 只股票 "
            f"(概念源: {len(raw_concepts)}, 行业源: {len(industry_map)})"
        )
    except Exception as e:
        logger.warning(f"板块映射加载失败: {e}")
        _sector_cache = None
    return _sector_cache or {}


def get_stock_sector(code: str) -> str:
    """查询个股所属概念板块（支持可转债识别与行业降级）"""
    if code.startswith(("11", "12")):
        return "可转债"
    mapping = _load_sector_map()
    sector = mapping.get(code)
    if sector and sector != "未知板块":
        return sector
    ind_map = _load_industry_map()
    if code in ind_map:
        return ind_map[code]
    return "未知板块"


# ── 核心聚合 ────────────────────────────────────────────────

def _aggregate_chart_data(
    inst_lookup: Dict[str, Dict[str, float]],
    code_sector_map: Dict[str, str],
    detail_records: List[Dict],
) -> Dict[str, Any]:
    """
    按板块聚合环形图数据

    inst_lookup: {code: {"inst_net": ..., "inst_buy": ..., "inst_sell": ...}}
    返回: {instTotal, hotTotal, instData: [{name, value}], hotData: [{name, value}]}
    """
    sector_inst: Dict[str, float] = defaultdict(float)
    sector_hot: Dict[str, float] = defaultdict(float)

    for row in detail_records:
        code = str(row.get("代码", "")).strip()
        if not code:
            continue
        lhb_net = float(row.get("龙虎榜净买额", 0) or 0)
        inst_net = inst_lookup.get(code, {}).get("inst_net", 0)
        hot_net = lhb_net - inst_net

        sector = code_sector_map.get(code, "未知板块")
        sector_inst[sector] += inst_net
        sector_hot[sector] += hot_net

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
    inst_lookup: Dict[str, Dict[str, float]],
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
        inst = inst_lookup.get(code, {})
        inst_net = inst.get("inst_net", 0)
        lhb_net = info["lhb_net"]
        hot_net = lhb_net - inst_net

        sector = code_sector_map.get(code, "未知板块")

        inst_buy = inst.get("inst_buy", 0)
        inst_sell = inst.get("inst_sell", 0)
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
            "lhbNetAmount": round(lhb_net / WAN, 2),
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

    # 并行拉取: 龙虎榜明细 + 机构席位追踪
    with ThreadPoolExecutor(max_workers=2) as executor:
        future_detail = executor.submit(fetch_lhb_daily_detail, start_date, end_date_clean)
        future_inst = executor.submit(fetch_institution_data)
        detail = future_detail.result()
        inst_lookup = future_inst.result()

    if not detail:
        logger.warning("龙虎榜明细为空, 返回空数据")
        return _empty_chart_data(), []

    # 板块映射
    code_sector_map = {}
    for r in detail:
        code = str(r.get("代码", "")).strip()
        if code and code not in code_sector_map:
            code_sector_map[code] = get_stock_sector(code)

    # 聚合
    chart_data = _aggregate_chart_data(inst_lookup, code_sector_map, detail)
    list_data = _aggregate_list_data(detail, inst_lookup, code_sector_map)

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
