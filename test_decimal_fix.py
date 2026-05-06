#!/usr/bin/env python3
"""
测试 Decimal 类型修复
"""
import requests
import json

def test_decimal_fix():
    """测试 Decimal 类型修复"""
    base_url = "http://localhost:8000"
    
    print("🔧 测试 Decimal 类型修复")
    print("=" * 50)
    
    # 测试接口列表
    test_endpoints = [
        ("/api/v1/distribution/test-data-mapping", "字段映射测试"),
        ("/api/v1/distribution/market", "市场分布数据"),
    ]
    
    for endpoint, name in test_endpoints:
        try:
            print(f"\n📊 测试 {name}")
            print(f"   URL: {base_url}{endpoint}")
            
            response = requests.get(f"{base_url}{endpoint}", timeout=30)
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    
                    if data.get('success'):
                        print(f"   ✅ 成功")
                        
                        # 检查数据类型
                        if endpoint == "/api/v1/distribution/test-data-mapping":
                            backend_data = data['data']['backend_format']
                            frontend_data = data['data']['frontend_format']
                            
                            print(f"   📊 后端数据类型检查:")
                            for key, value in backend_data.items():
                                print(f"      {key}: {type(value).__name__} = {value}")
                            
                            print(f"   📊 前端数据类型检查:")
                            for key, value in frontend_data.items():
                                print(f"      {key}: {type(value).__name__} = {value}")
                            
                            # 验证计算
                            validation = data['data']['validation_results']
                            print(f"   📈 验证结果:")
                            print(f"      数据完整性: {'✅' if validation['data_integrity'] else '❌'}")
                            print(f"      总数计算: {'✅' if validation['total_calculation_correct'] else '❌'}")
                            print(f"      比例总和: {'✅' if validation['ratio_sum_correct'] else '❌'}")
                            
                        elif endpoint == "/api/v1/distribution/market":
                            api_data = data['data']
                            print(f"   📊 API数据类型检查:")
                            for key, value in api_data.items():
                                if isinstance(value, (int, float)):
                                    print(f"      {key}: {type(value).__name__} = {value}")
                        
                    else:
                        print(f"   ❌ API返回失败: {data.get('message', 'Unknown')}")
                        
                except json.JSONDecodeError as e:
                    print(f"   ❌ JSON解析失败: {e}")
                    
            else:
                print(f"   ❌ HTTP错误: {response.status_code}")
                try:
                    error_data = response.json()
                    print(f"   📝 错误详情: {error_data.get('detail', 'Unknown')}")
                except:
                    print(f"   📝 响应内容: {response.text[:200]}")
                
        except requests.exceptions.ConnectionError:
            print(f"   ❌ 连接失败: 后端服务未启动")
            break
        except Exception as e:
            print(f"   ❌ 异常: {str(e)}")
    
    print(f"\n💡 修复说明:")
    print(f"1. 修复了数据库 Decimal 类型与 Python float 类型的运算问题")
    print(f"2. 在数据库管理器中添加了类型转换")
    print(f"3. 在API路由中添加了异常处理和类型转换")
    print(f"4. 确保所有数值都转换为 Python 原生类型")

if __name__ == "__main__":
    test_decimal_fix()