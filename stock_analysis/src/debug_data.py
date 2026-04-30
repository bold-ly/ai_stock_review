"""
调试脚本：查看akshare返回的数据结构
帮助理解数据格式和时间字段
"""
import akshare as ak
import pandas as pd

def debug_index_data(code, name):
    """调试指数数据"""
    print("=" * 70)
    print(f"调试 {name} ({code})")
    print("=" * 70)
    
    # 测试不同的接口
    interfaces = [
        ("东方财富日线", lambda: ak.stock_zh_index_daily_em(symbol=code)),
        ("腾讯日线", lambda: ak.stock_zh_index_daily_tx(symbol=code)),
    ]
    
    for interface_name, func in interfaces:
        print(f"\n【{interface_name}】")
        try:
            df = func()
            if df is not None and not df.empty:
                print(f"✓ 成功获取数据")
                print(f"  数据条数: {len(df)}")
                print(f"  列名: {list(df.columns)}")
                print(f"  索引类型: {type(df.index)}")
                print(f"  索引名称: {df.index.name}")
                
                # 显示索引的前5个值
                print(f"\n  索引前5个值:")
                for i, idx in enumerate(df.index[:5]):
                    print(f"    [{i}] {idx} (类型: {type(idx).__name__})")
                
                # 显示数据的前3行
                print(f"\n  数据前3行:")
                print(df.head(3).to_string())
                
                # 显示数据的最后3行
                print(f"\n  数据最后3行:")
                print(df.tail(3).to_string())
                
                # 如果有close列，显示统计信息
                if 'close' in df.columns:
                    print(f"\n  收盘价统计:")
                    print(f"    最新: {df['close'].iloc[-1]:.2f}")
                    print(f"    最高: {df['close'].max():.2f}")
                    print(f"    最低: {df['close'].min():.2f}")
                    print(f"    均值: {df['close'].mean():.2f}")
                
            else:
                print(f"✗ 数据为空")
                
        except Exception as e:
            print(f"✗ 失败: {e}")
    
    print()

def main():
    """主函数"""
    print("\n" + "=" * 70)
    print("AKShare 指数数据调试工具")
    print("=" * 70)
    print()
    
    # 测试四大指数
    indices = [
        ("sh000001", "上证指数"),
        ("sz399001", "深证成指"),
        ("sz399006", "创业板指"),
        ("sh000688", "科创综指")
    ]
    
    for code, name in indices:
        debug_index_data(code, name)
    
    print("=" * 70)
    print("调试完成！")
    print("=" * 70)

if __name__ == "__main__":
    main()
