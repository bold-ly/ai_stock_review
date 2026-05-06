#!/usr/bin/env python3
"""
测试前后端连接 - 验证超时问题是否解决
"""
import requests
import json
import time

def test_connection_with_timing():
    """测试连接并记录响应时间"""
    base_url = "http://localhost:8000"
    
    print("🔗 测试前后端连接和响应时间")
    print("=" * 60)
    
    # 测试端点及其预期响应时间
    test_cases = [
        {
            "endpoint": "/",
            "name": "根路径",
            "expected_time": 1,
            "timeout": 10
        },
        {
            "endpoint": "/health",
            "name": "健康检查",
            "expected_time": 1,
            "timeout": 10
        },
        {
            "endpoint": "/api/v1/intraday/000001",
            "name": "上证指数分时数据",
            "expected_time": 30,
            "timeout": 90
        },
        {
            "endpoint": "/api/v1/volume/market",
            "name": "市场成交额数据",
            "expected_time": 20,
            "timeout": 90
        },
        {
            "endpoint": "/api/v1/distribution/market",
            "name": "市场涨跌分布",
            "expected_time": 15,
            "timeout": 90
        },
        {
            "endpoint": "/api/v1/sentiment/market",
            "name": "市场情绪数据",
            "expected_time": 25,
            "timeout": 90
        },
        {
            "endpoint": "/api/v1/limit-board/statistics",
            "name": "涨停板统计",
            "expected_time": 20,
            "timeout": 90
        },
        {
            "endpoint": "/api/v1/limit-board/effect",
            "name": "打板效应数据",
            "expected_time": 15,
            "timeout": 90
        }
    ]
    
    results = []
    
    for test_case in test_cases:
        endpoint = test_case["endpoint"]
        name = test_case["name"]
        expected_time = test_case["expected_time"]
        timeout = test_case["timeout"]
        
        print(f"\n📊 测试 {name}")
        print(f"   URL: {base_url}{endpoint}")
        print(f"   预期时间: {expected_time}秒, 超时设置: {timeout}秒")
        
        start_time = time.time()
        
        try:
            response = requests.get(f"{base_url}{endpoint}", timeout=timeout)
            end_time = time.time()
            response_time = end_time - start_time
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    success = data.get('success', True)
                    
                    if success:
                        print(f"   ✅ 成功 - 响应时间: {response_time:.2f}秒")
                        
                        # 检查响应时间是否合理
                        if response_time <= expected_time:
                            print(f"   ⚡ 响应时间良好")
                        elif response_time <= expected_time * 2:
                            print(f"   ⚠️ 响应时间较慢，但可接受")
                        else:
                            print(f"   🐌 响应时间过慢，可能需要优化")
                        
                        # 检查数据来源
                        data_source_info = []
                        if data.get('from_database'):
                            data_source_info.append("数据库")
                        if data.get('is_historical'):
                            data_source_info.append("历史数据")
                        if data.get('is_mock'):
                            data_source_info.append("模拟数据")
                        
                        if data_source_info:
                            print(f"   📋 数据来源: {', '.join(data_source_info)}")
                        else:
                            print(f"   📋 数据来源: 实时数据")
                        
                        results.append({
                            'name': name,
                            'success': True,
                            'response_time': response_time,
                            'data_source': data_source_info or ['实时数据']
                        })
                        
                    else:
                        error_msg = data.get('message', 'Unknown error')
                        print(f"   ❌ API返回失败: {error_msg}")
                        print(f"   ⏱️ 响应时间: {response_time:.2f}秒")
                        
                        results.append({
                            'name': name,
                            'success': False,
                            'response_time': response_time,
                            'error': error_msg
                        })
                        
                except json.JSONDecodeError:
                    print(f"   ❌ JSON解析失败")
                    print(f"   ⏱️ 响应时间: {response_time:.2f}秒")
                    
                    results.append({
                        'name': name,
                        'success': False,
                        'response_time': response_time,
                        'error': 'JSON解析失败'
                    })
                    
            else:
                print(f"   ❌ HTTP错误: {response.status_code}")
                print(f"   ⏱️ 响应时间: {response_time:.2f}秒")
                
                results.append({
                    'name': name,
                    'success': False,
                    'response_time': response_time,
                    'error': f'HTTP {response.status_code}'
                })
                
        except requests.exceptions.Timeout:
            end_time = time.time()
            response_time = end_time - start_time
            print(f"   ⏰ 请求超时 ({timeout}秒)")
            print(f"   ⏱️ 实际等待时间: {response_time:.2f}秒")
            
            results.append({
                'name': name,
                'success': False,
                'response_time': response_time,
                'error': '请求超时'
            })
            
        except requests.exceptions.ConnectionError:
            print(f"   ❌ 连接失败: 后端服务未启动")
            
            results.append({
                'name': name,
                'success': False,
                'response_time': 0,
                'error': '连接失败'
            })
            break
            
        except Exception as e:
            end_time = time.time()
            response_time = end_time - start_time
            print(f"   ❌ 异常: {str(e)}")
            print(f"   ⏱️ 响应时间: {response_time:.2f}秒")
            
            results.append({
                'name': name,
                'success': False,
                'response_time': response_time,
                'error': str(e)
            })
    
    # 生成测试报告
    print(f"\n📊 测试报告")
    print("=" * 60)
    
    success_count = sum(1 for r in results if r['success'])
    total_count = len(results)
    
    print(f"总体结果: {success_count}/{total_count} 成功")
    print(f"成功率: {success_count/total_count*100:.1f}%")
    
    if results:
        avg_response_time = sum(r['response_time'] for r in results if r['response_time'] > 0) / len([r for r in results if r['response_time'] > 0])
        print(f"平均响应时间: {avg_response_time:.2f}秒")
        
        # 按响应时间排序
        sorted_results = sorted([r for r in results if r['success']], key=lambda x: x['response_time'])
        
        if sorted_results:
            print(f"\n⚡ 响应时间排行:")
            for i, result in enumerate(sorted_results[:3], 1):
                print(f"   {i}. {result['name']}: {result['response_time']:.2f}秒")
        
        # 显示失败的请求
        failed_results = [r for r in results if not r['success']]
        if failed_results:
            print(f"\n❌ 失败的请求:")
            for result in failed_results:
                print(f"   - {result['name']}: {result['error']}")
    
    print(f"\n💡 建议:")
    if success_count == total_count:
        print("   🎉 所有测试通过！前后端连接正常")
    elif success_count > total_count * 0.7:
        print("   ⚠️ 大部分测试通过，部分接口可能需要更长加载时间")
        print("   📝 前端已设置90秒超时，应该能够处理数据加载")
    else:
        print("   ❌ 多数测试失败，请检查:")
        print("   1. 后端服务是否正常启动")
        print("   2. 数据库连接是否正常")
        print("   3. 网络连接是否稳定")
        print("   4. API接口是否正确配置")

if __name__ == "__main__":
    test_connection_with_timing()