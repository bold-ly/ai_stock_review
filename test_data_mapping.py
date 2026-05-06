#!/usr/bin/env python3
"""
测试数据字段映射 - 验证前后端字段对应关系
"""
import requests
import json

def test_data_mapping():
    """测试数据字段映射"""
    base_url = "http://localhost:8000"
    
    print("🔍 测试数据字段映射")
    print("=" * 60)
    
    try:
        # 测试字段映射接口
        print("📊 调用测试接口...")
        response = requests.get(f"{base_url}/api/v1/distribution/test-data-mapping", timeout=30)
        
        if response.status_code == 200:
            data = response.json()
            
            if data.get('success'):
                test_data = data['data']
                
                print("✅ 测试接口调用成功")
                print(f"📋 测试目的: {test_data['test_info']['purpose']}")
                print(f"🔧 后端命名: {test_data['test_info']['backend_naming']}")
                print(f"🎨 前端命名: {test_data['test_info']['frontend_naming']}")
                print(f"📊 字段总数: {test_data['test_info']['total_fields']}")
                
                # 验证结果
                validation = test_data['validation_results']
                print(f"\n📈 验证结果:")
                print(f"   数据完整性: {'✅ 通过' if validation['data_integrity'] else '❌ 失败'}")
                print(f"   总数计算: {'✅ 正确' if validation['total_calculation_correct'] else '❌ 错误'}")
                print(f"   比例总和: {'✅ 正确' if validation['ratio_sum_correct'] else '❌ 错误'}")
                
                if validation['missing_fields']:
                    print(f"   缺失字段: {', '.join(validation['missing_fields'])}")
                
                # 字段映射对比
                print(f"\n🔄 字段映射对比:")
                backend_data = test_data['backend_format']
                frontend_data = test_data['frontend_format']
                field_mapping = test_data['field_mapping']
                
                print(f"{'后端字段':<20} {'前端字段':<20} {'后端值':<15} {'前端值':<15} {'匹配'}")
                print("-" * 80)
                
                match_count = 0
                total_count = 0
                
                for backend_field, frontend_field in field_mapping.items():
                    backend_value = backend_data.get(backend_field, 'N/A')
                    frontend_value = frontend_data.get(frontend_field, 'N/A')
                    match = backend_value == frontend_value
                    
                    if match:
                        match_count += 1
                    total_count += 1
                    
                    match_symbol = "✅" if match else "❌"
                    
                    print(f"{backend_field:<20} {frontend_field:<20} {str(backend_value):<15} {str(frontend_value):<15} {match_symbol}")
                
                print("-" * 80)
                print(f"匹配统计: {match_count}/{total_count} ({match_count/total_count*100:.1f}%)")
                
                # 数据示例
                print(f"\n📊 数据示例:")
                print(f"   总股票数: {frontend_data.get('totalStocks', 0)}")
                print(f"   上涨家数: {frontend_data.get('totalUp', 0)} ({frontend_data.get('upRatio', 0):.1f}%)")
                print(f"   下跌家数: {frontend_data.get('totalDown', 0)} ({frontend_data.get('downRatio', 0):.1f}%)")
                print(f"   平盘家数: {frontend_data.get('totalFlat', 0)} ({frontend_data.get('flatRatio', 0):.1f}%)")
                print(f"   涨停家数: {frontend_data.get('limitUp', 0)}")
                print(f"   跌停家数: {frontend_data.get('limitDown', 0)}")
                
                # 总结
                print(f"\n📋 测试总结:")
                if validation['data_integrity'] and match_count == total_count:
                    print("🎉 所有测试通过！前后端字段映射完全正确")
                    print("✅ 数据结构一致，可以正常进行前后端数据交互")
                elif match_count > total_count * 0.8:
                    print("⚠️ 大部分字段映射正确，但存在少量问题")
                    print("📝 建议检查不匹配的字段并进行修复")
                else:
                    print("❌ 字段映射存在较多问题")
                    print("🔧 需要修复字段映射关系")
                
            else:
                print(f"❌ 测试接口返回失败: {data.get('message', 'Unknown error')}")
                
        else:
            print(f"❌ HTTP错误: {response.status_code}")
            try:
                error_data = response.json()
                print(f"📝 错误详情: {error_data.get('detail', 'Unknown')}")
            except:
                print(f"📝 响应内容: {response.text[:200]}")
                
    except requests.exceptions.ConnectionError:
        print("❌ 连接失败: 后端服务未启动")
    except requests.exceptions.Timeout:
        print("⏰ 请求超时")
    except Exception as e:
        print(f"❌ 异常: {str(e)}")

def test_actual_api():
    """测试实际的API接口"""
    base_url = "http://localhost:8000"
    
    print(f"\n🔍 测试实际API接口")
    print("=" * 60)
    
    try:
        print("📊 调用市场分布API...")
        response = requests.get(f"{base_url}/api/v1/distribution/market", timeout=90)
        
        if response.status_code == 200:
            data = response.json()
            
            if data.get('success'):
                api_data = data['data']
                
                print("✅ API调用成功")
                print(f"📊 返回的字段:")
                
                # 检查前端期望的字段
                expected_fields = [
                    'limitDown', 'down5ToLimit', 'down1To5', 'down0To1', 'flat',
                    'up0To1', 'up1To5', 'up5ToLimit', 'limitUp',
                    'totalUp', 'totalDown', 'totalFlat',
                    'upRatio', 'downRatio', 'flatRatio', 'totalStocks',
                    'dataSource', 'date'
                ]
                
                missing_fields = []
                present_fields = []
                
                for field in expected_fields:
                    if field in api_data:
                        present_fields.append(field)
                        value = api_data[field]
                        print(f"   ✅ {field}: {value}")
                    else:
                        missing_fields.append(field)
                        print(f"   ❌ {field}: 缺失")
                
                print(f"\n📊 字段统计:")
                print(f"   存在字段: {len(present_fields)}/{len(expected_fields)}")
                print(f"   缺失字段: {len(missing_fields)}")
                
                if missing_fields:
                    print(f"   缺失列表: {', '.join(missing_fields)}")
                
                # 数据来源信息
                if 'fromDatabase' in api_data:
                    print(f"   数据来源: {'数据库' if api_data['fromDatabase'] else '实时'}")
                if 'isHistorical' in api_data:
                    print(f"   历史数据: {'是' if api_data['isHistorical'] else '否'}")
                if 'isMock' in api_data:
                    print(f"   模拟数据: {'是' if api_data['isMock'] else '否'}")
                
                if len(missing_fields) == 0:
                    print("🎉 API返回的字段完全符合前端期望！")
                else:
                    print("⚠️ API返回的字段不完整，需要修复")
                
            else:
                print(f"❌ API返回失败: {data.get('message', 'Unknown error')}")
                
        else:
            print(f"❌ HTTP错误: {response.status_code}")
            
    except Exception as e:
        print(f"❌ 异常: {str(e)}")

if __name__ == "__main__":
    test_data_mapping()
    test_actual_api()
    
    print(f"\n💡 使用说明:")
    print(f"1. 启动后端服务: cd stock_api && python start_api.py")
    print(f"2. 启动前端服务: cd stock-frontend && npm run dev")
    print(f"3. 访问测试页面: http://localhost:8080/test")
    print(f"4. 点击'运行测试'按钮查看详细的字段映射结果")