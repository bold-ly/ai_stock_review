"""
获取市场成交额和资金流向数据并存入数据库
包括：全市场成交额、北向资金净流入、主力资金净流入、成交额趋势等
"""
import akshare as ak
import pandas as pd
import time
import random
from datetime import datetime, timedelta
from db_manager import DatabaseManager


def add_anti_crawler_delay():
    """添加反爬虫延迟"""
    delay = random.uniform(1, 3)
    time.sleep(delay)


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

    print("  → 通过A股实时行情汇总...")
    try:
        add_anti_crawler_delay()
        # 获取A股实时行情
        df_stocks = ak.stock_zh_a_spot()
        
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
                print(f"  ✓ 实时行情汇总获取成功")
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
        print(f"  ✗ 实时行情汇总也失败: {e}")
    
    return None


def get_northbound_funds(retry_count: int = 3):
    """
    获取北向资金净流入数据（陆股通买入额 - 卖出额）
    
    返回:
        dict: 包含北向资金数据
    """
    print("【2/4】获取北向资金数据")
    

    
    # # 方法2：使用东方财富资金接口
    # print("  → 尝试东方财富接口...")
    # for attempt in range(retry_count):
    #     try:
    #         if attempt > 0:
    #             time.sleep(attempt * 2)
    #
    #         add_anti_crawler_delay()
    #         df_north_sina = ak.stock_hsgt_fund_flow_summary_em()
    #
    #         if df_north_sina is not None and not df_north_sina.empty:
    #             print(f"  → 东方财富数据列名: {list(df_north_sina.columns)}")
    #             # 获取最新数据
    #             latest = df_north_sina.iloc[-1]
    #             print(f"  → 最新数据: {latest.to_dict()}")
    #
    #             # 北向资金净流入
    #             sh_net = 0
    #             sz_net = 0
    #
    #             # 尝试不同的字段名
    #             if '沪股通' in latest:
    #                 sh_net = float(latest['沪股通'])
    #             if '深股通' in latest:
    #                 sz_net = float(latest['深股通'])
    #
    #             north_net = sh_net + sz_net
    #
    #             if north_net != 0:
    #                 print(f"  ✓ 新浪接口获取成功")
    #                 print(f"    沪股通净流入: {sh_net:.2f}亿")
    #                 print(f"    深股通净流入: {sz_net:.2f}亿")
    #                 print(f"    北向资金净流入: {north_net:.2f}亿")
    #
    #                 return {
    #                     'sh_connect_net': sh_net,
    #                     'sz_connect_net': sz_net,
    #                     'north_net': north_net
    #                 }
    #     except Exception as e:
    #         if attempt == retry_count - 1:
    #             print(f"  ✗ 新浪接口也失败: {e}")
    
    # 方法3：使用历史数据接口
    print("  → 尝试历史数据接口...")
    try:
        add_anti_crawler_delay()
        df_north_hist = ak.stock_hsgt_hist_em(symbol="北向资金")
        
        if df_north_hist is not None and not df_north_hist.empty:
            print(f"  → 历史数据列名: {list(df_north_hist.columns)}")
            
            # 获取最新一天的数据
            latest = df_north_hist.iloc[-1]
            print(f"  → 最新数据: {latest.to_dict()}")
            
            # 尝试获取当日数据
            today_str = datetime.now().strftime('%Y-%m-%d')
            today_data = df_north_hist[df_north_hist['日期'] == today_str]
            
            if not today_data.empty:
                latest = today_data.iloc[-1]
            
            # 尝试不同的字段名
            north_net = latest['当日资金流入']
            
            # 处理 NaN 值
            import math
            if isinstance(north_net, float) and (math.isnan(north_net) or math.isinf(north_net)):
                north_net = 0

            if north_net != 0:
                print(f"  ✓ 历史数据接口获取成功")
                print(f"    北向资金净流入: {north_net:.2f}亿")

                return {
                    'sh_connect_net': north_net * 0.6,  # 按比例估算
                    'sz_connect_net': north_net * 0.4,
                    'north_net': north_net
                }
    except Exception as e:
        print(f"  ✗ 历史数据接口也失败: {e}")
    
    # 方法4：使用个股资金流向接口
    print("  → 尝试个股资金流向接口...")
    try:
        add_anti_crawler_delay()
        df_individual = ak.stock_hsgt_individual_em(symbol="沪股通")
        
        if df_individual is not None and not df_individual.empty:
            print(f"  → 个股资金流向列名: {list(df_individual.columns)}")
            
            # 计算净流入
            if '成交净买额' in df_individual.columns:
                sh_net = df_individual['成交净买额'].sum() / 100000000  # 转换为亿
                
                add_anti_crawler_delay()
                df_individual_sz = ak.stock_hsgt_individual_em(symbol="深股通")
                
                if df_individual_sz is not None and not df_individual_sz.empty:
                    sz_net = df_individual_sz['成交净买额'].sum() / 100000000
                    north_net = sh_net + sz_net
                    
                    # 处理 NaN 值
                    import math
                    if isinstance(sh_net, float) and (math.isnan(sh_net) or math.isinf(sh_net)):
                        sh_net = 0
                    if isinstance(sz_net, float) and (math.isnan(sz_net) or math.isinf(sz_net)):
                        sz_net = 0
                    if isinstance(north_net, float) and (math.isnan(north_net) or math.isinf(north_net)):
                        north_net = 0
                    
                    print(f"  ✓ 个股资金流向接口获取成功")
                    print(f"    沪股通净流入: {sh_net:.2f}亿")
                    print(f"    深股通净流入: {sz_net:.2f}亿")
                    print(f"    北向资金净流入: {north_net:.2f}亿")
                    
                    return {
                        'sh_connect_net': sh_net,
                        'sz_connect_net': sz_net,
                        'north_net': north_net
                    }
    except Exception as e:
        print(f"  ✗ 个股资金流向接口也失败: {e}")
    
    print("  ✗ 所有北向资金接口都失败，返回默认值")
    return {
        'sh_connect_net': 0,
        'sz_connect_net': 0,
        'north_net': 0
    }


def get_main_funds(retry_count: int = 3):
    """
    获取主力资金净流入数据
    
    返回:
        dict: 包含主力资金数据
    """
    print("【3/4】获取主力资金数据")
    print("  → 尝试市场资金流向接口...")
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                time.sleep(attempt * 2)
            
            add_anti_crawler_delay()
            df_market_flow = ak.stock_market_fund_flow()
            
            if df_market_flow is not None and not df_market_flow.empty:
                latest = df_market_flow.iloc[-1]
                
                # 主力资金净流入
                main_net = latest.get('主力净流入-净额', 0) if '主力净流入-净额' in latest else 0
                
                # 如果是字符串，尝试转换
                if isinstance(main_net, str):
                    try:
                        # 移除可能的单位符号
                        main_net = main_net.replace('亿', '').replace('万', '').replace(',', '')
                        main_net = float(main_net)
                        if '万' in str(latest.get('主力净流入-净额', '')):
                            main_net = main_net / 10000  # 万转亿
                    except:
                        main_net = 0
                
                # 处理 NaN 值
                import math
                if isinstance(main_net, float) and (math.isnan(main_net) or math.isinf(main_net)):
                    main_net = 0
                
                print(f"  ✓ 市场资金流向接口获取成功")
                print(f"    主力净流入-净额: {main_net:.2f}亿")
                
                return {
                    'main_net': main_net
                }
        except Exception as e:
            if attempt == retry_count - 1:
                print(f"  ✗ 市场资金流向接口失败: {e}")
    
    # 如果所有尝试都失败，返回默认值
    print("  ✗ 无法获取主力资金数据，返回默认值")
    return {
        'main_net': 0
    }


def get_volume_trend(retry_count: int = 3, days: int = 10):
    """
    获取成交额趋势数据（最近N天）
    
    参数:
        days: 获取天数
    
    返回:
        list: 包含历史成交额数据
    """
    print(f"【4/4】获取成交额趋势数据（最近{days}天）")
    
    # 方法1：通过指数历史数据获取
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                time.sleep(attempt * 2)
            
            print(f"  → 获取指数历史成交额数据 (尝试 {attempt + 1}/{retry_count})...")
            add_anti_crawler_delay()
            
            # 获取沪深市场历史成交额
            df_sh_hist = ak.stock_zh_index_daily(symbol="sh000001")
            add_anti_crawler_delay()
            df_sz_hist = ak.stock_zh_index_daily(symbol="sz399001")
            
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
                    print(f"  ✓ 指数历史数据获取成功，共 {len(trend_data)} 天数据")
                    print("  趋势数据详情:")
                    for i, data in enumerate(trend_data):
                        print(f"    {i+1}. {data['date']}: 沪市{data['sh_volume']:.2f}亿, 深市{data['sz_volume']:.2f}亿, 总计{data['total_volume']:.2f}亿")
                    return trend_data
        except Exception as e:
            if attempt == retry_count - 1:
                print(f"  ✗ 指数历史数据获取失败: {e}")
    
    # 如果所有尝试都失败，返回空列表
    print("  ✗ 无法获取成交额趋势数据，返回空列表")
    return []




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
    
    # 先检查数据库中是否已有今日数据
    db_manager = DatabaseManager()
    today = datetime.now().date()
    
    print("【检查】检查数据库中是否已有今日数据")
    existing_data = db_manager.get_market_volume_data(trade_date=today)
    if existing_data:
        # print(f"  ✓ 数据库中已有今日数据")
        # user_input = input("  是否重新获取？(y/n): ").strip().lower()
        # if user_input != 'y':
        #     print("  → 使用数据库中的数据")
        return existing_data
    else:
        print("  ✗ 数据库中无今日数据，开始获取...")
    print()
    
    # 1. 获取市场成交额数据
    volume_data = get_market_volume_data(retry_count)
    if not volume_data:
        print("✗ 无法获取今日成交额数据，尝试获取最近交易日数据...")
        
        # 尝试获取最近5个交易日的数据
        for days_back in range(1, 6):
            fallback_date = today - timedelta(days=days_back)
            
            # 跳过周末
            if fallback_date.weekday() >= 5:
                continue
                
            print(f"  → 尝试获取 {fallback_date} 的数据...")
            fallback_data = db_manager.get_market_volume_data(trade_date=fallback_date)
            if fallback_data:
                print(f"  ✓ 找到 {fallback_date} 的数据，使用作为备用")
                return fallback_data
        
        print("✗ 无法获取任何历史数据")
        return None
    print()
    
    # 2. 获取北向资金数据
    north_data = get_northbound_funds(retry_count)
    if not north_data:
        print("  ✗ 北向资金数据获取失败，使用默认值")
        north_data = {'sh_connect_net': 0, 'sz_connect_net': 0, 'north_net': 0}
    print()
    
    # 3. 获取主力资金数据
    main_data = get_main_funds(retry_count)
    if not main_data:
        print("  ✗ 主力资金数据获取失败，使用默认值")
        main_data = {'main_net': 0}
    print()
    
    # 4. 获取成交额趋势
    trend_data = get_volume_trend(retry_count, days=10)
    if not trend_data:
        print("  ✗ 成交额趋势数据获取失败，使用空列表")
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
    
    # 保存到数据库
    if db_manager.save_market_volume_data(result):
        print("\n✓ 市场成交额数据已保存到数据库")
    else:
        print("\n✗ 市场成交额数据保存到数据库失败")
    
    # 保存趋势数据到数据库
    if trend_data and db_manager.save_volume_trend_data(trend_data):
        print("✓ 成交额趋势数据已保存到数据库")
    else:
        print("✗ 成交额趋势数据保存到数据库失败")
    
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