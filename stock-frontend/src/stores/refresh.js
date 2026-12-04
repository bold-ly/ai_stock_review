import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { isAsharesTradingTime, getTradingStatusInfo } from '@/utils/tradingTime'

export const useRefreshStore = defineStore('refresh', () => {
  // ── 核心持久化配置 ──
  const enabled = ref(localStorage.getItem('auto_refresh_enabled') !== 'false')
  const interval = ref(parseInt(localStorage.getItem('auto_refresh_interval') || '15', 10))
  const forceTrading = ref(localStorage.getItem('auto_refresh_force') === 'true')

  // ── 运行时瞬态状态 ──
  const countdown = ref(interval.value)
  const isRefreshing = ref(false)
  const isTabVisible = ref(!document.hidden)
  const isTrading = ref(isAsharesTradingTime())
  const lastRefreshedAt = ref(Date.now())

  // 当前激活页面的刷新回调注册表
  const activeHandler = ref(null)
  const activePageName = ref('')
  const activeIntervalSeconds = ref(null)
  const refreshInterval = computed(() => activeIntervalSeconds.value || interval.value)

  // 主计时器句柄
  let masterTimer = null
  let isClockInitialized = false

  // ── 计算属性 ──
  const statusInfo = computed(() => {
    if (!isTabVisible.value) {
      return {
        isTrading: isTrading.value,
        text: '后台标签页 (已挂起休眠)',
        statusType: 'info'
      }
    }
    if (!enabled.value) {
      return {
        isTrading: isTrading.value,
        text: '自动刷新已暂停',
        statusType: 'info'
      }
    }
    return getTradingStatusInfo(new Date(), forceTrading.value)
  })

  // 倒计时百分比 (0 ~ 100)
  const progressPercent = computed(() => {
    if (interval.value <= 0) return 0
    return Math.min(100, Math.max(0, Math.round((countdown.value / refreshInterval.value) * 100)))
  })

  // 是否具备执行条件
  const canExecute = computed(() => {
    if (window.__PREVIEW_MODE__) return false
    if (!localStorage.getItem('auth_token')) return false
    if (!enabled.value) return false
    if (!isTabVisible.value) return false
    if (isRefreshing.value) return false // 反压互斥锁
    if (!activeHandler.value) return false // 没有页面注册
    return forceTrading.value || isTrading.value
  })

  // ── 动作定义 ──
  function setEnabled(val) {
    enabled.value = !!val
    localStorage.setItem('auto_refresh_enabled', enabled.value ? 'true' : 'false')
    if (enabled.value) {
      countdown.value = refreshInterval.value
    }
  }

  function setIntervalSec(sec) {
    const s = parseInt(sec, 10) || 15
    interval.value = s
    countdown.value = refreshInterval.value
    localStorage.setItem('auto_refresh_interval', s.toString())
  }

  function setForceTrading(val) {
    forceTrading.value = !!val
    localStorage.setItem('auto_refresh_force', forceTrading.value ? 'true' : 'false')
  }

  /**
   * 页面挂载时注册刷新回调
   * @param {string} pageName 页面标识 (如 'Dashboard')
   * @param {Function} handler 刷新函数 (必须返回 Promise，且入参支持 silent)
   */
  function registerPage(pageName, handler, options = {}) {
    activePageName.value = pageName
    activeHandler.value = handler
    const override = parseInt(options.intervalSeconds, 10)
    activeIntervalSeconds.value = override > 0 ? override : null
    // 切换页面时重置倒计时
    countdown.value = refreshInterval.value
  }

  /**
   * 页面注销时移除回调
   * @param {string} pageName
   */
  function unregisterPage(pageName) {
    if (activePageName.value === pageName) {
      activePageName.value = ''
      activeHandler.value = null
      activeIntervalSeconds.value = null
      countdown.value = interval.value
    }
  }

  /**
   * 退出登录时清空当前注册的页面刷新回调并复位计时器
   */
  function resetOnLogout() {
    activePageName.value = ''
    activeHandler.value = null
    activeIntervalSeconds.value = null
    isRefreshing.value = false
    countdown.value = interval.value
  }

  /**
   * 执行单次安全刷新（带反压互斥锁与异常保护）
   * @param {boolean} [silent=true] 是否静默刷新
   */
  async function executeRefresh(silent = true) {
    if (!activeHandler.value || isRefreshing.value) {
      return
    }

    try {
      isRefreshing.value = true
      await activeHandler.value(silent)
      lastRefreshedAt.value = Date.now()
    } catch (err) {
      console.error(`[AutoRefresh] 页面 ${activePageName.value} 自动刷新执行异常:`, err)
    } finally {
      isRefreshing.value = false
    }
  }

  /**
   * 用户手动点击“立即刷新当前页”
   */
  async function triggerManualRefresh() {
    countdown.value = refreshInterval.value
    await executeRefresh(false)
  }

  /**
   * 初始化全局唯一的主心跳时钟（1秒节拍）
   */
  function initMasterClock() {
    if (isClockInitialized) return
    isClockInitialized = true

    // 监听浏览器标签页可见性 (Page Visibility API)
    document.addEventListener('visibilitychange', () => {
      isTabVisible.value = !document.hidden
      if (isTabVisible.value) {
        // 用户切回页面时，若在交易时段且距离上次刷新较久，立即触发一次静默对齐
        if (canExecute.value && Date.now() - lastRefreshedAt.value >= refreshInterval.value * 1000) {
          countdown.value = refreshInterval.value
          executeRefresh(true)
        }
      }
    })

    // 全局每秒心跳
    masterTimer = setInterval(() => {
      // 动态更新时段状态
      isTrading.value = isAsharesTradingTime()

      // 预览模式、未登录或处于禁用、不可见、休市状态时，倒计时冻结不扣减
      if (window.__PREVIEW_MODE__ || !localStorage.getItem('auth_token') || !enabled.value || !isTabVisible.value || (!forceTrading.value && !isTrading.value)) {
        return
      }

      if (!activeHandler.value) {
        return
      }

      // 如果当前仍在执行中（发生反压堆积），等待其完成，不强制扣减到负数
      if (isRefreshing.value) {
        return
      }

      countdown.value -= 1

      if (countdown.value <= 0) {
        countdown.value = refreshInterval.value
        executeRefresh(true)
      }
    }, 1000)
  }

  return {
    enabled,
    interval,
    forceTrading,
    countdown,
    isRefreshing,
    isTabVisible,
    isTrading,
    lastRefreshedAt,
    activePageName,
    refreshInterval,
    statusInfo,
    progressPercent,
    canExecute,
    setEnabled,
    setIntervalSec,
    setForceTrading,
    registerPage,
    unregisterPage,
    resetOnLogout,
    executeRefresh,
    triggerManualRefresh,
    initMasterClock
  }
})
