"""
交易日判断工具函数
提供判断日期是否为交易日、获取最近交易日等功能
"""
from datetime import datetime, timedelta
import sys
import os

# Tushare token配置
TUSHARE_TOKEN = "4c57573e64c0e10e9b86b7c3f051c96d032d2ba81282bdefa01d8640"

# 尝试导入Tushare
try:
    import tushare as ts
    ts.set_token(TUSHARE_TOKEN)
    pro = ts.pro_api()
    TUSHARE_AVAILABLE = True
except ImportError:
    TUSHARE_AVAILABLE = False
    pro = None


def is_trading_day(check_date: datetime = None) -> bool:
    """
    判断指定日期是否为交易日
    
    参数:
        check_date: 要检查的日期，默认为今天
    
    返回:
        bool: True=交易日, False=非交易日(周末或节假日)
    
    示例:
        # >>> from trading_utils import is_trading_day
        # >>> from datetime import datetime
        >>> is_trading_day(datetime(2024, 5, 10))  # 周五
        True
        # >>> is_trading_day(datetime(2024, 5, 11))  # 周六
        False
    """
    if check_date is None:
        check_date = datetime.now()
    
    # 1. 判断是否为周末 (5=周六, 6=周日)
    if check_date.weekday() >= 5:
        print(f"  → {check_date.strftime('%Y-%m-%d')} 是周末，非交易日")
        return False
    
    # 2. 判断是否为节假日
    # 方法1: 使用Tushare的交易日接口（如果可用）
    if TUSHARE_AVAILABLE:
        try:
            trade_cal = pro.trade_cal(
                exchange='SSE',
                start_date=check_date.strftime('%Y%m%d'),
                end_date=check_date.strftime('%Y%m%d')
            )
            if not trade_cal.empty:
                is_open = trade_cal.iloc[0]['is_open']
                if is_open == 0:
                    print(f"  → {check_date.strftime('%Y-%m-%d')} 是节假日，非交易日")
                    return False
                else:
                    print(f"  → {check_date.strftime('%Y-%m-%d')} 是交易日")
                    return True
        except Exception as e:
            print(f"  → Tushare交易日查询失败: {e}，仅使用周末判断")
    
    # 方法2: 如果Tushare不可用，只判断周末
    # 注意：这种方式无法识别节假日，但能覆盖大部分情况
    print(f"  → {check_date.strftime('%Y-%m-%d')} 不是周末，假设为交易日")
    return True


def get_latest_trading_day(before_days: int = 1) -> datetime:
    """
    获取最近的交易日
    
    参数:
        before_days: 从今天往前推的天数，默认为1（昨天）
    
    返回:
        datetime: 最近的交易日日期
    
    示例:
        # >>> from trading_utils import get_latest_trading_day
        >>> # 如果今天是周一，返回上周五
        # >>> get_latest_trading_day(before_days=1)
        datetime(2024, 5, 10, ...)
    """
    for i in range(before_days, before_days + 30):
        check_date = datetime.now() - timedelta(days=i)
        if is_trading_day(check_date):
            return check_date
    
    # 如果30天内都没找到交易日，返回最近的工作日
    print("  ⚠️ 警告：30天内未找到交易日，返回最近工作日")
    return datetime.now() - timedelta(days=before_days)


def get_previous_trading_day(target_date: datetime = None, days_back: int = 1) -> datetime:
    """
    获取指定日期之前的第N个交易日
    
    参数:
        target_date: 基准日期，默认为今天
        days_back: 往前推几个交易日，默认为1
    
    返回:
        datetime: 目标交易日日期
    
    示例:
        # >>> from trading_utils import get_previous_trading_day
        # >>> from datetime import datetime
        >>> # 获取2024-05-10之前的第1个交易日
        >>> get_previous_trading_day(datetime(2024, 5, 10), days_back=1)
        datetime(2024, 5, 9, ...)
    """
    if target_date is None:
        target_date = datetime.now()
    
    count = 0
    current = target_date - timedelta(days=1)
    
    while count < days_back:
        if is_trading_day(current):
            count += 1
            if count == days_back:
                return current
        current -= timedelta(days=1)
        
        # 防止无限循环
        if (target_date - current).days > 365:
            print(f"  ⚠️ 警告：超过1年未找到{days_back}个交易日")
            return current
    
    return current


def get_next_trading_day(target_date: datetime = None, days_forward: int = 1) -> datetime:
    """
    获取指定日期之后的第N个交易日
    
    参数:
        target_date: 基准日期，默认为今天
        days_forward: 往后推几个交易日，默认为1
    
    返回:
        datetime: 目标交易日日期
    
    示例:
        # >>> from trading_utils import get_next_trading_day
        >>> from datetime import datetime
        >>> # 获取2024-05-10之后的第1个交易日
        >>> get_next_trading_day(datetime(2024, 5, 10), days_forward=1)
        datetime(2024, 5, 13, ...)  # 跳过周末
    """
    if target_date is None:
        target_date = datetime.now()
    
    count = 0
    current = target_date + timedelta(days=1)
    
    while count < days_forward:
        if is_trading_day(current):
            count += 1
            if count == days_forward:
                return current
        current += timedelta(days=1)
        
        # 防止无限循环
        if (current - target_date).days > 365:
            print(f"  ⚠️ 警告：超过1年未找到{days_forward}个交易日")
            return current
    
    return current


def get_trading_days_range(start_date: datetime, end_date: datetime) -> list:
    """
    获取指定日期范围内的所有交易日
    
    参数:
        start_date: 开始日期
        end_date: 结束日期
    
    返回:
        list: 交易日列表（datetime对象）
    
    示例:
        # >>> from trading_utils import get_trading_days_range
        >>> from datetime import datetime
        >>> days = get_trading_days_range(datetime(2024, 5, 1), datetime(2024, 5, 10))
        >>> len(days)
        7  # 排除周末和劳动节假期
    """
    trading_days = []
    current = start_date
    
    while current <= end_date:
        if is_trading_day(current):
            trading_days.append(current)
        current += timedelta(days=1)
    
    return trading_days


def is_trading_time(check_time: datetime = None) -> bool:
    """
    判断当前时间是否在交易时间内
    
    A股交易时间：
    - 上午：09:30 - 11:30
    - 下午：13:00 - 15:00
    
    参数:
        check_time: 要检查的时间，默认为当前时间
    
    返回:
        bool: True=交易时间, False=非交易时间
    
    示例:
        # >>> from trading_utils import is_trading_time
        >>> from datetime import datetime
        >>> is_trading_time(datetime(2024, 5, 10, 10, 0))  # 上午10点
        True
        >>> is_trading_time(datetime(2024, 5, 10, 12, 0))  # 中午12点
        False
    """
    if check_time is None:
        check_time = datetime.now()
    
    # 首先判断是否为交易日
    if not is_trading_day(check_time):
        return False
    
    # 判断时间是否在交易时段
    hour = check_time.hour
    minute = check_time.minute
    
    # 上午交易时间：09:30 - 11:30
    if hour == 9 and minute >= 30:
        return True
    elif hour == 10:
        return True
    elif hour == 11 and minute <= 30:
        return True
    
    # 下午交易时间：13:00 - 15:00
    elif hour == 13:
        return True
    elif hour == 14:
        return True
    elif hour == 15 and minute == 0:
        return True
    
    return False


def get_trading_status(check_time: datetime = None) -> dict:
    """
    获取当前交易状态详细信息
    
    参数:
        check_time: 要检查的时间，默认为当前时间
    
    返回:
        dict: 包含交易状态的详细信息
    
    示例:
        # >>> from trading_utils import get_trading_status
        >>> status = get_trading_status()
        >>> print(status)
        {
            'is_trading_day': True,
            'is_trading_time': True,
            'current_session': 'morning',
            'message': '交易中 - 上午时段'
        }
    """
    if check_time is None:
        check_time = datetime.now()
    
    is_trading = is_trading_day(check_time)
    in_trading_hours = is_trading_time(check_time)
    
    result = {
        'is_trading_day': is_trading,
        'is_trading_time': in_trading_hours,
        'datetime': check_time,
        'date_str': check_time.strftime('%Y-%m-%d'),
        'time_str': check_time.strftime('%H:%M:%S'),
        'weekday': check_time.weekday(),
        'weekday_name': ['周一', '周二', '周三', '周四', '周五', '周六', '周日'][check_time.weekday()]
    }
    
    if not is_trading:
        result['status'] = 'closed'
        result['message'] = f"{result['weekday_name']} - 非交易日"
        result['current_session'] = None
    elif not in_trading_hours:
        result['status'] = 'closed'
        hour = check_time.hour
        if hour < 9 or (hour == 9 and check_time.minute < 30):
            result['current_session'] = 'pre-market'
            result['message'] = '盘前等待开盘'
        elif hour >= 11 and hour < 13:
            result['current_session'] = 'lunch-break'
            result['message'] = '午休时间'
        else:
            result['current_session'] = 'after-hours'
            result['message'] = '已收盘'
    else:
        result['status'] = 'trading'
        hour = check_time.hour
        if hour < 12:
            result['current_session'] = 'morning'
            result['message'] = '交易中 - 上午时段'
        else:
            result['current_session'] = 'afternoon'
            result['message'] = '交易中 - 下午时段'
    
    return result


# 测试代码
if __name__ == "__main__":
    print("=" * 60)
    print("交易日判断工具函数测试")
    print("=" * 60)
    
    # 测试1：判断今天是否为交易日
    print("\n【测试1】判断今天是否为交易日")
    today = datetime.now()
    print(f"今天: {today.strftime('%Y-%m-%d %A')}")
    print(f"是否交易日: {is_trading_day(today)}")
    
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
    print(f"是否交易时间: {is_trading_time(today)}")
    
    # 测试6：获取交易状态
    print("\n【测试6】获取详细交易状态")
    status = get_trading_status(today)
    for key, value in status.items():
        print(f"  {key}: {value}")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)
