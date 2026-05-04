import asyncio
import json
import websockets
import httpx

# 配置
API_KEY = "dfd29b48f9285c983d9e55a3b3329803-c-app"
ALLTICK_WS_URL = f"wss://quote.alltick.co/quote-b-ws-api?token={API_KEY}"
ALLTICK_REST_URL = f"https://quote.alltick.co/quote-b-api/kline?token={API_KEY}"


async def test_rest_api():
    """测试 REST API 获取历史数据"""
    print("\n=== 测试 REST API ===")
    
    query_data = {
        "symbol": "000001.SH",
        "kline_type": 1,
        "kline_timestamp_end": 0,
        "query_kline_num": 10
    }
    
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(
                ALLTICK_REST_URL,
                params=query_data,
                timeout=10.0
            )
            res_data = response.json()
            
            print(f"状态码: {response.status_code}")
            print(f"响应代码: {res_data.get('code')}")
            print(f"响应消息: {res_data.get('msg')}")
            
            if res_data.get("code") == "0":
                kline_list = res_data["data"].get("kline_list", [])
                print(f"✓ 成功获取 {len(kline_list)} 条K线数据")
                if kline_list:
                    print(f"  最新数据: 时间={kline_list[-1]['timestamp']}, 收盘价={kline_list[-1]['close']}")
                return True
            else:
                print(f"✗ API 返回错误")
                print(f"  完整响应: {json.dumps(res_data, indent=2, ensure_ascii=False)}")
                return False
                
        except Exception as e:
            print(f"✗ 请求异常: {e}")
            return False


async def test_websocket():
    """测试 WebSocket 实时数据推送"""
    print("\n=== 测试 WebSocket ===")
    
    try:
        async with websockets.connect(ALLTICK_WS_URL) as ws:
            print("✓ WebSocket 连接成功")
            
            # 订阅上证指数
            sub_msg = {
                "cmd_id": 22002,
                "seq_id": 123,
                "data": {"symbol_list": [{"code": "000001.SH"}]}
            }
            
            await ws.send(json.dumps(sub_msg))
            print(f"✓ 已发送订阅请求: {sub_msg}")
            
            # 接收前3条消息
            print("\n等待接收消息 (最多3条)...")
            for i in range(3):
                try:
                    response = await asyncio.wait_for(ws.recv(), timeout=10.0)
                    data = json.loads(response)
                    
                    print(f"\n消息 {i+1}:")
                    print(f"  cmd_id: {data.get('cmd_id')}")
                    
                    if data.get("cmd_id") == 22003:
                        tick = data.get("data", {})
                        print(f"  ✓ 收到实时行情数据")
                        print(f"    代码: {tick.get('code')}")
                        print(f"    最新价: {tick.get('last_price')}")
                        print(f"    时间: {tick.get('time')}")
                    else:
                        print(f"  消息类型: {data.get('cmd_id')}")
                        print(f"  内容: {json.dumps(data, indent=2, ensure_ascii=False)[:200]}")
                        
                except asyncio.TimeoutError:
                    print(f"  ⚠ 超时，未收到消息")
                    break
            
            return True
            
    except Exception as e:
        print(f"✗ WebSocket 连接失败: {e}")
        return False


async def main():
    print("=" * 50)
    print("AllTick API 连接测试")
    print("=" * 50)
    
    # 测试 REST API
    rest_ok = await test_rest_api()
    
    # 测试 WebSocket
    ws_ok = await test_websocket()
    
    # 总结
    print("\n" + "=" * 50)
    print("测试结果总结")
    print("=" * 50)
    print(f"REST API: {'✓ 通过' if rest_ok else '✗ 失败'}")
    print(f"WebSocket: {'✓ 通过' if ws_ok else '✗ 失败'}")
    
    if rest_ok and ws_ok:
        print("\n✓ 所有测试通过，AllTick 连接正常！")
    else:
        print("\n✗ 部分测试失败，请检查:")
        print("  1. API Token 是否正确")
        print("  2. 网络连接是否正常")
        print("  3. AllTick 服务是否可用")


if __name__ == "__main__":
    asyncio.run(main())
