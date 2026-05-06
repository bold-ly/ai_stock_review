#!/usr/bin/env python3
"""
股市复盘系统测试脚本
测试前后端集成和API连通性
"""

import requests
import json
from datetime import datetime

# API基础URL
BASE_URL = "http://localhost:8000"

def test_api_endpoint(endpoint, description):
    """测试API端点"""
    try:
        print(f"\n🔍 测试 {description}")
        print(f"   URL: {BASE_URL}{endpoint}")
        
        response = requests.get(f"{BASE_URL}{endpoint}", timeout=300)
        
        if response.status_code == 200:
            data = response.json()
            if data.get('success'):
                print(f"   ✅ 成功: {data.get('message', 'OK')}")
                return True
            else:
                print(f"   ❌ 失败: {data.get('message', 'Unknown error')}")
                return False
        else:
            print(f"   ❌ HTTP错误: {response.status_code}")
            return False
            
    except requests.exceptions.ConnectionError:
        print(f"   ❌ 连接失败: 无法连接到API服务器")
        return False
    except requests.exceptions.Timeout:
        print(f"   ❌ 超时: 请求超时")
        return False
    except Exception as e:
        print(f"   ❌ 异常: {str(e)}")
        return False

def main():
    """主测试函数"""
    print("=" * 60)
    print("🚀 股市复盘系统 - API连通性测试")
    print("=" * 60)
    
    # 测试端点列表
    test_cases = [
        ("/", "根路径"),
        ("/health", "健康检查"),
        ("/api/v1/intraday/", "分时数据API信息"),
        ("/api/v1/intraday/000001", "上证指数分时数据"),
        ("/api/v1/volume/", "成交额API信息"),
        ("/api/v1/volume/market", "市场成交额数据"),
        ("/api/v1/distribution/", "涨跌分布API信息"),
        ("/api/v1/distribution/market", "市场涨跌分布数据"),
        ("/api/v1/sentiment/", "市场情绪API信息"),
        ("/api/v1/sentiment/market", "市场情绪数据"),
        ("/api/v1/limit-board/", "涨停板API信息"),
        ("/api/v1/limit-board/statistics", "涨停板统计数据"),
        ("/api/v1/limit-board/effect", "打板效应数据"),
    ]
    
    # 执行测试
    success_count = 0
    total_count = len(test_cases)
    
    for endpoint, description in test_cases:
        if test_api_endpoint(endpoint, description):
            success_count += 1
    
    # 测试结果汇总
    print("\n" + "=" * 60)
    print("📊 测试结果汇总")
    print("=" * 60)
    print(f"总测试数: {total_count}")
    print(f"成功数: {success_count}")
    print(f"失败数: {total_count - success_count}")
    print(f"成功率: {success_count/total_count*100:.1f}%")
    
    if success_count == total_count:
        print("\n🎉 所有API测试通过！系统运行正常。")
        print("\n📋 下一步操作:")
        print("   1. 启动后端API服务: cd stock_api && python main.py")
        print("   2. 启动前端开发服务: cd stock-frontend && npm run dev")
        print("   3. 访问前端页面: http://localhost:8080")
    else:
        print(f"\n⚠️  有 {total_count - success_count} 个API测试失败，请检查后端服务。")
        print("\n🔧 故障排除:")
        print("   1. 确保后端API服务已启动")
        print("   2. 检查数据库连接")
        print("   3. 验证依赖包安装")
    
    print("\n" + "=" * 60)

if __name__ == "__main__":
    main()