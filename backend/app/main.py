import asyncio
import json
import websockets
import httpx
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- 配置区 ---
API_KEY = "dfd29b48f9285c983d9e55a3b3329803-c-app"  # 替换为你的 AllTick Token
ALLTICK_WS_URL = f"wss://quote.alltick.co/quote-b-ws-api?token={API_KEY}"
ALLTICK_REST_URL = f"https://quote.alltick.co/quote-b-api/kline?token={API_KEY}"


class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)


manager = ConnectionManager()


# ================= 新增：获取历史分时数据 =================
@app.get("/api/history/{symbol}")
async def get_history(symbol: str):
    """
    获取节前最后一个交易日的分时数据。
    采用获取过去 240 根 1分钟 K线（刚好是A股一天的交易时长）来模拟分时图。
    """
    # 构建 AllTick K线请求参数
    query_data = {
        "symbol": symbol,
        "kline_type": 1,  # 1 代表 1分钟 K线
        "kline_timestamp_end": 0,  # 0 代表获取最新数据（休市期间即为节前最后一天）
        "query_kline_num": 240  # A股一天交易4小时，共240分钟
    }

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(
                ALLTICK_REST_URL,
                params=query_data,
                timeout=10.0
            )
            res_data = response.json()

            if res_data.get("code") == "0":
                kline_list = res_data["data"].get("kline_list", [])

                # 整理格式返回给前端：[[时间戳, 收盘价], ...]
                formatted_data = []
                for k in kline_list:
                    # AllTick 可能会返回字符串，转为数字
                    timestamp = int(k["timestamp"]) * 1000  # 毫秒
                    close_price = float(k["close"])
                    formatted_data.append([timestamp, close_price])

                # 按照时间从小到大排序
                formatted_data.sort(key=lambda x: x[0])
                return {"status": "success", "data": formatted_data}
            else:
                return {"status": "error", "msg": "API 请求失败", "raw": res_data}
        except Exception as e:
            return {"status": "error", "msg": str(e)}


# ================= 保持不变：WebSocket 实时推送 =================
async def alltick_proxy(symbol: str, client_ws: WebSocket):
    try:
        async with websockets.connect(ALLTICK_WS_URL) as alltick_ws:
            sub_msg = {
                "cmd_id": 22002,
                "seq_id": 123,
                "data": {"symbol_list": [{"code": symbol}]}
            }
            await alltick_ws.send(json.dumps(sub_msg))

            while True:
                response = await alltick_ws.recv()
                data = json.loads(response)

                if data.get("cmd_id") == 22003:
                    tick = data.get("data", {})
                    payload = {
                        "symbol": symbol,
                        "price": tick.get("last_price"),
                        "time": tick.get("time"),
                    }
                    await client_ws.send_json(payload)
    except Exception as e:
        print(f"Proxy Error: {e}")


@app.websocket("/ws/{symbol}")
async def websocket_endpoint(websocket: WebSocket, symbol: str):
    await manager.connect(websocket)
    proxy_task = asyncio.create_task(alltick_proxy(symbol, websocket))
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        proxy_task.cancel()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)