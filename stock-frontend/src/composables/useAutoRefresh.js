/**
 * 通用页面级自动刷新 Hook (Vue 3 Composable)
 * 职责：
 * 1. 负责页面挂载/卸载时与全局 RefreshStore 的自动绑定与解绑（零内存泄漏）；
 * 2. 提供局部多层级数据的 TTL 保鲜期校验工具 (checkTTL / markFresh)；
 * 3. 暴露手动刷新触发器与刷新状态。
 */
import { onMounted, onUnmounted, onActivated, onDeactivated, reactive } from 'vue'
import { useRefreshStore } from '@/stores/refresh'
import { isCacheExpired } from '@/utils/tradingTime'

export function useAutoRefresh(pageName, refreshFn, options = {}) {
  const store = useRefreshStore()

  // 记录各独立图表/模块上次成功更新的时间戳 (Map: key -> timestamp)
  const cacheTimestamps = reactive({})

  /**
   * 判定指定模块的数据是否已超过保鲜期 (TTL)
   * @param {string} key 模块标识（如 'kline', 'sectors'）
   * @param {number} ttlSeconds 保鲜期（秒）
   * @returns {boolean} true: 需要重新拉取; false: 仍在有效期内，可复用跳过
   */
  function checkTTL(key, ttlSeconds) {
    const lastTime = cacheTimestamps[key] || 0
    return isCacheExpired(lastTime, ttlSeconds)
  }

  /**
   * 标记指定模块的数据刚刚更新完成，重置保鲜期起点
   * @param {string} key 模块标识
   */
  function markFresh(key) {
    cacheTimestamps[key] = Date.now()
  }

  onMounted(() => {
    // 确保全局主心跳已启动
    store.initMasterClock()
    // 注册当前页面到全局调度器
    store.registerPage(pageName, refreshFn, options)
  })

  // 适配 keep-alive 页面激活与失活生命周期
  onActivated(() => {
    store.initMasterClock()
    store.registerPage(pageName, refreshFn, options)
  })

  onDeactivated(() => {
    // 页面进入后台休眠时注销，防止后台幽灵轮询
    store.unregisterPage(pageName)
  })

  onUnmounted(() => {
    // 离开或销毁页面时注销
    store.unregisterPage(pageName)
  })

  return {
    store,
    checkTTL,
    markFresh,
    triggerRefresh: () => store.triggerManualRefresh()
  }
}
