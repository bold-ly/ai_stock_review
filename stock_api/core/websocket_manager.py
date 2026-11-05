"""
WebSocket 核心连接管理器 (ConnectionManager)
支持：
1. 客户端连接生命周期管理（握手接收、断线清理）；
2. 基于频道（Channel / Topic）的 Pub/Sub 订阅发布模型；
3. 异常坏连接自动熔断清理；
4. 消息广播协程并发隔离，防主事件循环阻塞。
"""
import asyncio
import json
import logging
from typing import Dict, Set, Any, Optional
from collections import defaultdict
from fastapi import WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)


class WebSocketConnectionManager:
    """全局单例 WebSocket 连接与频道订阅管理器"""

    def __init__(self):
        # 活跃连接池: { WebSocket实例: 客户端唯一标识 (client_id / user_id) }
        self.active_connections: Dict[WebSocket, str] = {}

        # 频道订阅注册表: { 频道名称: Set[WebSocket实例] }
        # 默认返回空 set，避免 KeyError
        self.channel_subscriptions: Dict[str, Set[WebSocket]] = defaultdict(set)

        # 内部状态变更协程锁
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, client_id: str):
        """处理新客户端接入握手与登记"""
        await websocket.accept()
        async with self._lock:
            self.active_connections[websocket] = client_id
        logger.info(f"[WebSocket] 客户端已接入: client_id={client_id}, 当前在线连接数: {len(self.active_connections)}")

    async def disconnect(self, websocket: WebSocket):
        """处理客户端断开连接，清理所有频道订阅与内存指针"""
        async with self._lock:
            client_id = self.active_connections.pop(websocket, "unknown")

            # 从所有已订阅的频道中剔除该连接
            empty_channels = []
            for channel, subscribers in self.channel_subscriptions.items():
                subscribers.discard(websocket)
                if not subscribers:
                    empty_channels.append(channel)

            # 清理无订阅者的空频道，释放内存
            for ch in empty_channels:
                self.channel_subscriptions.pop(ch, None)

        # 防御性确保底层 socket 被释放，避免半开连接导致服务端协程挂起泄漏
        try:
            await websocket.close()
        except Exception:
            pass

        logger.info(f"[WebSocket] 客户端已断开: client_id={client_id}, 剩余在线连接数: {len(self.active_connections)}")

    async def subscribe(self, websocket: WebSocket, channel: str):
        """客户端订阅指定频道 (如 'market_index')"""
        async with self._lock:
            if websocket in self.active_connections:
                self.channel_subscriptions[channel].add(websocket)
                client_id = self.active_connections[websocket]
                logger.debug(f"[WebSocket] 客户端 {client_id} 成功订阅频道: {channel}")

    async def unsubscribe(self, websocket: WebSocket, channel: str):
        """客户端退订指定频道"""
        async with self._lock:
            if channel in self.channel_subscriptions:
                self.channel_subscriptions[channel].discard(websocket)
                client_id = self.active_connections.get(websocket, "unknown")
                logger.debug(f"[WebSocket] 客户端 {client_id} 已退订频道: {channel}")

    async def send_personal_message(self, websocket: WebSocket, message: Dict[str, Any]):
        """向指定单一客户端发送消息 (如心跳 pong 或错误提示)"""
        try:
            await websocket.send_text(json.dumps(message, ensure_ascii=False, default=str))
        except Exception as e:
            logger.warning(f"[WebSocket] 单播消息发送失败: {e}")

    async def broadcast_channel(self, channel: str, payload: Any, event: str = "update"):
        """
        向订阅了指定频道的所有在线客户端并发广播数据

        :param channel: 频道名称 (例如 'market_index', 'leader_echelon')
        :param payload: 推送的数据实体
        :param event: 事件类型标识 (默认 'update')
        """
        subscribers: Set[WebSocket] = set()
        async with self._lock:
            if channel in self.channel_subscriptions:
                # 浅拷贝集合，避免并发遍历时集合发生改变导致 RuntimeError
                subscribers = set(self.channel_subscriptions[channel])

        if not subscribers:
            return

        message_text = json.dumps({
            "type": "data",
            "channel": channel,
            "event": event,
            "payload": payload
        }, ensure_ascii=False, default=str)

        # 收集发送失败的坏连接以便集中清理
        stale_connections = []

        async def _safe_send(ws: WebSocket):
            try:
                await ws.send_text(message_text)
            except Exception as e:
                logger.debug(f"[WebSocket] 频道 [{channel}] 推送失败，标记断开: {e}")
                stale_connections.append(ws)

        # 使用 asyncio.gather 并发广播给所有订阅者，不串行阻塞
        await asyncio.gather(*[_safe_send(ws) for ws in subscribers], return_exceptions=True)

        # 清理异常断开的死连接
        if stale_connections:
            for bad_ws in stale_connections:
                await self.disconnect(bad_ws)

    def get_status(self) -> Dict[str, Any]:
        """获取当前连接池与频道订阅概览（供监控探针使用）"""
        return {
            "total_connections": len(self.active_connections),
            "channels": {ch: len(subs) for ch, subs in self.channel_subscriptions.items()}
        }


# 全局单例管理器
ws_manager = WebSocketConnectionManager()