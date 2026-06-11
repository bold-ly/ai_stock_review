import re
import os

path = r'e:\ai_stock\stock_api\stock_ai_system\get_anomaly_data.py'

with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# Add xtquant import
if 'from xtquant import xtdata' not in content:
    content = content.replace('import pandas as pd', 'import pandas as pd\nfrom xtquant import xtdata')

# Remove _calc_stock_metrics logic and fetch_severe_cards_data
# I will use string splitting to replace everything from _calc_window_days down to before build_anomaly_monitor_cache

split_str1 = 'def _calc_window_days(start_date_str: str) -> int:'
split_str2 = 'async def build_anomaly_monitor_cache'

parts = content.split(split_str1)
header_part = parts[0]
middle_to_end = parts[1].split(split_str2)
cache_part = split_str2 + middle_to_end[1]

new_logic = '''def _to_qmt_code(code: str) -> str:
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

'''

final_content = header_part + new_logic + '\n' + cache_part
with open(path, 'w', encoding='utf-8') as f:
    f.write(final_content)
print("QMT rewrite successfully!")
