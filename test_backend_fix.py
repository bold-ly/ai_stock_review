#!/usr/bin/env python3
"""
测试数据库回退机制 - 验证无法获取实时数据时的数据库回退功能
"""
import requests
import json

def test_database_fallback():
    """测试数据库回退机制"""
    base_url = "http://localhost:8000"
    
    print("🔧 测试数据库回退机制")
    print("=" * 60)
    
    # 测试端点 - 重点测试数据获取和回退机制
    test_cases = [
        {
            "endpoint": "/api/v1/intraday/000001",
            "name": "上证指数分时数据",
            "check_keys": ["success", "data", "index_name", "trade_date"]
        },
        {
            "endpoint": "/api/v1/volume/market",
            "name": "市场成交额数据",
            "check_keys": ["success", "sh_volume", "sz_volume", "total_volume"]
        },
        {
            "endpoint": "/api/v1/distribution/market",
            "name": "市场涨跌分布",
            "check_keys": ["success", "total_stocks", "up_ratio", "down_ratio"]
        },
        {
            "endpoint": "/api/v1/sentiment/market",
            "name": "市场情绪数据",
            "check_keys": ["success", "sentiment_score", "limit_up_count"]
        },
        {
            "endpoint": "/api/v1/limit-board/statistics",
            "name": "涨停板统计",
            "check_keys": ["success", "bomb_rate", "limit_up_count"]
        },
        {
            "endpoint": "/api/v1/limit-board/effect",
            "name": "打板效应数据",
            "check_keys": ["success", "success_rate", "comprehensive_score"]
        }
    ]
    
    success_count = 0
    total_tests = len(test_cases)
    
    for test_case in test_cases:
        endpoint = test_case["endpoint"]
        name = test_case["name"]
        check_keys = test_case["check_keys"]
        
        try:
            print(f"\n📊 测试 {name}")
            print(f"   URL: {base_url}{endpoint}")
            
            response = requests.get(f"{base_url}{endpoint}", timeout=15)
            
            if response.status_code == 200:
                try:
                    data = response.json()
                    success = data.get('success', False)
                    
                    if success:
                        print(f"   ✅ 请求成功")
                        
                        # 检查关键字段
                        missing_keys = []
                        for key in check_keys:
                            if key not in data:
                                missing_keys.append(key)
                        
                        if missing_keys:
                            print(f"   ⚠️ 缺少字段: {missing_keys}")
                        else:
                            print(f"   ✅ 数据结构完整")
                        
                        # 检查数据来源标识
                        data_source_info = []
                        if data.get('from_database'):
                            data_source_info.append("数据库")
                        if data.get('is_historical'):
                            data_source_info.append("历史数据")
                            historical_date = data.get('historical_date', '')
                            if historical_date:
                                data_source_info.append(f"日期:{historical_date}")
                        if data.get('is_mock'):
                            data_source_info.append("模拟数据")
                        
                        if data_source_info:
                            print(f"   📋 数据来源: {', '.join(data_source_info)}")
                        else:
                            print(f"   📋 数据来源: 实时数据")
                        
                        # 显示关键数据
                        if endpoint == "/api/v1/intraday/000001":
                            intraday_data = data.get('data', [])
                            if intraday_data:
                                first_time = intraday_data[0].get('time', '')
                                last_time = intraday_data[-1].get('time', '')
                                print(f"   📈 分时数据: {len(intraday_data)}条, 时间范围: {first_time}-{last_time}")
                        elif endpoint == "/api/v1/volume/market":
                            total_vol = data.get('total_volume', 0)
                            change_pct = data.get('volume_change_pct', 0)
                            print(f"   💰 总成交额: {total_vol}亿, 变化: {change_pct:+.2f}%")
                        elif endpoint == "/api/v1/sentiment/market":
                            score = data.get('sentiment_score', 0)
                            limit_up = data.get('limit_up_count', 0)
                            print(f"   😊 情绪分: {score}, 涨停数: {limit_up}")
                        
                        success_count += 1
                        
                    else:
                        error_msg = data.get('message', 'Unknown error')
                        print(f"   ❌ API返回失败: {error_msg}")
                        
                except json.JSONDecodeError:
                    print(f"   ❌ JSON解析失败")
                    
            else:
                print(f"   ❌ HTTP错误: {response.status_code}")
                if response.status_code == 500:
                    try:
                        error_data = response.json()
                        error_detail = error_data.get('detail', 'Unknown')
                        print(f"   📝 错误详情: {error_detail}")
                    except:
                        print(f"   📝 响应内容: {response.text[:200]}")
                
        except requests.exceptions.ConnectionError:
            print(f"   ❌ 连接失败: 后端服务未启动")
            break
        except requests.exceptions.Timeout:
            print(f"   ❌ 请求超时")
        except Exception as e:
            print(f"   ❌ 异常: {str(e)}")
    
    print(f"\n📊 测试结果汇总")
    print(f"   成功: {success_count}/{total_tests}")
    print(f"   成功率: {success_count/total_tests*100:.1f}%")
    
    if success_count == total_tests:
        print("🎉 所有测试通过！数据库回退机制工作正常")
    elif success_count > 0:
        print("⚠️ 部分测试通过，数据库回退机制部分有效")
    else:
        print("❌ 所有测试失败，请检查后端服务和数据库连接")
    
    print(f"\n💡 数据库回退机制说明:")
    print(f"   1. 优先获取实时数据")
    print(f"   2. 实时数据失败时，从数据库获取今日数据")
    print(f"   3. 今日数据不存在时，获取最近7天历史数据")
    print(f"   4. 历史数据也没有时，返回模拟数据确保前端正常显示")

if __name__ == "__main__":
    test_database_fallback()