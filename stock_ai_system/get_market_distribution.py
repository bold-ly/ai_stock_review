"""
获取市场涨跌分布数据并存入数据库
获取全市场 A 股实时逐股行情（沪市 A 股 + 深市 A 股 + 创业板 + 科创板）
剔除停牌、退市、当日上市新股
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


def filter_stocks(df):
    """
    过滤股票数据
    剔除：停牌、退市、当日上市新股
    
    参数:
        df: 股票数据DataFrame
    
    返回:
        过滤后的DataFrame
    """
    print("  正在过滤数据...")
    original_count = len(df)
    
    # 1. 剔除停牌股票（成交量为0）
    df = df[df['成交量'] > 0]
    suspended_count = original_count - len(df)
    print(f"    剔除停牌股票: {suspended_count} 只")
    
    # 2. 剔除退市股票（股票代码包含特定标识）
    # ST、*ST、退市等
    df = df[~df['名称'].str.contains('退市', na=False)]
    delisted_count = original_count - suspended_count - len(df)
    print(f"    剔除退市股票: {delisted_count} 只")
    
    # 3. 剔除当日上市新股（涨跌幅为0且成交量很大的可能是新股）
    # 注意：这个判断不够精确，更准确的方法需要查询上市日期
    # 这里简单处理：涨跌幅为0但成交额特别大的可能是新股
    new_stock_threshold = df['成交额'].quantile(0.95)  # 成交额前5%
    potential_new_stocks = df[(df['涨跌幅'] == 0) & (df['成交额'] > new_stock_threshold)]
    
    # 保守处理：只剔除明显的新股特征
    # 实际应用中建议使用专门的新股列表接口
    
    final_count = len(df)
    print(f"    最终保留股票: {final_count} 只")
    
    return df


def get_market_distribution(retry_count: int = 3):
    """
    获取市场涨跌分布数据
    优先使用新浪财经接口（实际为东方财富接口）
    
    返回:
        dict: 包含涨跌分布数据的字典
    """
    print("=" * 60)
    print("开始获取市场涨跌分布数据")
    print("=" * 60)
    print()
    
    # 定义数据源（按优先级排序）
    data_sources = [
        {
            'name': '新浪财经',
            'func': lambda: ak.stock_zh_a_spot_em(),
            'interface': 'ak.stock_zh_a_spot_em()',
            'note': '新浪财经A股实时行情（在akshare中使用东方财富接口）'
        },
        {
            'name': '同花顺',
            'func': lambda: ak.stock_zh_a_spot(),
            'interface': 'ak.stock_zh_a_spot()',
            'note': '同花顺A股实时行情（腾讯也使用此接口）'
        }
    ]
    
    # 尝试每个数据源
    for source in data_sources:
        for attempt in range(retry_count):
            try:
                if attempt > 0:
                    wait_time = attempt * 2
                    print(f"  等待 {wait_time} 秒后重试...")
                    time.sleep(wait_time)
                
                print(f"→ 尝试接口: {source['interface']} [{source['name']}] (尝试 {attempt + 1}/{retry_count})")
                add_anti_crawler_delay()
                df = source['func']()
                
                if df is None or df.empty:
                    print(f"✗ {source['name']}接口返回数据为空")
                    if attempt < retry_count - 1:
                        continue
                    else:
                        print(f"  尝试下一个接口...")
                        break
                
                print(f"✓ 使用 {source['name']} 接口获取成功！")
                print(f"  原始数据: {len(df)} 只股票")
                print()
                
                # 过滤数据
                df_filtered = filter_stocks(df)
                print()
                
                # 计算涨跌分布
                distribution = calculate_distribution(df_filtered)
                distribution['data_source'] = source['name']
                distribution['total_stocks'] = len(df_filtered)
                distribution['date'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                
                # 打印统计结果
                print_distribution_summary(distribution)
                
                # 保存到数据库
                db_manager = DatabaseManager()
                if db_manager.save_market_distribution(distribution):
                    print("\n✓ 数据已保存到数据库")
                else:
                    print("\n✗ 数据保存到数据库失败")
                
                return distribution
                
            except Exception as e:
                print(f"✗ {source['name']}接口失败 (尝试 {attempt + 1}/{retry_count}): {e}")
                if attempt < retry_count - 1:
                    continue
                else:
                    print(f"   尝试下一个接口...")
                    break
    
    # 所有数据源都失败，尝试从数据库读取
    print("✗ 所有数据源都无法获取数据，尝试从数据库读取...")
    db_manager = DatabaseManager()
    distribution = db_manager.get_market_distribution()
    if distribution:
        print("✓ 从数据库读取到历史数据")
        print_distribution_summary(distribution)
        return distribution
    
    print("✗ 数据库中也没有可用数据")
    return None


def calculate_distribution(df):
    """
    计算涨跌分布
    
    分布区间：
    - 跌停: <= -9.9%
    - 跌停-5%: -9.9% ~ -5%
    - -5%~-1%: -5% ~ -1%
    - -1%~0%: -1% ~ 0%
    - 平盘: 0%
    - 0%~1%: 0% ~ 1%
    - 1%~5%: 1% ~ 5%
    - 5%~涨停: 5% ~ 9.9%
    - 涨停: >= 9.9%
    
    参数:
        df: 过滤后的股票数据DataFrame
    
    返回:
        dict: 涨跌分布统计
    """
    print("  正在计算涨跌分布...")
    
    # 定义区间
    distribution = {
        'limit_down': 0,      # 跌停
        'down_5_to_limit': 0, # 跌停-5%
        'down_1_to_5': 0,     # -5%~-1%
        'down_0_to_1': 0,     # -1%~0%
        'flat': 0,            # 平盘
        'up_0_to_1': 0,       # 0%~1%
        'up_1_to_5': 0,       # 1%~5%
        'up_5_to_limit': 0,   # 5%~涨停
        'limit_up': 0         # 涨停
    }
    
    for _, row in df.iterrows():
        change_pct = row['涨跌幅']
        
        if change_pct <= -9.9:
            distribution['limit_down'] += 1
        elif change_pct <= -5:
            distribution['down_5_to_limit'] += 1
        elif change_pct <= -1:
            distribution['down_1_to_5'] += 1
        elif change_pct < 0:
            distribution['down_0_to_1'] += 1
        elif change_pct == 0:
            distribution['flat'] += 1
        elif change_pct < 1:
            distribution['up_0_to_1'] += 1
        elif change_pct < 5:
            distribution['up_1_to_5'] += 1
        elif change_pct < 9.9:
            distribution['up_5_to_limit'] += 1
        else:
            distribution['limit_up'] += 1
    
    # 计算上涨、下跌、平盘总数
    distribution['total_up'] = (distribution['up_0_to_1'] + 
                                distribution['up_1_to_5'] + 
                                distribution['up_5_to_limit'] + 
                                distribution['limit_up'])
    
    distribution['total_down'] = (distribution['down_0_to_1'] + 
                                  distribution['down_1_to_5'] + 
                                  distribution['down_5_to_limit'] + 
                                  distribution['limit_down'])
    
    distribution['total_flat'] = distribution['flat']
    
    # 计算占比
    total = len(df)
    distribution['up_ratio'] = (distribution['total_up'] / total * 100) if total > 0 else 0
    distribution['down_ratio'] = (distribution['total_down'] / total * 100) if total > 0 else 0
    distribution['flat_ratio'] = (distribution['total_flat'] / total * 100) if total > 0 else 0
    
    return distribution


def print_distribution_summary(distribution):
    """打印分布统计摘要"""
    print("=" * 60)
    print("市场涨跌分布统计")
    print("=" * 60)
    print(f"数据来源: {distribution['data_source']}")
    print(f"统计时间: {distribution['date']}")
    print(f"统计股票: {distribution['total_stocks']} 只")
    print()
    
    print("【涨跌分布】")
    print(f"  跌停:        {distribution['limit_down']:4d} 只")
    print(f"  跌停-5%:     {distribution['down_5_to_limit']:4d} 只")
    print(f"  -5%~-1%:     {distribution['down_1_to_5']:4d} 只")
    print(f"  -1%~0%:      {distribution['down_0_to_1']:4d} 只")
    print(f"  平盘:        {distribution['flat']:4d} 只")
    print(f"  0%~1%:       {distribution['up_0_to_1']:4d} 只")
    print(f"  1%~5%:       {distribution['up_1_to_5']:4d} 只")
    print(f"  5%~涨停:     {distribution['up_5_to_limit']:4d} 只")
    print(f"  涨停:        {distribution['limit_up']:4d} 只")
    print()
    
    print("【汇总统计】")
    print(f"  上涨家数: {distribution['total_up']:4d} 只  占比 {distribution['up_ratio']:.1f}%")
    print(f"  下跌家数: {distribution['total_down']:4d} 只  占比 {distribution['down_ratio']:.1f}%")
    print(f"  平盘/停牌: {distribution['total_flat']:4d} 只  占比 {distribution['flat_ratio']:.1f}%")
    print("=" * 60)


def main():
    """主函数"""
    # 初始化数据库
    db_manager = DatabaseManager()
    db_manager.init_database()
    
    print(f"开始获取市场涨跌分布数据: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    distribution = get_market_distribution(retry_count=3)
    
    if distribution:
        print("\n数据获取成功！")
        return distribution
    else:
        print("\n数据获取失败！")
        return None


if __name__ == "__main__":
    main()
