"""
轻量测试 ThemeTrendService - 绕过 __init__.py 的 akshare 依赖
"""
import asyncio
import sys
import os
import importlib

# 直接添加路径，绕过 services/__init__.py
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "stock_api"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "stock_api", "services"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "stock_api", "stock_ai_system"))

# 直接导入模块文件，不经过 __init__.py
import importlib.util
spec = importlib.util.spec_from_file_location(
    "theme_trend_service",
    os.path.join(os.path.dirname(__file__), "stock_api", "services", "theme_trend_service.py")
)
tt_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tt_module)

_calc_period_return = tt_module._calc_period_return
_calc_annual_volatility = tt_module._calc_annual_volatility
_normalize_klines = tt_module._normalize_klines
ThemeTrendService = tt_module.ThemeTrendService

from eastmoney_api import (
    fetch_board_kline,
    fetch_board_constituent_stocks,
    fetch_stocks_kline_batch,
    close_shared_client,
)


async def test_calc_logic():
    """测试计算逻辑（使用模拟数据）"""
    print("=" * 60)
    print("测试1: 计算逻辑验证")
    print("=" * 60)

    # 模拟20日K线数据
    klines = []
    base = 1000.0
    for i in range(20):
        close = base * (1 + 0.005 * (i + 1))  # 每日涨0.5%
        klines.append({"date": f"2026-05-{i+1:02d}", "close": round(close, 2)})

    ret = _calc_period_return(klines)
    vol = _calc_annual_volatility(klines)
    norm = _normalize_klines(klines)

    print(f"  20日K线, 首日收盘={klines[0]['close']}, 末日收盘={klines[-1]['close']}")
    print(f"  区间涨幅: {ret}% (预期约10%)")
    print(f"  年化波动率: {vol}%")
    print(f"  归一化首值: {norm[0]} (预期100)")
    print(f"  归一化末值: {norm[-1]}")

    # 测试空数据
    assert _calc_period_return([]) == 0.0
    assert _calc_annual_volatility([]) == 0.0
    assert _normalize_klines([]) == []
    print("  空数据边界测试: 通过")


async def test_single_board_kline():
    """测试单板块K线获取 + 计算"""
    print("\n" + "=" * 60)
    print("测试2: 单板块K线 + 涨幅/波动率计算 (BK0890)")
    print("=" * 60)

    klines = await fetch_board_kline("BK0890", "2026-05-01", "2026-06-08")
    print(f"  K线条数: {len(klines)}")
    if klines:
        ret = _calc_period_return(klines)
        vol = _calc_annual_volatility(klines)
        norm = _normalize_klines(klines)
        print(f"  区间涨幅: {ret}%")
        print(f"  年化波动率: {vol}%")
        print(f"  归一化: 首值={norm[0]}, 末值={norm[-1]}")
    else:
        print("  [跳过] 未获取到K线数据")


async def test_stocks_data():
    """测试成分股 + 个股K线"""
    print("\n" + "=" * 60)
    print("测试3: 成分股数据 (BK0890)")
    print("=" * 60)

    stock_result = await fetch_board_constituent_stocks("BK0890")
    stock_items = stock_result.get("items", [])
    print(f"  成分股数: {len(stock_items)}")

    if stock_items:
        # 只取前5只测试K线
        test_codes = [s["code"] for s in stock_items[:5]]
        print(f"  测试个股K线: {test_codes}")
        kline_map = await fetch_stocks_kline_batch(test_codes, "2026-05-01", "2026-06-08", max_workers=3)
        for code, klines in kline_map.items():
            if klines:
                ret = _calc_period_return(klines)
                vol = _calc_annual_volatility(klines)
                print(f"  {code}: {len(klines)}条K线, 涨幅={ret}%, 波动率={vol}%")
            else:
                print(f"  {code}: 无K线数据")


async def main():
    try:
        await test_calc_logic()
        await test_single_board_kline()
        await test_stocks_data()
        print("\n" + "=" * 60)
        print("所有测试完成!")
        print("=" * 60)
    finally:
        await close_shared_client()


if __name__ == "__main__":
    asyncio.run(main())
