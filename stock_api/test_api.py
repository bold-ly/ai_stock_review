#!/usr/bin/env python3
"""
API测试脚本
"""
import requests
import json
from datetime import datetime


def test_api_endpoints():
    """测试API接口"""
    base_url = "http://localhost:8000"
    
    print("=" * 60)
    print("Stock AI System API 测试")
    print("=" * 60)
    
    # 1. 测试根路径
    print("\n1. 测试根路径...")
    try:
        response = requests.get(f"{base_url}/")
        if response.status_code == 200:
            print("✓ 根路径访问成功")
            data = response.json()
            print(f"  项目: {data.get('message')}")
            print(f"  版本: {data.get('version')}")
        else:
            print(f"✗ 根路径访问失败: {response.status_code}")
    except Exception as e:
        print(f"✗ 根路径访问异常: {e}")
    
    # 2. 测试健康检查
    print("\n2. 测试健康检查...")
    try:
        response = requests.get(f"{base_url}/health")
        if response.status_code == 200:
            print("✓ 健康检查成功")
            data = response.json()
            print(f"  状态: {data.get('status')}")
        else:
            print(f"✗ 健康检查失败: {response.status_code}")
    except Exception as e:
        print(f"✗ 健康检查异常: {e}")
    
    # 3. 测试分时数据API信息
    print("\n3. 测试分时数据API信息...")
    try:
        response = requests.get(f"{base_url}/api/v1/intraday/")
        if response.status_code == 200:
            print("✓ 分时数据API信息获取成功")
            data = response.json()
            print(f"  描述: {data.get('data', {}).get('description')}")
        else:
            print(f"✗ 分时数据API信息获取失败: {response.status_code}")
    except Exception as e:
        print(f"✗ 分时数据API信息获取异常: {e}")
    
    # 4. 测试获取单个指数分时数据
    print("\n4. 测试获取上证指数分时数据...")
    try:
        params = {
            "em_code": "000001",
            "name": "上证指数"
        }
        response = requests.get(f"{base_url}/api/v1/intraday/single", params=params)
        if response.status_code == 200:
            data = response.json()
            if data.get("success"):
                print("✓ 上证指数分时数据获取成功")
                print(f"  指数: {data.get('index_name')}")
                print(f"  日期: {data.get('trade_date')}")
                print(f"  数据量: {data.get('total_count')} 条")
            else:
                print(f"✗ 上证指数分时数据获取失败: {data.get('message')}")
        else:
            print(f"✗ 上证指数分时数据请求失败: {response.status_code}")
            print(f"  响应: {response.text}")
    except Exception as e:
        print(f"✗ 上证指数分时数据获取异常: {e}")
    
    # 5. 测试获取默认指数分时数据
    print("\n5. 测试获取默认指数分时数据...")
    try:
        response = requests.get(f"{base_url}/api/v1/intraday/default")
        if response.status_code == 200:
            data = response.json()
            if data.get("success"):
                print("✓ 默认指数分时数据获取成功")
                print(f"  总指数数: {data.get('total_indices')}")
                print(f"  成功数: {data.get('success_count')}")
                
                # 显示各指数结果
                for result in data.get('results', []):
                    status = "✓" if result.get('success') else "✗"
                    print(f"    {status} {result.get('index_name')}: {result.get('total_count')} 条数据")
            else:
                print(f"✗ 默认指数分时数据获取失败: {data.get('message')}")
        else:
            print(f"✗ 默认指数分时数据请求失败: {response.status_code}")
    except Exception as e:
        print(f"✗ 默认指数分时数据获取异常: {e}")
    
    # 6. 测试API文档
    print("\n6. 测试API文档...")
    try:
        response = requests.get(f"{base_url}/docs")
        if response.status_code == 200:
            print("✓ API文档访问成功")
            print(f"  文档地址: {base_url}/docs")
        else:
            print(f"✗ API文档访问失败: {response.status_code}")
    except Exception as e:
        print(f"✗ API文档访问异常: {e}")
    
    print("\n" + "=" * 60)
    print("测试完成")
    print("=" * 60)


if __name__ == "__main__":
    test_api_endpoints()