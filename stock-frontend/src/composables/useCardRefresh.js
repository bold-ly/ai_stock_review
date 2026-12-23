import { computed, onUnmounted, reactive } from 'vue'
import { createCardRefreshController } from '@/utils/cardRefreshState'

/**
 * 首页卡片刷新状态 Composable：
 * - 统一管理手动刷新的按钮旋转、最短 550ms 可感知加载时长与「已更新 / 失败」结果反馈。
 * - 自动轮询（silent = true）及首次建卡加载保持静默，不触发手动完成高亮。
 */
export function useCardRefresh(options = {}) {
  const {
    externalLoading = null,
    initialTime = '',
    minDuration = 550,
    doneDuration = 2200,
    errorDuration = 3500,
    resolveTimeLabel = null,
  } = options

  const refreshState = reactive({
    manualLoading: false,
    status: 'idle',
    updatedAt: initialTime || '',
    hasLoadedOnce: Boolean(initialTime),
  })

  const controller = createCardRefreshController({
    minDuration,
    doneDuration,
    errorDuration,
    onChange: (next) => {
      refreshState.manualLoading = next.manualLoading
      refreshState.status = next.status
      refreshState.updatedAt = next.updatedAt
      refreshState.hasLoadedOnce = next.hasLoadedOnce
    },
  })

  if (initialTime) {
    controller.setUpdatedAt(initialTime)
  }

  const buttonLoading = computed(() => refreshState.manualLoading)
  const overlayLoading = computed(
    () => refreshState.manualLoading || Boolean(externalLoading?.value)
  )
  const refreshStatus = computed(() => refreshState.status)
  const lastUpdatedAt = computed(() => refreshState.updatedAt)

  const triggerManualRefresh = async (taskFn, perCallOptions = {}) => {
    return controller.runManual(taskFn, {
      resolveTimeLabel: perCallOptions.resolveTimeLabel || resolveTimeLabel,
    })
  }

  const runExposedRefresh = async (silent, taskFn, perCallOptions = {}) => {
    const labelResolver = perCallOptions.resolveTimeLabel || resolveTimeLabel
    if (!silent && refreshState.hasLoadedOnce) {
      return controller.runManual(() => taskFn(false), {
        resolveTimeLabel: labelResolver,
      })
    }
    return controller.runSilent(() => taskFn(Boolean(silent)), {
      resolveTimeLabel: labelResolver,
    })
  }

  const markSilentUpdated = (customLabel = '') => {
    controller.markSilentUpdated(customLabel)
  }

  const setUpdatedAt = (label) => {
    controller.setUpdatedAt(label)
  }

  onUnmounted(() => {
    controller.dispose()
  })

  return {
    buttonLoading,
    overlayLoading,
    refreshStatus,
    lastUpdatedAt,
    refreshState,
    triggerManualRefresh,
    runExposedRefresh,
    markSilentUpdated,
    setUpdatedAt,
  }
}
