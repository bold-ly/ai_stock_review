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
    获取涨停/跌停分时数据（真实采样 + 智能补点）

    数据优先级:
      1. DB 中采样器记录的真实分时数据点
      2. 相邻真实点之间的线性插值
      3. 当前时刻实时抓取的涨停/跌停数（最新点）
      4. 未来时间点使用当前值平推（不虚增）

    时间范围：9:30-11:30, 13:00-15:00（每分钟一个点）

    返回:
        list: 包含各时间点涨停/跌停数量的列表
    """
    print("  正在获取涨停/跌停分时数据...")

    today = datetime.now().strftime("%Y%m%d")
    current_time = datetime.now()
    db_manager = DatabaseManager()

    # 1. 生成全量时间点（每分钟一个）
    time_labels = []
    for hour in range(9, 12):
        start_minute = 30 if hour == 9 else 0
        end_minute = 31 if hour == 11 else 60
        for minute in range(start_minute, end_minute):
            time_labels.append(f"{hour:02d}:{minute:02d}")
    for hour in range(13, 16):
        end_minute = 1 if hour == 15 else 60
        for minute in range(0, end_minute):
            time_labels.append(f"{hour:02d}:{minute:02d}")

    # 2. 从 DB 读取采样器记录的**真实**历史数据点
    db_points = {}  # time_label -> {up, down}
    try:
        db_rows = db_manager.get_limit_timeseries()
        if db_rows:
            for row in db_rows:
                db_points[row["time"]] = {
                    "up": row["limit_up_count"],
                    "down": row["limit_down_count"],
                }
            print(f"  ✓ DB 中有 {len(db_points)} 个真实采样点")
    except Exception as e:
        print(f"  DB 读取失败: {e}")

    # 3. 获取当前时刻的真实数据（作为最新数据点写入 DB 并参与插值）
    current_up = None
    current_down = None
    now_label = current_time.strftime("%H:%M")

    for attempt in range(retry_count):
        try:
            if attempt > 0:
                time.sleep(attempt * 2)
            add_anti_crawler_delay()
            df_up = ak.stock_zt_pool_em(date=today)
            current_up = len(df_up) if df_up is not None and not df_up.empty else 0
            add_anti_crawler_delay()
            df_down = ak.stock_zt_pool_dtgc_em(date=today)
            current_down = len(df_down) if df_down is not None and not df_down.empty else 0
            print(f"  ✓ 实时抓取 — {now_label} 涨停: {current_up} 只, 跌停: {current_down} 只")

            # 将当前点也写入 DB（采样器可能还没跑到这一分钟）
            if current_up is not None:
                try:
                    db_manager.save_limit_timeseries(
                        [{"time": now_label, "limit_up_count": current_up, "limit_down_count": current_down}],
                        current_time.date()
                    )
                except Exception:
                    pass
                db_points[now_label] = {"up": current_up, "down": current_down}
            break
        except Exception as e:
            if attempt == retry_count - 1:
                print(f"  ✗ 实时抓取失败: {e}")

    # 4. 构建分时数据：真实点 + 插值 + 平推
    timeseries_data = []
    known_times = sorted(db_points.keys())  # 所有已知真实数据点的时间

    for label in time_labels:
        if label in db_points:
            # 有真实采样数据 → 直接使用
            pt = db_points[label]
            timeseries_data.append({
                "time": label,
                "limit_up_count": pt["up"],
                "limit_down_count": pt["down"],
            })
            continue

        # 没有真实数据 → 找前后最近的两个已知点做线性插值
        prev_t, next_t = _find_neighbors(label, known_times)

        if prev_t and next_t:
            # 两个已知点之间 → 线性插值
            up_val = _interpolate(label, prev_t, db_points[prev_t]["up"], next_t, db_points[next_t]["up"])
            down_val = _interpolate(label, prev_t, db_points[prev_t]["down"], next_t, db_points[next_t]["down"])
        elif prev_t and not next_t:
            # 在最后一个已知点之后（未来）→ 平推，不虚增
            up_val = db_points[prev_t]["up"]
            down_val = db_points[prev_t]["down"]
        elif next_t and not prev_t:
            # 在第一个已知点之前 → 使用第一个已知值
            up_val = db_points[next_t]["up"]
            down_val = db_points[next_t]["down"]
        else:
            # 完全没有任何真实数据 → 回退为 0
            up_val = 0
            down_val = 0

        timeseries_data.append({
            "time": label,
            "limit_up_count": round(up_val),
            "limit_down_count": round(down_val),
        })

    real_count = len(db_points)
    print(f"  ✓ 生成 {len(timeseries_data)} 个分时数据点（{real_count} 个真实采样 + {len(timeseries_data) - real_count} 个插值/平推）")
    return timeseries_data


def _time_to_minutes(label: str) -> int:
    """将 'HH:MM' 转为从0点开始的分钟数"""
    h, m = label.split(":")
    return int(h) * 60 + int(m)


def _find_neighbors(target: str, known: list) -> tuple:
    """在已知时间列表中找到 target 的前后相邻点"""
    t_min = _time_to_minutes(target)
    prev_t, next_t = None, None
    for k in known:
        k_min = _time_to_minutes(k)
        if k_min < t_min:
            if prev_t is None or k_min > _time_to_minutes(prev_t):
                prev_t = k
        elif k_min > t_min:
            if next_t is None or k_min < _time_to_minutes(next_t):
                next_t = k
    return prev_t, next_t


def _interpolate(target: str, t1: str, v1: float, t2: str, v2: float) -> float:
    """在 (t1, v1) 和 (t2, v2) 之间对 target 做线性插值"""
    target_min = _time_to_minutes(target)
    t1_min = _time_to_minutes(t1)
    t2_min = _time_to_minutes(t2)
    if t2_min == t1_min:
        return (v1 + v2) / 2
    ratio = (target_min - t1_min) / (t2_min - t1_min)
    return v1 + (v2 - v1) * ratio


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
