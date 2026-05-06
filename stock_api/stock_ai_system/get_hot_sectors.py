"""
获取热点题材板块数据并存入数据库
包括：题材板块涨跌幅、涨停家数、龙头股、强度标签等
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
    
    return today.strftime("%Y%m%d")


def get_stock_data(retry_count: int = 3):
    """
    获取所有A股行情数据
    如果当天获取失败，自动回退到前一交易日
    
    返回:
        DataFrame: 包含股票代码、名称、昨收价、收盘价、涨跌幅等
    """
    print("【1/4】获取A股行情数据")
    
    # 尝试最近5个交易日
    for days_back in range(5):
        trade_date_obj = datetime.now() - timedelta(days=days_back)
        
        # 跳过周末
        if trade_date_obj.weekday() >= 5:
            continue
        
        trade_date = trade_date_obj.strftime("%Y-%m-%d")
        print(f"  尝试日期: {trade_date}")
        
        for attempt in range(retry_count):
            try:
                if attempt > 0:
                    time.sleep(attempt * 3)
                
                print(f"  → 使用akshare获取A股行情数据 (尝试 {attempt + 1}/{retry_count})...")
                add_anti_crawler_delay()
                
                # 使用akshare获取A股实时行情
                df = ak.stock_zh_a_spot()
                
                if df is not None and not df.empty:
                    # akshare返回的字段已经是中文，直接使用
                    print(f"  ✓ 获取成功，日期: {trade_date}，共 {len(df)} 只股票")
                    return df
            except Exception as e:
                if attempt == retry_count - 1:
                    print(f"  ✗ akshare获取失败: {e}")
        
        print(f"  ✗ 日期 {trade_date} 获取失败，尝试前一交易日...")
    
    print("  ✗ 无法获取最近5个交易日的数据")
    return None


def get_stock_concepts(retry_count: int = 3):
    """
    获取股票所属的概念/题材
    
    返回:
        DataFrame: 包含股票代码和概念标签
    """
    print("【2/4】获取股票概念标签")
    
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                time.sleep(attempt * 2)
            
            print(f"  → 获取概念板块数据 (尝试 {attempt + 1}/{retry_count})...")
            add_anti_crawler_delay()
            
            # 获取概念板块成分股
            df_concept = ak.stock_board_concept_cons_em(symbol="全部概念")
            
            if df_concept is not None and not df_concept.empty:
                print(f"  ✓ 获取成功，共 {len(df_concept)} 条记录")
                return df_concept
        except Exception as e:
            if attempt == retry_count - 1:
                print(f"  ✗ 获取失败: {e}")
    
    return None


def get_limit_up_stocks(retry_count: int = 3):
    """
    获取涨停股票列表
    如果当天获取失败，自动回退到前一交易日
    
    返回:
        DataFrame: 涨停股票数据
    """
    print("【3/4】获取涨停股票数据")
    
    # 尝试最近5个交易日
    for days_back in range(5):
        trade_date_obj = datetime.now() - timedelta(days=days_back)
        
        # 跳过周末
        if trade_date_obj.weekday() >= 5:
            continue
        
        trade_date = trade_date_obj.strftime("%Y%m%d")
        print(f"  尝试日期: {trade_date}")
        
        for attempt in range(retry_count):
            try:
                if attempt > 0:
                    time.sleep(attempt * 2)
                
                print(f"  → 获取涨停池数据 (尝试 {attempt + 1}/{retry_count})...")
                add_anti_crawler_delay()
                
                df = ak.stock_zt_pool_em(date=trade_date)
                
                if df is not None and not df.empty:
                    print(f"  ✓ 获取成功，日期: {trade_date}，共 {len(df)} 只涨停股")
                    return df
            except Exception as e:
                if attempt == retry_count - 1:
                    print(f"  ✗ 获取失败: {e}")
        
        print(f"  ✗ 日期 {trade_date} 获取失败，尝试前一交易日...")
    
    print("  ✗ 无法获取最近5个交易日的涨停数据")
    return pd.DataFrame()


def calculate_sector_strength(change_pct: float, limit_up_count: int) -> str:
    """
    计算板块强度标签
    
    参数:
        change_pct: 板块涨跌幅
        limit_up_count: 涨停家数
    
    返回:
        str: 强度标签
    """
    if change_pct >= 5 and limit_up_count >= 10:
        return "极强"
    elif change_pct >= 4 and limit_up_count >= 6:
        return "强势"
    elif change_pct >= 3 and limit_up_count >= 5:
        return "较强"
    elif change_pct >= 2 and limit_up_count >= 3:
        return "关注"
    else:
        return "轮动"


def analyze_hot_sectors(retry_count: int = 3):
    """
    分析热点题材板块
    
    返回:
        list: 板块分析结果列表
    """
    print("=" * 60)
    print("开始分析热点题材板块")
    print("=" * 60)
    print()
    
    # 先检查数据库中是否已有今日数据
    db_manager = DatabaseManager()
    today = datetime.now().date()
    
    print("【检查】检查数据库中是否已有今日数据")
    existing_data = db_manager.get_hot_sectors(trade_date=today, limit=1)
    if existing_data:
        print(f"  ✓ 数据库中已有今日数据（{len(existing_data)} 条记录）")
        user_input = input("  是否重新获取？(y/n): ").strip().lower()
        if user_input != 'y':
            print("  → 使用数据库中的数据")
            return db_manager.get_hot_sectors(trade_date=today, limit=50)
    else:
        print("  ✗ 数据库中无今日数据，开始获取...")
    print()
    
    # 1. 获取股票行情数据
    df_stock = get_stock_data(retry_count)
    if df_stock is None or df_stock.empty:
        print("✗ 无法获取股票数据，尝试从数据库读取历史数据...")
        return db_manager.get_hot_sectors()
    print()
    
    # 2. 获取概念板块数据
    df_concept = get_stock_concepts(retry_count)
    if df_concept is None or df_concept.empty:
        print("✗ 无法获取概念数据，尝试从数据库读取历史数据...")
        return db_manager.get_hot_sectors()
    print()
    
    # 3. 获取涨停股票
    df_limit_up = get_limit_up_stocks(retry_count)
    print()
    
    # 4. 按概念板块分组统计
    print("【4/4】按概念板块分组统计")
    
    # 获取所有概念板块列表
    concepts = df_concept['板块名称'].unique() if '板块名称' in df_concept.columns else []
    
    sector_results = []
    
    for concept in concepts[:50]:  # 限制处理前50个概念，避免处理时间过长
        try:
            # 获取该概念的成分股
            concept_stocks = df_concept[df_concept['板块名称'] == concept]['代码'].tolist()
            
            if not concept_stocks:
                continue
            
            # 筛选该概念的股票行情
            concept_df = df_stock[df_stock['代码'].isin(concept_stocks)]
            
            if concept_df.empty:
                continue
            
            # 计算板块涨跌幅（等权平均）
            avg_change = concept_df['涨跌幅'].mean()
            
            # 统计涨停家数
            limit_up_count = len([code for code in concept_stocks if code in df_limit_up['代码'].tolist()])
            
            # 选出龙头股（按涨跌幅排序，取前3只）
            top_stocks = concept_df.nlargest(3, '涨跌幅')
            leader_stock = ""
            leader_code = ""
            leader_change = 0.0
            
            if not top_stocks.empty:
                leader_stock = top_stocks.iloc[0]['名称']
                leader_code = top_stocks.iloc[0]['代码']
                leader_change = top_stocks.iloc[0]['涨跌幅']
            
            # 计算强度标签
            strength = calculate_sector_strength(avg_change, limit_up_count)
            
            sector_results.append({
                'sector_name': concept,
                'avg_change': round(avg_change, 2),
                'limit_up_count': limit_up_count,
                'leader_stock': leader_stock,
                'leader_code': leader_code,
                'leader_change': round(leader_change, 2),
                'strength': strength,
                'stock_count': len(concept_df),
                'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                'data_source': '东方财富'
            })
        except Exception as e:
            print(f"  处理概念 {concept} 时出错: {e}")
            continue
    
    # 按涨跌幅降序排序
    sector_results = sorted(sector_results, key=lambda x: x['avg_change'], reverse=True)
    
    print(f"  ✓ 分析完成，共 {len(sector_results)} 个板块")
    print()
    
    # 打印前10个板块
    print("=" * 60)
    print("热点题材板块 TOP 10")
    print("=" * 60)
    print(f"{'板块名称':<15} {'涨跌幅':<8} {'涨停数':<8} {'龙头股':<15} {'强度':<8}")
    print("-" * 60)
    
    for i, sector in enumerate(sector_results[:10], 1):
        print(f"{sector['sector_name']:<15} {sector['avg_change']:>6.2f}% {sector['limit_up_count']:>6}家 {sector['leader_stock']:<15} {sector['strength']:<8}")
    
    print("=" * 60)
    
    # 保存到数据库
    if db_manager.save_hot_sectors(sector_results):
        print("\n✓ 数据已保存到数据库")
    else:
        print("\n✗ 数据保存到数据库失败")
    
    return sector_results


def main():
    """主函数"""
    # 初始化数据库
    db_manager = DatabaseManager()
    db_manager.init_database()
    
    print(f"开始获取热点题材数据: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    sectors = analyze_hot_sectors(retry_count=3)
    
    if sectors:
        print("\n✓ 数据获取成功！")
        return sectors
    else:
        print("\n✗ 数据获取失败！")
        return None


if __name__ == "__main__":
    main()
