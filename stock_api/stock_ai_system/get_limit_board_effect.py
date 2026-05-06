"""
获取打板效应数据并存入数据库
包括：昨日非一字涨停股票总数、开盘收益分布、打板成功率、打板盈利率等
"""
import akshare as ak
import tushare as ts
import pandas as pd
import time
import random
from datetime import datetime, timedelta
from db_manager import DatabaseManager

# Tushare配置
TUSHARE_TOKEN = "4c57573e64c0e10e9b86b7c3f051c96d032d2ba81282bdefa01d8640"  # 请替换为你的tushare token
ts.set_token(TUSHARE_TOKEN)
pro = ts.pro_api()


def add_anti_crawler_delay():
    """添加反爬虫延迟"""
    delay = random.uniform(1, 3)
    time.sleep(delay)


def get_limit_board_effect(retry_count: int = 3):
    """
    获取打板效应数据
    包括：昨日非一字涨停股票总数、开盘收益分布、打板成功率、打板盈利率
    
    返回:
        dict: 包含所有打板效应数据的字典
    """
    print("=" * 60)
    print("开始获取打板效应数据")
    print("=" * 60)
    print()
    
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")
    today = datetime.now().strftime("%Y%m%d")
    
    # 1. 获取昨日涨停池数据
    print("【1/3】获取昨日涨停池数据")
    df_yesterday = None
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                time.sleep(attempt * 2)
            
            print(f"  → 尝试获取昨日涨停数据 (尝试 {attempt + 1}/{retry_count})...")
            add_anti_crawler_delay()
            df_yesterday = ak.stock_zt_pool_em(date=yesterday)
            
            if df_yesterday is not None and not df_yesterday.empty:
                print(f"  ✓ 获取成功，昨日涨停 {len(df_yesterday)} 只")
                break
        except Exception as e:
            if attempt == retry_count - 1:
                print(f"  ✗ 获取失败: {e}")
    
    if df_yesterday is None or df_yesterday.empty:
        print("  → 尝试从数据库读取历史数据...")
        db_manager = DatabaseManager()
        return db_manager.get_limit_board_effect()
    
    print()
    
    # 2. 筛选非一字涨停股票
    print("【2/3】筛选非一字涨停股票")
    # 一字涨停特征：首次涨停时间在09:25（集合竞价）或开盘价等于涨停价
    non_yizi_stocks = []
    
    if '首次涨停时间' in df_yesterday.columns:
        # 排除首次涨停时间为09:25的股票（集合竞价一字板）
        df_non_yizi = df_yesterday[df_yesterday['首次涨停时间'] != '09:25:00']
        non_yizi_stocks = df_non_yizi['代码'].tolist()
        print(f"  ✓ 昨日非一字涨停: {len(non_yizi_stocks)} 只")
    else:
        # 如果没有首次涨停时间字段，使用全部涨停股
        non_yizi_stocks = df_yesterday['代码'].tolist()
        print(f"  ✓ 昨日涨停股票: {len(non_yizi_stocks)} 只（无法区分一字板）")
    
    print()
    
    # 3. 获取今日行情数据
    print("【3/3】获取今日行情数据")
    df_today = None
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                wait_time = attempt * 2
                print(f"  等待 {wait_time} 秒后重试...")
                time.sleep(wait_time)
            
            print(f"  → 使用Tushare获取今日行情 (尝试 {attempt + 1}/{retry_count})...")
            time.sleep(0.5)  # Tushare限流
            
            # 使用Tushare获取今日行情
            df_today = pro.daily(trade_date=today)
            
            if df_today is not None and not df_today.empty:
                # 转换为6位代码格式
                df_today['代码'] = df_today['ts_code'].apply(lambda x: x.split('.')[0])
                df_today['涨跌幅'] = df_today['pct_chg']
                print(f"  ✓ 获取成功，共 {len(df_today)} 只股票")
                break
        except Exception as e:
            if attempt == retry_count - 1:
                print(f"  ✗ Tushare获取失败: {e}")
    
    if df_today is None or df_today.empty:
        print("  → 尝试从数据库读取历史数据...")
        db_manager = DatabaseManager()
        return db_manager.get_limit_board_effect()
    
    print()
    
    # 4. 计算打板效应数据
    print("【计算】打板效应统计")
    
    # 筛选昨日非一字涨停股票的今日表现
    df_performance = df_today[df_today['代码'].isin(non_yizi_stocks)]
    
    if df_performance.empty:
        print("  ✗ 未找到昨日涨停股的今日数据")
        db_manager = DatabaseManager()
        return db_manager.get_limit_board_effect()
    
    # 昨日非一字涨停股票总数
    non_yizi_count = len(non_yizi_stocks)
    
    # 开盘收益分布（按涨跌幅区间统计）
    distribution = {
        'down_10': 0,  # -10%以下
        'down_8': 0,   # -10%~-8%
        'down_6': 0,   # -8%~-6%
        'down_4': 0,   # -6%~-4%
        'down_2': 0,   # -4%~-2%
        'flat': 0,     # -2%~0%
        'up_2': 0,     # 0%~2%
        'up_4': 0,     # 2%~4%
        'up_6': 0,     # 4%~6%
        'up_8': 0,     # 6%~8%
        'up_10': 0     # 8%以上
    }
    
    for _, row in df_performance.iterrows():
        change = row['涨跌幅']
        if change < -10:
            distribution['down_10'] += 1
        elif change < -8:
            distribution['down_8'] += 1
        elif change < -6:
            distribution['down_6'] += 1
        elif change < -4:
            distribution['down_4'] += 1
        elif change < -2:
            distribution['down_2'] += 1
        elif change < 0:
            distribution['flat'] += 1
        elif change < 2:
            distribution['up_2'] += 1
        elif change < 4:
            distribution['up_4'] += 1
        elif change < 6:
            distribution['up_6'] += 1
        elif change < 8:
            distribution['up_8'] += 1
        else:
            distribution['up_10'] += 1
    
    # 打板成功率（今日上涨的比例）
    success_count = len(df_performance[df_performance['涨跌幅'] > 0])
    success_rate = (success_count / len(df_performance) * 100) if len(df_performance) > 0 else 0
    
    # 打板盈利率（平均涨跌幅）
    profit_rate = df_performance['涨跌幅'].mean()
    
    # 打板综合评分（0-100分）
    # 公式：成功率 * 0.6 + (盈利率/10 * 100) * 0.4
    comprehensive_score = success_rate * 0.6 + (profit_rate / 10 * 100) * 0.4
    comprehensive_score = max(0, min(100, comprehensive_score))
    
    print(f"  昨日非一字涨停: {non_yizi_count} 只")
    print(f"  打板成功率: {success_rate:.2f}%")
    print(f"  打板盈利率: {profit_rate:.2f}%")
    print(f"  打板综合评分: {comprehensive_score:.1f}分")
    print()
    
    print("  开盘收益分布:")
    print(f"    -10%以下: {distribution['down_10']} 只")
    print(f"    -10%~-8%: {distribution['down_8']} 只")
    print(f"    -8%~-6%: {distribution['down_6']} 只")
    print(f"    -6%~-4%: {distribution['down_4']} 只")
    print(f"    -4%~-2%: {distribution['down_2']} 只")
    print(f"    -2%~0%: {distribution['flat']} 只")
    print(f"    0%~2%: {distribution['up_2']} 只")
    print(f"    2%~4%: {distribution['up_4']} 只")
    print(f"    4%~6%: {distribution['up_6']} 只")
    print(f"    6%~8%: {distribution['up_8']} 只")
    print(f"    8%以上: {distribution['up_10']} 只")
    print()
    
    # 汇总结果
    result = {
        'non_yizi_count': non_yizi_count,
        'success_rate': success_rate,
        'profit_rate': profit_rate,
        'comprehensive_score': comprehensive_score,
        'dist_down_10': distribution['down_10'],
        'dist_down_8': distribution['down_8'],
        'dist_down_6': distribution['down_6'],
        'dist_down_4': distribution['down_4'],
        'dist_down_2': distribution['down_2'],
        'dist_flat': distribution['flat'],
        'dist_up_2': distribution['up_2'],
        'dist_up_4': distribution['up_4'],
        'dist_up_6': distribution['up_6'],
        'dist_up_8': distribution['up_8'],
        'dist_up_10': distribution['up_10'],
        'success_count': success_count,
        'total_count': len(df_performance),
        'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'data_source': '东方财富'
    }
    
    # 打印摘要
    print("=" * 60)
    print("打板效应数据摘要")
    print("=" * 60)
    print(f"昨日非一字涨停: {non_yizi_count} 只")
    print(f"打板成功率: {success_rate:.2f}%")
    print(f"打板盈利率: {profit_rate:.2f}%")
    print(f"打板综合评分: {comprehensive_score:.1f}分")
    print("=" * 60)
    
    # 保存到数据库
    db_manager = DatabaseManager()
    if db_manager.save_limit_board_effect(result):
        print("\n✓ 数据已保存到数据库")
    else:
        print("\n✗ 数据保存到数据库失败")
    
    return result


def main():
    """主函数"""
    # 初始化数据库
    db_manager = DatabaseManager()
    db_manager.init_database()
    
    print(f"开始获取打板效应数据: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    effect_data = get_limit_board_effect(retry_count=3)
    
    if effect_data:
        print("\n✓ 数据获取成功！")
        return effect_data
    else:
        print("\n✗ 数据获取失败！")
        return None


if __name__ == "__main__":
    main()
