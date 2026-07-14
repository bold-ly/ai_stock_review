"""
个股资金流向数据采集（akshare）

提供涨停池个股的主力净流入、超大单净流入等资金流向数据，
用于多题材连板晋级看板的盘口关键指标展示。

数据源: 东方财富个股资金流向排名 (stock_individual_fund_flow_rank)
"""
import logging
from typing import Dict, List, Optional, Any

logger = logging.getLogger(__name__)


def get_individual_fund_flow_rank(indicator: str = "今日") -> Optional[List[Dict[str, Any]]]:
    """
    获取个股资金流向排名（全市场 Top N）

    参数:
        indicator: "今日" / "3日" / "5日" / "10日"

    返回字段:
        代码, 名称, 最新价, 涨跌幅,
        主力净流入-净额, 主力净流入-净占比,
        超大单净流入-净额, 超大单净流入-净占比,
        大单净流入-净额, 大单净流入-净占比,
        中单净流入-净额, 中单净流入-净占比,
        小单净流入-净额, 小单净流入-净占比
    """
    try:
        import akshare as ak
        df = ak.stock_individual_fund_flow_rank(indicator=indicator)
        if df is None or df.empty:
            logger.info(f"个股资金流向排名为空 (indicator={indicator})")
            return []
        return df.to_dict(orient="records")
    except ImportError:
        logger.warning("akshare 未安装，跳过个股资金流向采集")
        return []
    except Exception as e:
        logger.warning(f"获取个股资金流向排名失败 (indicator={indicator}): {e}")
        return []


def get_fund_flow_for_codes(codes: List[str], indicator: str = "今日") -> Dict[str, Dict[str, Any]]:
    """
    对指定股票代码列表获取资金流向数据

    参数:
        codes: 股票代码列表，如 ['000001', '600992']
        indicator: 统计周期

    返回:
        {code: {mainNetInflow, superLargeNetInflow, largeNetInflow, changePct, ...}}
    """
    all_data = get_individual_fund_flow_rank(indicator=indicator)
    if not all_data:
        return {}

    code_set = {str(c).strip() for c in codes}
    result: Dict[str, Dict[str, Any]] = {}

    for item in all_data:
        code = str(item.get("代码", "")).strip()
        if code in code_set:
            result[code] = {
                "code": code,
                "name": str(item.get("名称", "")).strip(),
                "mainNetInflow": _safe_float(item.get("主力净流入-净额")),
                "mainNetInflowPct": _safe_float(item.get("主力净流入-净占比")),
                "superLargeNetInflow": _safe_float(item.get("超大单净流入-净额")),
                "superLargeNetInflowPct": _safe_float(item.get("超大单净流入-净占比")),
                "largeNetInflow": _safe_float(item.get("大单净流入-净额")),
                "largeNetInflowPct": _safe_float(item.get("大单净流入-净占比")),
                "changePct": _safe_float(item.get("涨跌幅")),
                "latestPrice": _safe_float(item.get("最新价")),
            }

    return result


def _safe_float(val, default: float = 0.0) -> float:
    """安全转换为 float"""
    if val is None or val == "-" or val == "":
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default
