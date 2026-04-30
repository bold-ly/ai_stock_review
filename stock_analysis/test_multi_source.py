"""快速测试多数据源切换功能"""
import sys
sys.path.insert(0, 'src')

from get_index_data import get_index_realtime

print("测试多数据源自动切换...")
print("=" * 60)

for name in ["上证指数", "深证成指", "创业板指", "科创综指"]:
    print(f"\n【{name}】")
    data = get_index_realtime(name)
    if data:
        print(f"  ✓ 成功")
        print(f"  价格: {data['price']:.2f}")
        print(f"  涨跌: {data['change']:+.2f} ({data['change_pct']:+.2f}%)")
        print(f"  来源: {data['source']}")
    else:
        print(f"  ✗ 失败")

print("\n" + "=" * 60)
print("测试完成")
