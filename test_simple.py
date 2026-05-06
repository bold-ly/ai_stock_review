#!/usr/bin/env python3
"""
测试前端大盘指数数据获取 - 简化版本
"""
import requests
import json

def test_api_endpoints():
    """测试关键API端点"""
    base_url = "http://localhost:8000"
    
    print("🔍 测试后端API关键端点")
    print("=" * 50)
    
    # 测试端点列表
    endpoints = [
        ("/health", "健康检查"),
        ("/api/v1/intraday/000001", "上证指数数据"),
        ("/api/v1/volume/market", "市场成交额"),
        ("/api/v1/sentiment/market", "市场情绪"),
        ("/api/v1/limit-board/statistics", "涨停板统计")
    ]
    
    success_count = 0
    
    for endpoint, name in endpoints:
        try:
            print(f"\n📊 测试 {name}")
            response = requests.get(f"{base_url}{endpoint}", timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                if data.get('success', True):  # 有些接口可能没有success字段
                    print(f"   ✅ 成功")
                    success_count += 1
                    
                    # 显示关键数据
                    if endpoint == "/api/v1/intraday/000001":
                        result_data = data.get('data', data)
                        current = result_data.get('current', 'N/A')
                        change_pct = result_data.get('change_percent', 'N/A')
                        print(f"   📈 当前价格: {current}, 涨跌幅: {change_pct}%")
                    
                else:
                    print(f"   ❌ API返回失败: {data.get('message', 'Unknown')}")
            else:
                print(f"   ❌ HTTP错误: {response.status_code}")
                
        except requests.exceptions.ConnectionError:
            print(f"   ❌ 连接失败: 后端服务未启动")
            break
        except Exception as e:
            print(f"   ❌ 异常: {str(e)}")
    
    print(f"\n📊 测试结果: {success_count}/{len(endpoints)} 成功")
    
    if success_count == len(endpoints):
        print("🎉 所有测试通过！")
    else:
        print("⚠️ 部分测试失败，请检查后端服务")

if __name__ == "__main__":
    test_api_endpoints()