import asyncio
import json
import websockets
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

# 允许跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- 配置区 ---
ALLTICK_WS_URL = "wss://quote.alltick.co/quote-b-ws-api?token=dfd29b48f9285c983d9e55a3b3329803-c-app"  # 替换为你的 Token

# 指数代码映射 (AllTick 格式，具体查阅其文档)
SYMBOL_MAP = {
    "000001.SH": "上证指数",
    "399001.SZ": "深证成指",
    "399006.SZ": "创业板指"
}


class ConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)


manager = ConnectionManager()


async def alltick_proxy(symbol: str, client_ws: WebSocket):
    """
    负责从 AllTick 获取数据并转发给前端
    """
    try:
        async with websockets.connect(ALLTICK_WS_URL) as alltick_ws:
            # 1. 订阅特定指数
            sub_msg = {
                "cmd_id": 22002,
                "seq_id": 123,
                "data": {
                    "symbol_list": [{"code": symbol}]
                }
            }
            await alltick_ws.send(json.dumps(sub_msg))
            print(f"Subscribed to {symbol}")

            # 2. 循环接收并转发
            while True:
                response = await alltick_ws.recv()
                data = json.loads(response)

                # 过滤出行情数据推送 (AllTick cmd_id 22003 为逐笔/实时行情)
                if data.get("cmd_id") == 22003:
                    tick = data.get("data", {})
                    # 简化数据格式发送给前端
                    payload = {
                        "symbol": symbol,
                        "price": tick.get("last_price"),
                        "time": tick.get("time"),  # 秒级时间戳
                    }
                    await client_ws.send_json(payload)

                # 保持心跳（根据AllTick文档可能需要发送ping）
                # await alltick_ws.send('{"cmd_id":22000}')

    except Exception as e:
        print(f"Proxy Error: {e}")


@app.websocket("/ws/{symbol}")
async def websocket_endpoint(websocket: WebSocket, symbol: str):
    await manager.connect(websocket)
    # 创建异步任务处理该客户端的数据代理
    proxy_task = asyncio.create_task(alltick_proxy(symbol, websocket))
    try:
        while True:
            # 保持连接，接收前端可能的控制消息
            data = await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        proxy_task.cancel()
        print(f"Client disconnected for {symbol}")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)