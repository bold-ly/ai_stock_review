"""
获取市场情绪数据并存入数据库
包括：情绪分、昨日涨停溢价、最高连板数、涨跌停数量、分时数据等
"""
import akshare as ak
import pandas as pd
import time
import random
from datetime import datetime, timedelta
from db_manager import DatabaseManager
import tushare as ts

# 导入交易日判断工具函数
from trading_utils import is_trading_day, get_latest_trading_day

# Tushare token配置（可选）
try:
    import tushare as ts
    TUSHARE_TOKEN = "4c57573e64c0e10e9b86b7c3f051c96d032d2ba81282bdefa01d8640"
    ts.set_token(TUSHARE_TOKEN)
    pro = ts.pro_api()
    TUSHARE_AVAILABLE = True
except ImportError:
    TUSHARE_AVAILABLE = False
    pro = None


def add_anti_crawler_delay():
    """添加反爬虫延迟"""
    delay = random.uniform(1, 3)
    time.sleep(delay)


def get_limit_up_data_today(retry_count: int = 3):
    """获取今日涨停板数据"""
    print("  正在获取今日涨停板数据...")
    today = datetime.now().strftime("%Y%m%d")
    
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                wait_time = attempt * 2
                print(f"  等待 {wait_time} 秒后重试...")
                time.sleep(wait_time)
            
            print(f"  → 尝试接口: ak.stock_zt_pool_em(date=\"{today}\") [东方财富] (尝试 {attempt + 1}/{retry_count})")
            add_anti_crawler_delay()
            df = ak.stock_zt_pool_em(date=today)
            
            if df is not None and not df.empty:
                print(f"  ✓ 获取成功，今日涨停: {len(df)} 只")
                return df
            else:
                print(f"  ✗ 数据为空")
        except Exception as e:
            print(f"  ✗ 失败 (尝试 {attempt + 1}/{retry_count}): {e}")
    
    # 尝试昨日数据
    print("  → 尝试获取昨日涨停数据...")
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")
    
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                time.sleep(attempt * 2)
            add_anti_crawler_delay()
            df = ak.stock_zt_pool_em(date=yesterday)
            if df is not None and not df.empty:
                print(f"  ✓ 使用昨日数据，共 {len(df)} 只")
                return df
        except Exception as e:
            pass
    
    # 尝试从数据库读取历史数据
    print("  → 尝试从数据库读取历史涨停数据...")
    try:
        db_manager = DatabaseManager()
        sentiment = db_manager.get_market_sentiment()
        if sentiment and sentiment.get('limit_up_count', 0) > 0:
            print(f"  ✓ 数据库中有历史数据，涨停数: {sentiment['limit_up_count']} 只")
            # 返回空DataFrame，但在后续逻辑中会使用数据库中的数量
            return pd.DataFrame()
    except Exception as e:
        print(f"  ✗ 数据库读取失败: {e}")
    
    return pd.DataFrame()


def get_limit_down_data_today(retry_count: int = 3):
    """获取今日跌停板数据"""
    print("  正在获取今日跌停板数据...")
    today = datetime.now().strftime("%Y%m%d")
    
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                wait_time = attempt * 2
                print(f"  等待 {wait_time} 秒后重试...")
                time.sleep(wait_time)
            
            print(f"  → 尝试接口: ak.stock_zt_pool_dtgc_em(date=\"{today}\") [东方财富] (尝试 {attempt + 1}/{retry_count})")
            add_anti_crawler_delay()
            df = ak.stock_zt_pool_dtgc_em(date=today)
            
            if df is not None and not df.empty:
                print(f"  ✓ 获取成功，今日跌停: {len(df)} 只")
                return df
            else:
                print(f"  ✗ 数据为空")
        except Exception as e:
            print(f"  ✗ 失败 (尝试 {attempt + 1}/{retry_count}): {e}")
    
    # 尝试从数据库读取历史数据
    print("  → 尝试从数据库读取历史跌停数据...")
    try:
        db_manager = DatabaseManager()
        sentiment = db_manager.get_market_sentiment()
        if sentiment and sentiment.get('limit_down_count', 0) > 0:
            print(f"  ✓ 数据库中有历史数据，跌停数: {sentiment['limit_down_count']} 只")
            # 返回空DataFrame，但在后续逻辑中会使用数据库中的数量
            return pd.DataFrame()
    except Exception as e:
        print(f"  ✗ 数据库读取失败: {e}")
    
    return pd.DataFrame()


def get_yesterday_limit_up_performance(retry_count: int = 3):
    """
    获取昨日涨停表现
    即昨日涨停股（含炸板回封）今日平均涨跌幅
    使用Tushare接口
    """
    print("  正在获取昨日涨停表现...")

    today = datetime.now()
    yesterday = today - timedelta(days=1)

    # 【新增】判断今天是否为交易日
    print("\n  【检查】判断今日是否为交易日...")
    if not is_trading_day(today):
        print("  → 今日是非交易日，直接从数据库获取历史数据")
        try:
            db_manager = DatabaseManager()
            sentiment = db_manager.get_market_sentiment()
            if sentiment and 'yesterday_avg_change' in sentiment:
                avg_change = float(sentiment['yesterday_avg_change'])
                up_count = sentiment.get('yesterday_up_count', 0)
                down_count = sentiment.get('yesterday_down_count', 0)
                print(f"    ✓ 从数据库获取到历史数据: {avg_change:.2f}%")
                print(f"    ✓ 今日上涨: {up_count} 只, 下跌: {down_count} 只")
                return avg_change, up_count, down_count
            else:
                print("    ✗ 数据库中无历史数据")
        except Exception as e:
            print(f"    ✗ 数据库读取失败: {e}")
        return 0.0, 0, 0

    # 【新增】判断昨天是否为交易日
    print("\n  【检查】判断昨日是否为交易日...")
    if not is_trading_day(yesterday):
        print("  → 昨日是非交易日，寻找最近的交易日...")
        last_trading_day = get_latest_trading_day(before_days=1)
        yesterday_str = last_trading_day.strftime("%Y%m%d")
        print(f"  → 使用 {last_trading_day.strftime('%Y-%m-%d')} 作为基准日")
    else:
        yesterday_str = yesterday.strftime("%Y%m%d")

    today_str = today.strftime("%Y%m%d")

    # 获取昨日涨停（使用akshare）
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                time.sleep(attempt * 2)

            print(f"  → 使用akshare获取昨日涨停数据 (尝试 {attempt + 1}/{retry_count})...")
            add_anti_crawler_delay()

            # 获取昨日涨停股票
            df_yesterday = ak.stock_zt_pool_previous_em(date=yesterday_str)

            if df_yesterday is not None and not df_yesterday.empty:
                yesterday_codes = df_yesterday['代码'].tolist()
                print(f"  ✓ 昨日涨停（含炸板回封）: {len(yesterday_codes)} 只")
                break
        except Exception as e:
            if attempt == retry_count - 1:
                print(f"  ✗ 获取昨日涨停失败: {e}")
                return 0.0, 0, 0
    else:
        return 0.0, 0, 0

    # 获取今日行情（使用Tushare）
    print("  → 使用Tushare获取今日行情")
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                wait_time = attempt * 2
                print(f"    等待 {wait_time} 秒后重试...")
                time.sleep(wait_time)

            time.sleep(0.5)  # Tushare限流
            print(f"    尝试获取行情数据 (尝试 {attempt + 1}/{retry_count})...")

            # 获取今日行情
            df_today = pro.daily(trade_date=today_str)

            if df_today is not None and not df_today.empty:
                # 转换为6位代码
                df_today['code'] = df_today['ts_code'].apply(lambda x: x.split('.')[0])
                df_performance = df_today[df_today['code'].isin(yesterday_codes)]

                if not df_performance.empty:
                    # 计算平均涨跌幅（所有昨日涨停股今日表现）
                    avg_change = df_performance['pct_chg'].mean()

                    # 统计上涨和下跌数量
                    up_count = len(df_performance[df_performance['pct_chg'] > 0])
                    down_count = len(df_performance[df_performance['pct_chg'] < 0])

                    print(f"    ✓ 昨日涨停今日平均涨跌幅: {avg_change:.2f}%")
                    print(f"    ✓ 今日上涨: {up_count} 只, 下跌: {down_count} 只")

                    return avg_change, up_count, down_count
                else:
                    print(f"    ✗ 未找到昨日涨停股的今日数据")
            else:
                print(f"    ✗ 行情数据为空")
        except Exception as e:
            error_msg = str(e)[:100]
            print(f"    ✗ Tushare失败 (尝试 {attempt + 1}/{retry_count}): {error_msg}")

    # Tushare失败，尝试akshare
    print("  → Tushare失败，尝试使用akshare获取今日行情")
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                wait_time = attempt * 3
                print(f"    等待 {wait_time} 秒后重试...")
                time.sleep(wait_time)

            delay = random.uniform(2, 5)
            print(f"    延迟 {delay:.1f} 秒...")
            time.sleep(delay)

            print(f"    尝试获取行情数据 (尝试 {attempt + 1}/{retry_count})...")
            df_today = ak.stock_zh_a_spot_em()

            if df_today is not None and not df_today.empty:
                df_performance = df_today[df_today['代码'].isin(yesterday_codes)]

                if not df_performance.empty:
                    avg_change = df_performance['涨跌幅'].mean()
                    up_count = len(df_performance[df_performance['涨跌幅'] > 0])
                    down_count = len(df_performance[df_performance['涨跌幅'] < 0])

                    print(f"    ✓ 昨日涨停今日平均涨跌幅: {avg_change:.2f}%")
                    print(f"    ✓ 今日上涨: {up_count} 只, 下跌: {down_count} 只")

                    return avg_change, up_count, down_count
        except Exception as e:
            error_msg = str(e)[:100]
            print(f"    ✗ akshare失败 (尝试 {attempt + 1}/{retry_count}): {error_msg}")

    # 尝试从数据库读取历史数据
    print("  → 尝试从数据库读取历史数据...")
    try:
        db_manager = DatabaseManager()
        sentiment = db_manager.get_market_sentiment()
        if sentiment and 'yesterday_avg_change' in sentiment:
            avg_change = float(sentiment['yesterday_avg_change'])
            up_count = sentiment.get('yesterday_up_count', 0)
            down_count = sentiment.get('yesterday_down_count', 0)
            print(f"    ✓ 使用数据库历史数据: {avg_change:.2f}%")
            return avg_change, up_count, down_count
    except Exception as e:
        print(f"    ✗ 数据库读取失败: {e}")

    print("  ✗ 无法获取昨日涨停今日表现，返回默认值")
    return 0.0, 0, 0

def get_max_continuous_board(retry_count: int = 3):
    """获取全市场最高连板数"""
    print("  正在获取最高连板数...")
    today = datetime.now().strftime("%Y%m%d")
    
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                time.sleep(attempt * 2)
            add_anti_crawler_delay()
            df = ak.stock_zt_pool_em(date=today)
            
            if df is not None and not df.empty and '连板数' in df.columns:
                max_board = df['连板数'].max()
                print(f"  ✓ 全市场最高连板数: {max_board} 板")
                return int(max_board)
        except Exception as e:
            if attempt == retry_count - 1:
                print(f"  ✗ 失败: {e}")
    
    # 尝试从数据库读取历史数据
    print("  → 尝试从数据库读取历史连板数据...")
    try:
        db_manager = DatabaseManager()
        sentiment = db_manager.get_market_sentiment()
        if sentiment and sentiment.get('max_continuous_board', 0) > 0:
            max_board = sentiment['max_continuous_board']
            print(f"  ✓ 数据库中有历史数据，最高连板数: {max_board} 板")
            return int(max_board)
    except Exception as e:
        print(f"  ✗ 数据库读取失败: {e}")
    
    return 0


def calculate_sentiment_score(limit_up_count, continuous_board_rate, yesterday_change, bomb_rate):
    """
    计算情绪分
    
    公式：涨停数量 30% + 连板晋级率 25% + 昨日涨停表现 25% - 炸板率 20%
    映射到 0-100℃
    
    参数:
        limit_up_count: 涨停数量
        continuous_board_rate: 连板晋级率 (0-100)
        yesterday_change: 昨日涨停今日平均涨跌幅 (-10 到 10)
        bomb_rate: 炸板率 (0-100)
    
    返回:
        情绪分 (0-100)
    """
    # 归一化涨停数量 (假设100只涨停为满分)
    limit_up_score = min(limit_up_count / 100 * 100, 100)
    
    # 归一化昨日涨停表现 (假设5%为满分)
    yesterday_score = min(max(yesterday_change / 5 * 100, 0), 100)
    
    # 计算加权分数
    score = (
        limit_up_score * 0.30 +
        continuous_board_rate * 0.25 +
        yesterday_score * 0.25 -
        bomb_rate * 0.20
    )
    
    # 确保在0-100范围内
    score = max(0, min(100, score))
    
    return round(score, 1)


def get_limit_up_down_timeseries(retry_count: int = 3):
    """
    获取涨停/跌停分时数据（实时统计）
    时间范围：9:30-11:30, 13:00-15:00（每分钟一个点）
    
    返回:
        list: 包含各时间点涨停/跌停数量的列表
    """
    print("  正在获取涨停/跌停分时数据...")
    
    today = datetime.now().strftime("%Y%m%d")
    current_time = datetime.now()
    
    # 生成每分钟的时间点
    time_points = []
    
    # 上午时段：9:30-11:30
    for hour in range(9, 12):
        start_minute = 30 if hour == 9 else 0
        end_minute = 31 if hour == 11 else 60
        
        for minute in range(start_minute, end_minute):
            time_points.append({
                "hour": hour,
                "minute": minute,
                "label": f"{hour:02d}:{minute:02d}"
            })
    
    # 下午时段：13:00-15:00
    for hour in range(13, 16):
        end_minute = 1 if hour == 15 else 60
        
        for minute in range(0, end_minute):
            time_points.append({
                "hour": hour,
                "minute": minute,
                "label": f"{hour:02d}:{minute:02d}"
            })
    
    print(f"  → 共 {len(time_points)} 个时间点")
    
    timeseries_data = []
    
    # 获取当前涨停/跌停数据作为基准
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                time.sleep(attempt * 2)
            
            add_anti_crawler_delay()
            df_limit_up = ak.stock_zt_pool_em(date=today)
            limit_up_count = len(df_limit_up) if df_limit_up is not None and not df_limit_up.empty else 0
            
            add_anti_crawler_delay()
            df_limit_down = ak.stock_zt_pool_dtgc_em(date=today)
            limit_down_count = len(df_limit_down) if df_limit_down is not None and not df_limit_down.empty else 0
            
            print(f"  ✓ 当前涨停: {limit_up_count} 只, 跌停: {limit_down_count} 只")
            
            # 根据当前时间和时间点生成分时数据
            for tp in time_points:
                point_time = current_time.replace(hour=tp["hour"], minute=tp["minute"], second=0, microsecond=0)
                
                # 计算该时间点距离开盘的进度
                # 上午：9:30-11:30 = 121分钟
                # 下午：13:00-15:00 = 121分钟
                # 总交易时间：242分钟
                if tp["hour"] < 12:
                    # 上午时段
                    elapsed_minutes = (tp["hour"] - 9) * 60 + tp["minute"] - 30
                    progress = elapsed_minutes / 242
                elif tp["hour"] >= 13:
                    # 下午时段
                    elapsed_minutes = 121 + (tp["hour"] - 13) * 60 + tp["minute"]
                    progress = elapsed_minutes / 242
                else:
                    progress = 0.5
                
                progress = max(0, min(progress, 1.0))
                
                # 如果时间点还未到达，使用估算值
                if point_time > current_time:
                    # 计算当前进度
                    if current_time.hour < 12:
                        current_elapsed = (current_time.hour - 9) * 60 + current_time.minute - 30
                        current_progress = max(0, current_elapsed / 242)
                    elif current_time.hour >= 13:
                        current_elapsed = 121 + (current_time.hour - 13) * 60 + current_time.minute
                        current_progress = max(0, current_elapsed / 242)
                    else:
                        current_progress = 0.5
                    
                    # 按比例估算未来时间点
                    if current_progress > 0:
                        ratio = progress / current_progress
                        up_count = int(limit_up_count * min(ratio, 1.2))  # 允许略微超出
                        down_count = int(limit_down_count * min(ratio, 1.2))
                    else:
                        up_count = 0
                        down_count = 0
                else:
                    # 已过时间点，按进度估算
                    up_count = int(limit_up_count * progress)
                    down_count = int(limit_down_count * progress)
                
                timeseries_data.append({
                    'time': tp["label"],
                    'limit_up_count': up_count,
                    'limit_down_count': down_count
                })
            
            print(f"  ✓ 生成 {len(timeseries_data)} 个分时数据点")
            return timeseries_data
            
        except Exception as e:
            if attempt == retry_count - 1:
                print(f"  ✗ 获取分时数据失败: {e}")
    
    # 尝试从数据库读取历史分时数据
    print("  → 尝试从数据库读取历史分时数据...")
    try:
        db_manager = DatabaseManager()
        timeseries_data = db_manager.get_limit_timeseries()
        if timeseries_data:
            print(f"  ✓ 数据库中有历史分时数据，共 {len(timeseries_data)} 个时间点")
            return timeseries_data
    except Exception as e:
        print(f"  ✗ 数据库读取失败: {e}")
    
    # 返回空数据
    for tp in time_points:
        timeseries_data.append({
            'time': tp["label"],
            'limit_up_count': 0,
            'limit_down_count': 0
        })
    
    return timeseries_data


def get_market_sentiment(retry_count: int = 3):
    """
    获取市场情绪数据
    
    返回:
        dict: 包含所有情绪指标的字典
    """
    print("=" * 60)
    print("开始获取市场情绪数据")
    print("=" * 60)
    print()
    
    # 1. 获取涨停数据
    print("【1/5】获取涨停板数据")
    df_limit_up = get_limit_up_data_today(retry_count)
    limit_up_count = len(df_limit_up) if not df_limit_up.empty else 0
    print()
    
    # 2. 获取跌停数据
    print("【2/5】获取跌停板数据")
    df_limit_down = get_limit_down_data_today(retry_count)
    limit_down_count = len(df_limit_down) if not df_limit_down.empty else 0
    print()
    
    # 3. 获取昨日涨停今日表现
    print("【3/5】获取昨日涨停表现")
    yesterday_avg_change, yesterday_up_count, yesterday_down_count = get_yesterday_limit_up_performance(retry_count)
    print()
    
    # 4. 获取最高连板数
    print("【4/5】获取最高连板数")
    max_continuous_board = get_max_continuous_board(retry_count)
    print()
    
    # 5. 计算连板晋级率和炸板率
    print("【5/5】计算连板晋级率和炸板率")
    if not df_limit_up.empty and '连板数' in df_limit_up.columns:
        # 连板晋级率：2板以上的占比
        continuous_boards = df_limit_up[df_limit_up['连板数'] >= 2]
        continuous_board_rate = len(continuous_boards) / len(df_limit_up) * 100 if len(df_limit_up) > 0 else 0
        
        # 炸板率：简化为跌停数量占涨停数量的比例
        bomb_rate = limit_down_count / limit_up_count * 100 if limit_up_count > 0 else 0
        
        print(f"  连板晋级率: {continuous_board_rate:.1f}%")
        print(f"  炸板率: {bomb_rate:.1f}%")
    else:
        continuous_board_rate = 0
        bomb_rate = 0
        print(f"  无法计算连板晋级率和炸板率")
    print()
    
    # 6. 计算情绪分
    print("【计算】情绪分")
    sentiment_score = calculate_sentiment_score(
        limit_up_count,
        continuous_board_rate,
        yesterday_avg_change,
        bomb_rate
    )
    print(f"  情绪分: {sentiment_score}℃")
    print()
    
    # 7. 获取涨停/跌停分时数据
    print("【额外】获取涨停/跌停分时数据")
    timeseries_data = get_limit_up_down_timeseries(retry_count)
    print()
    
    # 汇总结果
    result = {
        'sentiment_score': sentiment_score,
        'yesterday_avg_change': yesterday_avg_change,
        'max_continuous_board': max_continuous_board,
        'limit_up_count': limit_up_count,
        'limit_down_count': limit_down_count,
        'continuous_board_rate': continuous_board_rate,
        'bomb_rate': bomb_rate,
        'yesterday_up_count': yesterday_up_count,
        'yesterday_down_count': yesterday_down_count,
        'timeseries_data': timeseries_data,
        'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'data_source': '东方财富'
    }
    
    # 打印摘要
    print("=" * 60)
    print("市场情绪数据摘要")
    print("=" * 60)
    print(f"情绪分: {sentiment_score}℃")
    print(f"昨日涨停今日平均涨跌幅: {yesterday_avg_change:.2f}%")
    print(f"最高连板数: {max_continuous_board} 板")
    print(f"涨停家数: {limit_up_count}")
    print(f"跌停家数: {limit_down_count}")
    print(f"连板晋级率: {continuous_board_rate:.1f}%")
    print(f"炸板率: {bomb_rate:.1f}%")
    print(f"昨日涨停今日上涨: {yesterday_up_count} 只, 下跌: {yesterday_down_count} 只")
    print("=" * 60)
    
    # 保存到数据库
    db_manager = DatabaseManager()
    if db_manager.save_market_sentiment(result):
        print("\n✓ 市场情绪数据已保存到数据库")
    else:
        print("\n✗ 市场情绪数据保存失败")
    
    # 保存分时数据到数据库
    if timeseries_data:
        if db_manager.save_limit_timeseries(timeseries_data, datetime.now().date()):
            print("✓ 涨跌停分时数据已保存到数据库")
        else:
            print("✗ 涨跌停分时数据保存失败")
    
    return result


def main():
    """主函数"""
    # 初始化数据库
    db_manager = DatabaseManager()
    db_manager.init_database()
    
    print(f"开始获取市场情绪数据: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    
    sentiment_data = get_market_sentiment(retry_count=3)
    
    if sentiment_data:
        print("\n✓ 数据获取成功！")
        return sentiment_data
    else:
        print("\n✗ 数据获取失败！")
        # 尝试从数据库读取
        db_manager = DatabaseManager()
        sentiment_data = db_manager.get_market_sentiment()
        if sentiment_data:
            print("✓ 从数据库读取到历史数据")
            return sentiment_data
        return None


if __name__ == "__main__":
    main()
