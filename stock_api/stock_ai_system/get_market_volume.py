"""
获取市场成交额和资金流向数据并存入数据库
包括：全市场成交额、北向资金净流入、主力资金净流入、成交额趋势等
"""
import akshare as ak
import pandas as pd
from datetime import datetime, timedelta
from db_manager import DatabaseManager


_AKSHARE_CACHE = {}


def _cached_ak_call(func_name: str, *args, **kwargs):
    """缓存同一运行周期内的 AkShare 调用结果，避免重复请求相同接口。"""
    cache_key = (func_name, args, tuple(sorted(kwargs.items())))
    if cache_key not in _AKSHARE_CACHE:
        _AKSHARE_CACHE[cache_key] = getattr(ak, func_name)(*args, **kwargs)
    return _AKSHARE_CACHE[cache_key]


def get_latest_trade_date():
    """获取最近的交易日"""
    today = datetime.now()
    
    # 如果是周末，回退到周五
    if today.weekday() == 5:  # 周六
        today = today - timedelta(days=1)
    elif today.weekday() == 6:  # 周日
        today = today - timedelta(days=2)
    
    # 如果是交易日但还未开盘（9:30之前），使用前一交易日
    if today.hour < 9 or (today.hour == 9 and today.minute < 30):
        today = today - timedelta(days=1)
        # 再次检查是否是周末
        if today.weekday() == 5:
            today = today - timedelta(days=1)
        elif today.weekday() == 6:
            today = today - timedelta(days=2)
    
    return today


def get_market_volume_data(retry_count: int = 3):
    """
    获取全市场成交额数据
    
    返回:
        dict: 包含成交额数据
    """
    print("【1/4】获取全市场成交额数据")

    print("  -> 通过A股实时行情汇总...")
    try:
        # 获取A股实时行情
        df_stocks = _cached_ak_call("stock_zh_a_spot")
        
        if df_stocks is not None and not df_stocks.empty:
            # 按交易所分组汇总成交额
            sh_stocks = df_stocks[df_stocks['代码'].str.startswith(('sh60', 'sh68', 'sh11', 'sh50'))]  # 沪市（包括科创板）
            sz_stocks = df_stocks[df_stocks['代码'].str.startswith(('sz00', 'sz30', 'sz12'))]  # 深市（包括创业板）
            bj_stocks = df_stocks[df_stocks['代码'].str.startswith('bj')]  # 北交所
            
            # 成交额字段可能是'成交额'或'成交额'
            volume_col = '成交额'
            
            sh_volume = sh_stocks[volume_col].sum() / 100000000  # 转换为亿
            sz_volume = sz_stocks[volume_col].sum() / 100000000  # 转换为亿
            total_volume = sh_volume + sz_volume
            
            # 处理 NaN 值
            import math
            if isinstance(sh_volume, float) and (math.isnan(sh_volume) or math.isinf(sh_volume)):
                sh_volume = 0
            if isinstance(sz_volume, float) and (math.isnan(sz_volume) or math.isinf(sz_volume)):
                sz_volume = 0
            if isinstance(total_volume, float) and (math.isnan(total_volume) or math.isinf(total_volume)):
                total_volume = 0
            
            if total_volume > 0:
                print(f"  [OK] 实时行情汇总获取成功")
                print(f"    沪市成交额: {sh_volume:.2f}亿")
                print(f"    深市成交额: {sz_volume:.2f}亿")
                print(f"    总成交额: {total_volume:.2f}亿")
                
                return {
                    'sh_volume': sh_volume,
                    'sz_volume': sz_volume,
                    'total_volume': total_volume,
                    'trade_date': datetime.now().strftime('%Y-%m-%d')
                }
    except Exception as e:
        print(f"  [FAIL] 实时行情汇总也失败: {e}")
    
    return None


def get_northbound_funds(retry_count: int = 3, days: int = 10):
    """
    获取北向资金净流入数据（通过 stock_hsgt_hist_em）
    
    返回:
        dict: 包含当日北向资金数据 + 近N天趋势
    """
    print("【2/4】获取北向资金数据")
    import math

    def _safe(v, default=0.0):
        if v is None:
            return default
        try:
            f = float(v)
            if math.isnan(f) or math.isinf(f):
                return default
            return f
        except (ValueError, TypeError):
            return default

    # ---------- 1. 获取北向资金汇总历史 ----------
    print("  -> 获取北向资金历史数据...")
    north_list = []
    try:
        df = _cached_ak_call("stock_hsgt_hist_em", symbol="北向资金")
        if df is not None and not df.empty:
            print(f"    列名: {list(df.columns)}, 行数: {len(df)}")
            for _, row in df.iterrows():
                d = str(row.get("日期", ""))[:10]
                net = _safe(row.get("当日资金流入"))
                buy = _safe(row.get("当日买入成交额"))
                sell = _safe(row.get("当日卖出成交额"))
                if d:
                    north_list.append({
                        "trade_date": d,
                        "north_net": net,
                        "north_buy": buy,
                        "north_sell": sell,
                    })
    except Exception as e:
        print(f"    [FAIL] 北向资金历史数据获取失败: {e}")

    # ---------- 2. 获取沪股通 / 深股通分项 ----------
    sh_map = {}
    sz_map = {}
    for symbol, target_map in [("沪股通", sh_map), ("深股通", sz_map)]:
        try:
            df = _cached_ak_call("stock_hsgt_hist_em", symbol=symbol)
            if df is not None and not df.empty:
                for _, row in df.iterrows():
                    d = str(row.get("日期", ""))[:10]
                    net = _safe(row.get("当日资金流入"))
                    if d:
                        target_map[d] = net
        except Exception as e:
            print(f"    [FAIL] {symbol} 获取失败: {e}")

    # ---------- 3. 合并数据 ----------
    trend = []
    for item in north_list:
        d = item["trade_date"]
        item["sh_net"] = sh_map.get(d, 0)
        item["sz_net"] = sz_map.get(d, 0)
        trend.append(item)

    # 过滤有效数据（净流入不为0，或买卖额不同时为0）
    valid = [r for r in trend if r["north_net"] != 0 or r["north_buy"] != 0 or r["north_sell"] != 0]

    # 取最近 N 天
    recent = valid[-days:] if valid else []

    if recent:
        latest = recent[-1]
        print(f"  [OK] 获取成功，近 {len(recent)} 天数据")
        print(f"    最新 {latest['trade_date']}  北向净流入: {latest['north_net']:+.2f}亿  "
              f"沪股通: {latest['sh_net']:+.2f}亿  深股通: {latest['sz_net']:+.2f}亿")
        return {
            'sh_connect_net': latest['sh_net'],
            'sz_connect_net': latest['sz_net'],
            'north_net': latest['north_net'],
            'north_trend': recent,
        }

    # ---------- 4. 容错：所有接口失败 ----------
    print("  [FAIL] 北向资金历史接口均无有效数据，返回默认值")
    return {
        'sh_connect_net': 0,
        'sz_connect_net': 0,
        'north_net': 0,
        'north_trend': [],
    }


def get_main_funds(retry_count: int = 3):
    """
    获取主力资金净流入数据 (单位: 亿元)
    口径: 主力净流入 = 超大单净流入 + 大单净流入
    
    返回:
        dict: 包含主力资金数据 (main_net, super_large_net, large_net 等)
    """
    print("【3/4】获取主力资金数据")
    import requests
    import time
    import math

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Referer": "https://data.eastmoney.com/"
    }

    # 策略 1: 东方财富原生高可用接口 (push2.eastmoney.com 分时与日K资金流)
    for klt in ["1", "101"]:
        params = {
            "lmt": "5",
            "klt": klt,
            "secid": "1.000001",
            "secid2": "0.399001",
            "fields1": "f1,f2,f3,f7",
            "fields2": "f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65",
            "ut": "b2884a393a59ad64002292a3e90d46a5",
            "_": int(time.time() * 1000)
        }
        for attempt in range(retry_count):
            try:
                url = "https://push2.eastmoney.com/api/qt/stock/fflow/kline/get"
                resp = requests.get(url, params=params, headers=headers, timeout=4)
                if resp.status_code == 200:
                    j = resp.json()
                    klines = j.get("data", {}).get("klines", [])
                    if klines:
                        latest = klines[-1].split(",")
                        if len(latest) >= 6:
                            main_net_yuan = float(latest[1])
                            small_net_yuan = float(latest[2])
                            mid_net_yuan = float(latest[3])
                            large_net_yuan = float(latest[4])
                            super_large_net_yuan = float(latest[5])

                            main_net = round(main_net_yuan / 1e8, 2)
                            super_large_net = round(super_large_net_yuan / 1e8, 2)
                            large_net = round(large_net_yuan / 1e8, 2)

                            print(f"  [OK] 东方财富原生资金流接口获取成功 (klt={klt})")
                            print(f"    主力净流入: {main_net:+.2f}亿 (超大单: {super_large_net:+.2f}亿, 大单: {large_net:+.2f}亿)")

                            return {
                                'main_net': main_net,
                                'super_large_net': super_large_net,
                                'large_net': large_net,
                                'mid_net': round(mid_net_yuan / 1e8, 2),
                                'small_net': round(small_net_yuan / 1e8, 2)
                            }
            except Exception as e:
                time.sleep(0.1)
                continue

    # 策略 2: 回退至 AKShare
    print("  -> 尝试 AKShare 资金流向接口...")
    try:
        df_market_flow = _cached_ak_call("stock_market_fund_flow")
        if df_market_flow is not None and not df_market_flow.empty:
            latest = df_market_flow.iloc[-1]
            main_net = latest.get('主力净流入-净额', 0) if '主力净流入-净额' in latest else 0
            if isinstance(main_net, str):
                try:
                    main_net = main_net.replace('亿', '').replace('万', '').replace(',', '')
                    main_net = float(main_net)
                    if '万' in str(latest.get('主力净流入-净额', '')):
                        main_net = main_net / 10000
                except:
                    main_net = 0
            if isinstance(main_net, float) and (math.isnan(main_net) or math.isinf(main_net)):
                main_net = 0

            print(f"  [OK] AKShare 资金流向接口获取成功: {main_net:.2f}亿")
            return {'main_net': main_net}
    except Exception as e:
        print(f"  [FAIL] AKShare 资金流向接口失败: {e}")

    # 策略 3: 从数据库获取今日已有有效数据兜底
    try:
        from db_manager import DatabaseManager
        db = DatabaseManager()
        today_data = db.get_market_volume_data(trade_date=datetime.now().date())
        if today_data and today_data.get('main_net') is not None:
            existing_main = float(today_data.get('main_net', 0))
            if existing_main != 0:
                print(f"  [OK] 从数据库读取今日主力资金兜底: {existing_main:+.2f}亿")
                return {'main_net': existing_main}
    except Exception:
        pass

    print("  [FAIL] 无法获取主力资金数据，返回默认值 0")
    return {
        'main_net': 0
    }


def get_volume_trend(retry_count: int = 3, days: int = 30):
    """
    获取成交额趋势数据（最近N天）
    
    参数:
        days: 获取天数
    
    返回:
        list: 包含历史成交额数据
    """
    print(f"【4/4】获取成交额趋势数据（最近{days}天）")
    
    # 方法1：通过指数历史数据获取
    try:
        print("  → 获取指数历史成交额数据...")
        
        # 获取沪深市场历史成交额
        df_sh_hist = _cached_ak_call("stock_zh_index_daily", symbol="sh000001")
        df_sz_hist = _cached_ak_call("stock_zh_index_daily", symbol="sz399001")
        
        if df_sh_hist is not None and not df_sh_hist.empty and df_sz_hist is not None and not df_sz_hist.empty:
            # 获取最近N天的数据
            recent_sh = df_sh_hist.tail(days)
            recent_sz = df_sz_hist.tail(days)
            
            trend_data = []
            min_len = min(len(recent_sh), len(recent_sz))
            
            for i in range(min_len):
                sh_row = recent_sh.iloc[i]
                sz_row = recent_sz.iloc[i]
                
                sh_vol = sh_row.get('volume', 0) / 100000000  # 转换为亿
                sz_vol = sz_row.get('volume', 0) / 100000000  # 转换为亿
                total_vol = sh_vol + sz_vol
                
                # 处理 NaN 值
                import math
                if isinstance(sh_vol, float) and (math.isnan(sh_vol) or math.isinf(sh_vol)):
                    sh_vol = 0
                if isinstance(sz_vol, float) and (math.isnan(sz_vol) or math.isinf(sz_vol)):
                    sz_vol = 0
                if isinstance(total_vol, float) and (math.isnan(total_vol) or math.isinf(total_vol)):
                    total_vol = 0
                
                # 处理日期格式
                date_value = sh_row.get('date', '')
                if isinstance(date_value, str):
                    date_str = date_value
                else:
                    # 如果是datetime对象，转换为字符串
                    date_str = date_value.strftime('%Y-%m-%d') if hasattr(date_value, 'strftime') else str(date_value)
                
                trend_data.append({
                    'date': date_str,
                    'sh_volume': sh_vol,
                    'sz_volume': sz_vol,
                    'total_volume': total_vol
                })
            
            if trend_data:
                print(f"  [OK] 指数历史数据获取成功，共 {len(trend_data)} 天数据")
                print("  趋势数据详情:")
                for i, data in enumerate(trend_data):
                    print(f"    {i+1}. {data['date']}: 沪市{data['sh_volume']:.2f}亿, 深市{data['sz_volume']:.2f}亿, 总计{data['total_volume']:.2f}亿")
                return trend_data
    except Exception as e:
        print(f"  [FAIL] 指数历史数据获取失败: {e}")
    
    # 如果所有尝试都失败，返回空列表
    print("  [FAIL] 无法获取成交额趋势数据，返回空列表")
    return []




def _refresh_trend_data(db_manager, retry_count: int = 3):
    """
    刷新成交额趋势数据 + 北向资金趋势数据并保存到 DB。
    用于 DB 已有今日成交量但趋势数据可能缺失的场景。
    """
    print("  -> 刷新趋势数据...")
    try:
        # 1. 获取最新 30 天成交额趋势
        trend_data = get_volume_trend(retry_count, days=30)
        if trend_data:
            db_manager.save_volume_trend_data(trend_data)
            print(f"  [OK] 趋势数据已刷新: {len(trend_data)} 天")
        else:
            print("  [FAIL] 趋势数据为空，跳过")
    except Exception as e:
        print(f"  [FAIL] 刷新趋势数据失败: {e}")

    try:
        # 2. 获取最新北向资金趋势
        north_data = get_northbound_funds(retry_count, days=10)
        if north_data and north_data.get('north_trend'):
            # 更新 DB 中的 north_trend_json
            import json
            from datetime import datetime as dt
            try:
                conn = db_manager.get_connection()
                if conn:
                    cursor = conn.cursor()
                    cursor.execute(
                        "UPDATE market_volume_data SET north_trend_json = %s "
                        "WHERE trade_date = %s",
                        (json.dumps(north_data['north_trend'], ensure_ascii=False),
                         dt.now().date())
                    )
                    conn.commit()
                    cursor.close()
                    conn.close()
                    print(f"  [OK] 北向趋势已刷新: {len(north_data['north_trend'])} 天")
            except Exception as e:
                print(f"  [FAIL] 保存北向趋势失败: {e}")
    except Exception as e:
        print(f"  [FAIL] 刷新北向趋势失败: {e}")


def analyze_market_volume(retry_count: int = 3):
    """
    分析市场成交额和资金流向

    返回:
        dict: 包含所有市场数据的字典
    """
    print("=" * 60)
    print("开始获取市场成交额和资金流向数据")
    print("=" * 60)
    print()

    # 清除 AKShare 缓存，避免长期运行进程中的缓存数据过期
    _AKSHARE_CACHE.clear()

    # 先检查数据库中是否已有今日数据
    db_manager = DatabaseManager()
    today = datetime.now().date()

    from trading_utils import is_pre_market_or_holiday
    if is_pre_market_or_holiday():
        print("  [提示] 当前处于早盘未开盘阶段（9:25前）或休市，严格使用最近历史数据兜底，不写入今日数据库")
        for days_back in range(1, 6):
            fallback_date = today - timedelta(days=days_back)
            if fallback_date.weekday() >= 5:
                continue
            fallback_data = db_manager.get_market_volume_data(trade_date=fallback_date)
            if fallback_data:
                print(f"  [OK] 找到最近交易日 {fallback_date} 的历史数据并返回")
                return fallback_data
        return None

    print("【检查】检查数据库中是否已有今日数据")
    existing_data = db_manager.get_market_volume_data(trade_date=today)
    if existing_data:
        # DB 已有今日数据，跳过成交量拉取但刷新趋势数据（填补可能存在的缺口）
        print("  [OK] 数据库中已有今日数据，仅刷新趋势数据")
        _refresh_trend_data(db_manager, retry_count)
        return existing_data
    else:
        print("  [FAIL] 数据库中无今日数据，开始获取...")
    print()
    
    # 1. 获取市场成交额数据
    volume_data = get_market_volume_data(retry_count)
    if not volume_data:
        print("[FAIL] 无法获取今日成交额数据，尝试获取最近交易日数据...")
        
        # 尝试获取最近5个交易日的数据
        for days_back in range(1, 6):
            fallback_date = today - timedelta(days=days_back)
            
            # 跳过周末
            if fallback_date.weekday() >= 5:
                continue
                
            print(f"  -> 尝试获取 {fallback_date} 的数据...")
            fallback_data = db_manager.get_market_volume_data(trade_date=fallback_date)
            if fallback_data:
                print(f"  [OK] 找到 {fallback_date} 的数据，使用作为备用")
                return fallback_data
        
        print("[FAIL] 无法获取任何历史数据")
        return None
    print()
    
    # 2. 获取北向资金数据
    north_data = get_northbound_funds(retry_count, days=10)
    if not north_data:
        print("  [FAIL] 北向资金数据获取失败，使用默认值")
        north_data = {'sh_connect_net': 0, 'sz_connect_net': 0, 'north_net': 0, 'north_trend': []}
    print()
    
    # 3. 获取主力资金数据
    main_data = get_main_funds(retry_count)
    if not main_data:
        print("  [FAIL] 主力资金数据获取失败，使用默认值")
        main_data = {'main_net': 0}
    print()
    
    # 4. 获取成交额趋势
    trend_data = get_volume_trend(retry_count, days=30)
    if not trend_data:
        print("  [FAIL] 成交额趋势数据获取失败，使用空列表")
        trend_data = []
    print()
    
    # 5. 计算较昨日变化
    yesterday_volume = 0
    volume_change = 0
    volume_change_pct = 0
    
    if len(trend_data) >= 2:
        today_vol = trend_data[-1]['total_volume']
        yesterday_vol = trend_data[-2]['total_volume']
        
        if yesterday_vol > 0:
            volume_change = today_vol - yesterday_vol
            volume_change_pct = (volume_change / yesterday_vol) * 100
            yesterday_volume = yesterday_vol
    elif len(trend_data) == 1:
        # 如果只有一天数据，尝试从数据库获取昨日数据
        yesterday_date = today - timedelta(days=1)
        if yesterday_date.weekday() >= 5:  # 如果昨天是周末
            yesterday_date = yesterday_date - timedelta(days=yesterday_date.weekday() - 4)  # 回到周五
        
        yesterday_db_data = db_manager.get_market_volume_data(trade_date=yesterday_date)
        if yesterday_db_data:
            yesterday_volume = yesterday_db_data.get('total_volume', 0)
            today_vol = volume_data.get('total_volume', 0)
            if yesterday_volume > 0:
                volume_change = today_vol - yesterday_volume
                volume_change_pct = (volume_change / yesterday_volume) * 100
    
    # 汇总结果
    import math
    
    def safe_value(value, default=0):
        """安全处理值，将 NaN 和 None 转换为默认值"""
        if value is None:
            return default
        if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
            return default
        return value
    
    result = {
        'sh_volume': safe_value(volume_data.get('sh_volume', 0)),
        'sz_volume': safe_value(volume_data.get('sz_volume', 0)),
        'total_volume': safe_value(volume_data.get('total_volume', 0)),
        'yesterday_volume': safe_value(yesterday_volume),
        'volume_change': safe_value(volume_change),
        'volume_change_pct': safe_value(volume_change_pct),
        'trade_date': datetime.now().strftime('%Y-%m-%d'),
        'sh_connect_net': safe_value(north_data.get('sh_connect_net', 0)),
        'sz_connect_net': safe_value(north_data.get('sz_connect_net', 0)),
        'north_net': safe_value(north_data.get('north_net', 0)),
        'north_trend': north_data.get('north_trend', []),
        'main_net': safe_value(main_data.get('main_net', 0)),
        'trend_data': trend_data,
        'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'data_source': '东方财富'
    }
    
    # 打印摘要
    print("=" * 60)
    print("市场成交额和资金流向摘要")
    print("=" * 60)
    print(f"全市场成交额: {result['total_volume']:.2f}亿")
    print(f"  沪市: {result['sh_volume']:.2f}亿")
    print(f"  深市: {result['sz_volume']:.2f}亿")
    if result['yesterday_volume'] > 0:
        print(f"较昨日变化: {result['volume_change']:+.2f}亿 ({result['volume_change_pct']:+.2f}%)")
    print()
    print(f"北向资金净流入: {result['north_net']:+.2f}亿")
    print(f"  沪股通: {result['sh_connect_net']:+.2f}亿")
    print(f"  深股通: {result['sz_connect_net']:+.2f}亿")
    print()
    print(f"主力资金净流入: {result['main_net']:+.2f}亿")
    print("=" * 60)
    
    # 仅在开盘后保存到数据库
    if not is_pre_market_or_holiday():
        if db_manager.save_market_volume_data(result):
            print("\n[OK] 市场成交额数据已保存到数据库")
        else:
            print("\n[FAIL] 市场成交额数据保存到数据库失败")
    else:
        print("\n[SKIP] 早盘未开盘，跳过保存到数据库以防污染今日数据")
    
    # 保存趋势数据到数据库
    if trend_data and db_manager.save_volume_trend_data(trend_data):
        print("[OK] 成交额趋势数据已保存到数据库")
    else:
        print("[FAIL] 成交额趋势数据保存到数据库失败")
    
    return result


def main():
    """主函数"""
    # 初始化数据库
    db_manager = DatabaseManager()
    db_manager.init_database()
    
    print(f"开始获取市场成交额数据: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    market_data = analyze_market_volume(retry_count=3)
    
    if market_data:
        print("\n✓ 数据获取成功！")
        return market_data
    else:
        print("\n✗ 数据获取失败！")
        return None


if __name__ == "__main__":
    main()
