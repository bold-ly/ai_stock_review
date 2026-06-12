import os

path = r'e:\ai_stock\stock_api\stock_ai_system\index_hot_money\market_increase.py'

with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# Add xtquant import
if 'from xtquant import xtdata' not in content:
    content = content.replace('from stock_ai_system.eastmoney_api import (', 'from xtquant import xtdata\nfrom stock_ai_system.eastmoney_api import (')

# We will replace _calc_interval_metrics and build_market_increase_cache
new_calc_interval_metrics = '''
def _calc_interval_metrics(klines: list) -> dict:
    # 兼容原有的字典格式（主要是用于板块K线）
    if not klines:
        return {"increasePct": 0.0, "turnoverRate": 0.0, "volume": 0.0}

    first_close = klines[0]["close"]
    last_close = klines[-1]["close"]
    increase_pct = ((last_close / first_close) - 1) * 100 if first_close else 0.0
    turnover = sum(d.get("turnoverRate", 0.0) for d in klines)
    volume = sum(d.get("amount", 0.0) for d in klines)

    return {
        "increasePct": round(increase_pct, 2),
        "turnoverRate": round(turnover, 2),
        "volume": volume,
    }

def _to_qmt_code(code: str) -> str:
    if code.startswith('6') or code.startswith('5'):
        return f"{code}.SH"
    elif code.startswith('8') or code.startswith('4') or code.startswith('2'):
        return f"{code}.BJ"
    else:
        return f"{code}.SZ"

'''

split_str1 = 'def _calc_interval_metrics(klines: List[dict]) -> dict:'
split_str2 = 'def _calc_fund_flow_metrics(flows: List[dict]) -> dict:'

parts1 = content.split(split_str1)
header_part = parts1[0]
middle_part1 = parts1[1].split(split_str2)[1]

new_build_cache = '''
async def build_market_increase_cache(date_str: str, days: int, db_manager):
    """
    后台任务调用：使用 QMT 并行计算个股区间数据，极大提升速度。
    """
    start_time = time.time()
    trading_days = get_trading_days(date_str, count=days)
    if not trading_days:
        return
    start_date = trading_days[0]
    end_date = trading_days[-1]
    
    qmt_start = start_date.replace('-', '')
    qmt_end = end_date.replace('-', '')
    
    date_range_str = f"{start_date} 至 {end_date}"

    logger.info(f"开始构建市场总涨幅缓存(QMT版): date={date_str}, days={days}, 区间={date_range_str}")

    # 1. 获取全局快照数据
    snapshots = await fetch_all_stocks_snapshot()
    lhb_codes = await fetch_lhb_stock_set(start_date, end_date)
    concept_map = load_concept_map()
    board_snapshots = await fetch_concept_board_snapshot()

    if not snapshots:
        logger.error("快照数据拉取失败！")
        return

    # 2. 筛选活跃个股池以计算个股排名
    candidates = [
        code for code, info in snapshots.items()
        if abs(info.get("changePct", 0)) > 2.0 or info.get("turnoverRate", 0) > 5.0
    ]
    if len(candidates) < 100:
        candidates = list(snapshots.keys())
    if len(candidates) > 600:
        candidates = sorted(
            snapshots.keys(),
            key=lambda c: abs(snapshots[c].get("changePct", 0)),
            reverse=True,
        )[:600]

    # 3. 使用 QMT 拉取个股 K 线
    qmt_codes = [_to_qmt_code(c) for c in candidates]
    logger.info(f"下载 QMT 个股历史数据: {len(qmt_codes)} 只")
    
    for c in qmt_codes:
        xtdata.download_history_data(c, period='1d', start_time=qmt_start)
        
    qmt_kline_data = xtdata.get_market_data_ex(
        field_list=[], 
        stock_list=qmt_codes, 
        period='1d', 
        start_time=qmt_start,
        end_time=qmt_end,
        dividend_type='front'
    )
    
    # 东方财富资金流保持不变
    fund_flow_data = await fetch_stocks_fund_flow_batch(candidates, max_workers=5)

    # 4. 计算个股指标
    stock_items = []
    for code in candidates:
        qmt_c = _to_qmt_code(code)
        df_stock = qmt_kline_data.get(qmt_c)
        if df_stock is None or df_stock.empty:
            continue
            
        # 根据 QMT DataFrame 计算
        first_open = float(df_stock.iloc[0]["open"])
        last_close = float(df_stock.iloc[-1]["close"])
        increase_pct = ((last_close / first_open) - 1) * 100 if first_open else 0.0
        
        volume_amt = float(df_stock["amount"].sum())
        
        snapshot = snapshots.get(code, {})
        circ_val = snapshot.get("circulatingValue", 0)
        
        # 换手率 = 成交金额 / 流通市值
        if circ_val and circ_val > 0:
            turnover_rate = (volume_amt / circ_val) * 100
        else:
            turnover_rate = 0.0
        
        flows = fund_flow_data.get(code, [])
        period_flows = [f for f in flows if start_date <= f["date"] <= end_date]
        ff = _calc_fund_flow_metrics(period_flows)
        
        concepts = concept_map.get(code, [])
        sector_name = concepts[0] if concepts else "其他"
        
        stock_items.append({
            "stockCode": code,
            "stockName": snapshot.get("name", ""),
            "sectorName": sector_name,
            "_raw_increasePct": increase_pct,
            "increasePct": f"{increase_pct:+.2f}%",
            "mainBuy": f"{ff['mainBuy']:.1f}亿",
            "mainSell": f"{ff['mainSell']:.1f}亿",
            "_raw_netAmount": ff['netAmount'],
            "netAmount": f"{ff['netAmount']:+.1f}亿",
            "turnoverRate": f"{turnover_rate:.2f}%",
            "_raw_volume": volume_amt,
            "volume": f"{volume_amt / 1e8:.1f}亿" if volume_amt else "-",
            "circulatingValue": f"{circ_val / 1e8:.1f}亿" if circ_val else "-",
            "appearances": "游资" if code in lhb_codes else "-",
            "netInflowDays": ff["netInflowDays"],
        })

    # ============ 存储【市场涨幅】数据 ============
    stock_items.sort(key=lambda x: x["_raw_increasePct"], reverse=True)
    increase_result = []
    for rank, item in enumerate(stock_items[:100], 1):
        clean_item = {k: v for k, v in item.items() if not k.startswith('_')}
        clean_item["rank"] = rank
        increase_result.append(clean_item)

    if db_manager:
        await db_manager.save_market_increase_cache(date_str, days, "increase", {
            "items": increase_result,
            "dateRange": date_range_str
        })

    # ============ 存储【市场详情】板块数据 ============
    sector_flows = {}
    for item in stock_items:
        s_name = item["sectorName"]
        if s_name not in sector_flows:
            sector_flows[s_name] = {
                "mainBuy": 0.0, "mainSell": 0.0, "netAmount": 0.0,
                "netInflowDays": item["netInflowDays"],
                "stocks": []
            }
        
        sf = sector_flows[s_name]
        sf["mainBuy"] += float(item["mainBuy"].replace("亿", ""))
        sf["mainSell"] += float(item["mainSell"].replace("亿", ""))
        sf["netAmount"] += float(item["netAmount"].replace("亿", "").replace("+", ""))
        
        clean_item = {k: v for k, v in item.items() if not k.startswith('_')}
        sf["stocks"].append(clean_item)

    board_name_to_code = {b["name"]: b["code"] for b in board_snapshots}
    target_boards = list(sector_flows.keys())
    target_board_codes = [board_name_to_code[name] for name in target_boards if name in board_name_to_code][:80]
    
    board_klines = {}
    if target_board_codes:
        # 板块K线依然使用原来API，避免没有映射导致报错
        board_klines = await fetch_board_kline_batch(target_board_codes, start_date, end_date, max_workers=5)

    details_result = []
    for s_name, sf in sector_flows.items():
        b_code = board_name_to_code.get(s_name)
        if not b_code or b_code not in board_klines:
            continue
            
        b_interval = _calc_interval_metrics(board_klines[b_code])
        b_snap = next((b for b in board_snapshots if b["name"] == s_name), None)
        circ_val = b_snap["circulatingValue"] if b_snap else 0
        
        sf["stocks"].sort(key=lambda x: float(x["increasePct"].replace("%", "").replace("+", "")), reverse=True)
        for idx, s in enumerate(sf["stocks"], 1):
            s["rank"] = idx
            
        intensity = b_interval["increasePct"] + (sf["netAmount"] / 10)
        
        details_result.append({
            "sectorName": s_name,
            "increasePct": f"{b_interval['increasePct']:+.2f}%",
            "mainBuy": f"{sf['mainBuy']:.1f}亿",
            "mainSell": f"{sf['mainSell']:.1f}亿",
            "netAmount": f"{sf['netAmount']:+.1f}亿",
            "volume": f"{b_interval['volume'] / 1e8:.1f}亿" if b_interval['volume'] else "-",
            "circulatingValue": f"{circ_val / 1e8:.1f}亿" if circ_val else "-",
            "netInflowDays": sf["netInflowDays"],
            "intensity": f"{intensity:.1f}",
            "_raw_intensity": intensity,
            "stocks": sf["stocks"][:10]
        })
        
    details_result.sort(key=lambda x: x["_raw_intensity"], reverse=True)
    for rank, item in enumerate(details_result, 1):
        item["rank"] = rank
        del item["_raw_intensity"]

    if db_manager:
        await db_manager.save_market_increase_cache(date_str, days, "details", {
            "items": details_result,
            "dateRange": date_range_str
        })
        
    logger.info(f"市场总涨幅缓存构建完毕(QMT版), 耗时 {time.time()-start_time:.1f}s")

'''

parts2 = content.split('async def build_market_increase_cache')
header_part2 = header_part + new_calc_interval_metrics + 'def _calc_fund_flow_metrics(flows: List[dict]) -> dict:' + middle_part1
footer_part = parts2[1].split('async def fetch_market_increase_data')[1]

final_content = header_part2.split('async def build_market_increase_cache')[0] + new_build_cache + '\nasync def fetch_market_increase_data' + footer_part

# Remove the unused fetch_stocks_kline_batch import
final_content = final_content.replace('fetch_stocks_kline_batch,', '')

with open(path, 'w', encoding='utf-8') as f:
    f.write(final_content)

print("Patch applied to market_increase.py")
