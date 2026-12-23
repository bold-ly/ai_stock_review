/**
 * 首页卡片刷新状态机（纯 JS，可直接在 Node 单元测试）。
 *
 * 设计目标：
 * 1. 手动点击刷新（manual）至少维持 minDuration（默认 550ms）的明显加载状态，
 *    避免因 DB 缓存 20-80ms 返回导致加载遮罩一闪而过、用户误以为点击无效。
 * 2. 静默轮询（silent）不触发手动遮罩与按钮旋转高亮，仅在成功时静默更新时间戳。
 * 3. 通过递增 token 隔离并发/重叠请求，防止旧请求或静默请求提前关闭或卡死加载态。
 */

export function formatRefreshClock(dateInput = new Date()) {
  const d = dateInput instanceof Date ? dateInput : new Date(dateInput)
  if (Number.isNaN(d.getTime())) return ''
  const hh = String(d.getHours()).padStart(2, '0')
  const mm = String(d.getMinutes()).padStart(2, '0')
  const ss = String(d.getSeconds()).padStart(2, '0')
  return `${hh}:${mm}:${ss}`
}

export function createCardRefreshController({
  minDuration = 550,
  doneDuration = 2200,
  errorDuration = 3500,
  now = () => Date.now(),
  setTimer = (fn, ms) => setTimeout(fn, ms),
  clearTimer = (id) => clearTimeout(id),
  onChange = () => {},
} = {}) {
  const state = {
    manualLoading: false,
    status: 'idle', // 'idle' | 'refreshing' | 'done' | 'error'
    updatedAt: '',
    hasLoadedOnce: false,
  }

  let activeManualToken = 0
  let feedbackTimerId = null
  let minDurationTimerId = null
  let disposed = false

  function emit() {
    if (!disposed) {
      onChange({ ...state })
    }
  }

  function clearFeedbackTimer() {
    if (feedbackTimerId !== null) {
      clearTimer(feedbackTimerId)
      feedbackTimerId = null
    }
  }

  function clearMinDurationTimer() {
    if (minDurationTimerId !== null) {
      clearTimer(minDurationTimerId)
      minDurationTimerId = null
    }
  }

  function scheduleStatusReset(tokenSnapshot, duration) {
    clearFeedbackTimer()
    feedbackTimerId = setTimer(() => {
      feedbackTimerId = null
      if (disposed || activeManualToken !== tokenSnapshot || state.manualLoading) return
      state.status = 'idle'
      emit()
    }, duration)
  }

  function setUpdatedAt(label) {
    if (label) {
      state.updatedAt = String(label)
      emit()
    }
  }

  function markSilentUpdated(customLabel = '') {
    if (disposed) return
    state.hasLoadedOnce = true
    state.updatedAt = customLabel || formatRefreshClock(new Date(now()))
    emit()
  }

  async function runManual(taskFn, { resolveTimeLabel } = {}) {
    if (disposed || state.manualLoading) {
      return { ok: false, skipped: true }
    }

    clearFeedbackTimer()
    clearMinDurationTimer()

    const myToken = ++activeManualToken
    const startedAt = now()
    state.manualLoading = true
    state.status = 'refreshing'
    emit()

    let ok = true
    let result = null
    let error = null

    try {
      result = await taskFn()
      if (result === false) {
        ok = false
      }
    } catch (err) {
      ok = false
      error = err
    }

    const elapsed = Math.max(0, now() - startedAt)
    const remaining = Math.max(0, minDuration - elapsed)

    if (remaining > 0 && !disposed && activeManualToken === myToken) {
      await new Promise((resolve) => {
        minDurationTimerId = setTimer(() => {
          minDurationTimerId = null
          resolve()
        }, remaining)
      })
    }

    if (disposed || activeManualToken !== myToken) {
      return { ok, result, error, aborted: true }
    }

    state.manualLoading = false
    if (ok) {
      state.hasLoadedOnce = true
      const resolved = typeof resolveTimeLabel === 'function' ? resolveTimeLabel(result) : ''
      state.updatedAt = resolved || formatRefreshClock(new Date(now()))
      state.status = 'done'
      emit()
      scheduleStatusReset(myToken, doneDuration)
    } else {
      state.status = 'error'
      emit()
      scheduleStatusReset(myToken, errorDuration)
    }

    return { ok, result, error }
  }

  async function runSilent(taskFn, { resolveTimeLabel } = {}) {
    if (disposed) return { ok: false, aborted: true }
    try {
      const result = await taskFn()
      if (disposed) return { ok: false, aborted: true }
      if (result !== false) {
        state.hasLoadedOnce = true
        const resolved = typeof resolveTimeLabel === 'function' ? resolveTimeLabel(result) : ''
        state.updatedAt = resolved || formatRefreshClock(new Date(now()))
        emit()
        return { ok: true, result }
      }
      return { ok: false, result }
    } catch (error) {
      return { ok: false, error }
    }
  }

  function dispose() {
    disposed = true
    activeManualToken += 1
    clearFeedbackTimer()
    clearMinDurationTimer()
  }

  return {
    getState: () => ({ ...state }),
    setUpdatedAt,
    markSilentUpdated,
    runManual,
    runSilent,
    dispose,
  }
}
