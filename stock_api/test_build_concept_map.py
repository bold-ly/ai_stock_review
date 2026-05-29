"""
测试脚本：调用 build_concept_map_via_eastmoney() 构建概念板块映射缓存
"""
import sys
import os

# 确保 stock_ai_system 可导入
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "stock_ai_system"))

from stock_ai_system.concept_map_cache import build_concept_map_via_eastmoney, load_concept_map, CACHE_FILE

print("=" * 60)
print("开始构建概念板块映射...")
print("=" * 60)

result = build_concept_map_via_eastmoney(max_sectors=500)

print(f"\n构建结果: {len(result)} 只股票有概念板块映射")

# 展示前 10 个
print("\n前 10 条映射示例:")
for i, (code, concepts) in enumerate(sorted(result.items())[:10]):
    print(f"  {code} → {concepts}")

# 验证缓存文件
print(f"\n缓存文件: {CACHE_FILE}")
if os.path.exists(CACHE_FILE):
    size_kb = os.path.getsize(CACHE_FILE) / 1024
    print(f"缓存文件大小: {size_kb:.1f} KB")

    # 验证可重新加载
    verify = load_concept_map()
    print(f"重新加载验证: {len(verify)} 只股票 (与原始一致: {len(verify) == len(result)})")
else:
    print("错误: 缓存文件未生成!")

print("\n完成!")
