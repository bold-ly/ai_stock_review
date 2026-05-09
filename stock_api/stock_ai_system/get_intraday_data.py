"""
获取大盘指数今日分时数据并存入数据库
"""
import akshare as ak
import pandas as pd
from datetime import datetime, timedelta
from db_manager import DatabaseManager
import time
from get_sentiment_data import is_trading_day, get_latest_trading_day

def get_intraday_data(em_code: str, name: str, target_date: datetime = None, retry_count: int = 3) -> pd.DataFrame | None:
    """获取指定日期分时数据（1 分钟 K 线），横跨 09:30-15:00。"""
    if target_date is None:
        target_date = datetime.now()
    
    date_str = target_date.strftime("%Y-%m-%d")
    start_dt = f"{date_str} 09:30:00"
    end_dt = f"{date_str} 15:00:00"
    
    db_manager = DatabaseManager()
    
    for attempt in range(retry_count):
        try:
            if attempt > 0:
                wait_time = attempt * 2
                print(f"等待 {wait_time} 秒后重试...")
                time.sleep(wait_time)
            
            df = ak.index_zh_a_hist_min_em(
                symbol=em_code,
                period="1",
                start_date=start_dt,
                end_date=end_dt,
            )
            if df is None or df.empty:
                return db_manager.get_intraday_data(name, target_date.date())
            
            df["时间"] = pd.to_datetime(df["时间"])
            df = df.sort_values("时间").reset_index(drop=True)
            
            # 保存到数据库
            db_manager.save_intraday_data(name, df)
            print(f"成功保存 {name} {date_str} 分时数据到数据库，共 {len(df)} 条记录")
            
            return df
        except Exception as e:
            print(f"获取 {name} {date_str} 分时数据失败 (尝试 {attempt + 1}/{retry_count}): {e}")
            if attempt == retry_count - 1:
                return db_manager.get_intraday_data(name, target_date.date())
    
    return None


def get_intraday_data_with_fallback(em_code: str, name: str, max_days_back: int = 1) -> pd.DataFrame | None:
    """获取分时数据，如果当天无数据则回溯获取最近交易日数据（避开周末）"""
    db_manager = DatabaseManager()
    current_date = datetime.now()
    
    for days_back in range(max_days_back):
        target_date = current_date - timedelta(days=days_back)
        
        # 跳过周末
        if target_date.weekday() >= 5:  # 5=周六, 6=周日
            print(f"跳过周末: {target_date.strftime('%Y-%m-%d')}")
            continue
        
        print(f"尝试获取 {name} {target_date.strftime('%Y-%m-%d')} 的分时数据...")
        
        # 请求间隔，避免频繁请求
        if days_back > 0:
            time.sleep(1)
        
        df = get_intraday_data(em_code, name, target_date)
        
        if df is not None and not df.empty:
            print(f"成功获取 {name} {target_date.strftime('%Y-%m-%d')} 的分时数据")
            return df
    
    print(f"未能获取 {name} 最近 {max_days_back} 天内的分时数据")
    return None


def main():
    """主函数"""
    # 初始化数据库
    db_manager = DatabaseManager()
    db_manager.init_database()
    
    # 主要指数配置
    indices = [
        {"em_code": "000001", "name": "上证指数"},
        {"em_code": "399001", "name": "深证成指"},
        {"em_code": "399006", "name": "创业板指"},
        {"em_code": "000688", "name": "科创综指"},
    ]
    
    print(f"开始获取分时数据: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    for i, index in enumerate(indices):
        print(f"\n{'='*60}")
        print(f"正在获取 {index['name']} 分时数据...")
        
        # 指数之间增加延迟，避免请求过快
        if i > 0:
            time.sleep(2)
        
        df = get_intraday_data_with_fallback(index['em_code'], index['name'], max_days_back=10)
        if df is not None and not df.empty:
            print(f"{index['name']} 数据获取成功，时间范围: {df['时间'].min()} 至 {df['时间'].max()}")
        else:
            print(f"{index['name']} 数据获取失败或无数据")
    
    print(f"\n{'='*60}")
    print(f"数据获取完成: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")


if __name__ == "__main__":
    main()
