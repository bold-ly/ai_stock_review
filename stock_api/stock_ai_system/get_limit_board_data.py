"""
获取涨停板相关数据并存入数据库
包括：炸板率、封板资金、市场最高连板股票、连板梯队等
"""
import akshare as ak
import pandas as pd
import time
import random
from datetime import datetime, timedelta
from db_manager import DatabaseManager
try:
    from stock_ai_system.trading_utils import is_pre_market_or_holiday, get_latest_closed_trading_day, shanghai_now
    from stock_ai_system.get_zt_data import fetch_em_zt_pool_qdate
except ImportError:
    from trading_utils import is_pre_market_or_holiday, get_latest_closed_trading_day, shanghai_now
    from get_zt_data import fetch_em_zt_pool_qdate


def add_anti_crawler_delay():
    """添加反爬虫延迟"""
    delay = random.uniform(1, 3)
    time.sleep(delay)


def get_limit_board_statistics(retry_count: int = 3):
    """
    获取涨停板统计数据
    包括：炸板率、封板资金、最高连板股票、连板梯队
    
    返回:
        dict: 包含所有涨停板统计数据的字典
    """
    print("=" * 60)
    print("开始获取涨停板统计数据")
    print("=" * 60)
    print()
    
    now = shanghai_now()
    today = now.strftime("%Y%m%d")

    # 非交易日或盘前（09:25前）禁止拉取东财（东财会静默回退上一交易日数据并带 qdate=昨收日）
    if is_pre_market_or_holiday(now):
        print(f"  [SKIP] 当前 {today} 未开盘或非交易日，回退数据库最近交易日记录...")
        db_manager = DatabaseManager()
        hist = db_manager.get_limit_board_statistics(trade_date=get_latest_closed_trading_day(now, cutoff_hour=9, cutoff_minute=25))
        if isinstance(hist, dict):
            hist['is_historical'] = True
            hist['from_database'] = True
        return hist

    # 校验东财实际返回日期 qdate，防止盘前或法定节假日把上一交易日数据写入今日
    qdate = fetch_em_zt_pool_qdate(today)
    if qdate and qdate != today:
        print(f"  [SKIP] 东财涨停池实际日期 qdate={qdate} 与今日 {today} 不一致，拒绝按今日入库...")
        db_manager = DatabaseManager()
        try:
            q_date_obj = datetime.strptime(qdate, "%Y%m%d").date()
        except ValueError:
            q_date_obj = get_latest_closed_trading_day(now, cutoff_hour=9, cutoff_minute=25)
        hist = db_manager.get_limit_board_statistics(trade_date=q_date_obj)
        if isinstance(hist, dict):
            hist['is_historical'] = True
            hist['from_database'] = True
        return hist
    
    # 获取涨停池数据
    print("【1/3】获取涨停池数据")
    df_limit_up = None
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                time.sleep(attempt * 2)
            
            print(f"  → 尝试获取涨停池数据 (尝试 {attempt + 1}/{retry_count})...")
            add_anti_crawler_delay()
            df_limit_up = ak.stock_zt_pool_em(date=today)
            
            if df_limit_up is not None and not df_limit_up.empty:
                print(f"  [OK] 获取成功，共 {len(df_limit_up)} 只涨停股")
                break
        except Exception as e:
            if attempt == retry_count - 1:
                print(f"  [FAIL] 获取失败: {e}")
    
    if df_limit_up is None or df_limit_up.empty:
        print("  → 尝试从数据库读取历史数据...")
        db_manager = DatabaseManager()
        return db_manager.get_limit_board_statistics()
    
    print()
    
    # 获取炸板池数据
    print("【2/3】获取炸板池数据")
    df_bomb = None
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                time.sleep(attempt * 2)
            
            print(f"  → 尝试获取炸板池数据 (尝试 {attempt + 1}/{retry_count})...")
            add_anti_crawler_delay()
            df_bomb = ak.stock_zt_pool_zbgc_em(date=today)
            
            if df_bomb is not None and not df_bomb.empty:
                print(f"  [OK] 获取成功，共 {len(df_bomb)} 只炸板股")
                break
        except Exception as e:
            if attempt == retry_count - 1:
                print(f"  [FAIL] 获取失败: {e}")
    
    if df_bomb is None:
        df_bomb = pd.DataFrame()
    
    print()
    
    # 计算统计数据
    print("【3/3】计算统计数据")
    
    # 1. 炸板率
    limit_up_count = len(df_limit_up)
    bomb_count = len(df_bomb)
    bomb_rate = (bomb_count / (limit_up_count + bomb_count) * 100) if (limit_up_count + bomb_count) > 0 else 0
    print(f"  炸板率: {bomb_rate:.2f}%")
    
    # 2. 封板资金（封单金额总和）
    seal_amount = 0
    seal_col = None
    for col_name in ['封单金额', '封板资金', '封单资金']:
        if col_name in df_limit_up.columns:
            seal_col = col_name
            break

    if seal_col:
        seal_amount = df_limit_up[seal_col].sum() / 100000000  # 转换为亿
        print(f"  封板资金 ({seal_col}): {seal_amount:.2f}亿")
    else:
        print(f"  封板资金列未找到，可用列: {list(df_limit_up.columns)[:20]}")
        # 回退：从 limit_up_stocks 表汇总封单金额
        try:
            db = DatabaseManager()
            stocks = db.get_limit_up_stocks(trade_date=datetime.now().date())
            if stocks:
                seal_amount = sum(
                    float(s.get('seal_amount', 0) or 0) for s in stocks
                ) / 100000000  # 单股封单金额是元，汇总后转亿
                print(f"  封板资金 (limit_up_stocks汇总): {seal_amount:.2f}亿")
            else:
                print(f"  封板资金: 无可用数据源")
        except Exception as e:
            print(f"  封板资金回退失败: {e}")
    
    # 3. 最高连板股票
    max_board_stock = ""
    max_board_count = 0
    max_board_change = 0.0
    
    if '连板数' in df_limit_up.columns and not df_limit_up.empty:
        max_board_idx = df_limit_up['连板数'].idxmax()
        max_board_stock = df_limit_up.loc[max_board_idx, '名称']
        max_board_count = int(df_limit_up.loc[max_board_idx, '连板数'])
        
        # 获取涨跌幅
        if '涨跌幅' in df_limit_up.columns:
            max_board_change = float(df_limit_up.loc[max_board_idx, '涨跌幅'])
        
        print(f"  市场最高板: {max_board_stock} ({max_board_count}连板, {max_board_change:+.2f}%)")
    else:
        print(f"  市场最高板: 数据不可用")
    
    # 4. 连板梯队统计
    board_ladder = {
        'one_board': 0,      # 一板
        'two_board': 0,      # 二板
        'three_board': 0,    # 三板
        'high_board': 0,     # 高度板(4板及以上)
        'one_board_rate': 0,
        'two_board_rate': 0,
        'three_board_rate': 0,
        'high_board_rate': 0
    }
    
    if '连板数' in df_limit_up.columns and not df_limit_up.empty:
        board_ladder['one_board'] = len(df_limit_up[df_limit_up['连板数'] == 1])
        board_ladder['two_board'] = len(df_limit_up[df_limit_up['连板数'] == 2])
        board_ladder['three_board'] = len(df_limit_up[df_limit_up['连板数'] == 3])
        board_ladder['high_board'] = len(df_limit_up[df_limit_up['连板数'] >= 4])
        
        # 计算连板率
        total = limit_up_count
        if total > 0:
            board_ladder['one_board_rate'] = board_ladder['one_board'] / total * 100
            board_ladder['two_board_rate'] = board_ladder['two_board'] / total * 100
            board_ladder['three_board_rate'] = board_ladder['three_board'] / total * 100
            board_ladder['high_board_rate'] = board_ladder['high_board'] / total * 100
        
        print(f"  连板梯队:")
        print(f"    一板: {board_ladder['one_board']} 只 ({board_ladder['one_board_rate']:.1f}%)")
        print(f"    二板: {board_ladder['two_board']} 只 ({board_ladder['two_board_rate']:.1f}%)")
        print(f"    三板: {board_ladder['three_board']} 只 ({board_ladder['three_board_rate']:.1f}%)")
        print(f"    高度板: {board_ladder['high_board']} 只 ({board_ladder['high_board_rate']:.1f}%)")
    else:
        print(f"  连板梯队: 数据不可用")
    
    print()
    
    # 汇总结果
    result = {
        'bomb_rate': bomb_rate,
        'seal_amount': seal_amount,
        'max_board_stock': max_board_stock,
        'max_board_count': max_board_count,
        'max_board_change': max_board_change,
        'one_board': board_ladder['one_board'],
        'two_board': board_ladder['two_board'],
        'three_board': board_ladder['three_board'],
        'high_board': board_ladder['high_board'],
        'one_board_rate': board_ladder['one_board_rate'],
        'two_board_rate': board_ladder['two_board_rate'],
        'three_board_rate': board_ladder['three_board_rate'],
        'high_board_rate': board_ladder['high_board_rate'],
        'limit_up_count': limit_up_count,
        'bomb_count': bomb_count,
        'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'data_source': '东方财富'
    }
    
    # 打印摘要
    print("=" * 60)
    print("涨停板统计数据摘要")
    print("=" * 60)
    print(f"炸板率: {bomb_rate:.2f}%")
    print(f"封板资金: {seal_amount:.2f}亿")
    print(f"市场最高板: {max_board_stock} ({max_board_count}连板)")
    print(f"涨停数: {limit_up_count} 只, 炸板数: {bomb_count} 只")
    print(f"连板梯队: 一板{board_ladder['one_board']}只 | 二板{board_ladder['two_board']}只 | 三板{board_ladder['three_board']}只 | 高度板{board_ladder['high_board']}只")
    print("=" * 60)
    
    # 保存到数据库
    db_manager = DatabaseManager()
    if db_manager.save_limit_board_statistics(result):
        print("\n[OK] 数据已保存到数据库")
    else:
        print("\n[FAIL] 数据保存到数据库失败")
    
    return result


def main():
    """主函数"""
    # 初始化数据库
    db_manager = DatabaseManager()
    db_manager.init_database()
    
    print(f"开始获取涨停板统计数据: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    statistics = get_limit_board_statistics(retry_count=3)
    
    if statistics:
        print("\n[OK] 数据获取成功！")
        return statistics
    else:
        print("\n[FAIL] 数据获取失败！")
        return None


if __name__ == "__main__":
    main()
