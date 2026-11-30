/**
 * 全局单例 WebSocket 通信 Store (Pinia)
 * 职责：
 * 1. 负责整站唯一的 WebSocket 长连接生命周期（建立连接、异常捕获、优雅关闭）；
 * 2. 指数退避重连算法（带 Jitter 抖动，防止雷鸣风暴）；
 * 3. 15s 双向 Ping/Pong 心跳保活与僵尸连接熔断探测；
 * 4. 集中式频道分发中心（Pub/Sub 模式）：页面按需订阅，收到消息精准派发；
 * 5. 跨标签页感知：切到后台自动暂停非关键信令，切回前台自动检活。
 */
import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useWebSocketStore = defineStore('websocket', () => {
  // ── 连接状态 ──
  const isConnected = ref(false)
  const isConnecting = ref(false)
  const lastError = ref(null)
  const reconnectAttempts = ref(0)
  const clientId = ref('')

  // 内部 WebSocket 实例与定时器句柄
  let socket = null
  let pingTimer = null
  let pongTimeoutTimer = null
  let reconnectTimer = null
  let stoppedForAuth = false
  const MAX_RECONNECT_ATTEMPTS = 8

  // 频道订阅回调表: { channelName: Set<callback> }
  const channelSubscribers = new Map()

  // ── 工具方法：计算 WebSocket 地址 ──
  function resolveWsUrl(token) {
    const loc = window.location
    const protocol = loc.protocol === 'https:' ? 'wss:' : 'ws:'
    // 优先读取显式环境变量；次选通过前端同源反向代理；备选直连后端 8007 端口
    const host = import.meta.env.VITE_WS_HOST || loc.host || (loc.hostname + ':8007')
    const cid = clientId.value || 'vue_' + Math.random().toString(36).substring(2, 10)
    clientId.value = cid
    return `${protocol}//${host}/api/v1/ws/market?client_id=${cid}&token=${encodeURIComponent(token)}`
  }

  // ── 建立连接 ──
  function connect() {
    stoppedForAuth = false
    const token = localStorage.getItem('auth_token')
    if (!token) {
      console.info('[WS] 未检测到登录令牌，跳过 WebSocket 建连')
      return
    }

    if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) {
      return
    }

    if (reconnectTimer) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }

    // 彻底脱钩并关闭旧 socket 实例，杜绝幽灵 onclose 回调误杀新连接
    if (socket) {
      socket.onopen = null
      socket.onmessage = null
      socket.onerror = null
      socket.onclose = null
      try {
        if (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING) {
          socket.close()
        }
      } catch (e) {}
      socket = null
    }

    isConnecting.value = true
    const wsUrl = resolveWsUrl(token)
    let currentSocket = null

    try {
      currentSocket = new WebSocket(wsUrl)
      socket = currentSocket
    } catch (err) {
      console.warn('[WS] 无法创建 WebSocket 实例:', err)
      scheduleReconnect()
      return
    }

    currentSocket.onopen = () => {
      if (socket !== currentSocket) return
      isConnected.value = true
      isConnecting.value = false
      lastError.value = null
      reconnectAttempts.value = 0
      console.log('[WS] 长连接已建立，客户端ID:', clientId.value)

      // 启动 15 秒心跳保活
      startHeartbeat()

      // 自动恢复之前已注册的频道订阅（断网重连后无缝复原）
      resubscribeAllChannels()
    }

    currentSocket.onmessage = (event) => {
      if (socket !== currentSocket) return
      handleIncomingMessage(event.data)
    }

    currentSocket.onerror = (err) => {
      if (socket !== currentSocket) return
      console.warn('[WS] 连接发生异常:', err)
      lastError.value = err
    }

    currentSocket.onclose = (event) => {
      if (socket !== currentSocket) return
      isConnected.value = false
      isConnecting.value = false
      stopHeartbeat()
      socket = null
      if (event.code === 1008) {
        stoppedForAuth = true
        lastError.value = event.reason || 'Unauthorized'
        console.warn(`[WS] 鉴权失败或登录态已失效 (code: 1008)，停止重连`)
        return
      }
      console.warn(`[WS] 连接已断开 (code: ${event.code})，准备重连...`)
      scheduleReconnect()
    }
  }

  // ── 主动断开连接与销毁 ──
  function disconnect() {
    if (reconnectTimer) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
    stopHeartbeat()
    if (socket) {
      socket.onclose = null // 移除自动重连触发器
      socket.close()
      socket = null
    }
    isConnected.value = false
    isConnecting.value = false
    reconnectAttempts.value = 0
    stoppedForAuth = false
    console.log('[WS] 长连接已主动关闭')
  }

  // ── 消息派发 ──
  function handleIncomingMessage(rawText) {
    try {
      const msg = JSON.parse(rawText)

      // A. 心跳 Pong 响应
      if (msg.type === 'heartbeat' && msg.action === 'pong') {
        if (pongTimeoutTimer) {
          clearTimeout(pongTimeoutTimer)
          pongTimeoutTimer = null
        }
        return
      }

      // B. 握手欢迎报文
      if (msg.type === 'system' && msg.event === 'connected') {
        if (msg.client_id) clientId.value = msg.client_id
        return
      }

      // C. 业务频道数据推送
      if (msg.type === 'data' && msg.channel) {
        const callbacks = channelSubscribers.get(msg.channel)
        if (callbacks && callbacks.size > 0) {
          callbacks.forEach((cb) => {
            try {
              cb(msg.payload, msg.event)
            } catch (err) {
              console.error(`[WS] 频道 [${msg.channel}] 回调执行报错:`, err)
            }
          })
        }
      }
    } catch (e) {
      console.warn('[WS] 解析消息失败:', e, rawText)
    }
  }

  // ── 心跳保活（15s ping / 15s pong 超时熔断） ──
  function startHeartbeat() {
    stopHeartbeat()
    pingTimer = setInterval(() => {
      if (socket && socket.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ action: 'ping', time: Date.now() }))

        if (!pongTimeoutTimer) {
          pongTimeoutTimer = setTimeout(() => {
            console.warn('[WS] 心跳超时未收到 pong，主动断开并触发重连')
            if (socket) socket.close()
          }, 15000)
        }
      }
    }, 15000)
  }

  function stopHeartbeat() {
    if (pingTimer) {
      clearInterval(pingTimer)
      pingTimer = null
    }
    if (pongTimeoutTimer) {
      clearTimeout(pongTimeoutTimer)
      pongTimeoutTimer = null
    }
  }

  // ── 指数退避重连算法 ──
  function scheduleReconnect() {
    if (reconnectTimer || stoppedForAuth) return
    if (reconnectAttempts.value >= MAX_RECONNECT_ATTEMPTS) {
      console.warn(`[WS] 重连已达 ${MAX_RECONNECT_ATTEMPTS} 次上限，停止重连`)
      return
    }

    reconnectAttempts.value += 1
    const baseDelay = Math.min(30000, 1000 * Math.pow(2, Math.min(reconnectAttempts.value, 5)))
    const jitter = Math.random() * 800
    const delay = Math.round(baseDelay + jitter)

    console.log(`[WS] 将在 ${(delay / 1000).toFixed(1)} 秒后进行第 ${reconnectAttempts.value} 次重连`)
    reconnectTimer = setTimeout(() => {
      reconnectTimer = null
      if (stoppedForAuth) return
      connect()
    }, delay)
  }

  // ── 频道订阅接口 (Pub/Sub) ──
  function subscribe(channel, callback) {
    if (!channel || typeof callback !== 'function') return

    const isNewChannel = !channelSubscribers.has(channel) || channelSubscribers.get(channel).size === 0
    if (!channelSubscribers.has(channel)) {
      channelSubscribers.set(channel, new Set())
    }
    channelSubscribers.get(channel).add(callback)

    connect()

    // 仅在该频道本地订阅者从 0 变 1 时，才向服务端发送网络指令，杜绝同频道多组件冗余信令
    if (isNewChannel && socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ action: 'subscribe', channels: [channel] }))
    }
  }

  function unsubscribe(channel, callback) {
    if (!channelSubscribers.has(channel)) return

    const callbacks = channelSubscribers.get(channel)
    callbacks.delete(callback)

    if (callbacks.size === 0) {
      channelSubscribers.delete(channel)
      if (socket && socket.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ action: 'unsubscribe', channels: [channel] }))
      }
    }
  }

  function resubscribeAllChannels() {
    const activeChannels = Array.from(channelSubscribers.keys())
    if (activeChannels.length > 0 && socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ action: 'subscribe', channels: activeChannels }))
    }
  }

  // ── 页面可见性感知 ──
  if (typeof document !== 'undefined') {
    document.addEventListener('visibilitychange', () => {
      if (stoppedForAuth) return
      if (!document.hidden && !isConnected.value && !isConnecting.value) {
        reconnectAttempts.value = 0
        connect()
      }
    })
  }

  return {
    isConnected: computed(() => isConnected.value),
    isConnecting: computed(() => isConnecting.value),
    reconnectAttempts: computed(() => reconnectAttempts.value),
    connect,
    disconnect,
    subscribe,
    unsubscribe
  }
})
