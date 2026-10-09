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


def _to_qmt_code(code: str) -> str:
    """将股票代码转换为 QMT 格式"""
    if code.startswith('6') or code.startswith('5'):
        return f"{code}.SH"
    elif code.startswith('8') or code.startswith('4') or code.startswith('2'):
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

    # 个股区间涨幅
    stock_end = float(df_stock_range.iloc[-1]["close"])
    stock_start = float(df_stock_range.iloc[0]["open"])
    stock_return = round((stock_end / stock_start - 1) * 100, 2)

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
            idx_start = float(df_index_range.iloc[0]["open"] if "open" in df_index_range else df_index_range.iloc[0]["close"])
            idx_return = (idx_end / idx_start - 1) * 100
            deviation = round(stock_return - idx_return, 2)

    return {
        "todayChange": round(today_change, 2),
        "rangeDeviation": deviation,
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

def fetch_severe_cards_data() -> Optional[Dict[str, Any]]:
    logger.info("开始计算严重偏离监控卡片数据(QMT版本)...")

    pool_data = fetch_monitor_pool_from_api("001")
    if not pool_data or not pool_data.get("data"):
        return None

    raw_list = pool_data.get("data", [])
    sorted_list = sorted(raw_list, key=lambda r: r.get("NOTICE_DATE", "") or "", reverse=True)
    selected = sorted_list[:12] # 取前12只候选

    # 1. 收集 QMT 代码并预下载
    code_map = {} # qmt_code -> r
    idx_set = set()
    
    # 找最近30天的日期作为下载起点
    start_time_d = (datetime.now() - timedelta(days=60)).strftime("%Y%m%d")
    
    for r in selected:
        code = r.get("SECURITY_CODE", "")
        qmt_code = _to_qmt_code(code)
        qmt_idx = _to_qmt_index(_get_benchmark_index(code))
        code_map[qmt_code] = r
        idx_set.add(qmt_idx)

    if xtdata is None:
        logger.warning("未检测到本地 xtquant 模块，跳过严重偏离监控卡片构建")
        return []

    all_qmt_codes = list(code_map.keys()) + list(idx_set)
    logger.info(f"下载 QMT 历史数据: {all_qmt_codes}")
    for c in all_qmt_codes:
        xtdata.download_history_data(c, period='1d', start_time=start_time_d)
        
    # 2. 本地全量提取
    df_dict = xtdata.get_market_data_ex(
        field_list=[], 
        stock_list=all_qmt_codes, 
        period='1d', 
        start_time=start_time_d,
        dividend_type='front'
    )

    cards = []
    for qmt_code, r in code_map.items():
        if len(cards) >= 8:
            break
            
        code = r.get("SECURITY_CODE", "")
        name = r.get("SECURITY_NAME_ABBR", "")
        start_date = r.get("START_DATE") or r.get("PREDICT_START_DATE", "")
        end_date = r.get("END_DATE") or datetime.now().strftime("%Y-%m-%d")
        reason_type = r.get("UNUSUAL_REASON_TYPE", "")
        qmt_idx = _to_qmt_index(_get_benchmark_index(code))

        # 计算指标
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
        })

    logger.info(f"严重偏离监控卡片计算完成: {len(cards)} 张")
    return {
        "updateTime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "cards": cards,
    }


async def build_anomaly_monitor_cache(db_manager):
    """
    后台任务: 并发拉取 10日频率榜、重点监控池、严重偏离监控卡片，并存入数据库缓存
    """
    logger.info("开始构建严重异动监控缓存...")
    import time
    start_time = time.time()
    
    date_str = datetime.now().strftime('%Y-%m-%d')
    
    # 1. 获取 10日频率榜
    try:
        radar_raw = fetch_radar_rank_from_api()
        if radar_raw:
            radar_data = transform_radar_rank(radar_raw)
            await db_manager.save_anomaly_cache(date_str, 'radar_rank', {
                'updateTime': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'list': radar_data
            })
    except Exception as e:
        logger.error(f"构建 radar_rank 缓存失败: {e}")

    # 2. 获取重点监控池
    try:
        pool_raw = fetch_monitor_pool_from_api("002")
        if pool_raw:
            pool_data = transform_monitor_pool(pool_raw)
            await db_manager.save_anomaly_cache(date_str, 'monitor_pool', pool_data)
    except Exception as e:
        logger.error(f"构建 monitor_pool 缓存失败: {e}")

    # 3. 获取严重偏离监控卡片 (重算)
    try:
        cards_data = fetch_severe_cards_data()
        if cards_data:
            await db_manager.save_anomaly_cache(date_str, 'severe_cards', cards_data)
    except Exception as e:
        logger.error(f"构建 severe_cards 缓存失败: {e}")
        
    logger.info(f"严重异动监控缓存构建完毕，耗时 {time.time()-start_time:.1f}s")

