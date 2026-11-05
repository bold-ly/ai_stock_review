/**
 * Vue 3 组件级 WebSocket 频道订阅 Hook (Composable)
 * 职责：
 * 1. 声明式订阅指定频道，接收实时广播回调；
 * 2. 适配 keep-alive 页面生命周期：
 *    - onMounted / onActivated 自动订阅（带防抖去重，避免首次挂载双重信令）；
 *    - onDeactivated / onUnmounted 自动退订，释放带宽；
 * 3. 暴露 isConnected 状态，供组件执行双轨降级判断。
 */
import { onMounted, onUnmounted, onActivated, onDeactivated, ref, computed } from 'vue'
import { useWebSocketStore } from '@/stores/websocket'

export function useWebSocketChannel(channel, onMessage) {
  const wsStore = useWebSocketStore()
  const lastReceivedTime = ref(0)
  let isSubscribed = false

  // 内部消息处理代理
  const handleMessage = (payload, event) => {
    lastReceivedTime.value = Date.now()
    if (typeof onMessage === 'function') {
      onMessage(payload, event)
    }
  }

  const doSubscribe = () => {
    if (isSubscribed) return
    isSubscribed = true
    wsStore.subscribe(channel, handleMessage)
  }

  const doUnsubscribe = () => {
    if (!isSubscribed) return
    isSubscribed = false
    wsStore.unsubscribe(channel, handleMessage)
  }

  onMounted(doSubscribe)
  onActivated(doSubscribe)
  onDeactivated(doUnsubscribe)
  onUnmounted(doUnsubscribe)

  return {
    isConnected: wsStore.isConnected,
    isConnecting: wsStore.isConnecting,
    lastReceivedTime: computed(() => lastReceivedTime.value)
  }
}
