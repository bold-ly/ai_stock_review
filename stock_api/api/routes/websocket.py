"""
WebSocket 行情推送路由接口
负责：
1. 客户端握手建立（支持 Token 或 ClientId 灵活鉴权）；
2. 持续接收客户端发送的控制信令 (Ping/Pong、订阅频道、退订频道)；
3. 频道白名单安全校验与防 DoS 订阅上限防护；
4. 异常断开与连接销毁清理。
"""
import json
import logging
import uuid
from typing import Optional, Set
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, Query, status
from api.dependencies import auth_service, get_current_admin_user
from core.security import decode_access_token
from core.websocket_manager import ws_manager

logger = logging.getLogger(__name__)

router = APIRouter()

# 允许订阅的合法业务频道白名单
ALLOWED_CHANNELS: Set[str] = {
    "market_index",     # 大盘核心指数分时
    "leader_echelon",   # 连板梯队/龙头
    "sentiment_limit",  # 情绪与涨跌停
    "market_monitor",   # 市场异动与监控
}

# 单客户端最大允许订阅频道数，防止 DoS 与内存膨胀
MAX_SUBSCRIBE_PER_CLIENT = 20


async def _reject_websocket(websocket: WebSocket, reason: str) -> None:
    """先完成握手再以 1008 关闭。未 accept 就 close 时，浏览器只能看到 1006，前端会当成断线一直重连。拒绝的连接不进入在线表。"""
    try:
        await websocket.accept()
    except Exception:
        return
    try:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason=reason)
    except Exception:
        logger.debug("WebSocket 拒绝时连接已断开: %s", reason)


@router.websocket("/ws/market")
async def market_websocket_endpoint(
        websocket: WebSocket,
        client_id: Optional[str] = Query(None, description="客户端唯一标识（未传则自动生成）"),
        token: Optional[str] = Query(None, description="用户鉴权 Token（必填）")
):
    """
    行情推送全双工长连接通道
    接入地址: ws://<host>:<port>/api/v1/ws/market?client_id=xxx&token=xxx
    """
    payload = decode_access_token(token) if token else None
    username = payload.get("sub") if payload else None
    if not username:
        await _reject_websocket(websocket, "未提供有效的身份认证令牌")
        return

    user = await auth_service.get_current_user(username)
    if not user:
        await _reject_websocket(websocket, "用户不存在或已被删除")
        return

    token_session_id = payload.get("session_id")
    db_session_id = user.get("session_id")
    if db_session_id and token_session_id != db_session_id:
        await _reject_websocket(websocket, "您的账号已在其他设备登录")
        return

    assigned_client_id = client_id or f"user_{user.get('id', uuid.uuid4().hex[:8])}"

    try:
        # 1. 握手并在账本登记（移入 try...finally 确保任何早期异常都能执行清理）
        await ws_manager.connect(websocket, assigned_client_id)

        # 2. 发送欢迎报文
        await ws_manager.send_personal_message(websocket, {
            "type": "system",
            "event": "connected",
            "client_id": assigned_client_id,
            "message": "WebSocket 连接已建立，欢迎订阅行情频道",
            "allowed_channels": sorted(list(ALLOWED_CHANNELS))
        })

        # 3. 循环监听信令
        while True:
            raw_text = await websocket.receive_text()

            try:
                data = json.loads(raw_text)
            except json.JSONDecodeError:
                await ws_manager.send_personal_message(websocket, {
                    "type": "error",
                    "message": "无法解析的数据格式，必须是合法 JSON"
                })
                continue

            action = str(data.get("action", "")).lower()

            # ── 信令 A：心跳保活 ──
            if action == "ping":
                await ws_manager.send_personal_message(websocket, {
                    "type": "heartbeat",
                    "action": "pong",
                    "time": data.get("time")
                })

            # ── 信令 B：订阅频道 (带白名单与限额校验) ──
            elif action == "subscribe":
                raw_channels = data.get("channels") or ([data.get("channel")] if data.get("channel") else [])
                valid_channels = []
                invalid_channels = []

                for ch in raw_channels:
                    ch_str = str(ch).strip()
                    if ch_str in ALLOWED_CHANNELS:
                        valid_channels.append(ch_str)
                    else:
                        invalid_channels.append(ch_str)

                if invalid_channels:
                    await ws_manager.send_personal_message(websocket, {
                        "type": "warning",
                        "message": f"存在不允许订阅的频道: {invalid_channels}，系统开放频道: {sorted(list(ALLOWED_CHANNELS))}"
                    })

                # 检查单客户端纯增量频道订阅限额（已订阅的频道重新订阅时不重复计入配额）
                current_subs = [ch for ch, subs in ws_manager.channel_subscriptions.items() if websocket in subs]
                new_channels = [ch for ch in valid_channels if ch not in current_subs]

                if len(current_subs) + len(new_channels) > MAX_SUBSCRIBE_PER_CLIENT:
                    await ws_manager.send_personal_message(websocket, {
                        "type": "error",
                        "message": f"订阅频道总数超过单客户端上限 ({MAX_SUBSCRIBE_PER_CLIENT})"
                    })
                else:
                    for ch in valid_channels:
                        await ws_manager.subscribe(websocket, ch)

                    if valid_channels:
                        await ws_manager.send_personal_message(websocket, {
                            "type": "ack",
                            "action": "subscribed",
                            "channels": valid_channels
                        })

            # ── 信令 C：退订频道 ──
            elif action == "unsubscribe":
                raw_channels = data.get("channels") or ([data.get("channel")] if data.get("channel") else [])
                unsub_channels = []
                for ch in raw_channels:
                    ch_str = str(ch).strip()
                    if ch_str:
                        await ws_manager.unsubscribe(websocket, ch_str)
                        unsub_channels.append(ch_str)

                await ws_manager.send_personal_message(websocket, {
                    "type": "ack",
                    "action": "unsubscribed",
                    "channels": unsub_channels
                })

            # ── 其他未知信令 ──
            else:
                await ws_manager.send_personal_message(websocket, {
                    "type": "warning",
                    "message": f"未知的操作指令: {action}"
                })

    except WebSocketDisconnect:
        logger.info(f"[WebSocket] 前端客户端主动断开连接: client_id={assigned_client_id}")
    except Exception as e:
        logger.warning(f"[WebSocket] 连接发生异常: client_id={assigned_client_id}, error={e}")
    finally:
        # 4. 离场清理：无论是正常关网页还是突发异常，总机划掉此人
        await ws_manager.disconnect(websocket)


@router.get("/ws/status")
async def get_websocket_status(admin_user: dict = Depends(get_current_admin_user)):
    """查看当前 WebSocket 在线总人数与各频道订阅情况（监控排查用）"""
    return {
        "success": True,
        "data": ws_manager.get_status()
    }
