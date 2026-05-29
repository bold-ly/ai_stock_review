"""
测试脚本：验证市场涨幅数据聚合 (东方财富原生 API)
"""
import sys
import os
import time

# 确保导入路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "stock_ai_system"))

from stock_ai_system.index_hot_money.market_increase import fetch_market_increase_data

print("=" * 60)
print("测试市场涨幅数据聚合")
print("=" * 60)

start = time.time()

result = fetch_market_increase_data(
    date="2026-05-29",
    days=5,
    sub_tab="increase",
    db_manager=None,  # 板块映射暂不使用
)

elapsed = time.time() - start
items = result.get("items", [])
date_range = result.get("dateRange", "")

print(f"\n区间: {date_range}")
print(f"返回条数: {len(items)}")
print(f"总耗时: {elapsed:.1f}s")

if items:
    print(f"\nTop 5 涨幅个股:")
    print("-" * 80)
    print(f"{'排名':<6}{'代码':<10}{'名称':<10}{'板块':<12}{'区间涨幅':<10}{'主力买入':<10}{'主力卖出':<10}{'净额':<10}{'换手':<10}{'成交':<12}{'流通':<10}{'上榜':<6}{'净流入天':<8}")
    print("-" * 80)
    for item in items[:5]:
        print(f"{item['rank']:<6}{item['stockCode']:<10}{item['stockName']:<10}"
              f"{item['sectorName']:<12}{item['increasePct']:<10}"
              f"{item['mainBuy']:<10}{item['mainSell']:<10}{item['netAmount']:<10}"
              f"{item['turnoverRate']:<10}{item['volume']:<12}"
              f"{item['circulatingValue']:<10}{item['appearances']:<6}"
              f"{item['netInflowDays']:<8}")
    print("-" * 80)
else:
    print("无数据返回!")
