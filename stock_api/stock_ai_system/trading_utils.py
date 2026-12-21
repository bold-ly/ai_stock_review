"""
交易日判断工具函数
提供判断日期是否为交易日、获取最近交易日等功能
"""
from datetime import date, datetime, time as dt_time, timedelta
from typing import Any, List, Optional
from zoneinfo import ZoneInfo

SH_TZ = ZoneInfo("Asia/Shanghai")

# 上交所公布的具体休市日期。超出覆盖年度时，调用方不推定工作日一定开市。
_CHINA_MARKET_HOLIDAYS = frozenset({
    # 2025
    "2025-01-01",
    "2025-01-28", "2025-01-29", "2025-01-30", "2025-01-31", "2025-02-03", "2025-02-04",
    "2025-04-04",
    "2025-05-01", "2025-05-02", "2025-05-05",
    "2025-06-02",
    "2025-10-01", "2025-10-02", "2025-10-03", "2025-10-06", "2025-10-07", "2025-10-08",
    # 2026
    "2026-01-01", "2026-01-02",
    "2026-02-16", "2026-02-17", "2026-02-18", "2026-02-19", "2026-02-20", "2026-02-23",
    "2026-04-06",
    "2026-05-01", "2026-05-04", "2026-05-05",
    "2026-06-19",
    "2026-09-25",
    "2026-10-01", "2026-10-02", "2026-10-05", "2026-10-06", "2026-10-07",
    # 2027
    "2027-01-01",
    "2027-02-05", "2027-02-08", "2027-02-09", "2027-02-10", "2027-02-11",
    "2027-04-05",
    "2027-05-03", "2027-05-04",
    "2027-06-09",
    "2027-09-15",
    "2027-10-01", "2027-10-04", "2027-10-05", "2027-10-06", "2027-10-07",
})


def shanghai_now() -> datetime:
    """获取 Asia/Shanghai 当前本地时间（naive datetime 兼容既有比较逻辑）"""
    return datetime.now(SH_TZ).replace(tzinfo=None)


def _coerce_date(val: Any) -> date:
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    s = str(val).strip().replace("/", "-")
    if len(s) == 8 and s.isdigit():
        return datetime.strptime(s, "%Y%m%d").date()
    return datetime.strptime(s[:10], "%Y-%m-%d").date()


def is_a_share_session(day: date) -> bool:
    return 2025 <= day.year <= 2027 and day.weekday() < 5 and day.isoformat() not in _CHINA_MARKET_HOLIDAYS


def is_pre_market_or_holiday(check_time: datetime = None) -> bool:
    """判断当前时间是否属于早盘未开盘（9:25集合竞价撮合前）或非交易日"""
    if check_time is None:
        check_time = shanghai_now()
    if not is_trading_day(check_time):
        return True
    minutes = check_time.hour * 60 + check_time.minute
    if minutes < 9 * 60 + 25:
        return True
    return False


def is_trading_day(check_date: Any = None) -> bool:
    """
    判断指定日期是否为 A 股交易日（结合工作日与法定节假日日历）。
    """
    if check_date is None:
        d = shanghai_now().date()
    else:
        d = _coerce_date(check_date)

    if d.weekday() >= 5:
        return False
    if 2025 <= d.year <= 2027:
        return d.isoformat() not in _CHINA_MARKET_HOLIDAYS
    return True


def get_latest_closed_trading_day(
    ref_dt: Optional[datetime] = None,
    cutoff_hour: int = 16,
    cutoff_minute: int = 0,
) -> date:
    """获取最近一个已到达发布/收盘窗口的交易日（默认 16:00 作为龙虎榜公布基准，盘前/盘中取前一个交易日）。"""
    now = ref_dt or shanghai_now()
    d = now.date()
    if is_trading_day(d) and now.time() >= dt_time(cutoff_hour, cutoff_minute):
        return d
    cur = d - timedelta(days=1)
    for _ in range(30):
        if is_trading_day(cur):
            return cur
        cur -= timedelta(days=1)
    return d - timedelta(days=1)


def get_recent_trading_days(end_date: Any, count: int) -> List[str]:
    """返回截止到 end_date（含，若为交易日）的最近 count 个交易日，按日期升序 YYYY-MM-DD。"""
    if count <= 0:
        return []
    cur = _coerce_date(end_date)
    days: List[str] = []
    guard = max(count * 3, 60)
    while len(days) < count and guard > 0:
        if is_trading_day(cur):
            days.append(cur.isoformat())
        cur -= timedelta(days=1)
        guard -= 1
    days.reverse()
    return days


def get_trading_days_between(start_date: Any, end_date: Any) -> List[str]:
    """返回 [start_date, end_date] 区间内所有交易日（升序 YYYY-MM-DD）。"""
    s = _coerce_date(start_date)
    e = _coerce_date(end_date)
    if s > e:
        return []
    out: List[str] = []
    cur = s
    while cur <= e:
        if is_trading_day(cur):
            out.append(cur.isoformat())
        cur += timedelta(days=1)
    return out


def get_natural_week_trading_days(ref_date: Any = None) -> List[str]:
    """返回 ref_date 所在自然周（周一至 ref_date）内的全部 A 股交易日（升序 YYYY-MM-DD）。"""
    ref = _coerce_date(ref_date) if ref_date is not None else shanghai_now().date()
    monday = ref - timedelta(days=ref.weekday())
    return get_trading_days_between(monday, ref)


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
        check_date = shanghai_now() - timedelta(days=i)
        if is_trading_day(check_date):
            return check_date
    
    # 如果30天内都没找到交易日，返回最近的工作日
    print("  ⚠️ 警告：30天内未找到交易日，返回最近工作日")
    return shanghai_now() - timedelta(days=before_days)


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
        target_date = shanghai_now()
    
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
        target_date = shanghai_now()
    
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
        check_time = shanghai_now()
    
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
        check_time = shanghai_now()
    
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
