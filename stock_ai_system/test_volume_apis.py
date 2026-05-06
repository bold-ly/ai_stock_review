"""
测试市场成交额相关API接口
"""
import akshare as ak
import time

def test_market_volume_apis():
    """测试各种市场成交额API"""
    print("测试市场成交额相关API接口")
    print("=" * 50)
    
    # 测试1：市场总貌接口
    print("1. 测试市场总貌接口 ak.stock_zh_a_gdhs()")
    try:
        df = ak.stock_zh_a_gdhs()
        if df is not None and not df.empty:
            print(f"   ✓ 成功，数据形状: {df.shape}")
            print(f"   列名: {list(df.columns)}")
            if len(df) > 0:
                print(f"   最新数据: {df.iloc[-1].to_dict()}")
        else:
            print("   ✗ 返回空数据")
    except Exception as e:
        print(f"   ✗ 失败: {e}")
    
    print()
    time.sleep(2)
    
    # 测试2：指数成交额
    print("2. 测试指数成交额接口")
    try:
        print("   测试上证指数...")
        df_sh = ak.stock_zh_index_daily_em(symbol="sh000001")
        if df_sh is not None and not df_sh.empty:
            print(f"   ✓ 上证指数成功，最新成交额: {df_sh.iloc[-1].get('成交额', 0) / 100000000:.2f}亿")
        
        time.sleep(1)
        print("   测试深证成指...")
        df_sz = ak.stock_zh_index_daily_em(symbol="sz399001")
        if df_sz is not None and not df_sz.empty:
            print(f"   ✓ 深证成指成功，最新成交额: {df_sz.iloc[-1].get('成交额', 0) / 100000000:.2f}亿")
            
        if df_sh is not None and df_sz is not None:
            total = (df_sh.iloc[-1].get('成交额', 0) + df_sz.iloc[-1].get('成交额', 0)) / 100000000
            print(f"   ✓ 总成交额: {total:.2f}亿")
    except Exception as e:
        print(f"   ✗ 失败: {e}")
    
    print()
    time.sleep(2)
    
    # 测试3：北向资金
    print("3. 测试北向资金接口")
    try:
        print("   测试东方财富北向资金...")
        df_north = ak.stock_hsgt_north_net_flow_in_em()
        if df_north is not None and not df_north.empty:
            print(f"   ✓ 东方财富接口成功，数据形状: {df_north.shape}")
            print(f"   列名: {list(df_north.columns)}")
            if len(df_north) > 0:
                latest = df_north.iloc[-1]
                print(f"   最新数据: {latest.to_dict()}")
        else:
            print("   ✗ 东方财富接口返回空数据")
    except Exception as e:
        print(f"   ✗ 东方财富接口失败: {e}")
    
    print()
    time.sleep(2)
    
    # 测试4：主力资金
    print("4. 测试主力资金接口")
    try:
        print("   测试个股资金流向排名...")
        df_main = ak.stock_individual_fund_flow_rank()
        if df_main is not None and not df_main.empty:
            print(f"   ✓ 个股资金流向成功，数据形状: {df_main.shape}")
            print(f"   列名: {list(df_main.columns)}")
            if '主力净流入-净额' in df_main.columns:
                total_main = df_main['主力净流入-净额'].sum() / 100000000
                print(f"   主力资金净流入总计: {total_main:.2f}亿")
        else:
            print("   ✗ 返回空数据")
    except Exception as e:
        print(f"   ✗ 失败: {e}")

if __name__ == "__main__":
    test_market_volume_apis()