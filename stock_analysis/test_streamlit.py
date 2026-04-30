"""
测试 Streamlit 应用的数据获取功能
在启动完整应用前，先测试数据是否能正常获取
"""
import sys
import os

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

def test_imports():
    """测试必要的库是否已安装"""
    print("=" * 60)
    print("测试 1: 检查依赖库")
    print("=" * 60)
    
    required_packages = {
        'streamlit': 'Streamlit Web框架',
        'plotly': 'Plotly 图表库',
        'akshare': 'AKShare 数据接口',
        'pandas': 'Pandas 数据处理',
    }
    
    all_installed = True
    for package, description in required_packages.items():
        try:
            __import__(package)
            print(f"✓ {package:15s} - {description}")
        except ImportError:
            print(f"✗ {package:15s} - {description} [未安装]")
            all_installed = False
    
    print()
    if all_installed:
        print("✓ 所有依赖库已安装")
    else:
        print("✗ 部分依赖库未安装，请运行: pip install -r requirements.txt")
    
    return all_installed

def test_data_fetch():
    """测试数据获取功能"""
    print("\n" + "=" * 60)
    print("测试 2: 数据获取功能")
    print("=" * 60)
    
    try:
        import akshare as ak
        
        indices = {
            "上证指数": "sh000001",
            "深证成指": "sz399001",
            "创业板指": "sz399006",
            "科创综指": "sh000688"
        }
        
        success_count = 0
        for name, code in indices.items():
            try:
                print(f"\n正在测试 {name} ({code})...")
                df = ak.stock_zh_index_daily_tx(symbol=code)
                
                if df is not None and not df.empty:
                    print(f"  ✓ 数据获取成功")
                    print(f"  - 数据条数: {len(df)}")
                    print(f"  - 最新价格: {df['close'].iloc[-1]:.2f}")
                    print(f"  - 日期范围: {df.index[0]} 至 {df.index[-1]}")
                    success_count += 1
                else:
                    print(f"  ✗ 数据为空")
            except Exception as e:
                print(f"  ✗ 获取失败: {e}")
        
        print("\n" + "-" * 60)
        print(f"测试结果: {success_count}/{len(indices)} 个指数数据获取成功")
        
        return success_count == len(indices)
        
    except Exception as e:
        print(f"✗ 测试失败: {e}")
        return False

def test_plotly():
    """测试 Plotly 图表功能"""
    print("\n" + "=" * 60)
    print("测试 3: Plotly 图表功能")
    print("=" * 60)
    
    try:
        import plotly.graph_objects as go
        import pandas as pd
        
        # 创建简单的测试数据
        df = pd.DataFrame({
            'x': [1, 2, 3, 4, 5],
            'y': [10, 15, 13, 17, 20]
        })
        
        # 创建测试图表
        fig = go.Figure(data=go.Scatter(x=df['x'], y=df['y']))
        
        print("✓ Plotly 图表创建成功")
        print(f"  - 图表类型: Scatter")
        print(f"  - 数据点数: {len(df)}")
        
        return True
        
    except Exception as e:
        print(f"✗ Plotly 测试失败: {e}")
        return False

def main():
    """主测试函数"""
    print("\n" + "=" * 60)
    print("Streamlit 应用测试工具")
    print("=" * 60)
    print()
    
    # 运行所有测试
    test_results = []
    
    test_results.append(("依赖库检查", test_imports()))
    
    if test_results[0][1]:  # 只有依赖库都安装了才继续测试
        test_results.append(("数据获取", test_data_fetch()))
        test_results.append(("图表功能", test_plotly()))
    
    # 显示测试总结
    print("\n" + "=" * 60)
    print("测试总结")
    print("=" * 60)
    
    for test_name, result in test_results:
        status = "✓ 通过" if result else "✗ 失败"
        print(f"{test_name:15s}: {status}")
    
    all_passed = all(result for _, result in test_results)
    
    print("\n" + "=" * 60)
    if all_passed:
        print("✓ 所有测试通过！")
        print("\n可以启动 Streamlit 应用了:")
        print("  Windows: 双击 run_streamlit.bat")
        print("  Linux/Mac: ./run_streamlit.sh")
        print("  或运行: streamlit run src/streamlit_app.py")
    else:
        print("✗ 部分测试失败")
        print("\n请检查:")
        print("  1. 是否安装了所有依赖: pip install -r requirements.txt")
        print("  2. 网络连接是否正常")
        print("  3. Python 版本是否 >= 3.8")
    print("=" * 60)
    
    return all_passed

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
