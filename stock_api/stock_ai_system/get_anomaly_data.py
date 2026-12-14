"""
严重异动监控 — 东方财富数据采集
数据源:
  - 异动频率榜: https://dycalchis.eastmoney.com/price-anomaly/count
  - 重点监控池: https://datacenter.eastmoney.com/securities/api/data/v1/get
"""
import requests
import httpx
import asyncio
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta

import akshare as ak
import pandas as pd
try:
    from xtquant import xtdata
except Exception:
    xtdata = None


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
            "triggerStartDate": _parse_date(r.get("START_DATE")),
            "triggerEndDate": _parse_date(r.get("END_DATE")),
            "noticeDate": _parse_date(r.get("NOTICE_DATE")),
            "reason": (r.get("UNUSUAL_REASON") or "").strip(),
            "marketType": r.get("MRAKET_TYPE") or "",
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

BENCHMARK_NAME_MAP = {
    "sz399107": "深证A指",
    "sz399102": "创业板综",
    "sh000002": "上证A指",
    "sh000688": "科创50",
    "sh000001": "上证指数",
}

def _build_card_redline_fields(code: str, deviation_10d: float) -> Dict[str, Any]:
    """计算所属基准指数与距10日严重异动红线(+100%/-50%)的空间（基于近10个交易日滚动偏离）。"""
    idx_symbol = _get_benchmark_index(code)
    benchmark_name = BENCHMARK_NAME_MAP.get(idx_symbol, "上证指数")
    dev_val = round(float(deviation_10d or 0.0), 2)
    is_positive = dev_val >= 0
    redline_pct = 100.0 if is_positive else -50.0
    denom = 100.0 if is_positive else 50.0
    progress = min(100.0, round(abs(dev_val) / denom * 100.0, 1))
    distance = round((100.0 - dev_val) if is_positive else (dev_val - (-50.0)), 2)
    return {
        "benchmarkName": benchmark_name,
        "deviation10d": dev_val,
        "redlinePct": redline_pct,
        "redlineProgress": progress,
        "distanceToRedline": distance,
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


def _to_qmt_code(code: str) -> str:
    """将股票代码转换为 QMT 格式"""
    if code.startswith(('6', '5')):
        return f"{code}.SH"
    elif code.startswith(('8', '4', '2', '92')):
        return f"{code}.BJ"
    else:
        return f"{code}.SZ"

def _to_qmt_index(idx_symbol: str) -> str:
    """将基准指数格式转为 QMT 格式 (sz399107 -> 399107.SZ)"""
    if idx_symbol.startswith('sz'):
        return f"{idx_symbol[2:]}.SZ"
    elif idx_symbol.startswith('sh'):
        return f"{idx_symbol[2:]}.SH"
    return idx_symbol

def _calc_window_days(start_date_str: str) -> int:
    """计算异常窗口交易日数：从 start_date 到今天的交易日天数"""
    if not start_date_str:
        return 10
    try:
        start_dt = datetime.strptime(start_date_str[:10], "%Y-%m-%d")
        days = (datetime.now() - start_dt).days
        return max(1, int(days * 5 / 7)) # 简化计算，不再依赖外部库
    except Exception:
        return 10

def _calc_stock_metrics_qmt(qmt_code: str, qmt_idx: str, start_date: str, end_date: str, df_dict: dict) -> Optional[Dict[str, Any]]:
    """使用传入的 QMT 本地 DataFrame 计算偏离值"""
    if not start_date:
        start_date = (datetime.now() - timedelta(days=10)).strftime("%Y%m%d")
    else:
        start_date = start_date[:10].replace("-", "")
    if not end_date:
        end_date = datetime.now().strftime("%Y%m%d")
    else:
        end_date = end_date[:10].replace("-", "")
        
    df_stock = df_dict.get(qmt_code)
    if df_stock is None or df_stock.empty:
        logger.warning(f"{qmt_code} 无本地 K 线数据")
        return None

    # 按时间截取
    df_stock_range = df_stock.loc[start_date:end_date]
    if df_stock_range.empty:
        return None
        
    # 今日涨跌幅（简单计算，以最后一天相比前一天）
    if len(df_stock_range) >= 2:
        prev_close = float(df_stock_range.iloc[-2]["close"])
        today_close = float(df_stock_range.iloc[-1]["close"])
        today_change = (today_close / prev_close - 1) * 100
    else:
        today_change = 0.0

    # 个股区间涨幅（严格对齐交易所规则：基准价优先取异动起始日前一交易日收盘价）
    stock_end = float(df_stock_range.iloc[-1]["close"])
    try:
        matching_idx = df_stock.index.searchsorted(start_date)
        if matching_idx > 0 and matching_idx < len(df_stock):
            stock_start = float(df_stock.iloc[matching_idx - 1]["close"])
            base_day = df_stock.index[matching_idx - 1]
            use_pre_close = True
        else:
            stock_start = float(df_stock_range.iloc[0]["open"])
            base_day = df_stock_range.index[0]
            use_pre_close = False
        if stock_start <= 0:
            stock_start = float(df_stock_range.iloc[0]["close"])
        stock_return = round((stock_end / stock_start - 1) * 100, 2)
    except Exception:
        stock_start = float(df_stock_range.iloc[0]["open"])
        stock_return = round((stock_end / stock_start - 1) * 100, 2) if stock_start > 0 else 0.0
        use_pre_close = False
        base_day = df_stock_range.index[0]

    # 指数区间涨幅
    df_index = df_dict.get(qmt_idx)
    if df_index is None or df_index.empty:
        deviation = stock_return
    else:
        df_index_range = df_index.loc[start_date:end_date]
        if df_index_range.empty:
            deviation = stock_return
        else:
            idx_end = float(df_index_range.iloc[-1]["close"])
            if use_pre_close:
                try:
                    idx_matching = df_index.index.searchsorted(base_day)
                    if idx_matching < len(df_index) and df_index.index[idx_matching] == base_day:
                        idx_start = float(df_index.iloc[idx_matching]["close"])
                    elif idx_matching > 0:
                        idx_start = float(df_index.iloc[idx_matching - 1]["close"])
                    else:
                        idx_start = float(df_index.iloc[0]["close"])
                except Exception:
                    idx_start = float(df_index_range.iloc[0]["open"])
            else:
                idx_start = float(df_index_range.iloc[0]["open"] if "open" in df_index_range else df_index_range.iloc[0]["close"])

            idx_return = (idx_end / idx_start - 1) * 100 if idx_start > 0 else 0.0
            deviation = round(stock_return - idx_return, 2)

    # 近10个交易日滚动偏离（用于10日红线进度）
    deviation_10d = deviation
    try:
        df_stock_upto = df_stock.loc[:end_date]
        if len(df_stock_upto) >= 2:
            if len(df_stock_upto) >= 11:
                s10_start = float(df_stock_upto.iloc[-11]["close"])
                s10_base_day = df_stock_upto.index[-11]
                s10_pre = True
            else:
                s10_start = float(df_stock_upto.iloc[0]["open"])
                s10_base_day = df_stock_upto.index[0]
                s10_pre = False
            s10_end = float(df_stock_upto.iloc[-1]["close"])
            s10_end_day = df_stock_upto.index[-1]
            s10_ret = ((s10_end / s10_start - 1) * 100) if s10_start > 0 else 0.0
            idx10_ret = 0.0
            if df_index is not None and not df_index.empty:
                df_idx_upto = df_index.loc[:s10_end_day]
                if not df_idx_upto.empty:
                    idx10_end = float(df_idx_upto.iloc[-1]["close"])
                    if s10_pre:
                        pos10 = df_index.index.searchsorted(s10_base_day)
                        if pos10 < len(df_index) and df_index.index[pos10] == s10_base_day:
                            idx10_start = float(df_index.iloc[pos10]["close"])
                        elif pos10 > 0:
                            idx10_start = float(df_index.iloc[pos10 - 1]["close"])
                        else:
                            idx10_start = float(df_index.iloc[0]["close"])
                    else:
                        idx10_start = float(df_idx_upto.iloc[0]["open"] if "open" in df_idx_upto else df_idx_upto.iloc[0]["close"])
                    idx10_ret = ((idx10_end / idx10_start - 1) * 100) if idx10_start > 0 else 0.0
            deviation_10d = round(s10_ret - idx10_ret, 2)
    except Exception:
        pass

    return {
        "todayChange": round(today_change, 2),
        "rangeDeviation": deviation,
        "deviation10d": deviation_10d,
        "abnormalGain": stock_return,
    }

def _determine_status(deviation: float) -> str:
    for _, pos, neg in SEVERE_RULES:
        if deviation > 0 and deviation >= pos * 0.8:
            return "已触发"
        if deviation < 0 and deviation <= neg * 0.8:
            return "已触发"
    return "临界"

def _format_threshold(reason_type: str) -> str:
    if not reason_type:
        return "偏离值超阈值"
    text = reason_type.replace("连续", "").replace("个交易日内日", "日").replace("收盘价格", "").replace("偏离值累计", "偏离值")
    return text

def _to_sina_symbol(code: str) -> str:
    """转换为新浪行情标准代码"""
    code = str(code).strip()
    if code.startswith(('8', '4', '2', '92')):
        return f"bj{code}"
    if code.startswith(('6', '5', '9')):
        return f"sh{code}"
    return f"sz{code}"

async def _fetch_sina_kline_async(client: httpx.AsyncClient, symbol: str, datalen: int = 30) -> list:
    """异步非阻塞拉取新浪日K线数据 (scale=240 为日K)"""
    url = f"http://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData?symbol={symbol}&scale=240&ma=no&datalen={datalen}"
    try:
        resp = await client.get(url)
        if resp.status_code == 200:
            return resp.json()
    except Exception as e:
        logger.debug(f"异步拉取新浪K线失败 ({symbol}): {e}")
    return []

def _calc_stock_metrics_standalone_aligned(stock_kl: list, idx_kl: list, start_date: str) -> Optional[Dict[str, Any]]:
    """
    免客户端模式：基于日期严格物理对齐计算股票区间偏离值
    严格遵守交易所规则：基准价优先取异动起始日前一交易日的收盘价（前收盘价），
    解决停牌导致窗口不一致缺陷，同时避免首日开盘价丢失跳空涨跌幅的问题。
    """
    if not stock_kl or len(stock_kl) < 1:
        return None

    # 1. 计算今日涨跌幅（最后一天相比前一天）
    try:
        if len(stock_kl) >= 2:
            prev_close = float(stock_kl[-2]["close"])
            today_close = float(stock_kl[-1]["close"])
            today_change = round((today_close / prev_close - 1) * 100, 2)
        else:
            today_change = 0.0
    except Exception:
        today_change = 0.0

    # 2. 定位异动起始日索引
    start_d_str = start_date[:10] if start_date else ""
    start_idx = 0
    if start_d_str:
        found = False
        for i, k in enumerate(stock_kl):
            if k.get("day", "") >= start_d_str:
                start_idx = i
                found = True
                break
        if not found:
            # start_date 晚于所有 K 线日期（如未来日期或 K 线历史过于陈旧），无有效区间数据
            return None

    window_kl = stock_kl[start_idx:]
    if not window_kl:
        return None

    last_trade_day = window_kl[-1].get("day", "")

    # 3. 确定个股区间基准起始价与起始基准日
    try:
        stock_end = float(window_kl[-1]["close"])
        if start_idx > 0:
            # 标准交易所规则：以起始日前一交易日的收盘价为基数
            stock_start = float(stock_kl[start_idx - 1]["close"])
            base_day = stock_kl[start_idx - 1].get("day", "")
            use_pre_close = True
        else:
            # 边界回退（如新股首日异动）：使用首日开盘价
            stock_start = float(window_kl[0]["open"])
            base_day = window_kl[0].get("day", "")
            use_pre_close = False

        if stock_start <= 0:
            stock_start = float(window_kl[0]["close"])
        stock_return = round((stock_end / stock_start - 1) * 100, 2)
    except Exception:
        stock_return = 0.0
        use_pre_close = False
        base_day = window_kl[0].get("day", "")

    # 4. 指数区间涨跌幅：严格基于个股的首末实际交易日与基准规则对齐
    deviation = stock_return
    if idx_kl:
        try:
            if use_pre_close:
                # 寻找 <= base_day 的最近指数收盘价作为起始价
                idx_pre_candidates = [k for k in idx_kl if k.get("day", "") <= base_day]
                idx_start = float(idx_pre_candidates[-1]["close"]) if idx_pre_candidates else float(idx_kl[0]["close"])
                # 寻找 <= last_trade_day 的最近指数收盘价作为结束价
                idx_end_candidates = [k for k in idx_kl if k.get("day", "") <= last_trade_day]
                idx_end = float(idx_end_candidates[-1]["close"]) if idx_end_candidates else float(idx_kl[-1]["close"])
                idx_return = (idx_end / idx_start - 1) * 100 if idx_start > 0 else 0.0
            else:
                aligned_idx = [k for k in idx_kl if base_day <= k.get("day", "") <= last_trade_day]
                if not aligned_idx:
                    aligned_idx = idx_kl
                idx_start = float(aligned_idx[0]["open"])
                idx_end = float(aligned_idx[-1]["close"])
                idx_return = (idx_end / idx_start - 1) * 100 if idx_start > 0 else 0.0

            deviation = round(stock_return - idx_return, 2)
        except Exception:
            deviation = stock_return

    # 5. 近10个交易日滚动偏离（用于10日红线进度）
    deviation_10d = 0.0
    try:
        if len(stock_kl) >= 11:
            s10_start = float(stock_kl[-11]["close"])
            s10_base_day = stock_kl[-11].get("day", "")
            s10_pre = True
        else:
            s10_start = float(stock_kl[0]["open"])
            s10_base_day = stock_kl[0].get("day", "")
            s10_pre = False
        s10_end = float(stock_kl[-1]["close"])
        s10_end_day = stock_kl[-1].get("day", "")
        if s10_start <= 0:
            s10_start = float(stock_kl[0]["close"])
        s10_ret = ((s10_end / s10_start - 1) * 100) if s10_start > 0 else 0.0
        idx10_ret = 0.0
        if idx_kl:
            if s10_pre:
                pre10 = [k for k in idx_kl if k.get("day", "") <= s10_base_day]
                end10 = [k for k in idx_kl if k.get("day", "") <= s10_end_day]
                i10_start = float(pre10[-1]["close"]) if pre10 else float(idx_kl[0]["close"])
                i10_end = float(end10[-1]["close"]) if end10 else float(idx_kl[-1]["close"])
            else:
                win10 = [k for k in idx_kl if s10_base_day <= k.get("day", "") <= s10_end_day] or idx_kl
                i10_start = float(win10[0]["open"])
                i10_end = float(win10[-1]["close"])
            idx10_ret = ((i10_end / i10_start - 1) * 100) if i10_start > 0 else 0.0
        deviation_10d = round(s10_ret - idx10_ret, 2)
    except Exception:
        deviation_10d = 0.0

    return {
        "todayChange": today_change,
        "rangeDeviation": deviation,
        "deviation10d": deviation_10d,
        "abnormalGain": stock_return,
    }

async def fetch_severe_cards_data_async() -> Optional[Dict[str, Any]]:
    """异步非阻塞计算严重偏离监控卡片数据"""
    logger.info("开始计算严重偏离监控卡片数据(异步模式)...")

    # 1. 抓取候选监控池 (通过线程池隔离同步 requests)
    pool_data = await asyncio.to_thread(fetch_monitor_pool_from_api, "001")
    if not pool_data or not pool_data.get("data"):
        return None

    raw_list = pool_data.get("data", [])
    sorted_list = sorted(raw_list, key=lambda r: r.get("NOTICE_DATE", "") or "", reverse=True)
    selected = sorted_list[:24]  # 取前24只候选

    # 优先检查本地 QMT 客户端，若无则平滑切换至免客户端独立模式
    if xtdata is None:
        logger.info("未检测到本地 xtquant 模块，采用免客户端原生异步引擎构建严重偏离卡片")
        
        # 优化1：去重预先并发拉取基准指数（消除循环内重复网络 I/O）
        unique_indices = list(set(_get_benchmark_index(r.get("SECURITY_CODE", "")) for r in selected))
        
        async with httpx.AsyncClient(headers={"User-Agent": "Mozilla/5.0"}, timeout=8.0) as client:
            idx_results = await asyncio.gather(
                *[_fetch_sina_kline_async(client, idx) for idx in unique_indices],
                return_exceptions=True
            )
            idx_cache = {}
            for idx, res in zip(unique_indices, idx_results):
                idx_cache[idx] = res if not isinstance(res, Exception) else []

            # 优化2：并发一次性拉取所有候选个股 K 线 (全异步并发)
            codes = [r.get("SECURITY_CODE", "") for r in selected]
            stock_results = await asyncio.gather(
                *[_fetch_sina_kline_async(client, _to_sina_symbol(c)) for c in codes],
                return_exceptions=True
            )
            stock_cache = {}
            for code, res in zip(codes, stock_results):
                stock_cache[code] = res if not isinstance(res, Exception) else []

        cards = []
        for r in selected:
            if len(cards) >= 20:
                break
            code = r.get("SECURITY_CODE", "")
            name = r.get("SECURITY_NAME_ABBR", "")
            start_date = r.get("START_DATE") or r.get("PREDICT_START_DATE", "")
            reason_type = r.get("UNUSUAL_REASON_TYPE", "")
            idx_symbol = _get_benchmark_index(code)

            stock_kl = stock_cache.get(code, [])
            idx_kl = idx_cache.get(idx_symbol, [])

            metrics = _calc_stock_metrics_standalone_aligned(stock_kl, idx_kl, start_date)
            if not metrics:
                continue

            cards.append({
                "name": name,
                "code": code,
                "status": _determine_status(metrics["rangeDeviation"]),
                "todayChange": metrics["todayChange"],
                "rangeDeviation": metrics["rangeDeviation"],
                "window": f"{_calc_window_days(start_date)}日周期",
                "abnormalGain": metrics["abnormalGain"],
                "threshold": _format_threshold(reason_type),
                "noticeDate": _parse_date(r.get("NOTICE_DATE")),
                "reason": (r.get("UNUSUAL_REASON") or "").strip(),
                **_build_card_redline_fields(code, metrics.get("deviation10d", 0.0)),
            })

        logger.info(f"免客户端原生异步引擎：严重偏离监控卡片并发计算完成: {len(cards)} 张")
        return {
            "updateTime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "cards": cards,
        }

    # QMT 分支：通过线程池运行
    return await asyncio.to_thread(_fetch_severe_cards_qmt_sync, selected)

def _fetch_severe_cards_qmt_sync(selected: list) -> Optional[Dict[str, Any]]:
    """QMT 本地客户端同步拉取实现"""
    code_map = {}
    idx_set = set()
    start_time_d = (datetime.now() - timedelta(days=60)).strftime("%Y%m%d")

    for r in selected:
        code = r.get("SECURITY_CODE", "")
        qmt_code = _to_qmt_code(code)
        qmt_idx = _to_qmt_index(_get_benchmark_index(code))
        code_map[qmt_code] = r
        idx_set.add(qmt_idx)

    all_qmt_codes = list(code_map.keys()) + list(idx_set)
    logger.info(f"下载 QMT 历史数据: {all_qmt_codes}")
    for c in all_qmt_codes:
        xtdata.download_history_data(c, period='1d', start_time=start_time_d)

    df_dict = xtdata.get_market_data_ex(
        field_list=[], 
        stock_list=all_qmt_codes, 
        period='1d', 
        start_time=start_time_d,
        dividend_type='front'
    )

    cards = []
    for qmt_code, r in code_map.items():
        if len(cards) >= 20:
            break
        code = r.get("SECURITY_CODE", "")
        name = r.get("SECURITY_NAME_ABBR", "")
        start_date = r.get("START_DATE") or r.get("PREDICT_START_DATE", "")
        end_date = r.get("END_DATE") or datetime.now().strftime("%Y-%m-%d")
        reason_type = r.get("UNUSUAL_REASON_TYPE", "")
        qmt_idx = _to_qmt_index(_get_benchmark_index(code))

        metrics = _calc_stock_metrics_qmt(qmt_code, qmt_idx, start_date, end_date, df_dict)
        if not metrics:
            continue

        cards.append({
            "name": name,
            "code": code,
            "status": _determine_status(metrics["rangeDeviation"]),
            "todayChange": metrics["todayChange"],
            "rangeDeviation": metrics["rangeDeviation"],
            "window": f"{_calc_window_days(start_date)}日周期",
            "abnormalGain": metrics["abnormalGain"],
            "threshold": _format_threshold(reason_type),
            "noticeDate": _parse_date(r.get("NOTICE_DATE")),
            "reason": (r.get("UNUSUAL_REASON") or "").strip(),
            **_build_card_redline_fields(code, metrics.get("deviation10d", 0.0)),
        })

    logger.info(f"QMT 严重偏离监控卡片计算完成: {len(cards)} 张")
    return {
        "updateTime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "cards": cards,
    }

def fetch_severe_cards_data() -> Optional[Dict[str, Any]]:
    """同步调用兼容入口（仅供纯 CLI / 离线脚本调用，严禁在运行中的事件循环中阻塞调用）"""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None

    if loop and loop.is_running():
        raise RuntimeError(
            "fetch_severe_cards_data 是同步阻塞方法，严禁在运行中的事件循环内调用！"
            "在 FastAPI 或异步协程中请直接使用: await fetch_severe_cards_data_async()"
        )

    return asyncio.run(fetch_severe_cards_data_async())

async def build_anomaly_monitor_cache(db_manager):
    """
    后台任务: 并发拉取 10日频率榜、重点监控池、严重偏离监控卡片，并存入数据库缓存
    带硬超时看门狗保护，防止外部三方 API 挂起拖垮主循环
    """
    logger.info("开始构建严重异动监控缓存...")
    import time
    start_time = time.time()
    date_str = datetime.now().strftime('%Y-%m-%d')

    # 1. 获取 10日频率榜 (线程池隔离同步调用 + 硬超时)
    try:
        radar_raw = await asyncio.wait_for(
            asyncio.to_thread(fetch_radar_rank_from_api),
            timeout=10.0
        )
        if radar_raw:
            radar_data = transform_radar_rank(radar_raw)
            await db_manager.save_anomaly_cache(date_str, 'radar_rank', {
                'updateTime': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'list': radar_data
            })
    except Exception as e:
        logger.error(f"构建 radar_rank 缓存失败: {e}")

    # 2. 获取重点监控池 (线程池隔离同步调用 + 硬超时)
    try:
        pool_raw = await asyncio.wait_for(
            asyncio.to_thread(fetch_monitor_pool_from_api, "002"),
            timeout=10.0
        )
        if pool_raw:
            pool_data = transform_monitor_pool(pool_raw)
            await db_manager.save_anomaly_cache(date_str, 'monitor_pool', pool_data)
    except Exception as e:
        logger.error(f"构建 monitor_pool 缓存失败: {e}")

    # 3. 获取严重偏离监控卡片 (原生异步 + 硬超时)
    try:
        cards_data = await asyncio.wait_for(
            fetch_severe_cards_data_async(),
            timeout=15.0
        )
        if cards_data:
            await db_manager.save_anomaly_cache(date_str, 'severe_cards', cards_data)
    except Exception as e:
        logger.error(f"构建 severe_cards 缓存失败: {e}")

    logger.info(f"严重异动监控缓存构建完毕，耗时 {time.time()-start_time:.1f}s")

