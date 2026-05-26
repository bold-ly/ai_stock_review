"""
严重异动监控 — 东方财富数据采集
数据源:
  - 异动频率榜: https://dycalchis.eastmoney.com/price-anomaly/count
  - 重点监控池: https://datacenter.eastmoney.com/securities/api/data/v1/get
"""
import requests
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta

import akshare as ak
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

RADAR_RANK_API = "https://dycalchis.eastmoney.com/price-anomaly/count"
MONITOR_POOL_API = "https://datacenter.eastmoney.com/securities/api/data/v1/get"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/148.0.0.0 Safari/537.36 Edg/148.0.0.0",
}
COOKIES = {
    "qgqp_b_id": "667288b63c35daa03558164571aa4ac3",
    "st_nvi": "hZJCT-hMWYRIPsFoDw98i570e",
    "st_si": "76278108293211",
    "st_psi": "20260525144233468-113807304294-3261013373",
    "st_asi": "20260525144138157-119122913307-1562396536-vip.yzydtx.dcyd.fqdj-2",
    "st_pvi": "04990917919706",
}

# UNUSUAL_TYPE 中文映射（后续确认触发条件后再调整）
UNUSUAL_TYPE_MAP = {
    "001": "异常波动",
    "002": "严重异常波动",
}


def _parse_price(val) -> Optional[float]:
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def _parse_date(val) -> str:
    """截取日期部分 YYYY-MM-DD，空值返回空字符串"""
    if not val:
        return ""
    return str(val)[:10]


# ======================== 异动频率榜 ========================

def fetch_radar_rank_from_api(
    page_size: int = 200,
    page_no: int = 1,
    sort_key: int = 0,
    sort_dir: int = 0,
) -> Optional[Dict[str, Any]]:
    """从东方财富接口获取异动频率榜原始数据"""
    params = {
        "team": "h5",
        "product": "EastMoney",
        "client": "WAP",
        "version": "9001",
        "name": "WAP",
        "user": "12",
        "pageSize": page_size,
        "pageNo": page_no,
        "sortKey": sort_key,
        "sortDir": sort_dir,
    }
    try:
        resp = requests.get(RADAR_RANK_API, params=params, headers=HEADERS, cookies=COOKIES, timeout=15)
        resp.raise_for_status()
        data = resp.json()
        if data.get("result") != 0:
            logger.warning(f"东方财富异动频率榜接口返回异常: {data.get('msg')}")
            return None
        return data
    except requests.RequestException as e:
        logger.error(f"请求异动频率榜失败: {e}")
        return None
    except ValueError as e:
        logger.error(f"解析异动频率榜JSON失败: {e}")
        return None


def transform_radar_rank(api_data: Dict[str, Any]) -> List[Dict[str, Any]]:
    """将东方财富API原始数据转换为前端所需格式"""
    records = api_data.get("data") or []
    trade_date = str(api_data.get("date", ""))

    result = []
    for idx, item in enumerate(records):
        result.append({
            "rank": idx + 1,
            "code": item.get("c", ""),
            "name": item.get("n", ""),
            "gain": _parse_price(item.get("a")),
            "price": _parse_price(item.get("p")),
            "maxDeviation": _parse_price(item.get("x")),
            "abnormalCount": item.get("t", 0),
            "market": item.get("m", 0),
            "statDays": item.get("d", 0),
            "tradeDate": trade_date,
        })
    return result


# ======================== 重点监控池 ========================

def fetch_monitor_pool_from_api(unusual_type: str = "002") -> Optional[Dict[str, Any]]:
    """
    从东方财富接口获取重点监控证券数据（全部页）

    参数:
        unusual_type: "001"=异常波动, "002"=严重异常波动
    """
    all_data = []
    page_no = 1

    while True:
        params = {
            "pageNumber": page_no,
            "pageSize": "50",
            "sortTypes": "-1,-1",
            "sortColumns": "NOTICE_DATE,END_DATE",
            "source": "SECURITIES",
            "client": "APP",
            "reportName": "RPT_APP_UNUSUALBASIC",
            "columns": "SECUCODE,SECURITY_CODE,SECURITY_NAME_ABBR,UNUSUAL_TYPE,START_DATE,END_DATE,INFO_CODE,NOTICE_DATE,UNUSUAL_REASON,UNUSUAL_REASON_TYPE,MRAKET_TYPE,PREDICT_START_DATE,PREDICT_END_DATE,IS_HIS",
            "filter": f'(UNUSUAL_TYPE="{unusual_type}")(IS_HIS="1")',
            "v": "05474366780167972",
        }
        try:
            resp = requests.get(MONITOR_POOL_API, params=params, headers=HEADERS, timeout=15)
            resp.raise_for_status()
            body = resp.json()
            if not body.get("success"):
                logger.warning(f"重点监控池接口返回失败")
                break

            result = body.get("result") or {}
            page_data = result.get("data") or []
            all_data.extend(page_data)

            total_pages = result.get("pages", 1)
            if page_no >= total_pages:
                break
            page_no += 1

        except requests.RequestException as e:
            logger.error(f"请求重点监控池失败: {e}")
            return None
        except ValueError as e:
            logger.error(f"解析重点监控池JSON失败: {e}")
            return None

    return {"data": all_data, "total": len(all_data)}


def transform_monitor_pool(api_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    将重点监控池API数据转换为前端格式
    字段映射: SECURITY_CODE→code, SECURITY_NAME_ABBR→name,
             PREDICT_START_DATE~PREDICT_END_DATE→监控区间,
             UNUSUAL_TYPE→status
    """
    records = api_data.get("data") or []

    items = []
    for r in records:
        start_date = _parse_date(r.get("PREDICT_START_DATE"))
        end_date = _parse_date(r.get("PREDICT_END_DATE"))
        unusual_type = r.get("UNUSUAL_TYPE", "")
        status = UNUSUAL_TYPE_MAP.get(unusual_type, "异常波动")

        items.append({
            "code": r.get("SECURITY_CODE", ""),
            "name": r.get("SECURITY_NAME_ABBR", ""),
            "startDate": start_date,
            "endDate": end_date,
            "status": status,
        })

    return {
        "total": api_data.get("total", len(items)),
        "list": items,
    }


# ======================== 严重偏离监控卡片 ========================

# 基准指数映射（根据股票代码前缀）
BENCHMARK_INDEX_MAP = {
    "00": "sz399107",   # 深证A指
    "30": "sz399102",   # 创业板综
    "60": "sh000002",   # 上证A指
    "68": "sh000688",   # 科创50
}

# 严重异常波动规则阈值
SEVERE_RULES = [
    (10, 100, -50),    # 10日偏离 +100%/-50%
    (30, 200, -70),    # 30日偏离 +200%/-70%
]


def _get_benchmark_index(code: str) -> str:
    """根据股票代码前缀确定基准指数"""
    for prefix, idx in BENCHMARK_INDEX_MAP.items():
        if code.startswith(prefix):
            return idx
    return "sh000001"


def _calc_window_days(start_date_str: str) -> int:
    """
    计算异常窗口交易日数：从 start_date 到今天的交易日天数
    """
    if not start_date_str:
        return 10
    try:
        start_dt = datetime.strptime(start_date_str[:10], "%Y-%m-%d")
        today = datetime.now()

        # 获取交易日历
        trade_cal = ak.tool_trade_date_hist_sina()
        trade_dates = set()
        for _, row in trade_cal.iterrows():
            trade_dates.add(str(row["trade_date"])[:10])

        count = 0
        current = start_dt + timedelta(days=1)  # 从次日开始
        while current <= today:
            if current.strftime("%Y-%m-%d") in trade_dates:
                count += 1
            current += timedelta(days=1)
        return count
    except Exception as e:
        logger.warning(f"计算交易日数失败: {e}")
        # 回退：估算 (日历天数 × 5/7)
        try:
            days = (datetime.now() - datetime.strptime(start_date_str[:10], "%Y-%m-%d")).days
            return max(1, int(days * 5 / 7))
        except Exception:
            return 10


def _calc_stock_metrics(code: str, start_date: str, end_date: str, idx_symbol: str) -> Optional[Dict[str, Any]]:
    """
    对单只股票计算：今日涨跌、区间偏离、异动涨幅
    含重试机制 + 请求间隔，避免触发反爬限流

    返回:
        {todayChange, rangeDeviation, abnormalGain} 或 None
    """
    import time

    if not start_date:
        start_date = (datetime.now() - timedelta(days=10)).strftime("%Y%m%d")
    else:
        start_date = start_date[:10].replace("-", "")
    if not end_date:
        end_date = datetime.now().strftime("%Y%m%d")
    else:
        end_date = end_date[:10].replace("-", "")

    # 拉取个股 K 线（带重试）
    df_stock = None
    for attempt in range(3):
        try:
            time.sleep(0.5)  # 请求间隔，避免反爬
            df_stock = ak.stock_zh_a_hist(symbol=code, period="daily",
                                          start_date=start_date, end_date=end_date)
            if df_stock is not None and not df_stock.empty:
                break
        except Exception as e:
            if attempt == 2:
                logger.error(f"计算 {code} 偏离值失败(hist重试耗尽): {e}")
                return None
            time.sleep(attempt + 1)

    if df_stock is None or df_stock.empty:
        logger.warning(f"{code} 无K线数据")
        return None

    # 今日涨跌
    try:
        today_change = float(df_stock.iloc[-1].get("涨跌幅", 0) or 0)
    except Exception:
        today_change = 0

    # 个股区间涨幅
    stock_end = float(df_stock.iloc[-1]["收盘"])
    stock_start = float(df_stock.iloc[0]["开盘"])
    stock_return = round((stock_end / stock_start - 1) * 100, 2)

    # 指数区间涨幅（带重试）
    df_index = None
    for attempt in range(3):
        try:
            time.sleep(0.5)
            df_index = ak.stock_zh_index_daily(symbol=idx_symbol)
            if df_index is not None and not df_index.empty:
                break
        except Exception as e:
            if attempt == 2:
                logger.error(f"计算 {code} 指数涨幅失败(index重试耗尽): {e}")
            time.sleep(attempt + 1)

    if df_index is None or df_index.empty:
        deviation = stock_return
    else:
        df_index["date"] = pd.to_datetime(df_index["date"])
        idx_in_range = df_index[
            (df_index["date"] >= pd.to_datetime(start_date)) &
            (df_index["date"] <= pd.to_datetime(end_date))
        ]
        if idx_in_range.empty:
            deviation = stock_return
        else:
            idx_end = float(idx_in_range.iloc[-1]["close"])
            idx_start = float(idx_in_range.iloc[0]["close"])
            idx_return = (idx_end / idx_start - 1) * 100
            deviation = round(stock_return - idx_return, 2)

    return {
        "todayChange": round(today_change, 2),
        "rangeDeviation": deviation,
        "abnormalGain": stock_return,
    }


def _determine_status(deviation: float) -> str:
    """
    根据偏离值判断状态

    规则:
      - 偏离值超过任一规则阈值的 80% → "已触发"
      - 否则 → "临界"
    """
    for _, pos, neg in SEVERE_RULES:
        if deviation > 0 and deviation >= pos * 0.8:
            return "已触发"
        if deviation < 0 and deviation <= neg * 0.8:
            return "已触发"
    return "临界"


def _format_threshold(reason_type: str) -> str:
    """
    从 UNUSUAL_REASON_TYPE 提取临界阈值文本
      "连续3个交易日内日收盘价格涨幅偏离值累计达到20%" → "3日涨幅偏离值达到20%"
      "连续10个交易日内日收盘价格跌幅偏离值累计达到100%" → "10日跌幅偏离值达到100%"
    """
    if not reason_type:
        return "偏离值超阈值"

    text = reason_type
    text = text.replace("连续", "")
    text = text.replace("个交易日内日", "日")
    text = text.replace("收盘价格", "")
    text = text.replace("偏离值累计", "偏离值")
    return text


def fetch_severe_cards_data() -> Dict[str, Any]:
    """
    获取严重偏离监控卡片数据（8 张卡片）

    流程:
      1. 从监控池获取名单
      2. 选 NOTICE_DATE 最新的 8 只
      3. 逐只计算偏离值、异常窗口、状态
    """
    logger.info("开始计算严重偏离监控卡片数据...")

    pool_data = fetch_monitor_pool_from_api("001")
    if not pool_data:
        logger.warning("获取监控池数据失败，无法计算卡片")
        return None

    raw_list = pool_data.get("data", [])
    if not raw_list:
        logger.warning("监控池无数据")
        return None

    # 按 NOTICE_DATE 降序，取前 8 只
    sorted_list = sorted(
        raw_list,
        key=lambda r: r.get("NOTICE_DATE", "") or "",
        reverse=True,
    )
    selected = sorted_list[:20]

    cards = []
    for r in selected:
        if len(cards) >= 8:
            break
        code = r.get("SECURITY_CODE", "")
        name = r.get("SECURITY_NAME_ABBR", "")
        start_date = r.get("START_DATE") or r.get("PREDICT_START_DATE", "")
        end_date = r.get("END_DATE") or datetime.now().strftime("%Y-%m-%d")
        reason_type = r.get("UNUSUAL_REASON_TYPE", "")

        idx_symbol = _get_benchmark_index(code)

        # 计算偏离值
        metrics = _calc_stock_metrics(code, start_date, end_date, idx_symbol)
        if not metrics:
            continue

        # 计算异常窗口
        window_days = _calc_window_days(start_date)
        window_text = f"{window_days}日周期"

        # 判断状态
        status = _determine_status(metrics["rangeDeviation"])

        # 格式化临界阈值
        threshold = _format_threshold(reason_type)

        cards.append({
            "name": name,
            "code": code,
            "status": status,
            "todayChange": metrics["todayChange"],
            "rangeDeviation": metrics["rangeDeviation"],
            "window": window_text,
            "abnormalGain": metrics["abnormalGain"],
            "threshold": threshold,
        })

    logger.info(f"严重偏离监控卡片计算完成: {len(cards)} 张")
    return {
        "updateTime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "cards": cards,
    }
