"""
测试akshare不同数据源接口
测试新浪财经、同花顺、东方财富的接口可用性
"""
import akshare as ak
from datetime import datetime

def test_sina():
    """测试新浪财经接口"""
    print("=" * 50)
    print("测试新浪财经接口")
    print("=" * 50)
    try:
        # 获取上证指数实时数据
        df = ak.stock_zh_index_spot_sina()
        print("✓ 新浪财经接口可用")
        print(f"获取到 {len(df)} 条指数数据")
        print("\n前5条数据:")
        print(df.head())
        return True, df
    except Exception as e:
        print(f"✗ 新浪财经接口失败: {e}")
        return False, None

def test_ths():
    """测试同花顺接口"""
    print("\n" + "=" * 50)
    print("测试同花顺接口")
    print("=" * 50)
    try:
        # 获取A股实时行情数据
        df = ak.stock_zh_a_spot()
        print("✓ 同花顺接口可用")
        print(f"获取到 {len(df)} 条股票数据")
        print("\n前5条数据:")
        print(df.head())
        return True, df
    except Exception as e:
        print(f"✗ 同花顺接口失败: {e}")
        return False, None

def test_eastmoney():
    """测试东方财富接口"""
    print("\n" + "=" * 50)
    print("测试东方财富接口")
    print("=" * 50)
    try:
        # 获取实时行情数据
        df = ak.stock_zh_a_spot_em()
        print("✓ 东方财富接口可用")
        print(f"获取到 {len(df)} 条股票数据")
        print("\n前5条数据:")
        print(df.head())
        return True, df
    except Exception as e:
        print(f"✗ 东方财富接口失败: {e}")
        return False, None

if __name__ == "__main__":
    print("开始测试akshare数据源接口...\n")
    
    results = {
        "新浪财经": test_sina(),
        "同花顺": test_ths(),
        "东方财富": test_eastmoney()
    }
    
    print("\n" + "=" * 50)
    print("测试结果汇总")
    print("=" * 50)
    for source, (success, _) in results.items():
        status = "✓ 可用" if success else "✗ 不可用"
        print(f"{source}: {status}")
