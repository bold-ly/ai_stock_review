"""
测试交易日判断工具模块
"""
from trading_utils import (
    is_trading_day,
    get_latest_trading_day,
    get_previous_trading_day,
    get_next_trading_day,
    get_trading_days_range,
    is_trading_time,
    get_trading_status
)
from datetime import datetime, timedelta


def test_basic_functions():
    """测试基础功能"""
    print("=" * 60)
    print("测试交易日判断工具模块")
    print("=" * 60)
    
    # 测试1：判断今天是否为交易日
    print("\n【测试1】判断今天是否为交易日")
    today = datetime.now()
    print(f"今天: {today.strftime('%Y-%m-%d %A')}")
    result = is_trading_day(today)
    print(f"是否交易日: {result}")
    
    # 测试2：获取最近的交易日
    print("\n【测试2】获取最近的交易日")
    latest = get_latest_trading_day(before_days=1)
    print(f"最近交易日: {latest.strftime('%Y-%m-%d %A')}")
    
    # 测试3：获取之前/之后的交易日
    print("\n【测试3】获取之前/之后的交易日")
    prev_day = get_previous_trading_day(today, days_back=1)
    next_day = get_next_trading_day(today, days_forward=1)
    print(f"前一个交易日: {prev_day.strftime('%Y-%m-%d %A')}")
    print(f"后一个交易日: {next_day.strftime('%Y-%m-%d %A')}")
    
    # 测试4：获取交易日范围
    print("\n【测试4】获取本周的交易日")
    start = today - timedelta(days=today.weekday())  # 本周一
    end = start + timedelta(days=4)  # 本周五
    trading_days = get_trading_days_range(start, end)
    print(f"本周交易日数量: {len(trading_days)}")
    for day in trading_days:
        print(f"  - {day.strftime('%Y-%m-%d %A')}")
    
    # 测试5：判断是否在交易时间
    print("\n【测试5】判断当前是否在交易时间")
    print(f"当前时间: {today.strftime('%Y-%m-%d %H:%M:%S')}")
    result = is_trading_time(today)
    print(f"是否交易时间: {result}")
    
    # 测试6：获取交易状态
    print("\n【测试6】获取详细交易状态")
    status = get_trading_status(today)
    for key, value in status.items():
        print(f"  {key}: {value}")


def test_holiday_detection():
    """测试节假日检测"""
    print("\n" + "=" * 60)
    print("测试节假日检测")
    print("=" * 60)
    
    # 测试几个已知的节假日（2024年）
    holidays_2024 = [
        ("2024-01-01", "元旦"),
        ("2024-02-10", "春节"),
        ("2024-02-11", "春节"),
        ("2024-04-04", "清明节"),
        ("2024-05-01", "劳动节"),
        ("2024-05-02", "劳动节"),
    ]
    
    print("\n检查2024年已知节假日：")
    for date_str, name in holidays_2024:
        test_date = datetime.strptime(date_str, "%Y-%m-%d")
        is_trading = is_trading_day(test_date)
        status = "[FAIL] 非交易日" if not is_trading else "[OK] 交易日"
        print(f"  {date_str} ({name}): {status}")
    
    # 测试几个工作日
    workdays_2024 = [
        ("2024-05-06", "周一"),
        ("2024-05-07", "周二"),
        ("2024-05-08", "周三"),
    ]
    
    print("\n检查2024年工作日：")
    for date_str, name in workdays_2024:
        test_date = datetime.strptime(date_str, "%Y-%m-%d")
        is_trading = is_trading_day(test_date)
        status = "[OK] 交易日" if is_trading else "[FAIL] 非交易日"
        print(f"  {date_str} ({name}): {status}")


def test_weekend_detection():
    """测试周末检测"""
    print("\n" + "=" * 60)
    print("测试周末检测")
    print("=" * 60)
    
    today = datetime.now()
    # 找到本周的周六和周日
    weekday = today.weekday()
    saturday = today + timedelta(days=(5 - weekday))
    sunday = today + timedelta(days=(6 - weekday))
    
    print(f"\n本周六: {saturday.strftime('%Y-%m-%d %A')}")
    print(f"是否交易日: {is_trading_day(saturday)}")
    
    print(f"\n本周日: {sunday.strftime('%Y-%m-%d %A')}")
    print(f"是否交易日: {is_trading_day(sunday)}")


if __name__ == "__main__":
    try:
        test_basic_functions()
        test_holiday_detection()
        test_weekend_detection()
        
        print("\n" + "=" * 60)
        print("所有测试完成！")
        print("=" * 60)
    except Exception as e:
        print(f"\n[FAIL] 测试失败: {e}")
        import traceback
        traceback.print_exc()
