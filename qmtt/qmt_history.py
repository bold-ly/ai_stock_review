# coding:utf-8
"""
QMT 获取行情数据示例
参考文档: https://dict.thinktrader.net/dictionary/stock.html?id=il3YeT#获取行情数据
"""
from xtquant import xtdata
import pandas as pd


def get_realtime_quote(stock_list):
    """
    获取实时行情（全推行情）

    参数:
        stock_list: 股票代码列表，如 ['601005.SH', '600010.SH']

    返回:
        dict: 股票实时行情数据
    """
    # 订阅行情（需要先订阅才能获取实时数据）
    for stock in stock_list:
        xtdata.subscribe_quote(stock, period='tick')

    # 获取全推行情
    full_tick = xtdata.get_full_tick(stock_list)

    for stock, data in full_tick.items():
        print(f"\n【{stock}】实时行情:")
        print(f"  最新价: {data.get('lastPrice', 'N/A')}")
        print(f"  开盘价: {data.get('open', 'N/A')}")
        print(f"  最高价: {data.get('high', 'N/A')}")
        print(f"  最低价: {data.get('low', 'N/A')}")
        print(f"  昨收价: {data.get('lastClose', 'N/A')}")
        print(f"  成交量: {data.get('volume', 'N/A')}")
        print(f"  成交额: {data.get('amount', 'N/A')}")
        print(f"  买一价: {data.get('bidPrice', ['N/A'])[0] if data.get('bidPrice') else 'N/A'}")
        print(f"  卖一价: {data.get('askPrice', ['N/A'])[0] if data.get('askPrice') else 'N/A'}")

    return full_tick


def get_history_kline(stock, period='1d', start_time='', end_time='', count=-1):
    """
    获取历史K线数据

    参数:
        stock: 股票代码，如 '601005.SH'
        period: K线周期，支持 'tick', '1m', '5m', '15m', '30m', '1h', '1d', '1w', '1mon'
        start_time: 开始时间，格式 'YYYYMMDD' 或 'YYYYMMDDHHmmss'
        end_time: 结束时间，格式同上
        count: 获取数量，-1表示全部

    返回:
        DataFrame: K线数据
    """
    # 下载历史数据（首次需要下载）
    xtdata.download_history_data(stock, period=period, start_time=start_time, end_time=end_time)

    # 使用 get_market_data_ex 获取数据（返回DataFrame格式）
    kline_data = xtdata.get_market_data_ex(
        field_list=[],  # 空列表表示获取所有字段
        stock_list=[stock],
        period=period,
        start_time=start_time,
        end_time=end_time,
        count=count,
        dividend_type='front',  # 前复权: front, 后复权: back, 不复权: none
        fill_data=True  # 填充数据
    )

    if not kline_data or stock not in kline_data:
        print(f"未获取到 {stock} 的K线数据")
        return None

    df = kline_data[stock]

    if df is None or df.empty:
        print(f"未获取到 {stock} 的K线数据")
        return None

    print(f"\n【{stock}】{period} K线数据 (共{len(df)}条):")
    print(df.tail(10))

    return df


def get_instrument_detail(stock):
    """
    获取合约基础信息

    参数:
        stock: 股票代码，如 '601005.SH'

    返回:
        dict: 合约详细信息
    """
    detail = xtdata.get_instrument_detail(stock)

    if detail:
        print(f"\n【{stock}】合约信息:")
        print(f"  名称: {detail.get('InstrumentName', 'N/A')}")
        print(f"  上市日期: {detail.get('OpenDate', 'N/A')}")
        print(f"  前收盘价: {detail.get('PreClose', 'N/A')}")
        print(f"  涨停价: {detail.get('UpStopPrice', 'N/A')}")
        print(f"  跌停价: {detail.get('DownStopPrice', 'N/A')}")
        print(f"  流通股本: {detail.get('FloatVolume', 'N/A')}")
        print(f"  总股本: {detail.get('TotalVolume', 'N/A')}")
        print(f"  停牌状态: {detail.get('InstrumentStatus', 0)} (<=0正常, >=1停牌天数)")

    return detail


if __name__ == '__main__':
    # 测试股票
    test_stocks = ['601005.SH', '600010.SH']  # 重庆钢铁、包钢股份

    print("=" * 50)
    print("1. 获取合约基础信息")
    print("=" * 50)
    for stock in test_stocks:
        get_instrument_detail(stock)

    print("\n" + "=" * 50)
    print("2. 获取实时行情")
    print("=" * 50)
    get_realtime_quote(test_stocks)

    print("\n" + "=" * 50)
    print("3. 获取历史K线数据")
    print("=" * 50)
    # 获取日K线
    get_history_kline('601005.SH', period='1d', start_time='20250101', count=30)

    # 获取5分钟K线
    # get_history_kline('601005.SH', period='5m', start_time='20250110', count=50)
