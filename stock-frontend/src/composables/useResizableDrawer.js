import { ref, computed, onMounted, onBeforeUnmount } from 'vue'

/**
 * 计算当前视口下的允许宽度上限，并夹逼目标宽度到固定区间 [minWidth, effectiveMax]。
 */
export function clampDrawerWidth(
  value,
  {
    minWidth = 420,
    maxWidth = 1100,
    maxViewportRatio = 0.92,
    viewportWidth = typeof window !== 'undefined' ? window.innerWidth : 1440,
  } = {}
) {
  const numeric = Number(value)
  const vpMax = Math.floor(viewportWidth * maxViewportRatio)
  const effectiveMax = Math.max(minWidth, Math.min(maxWidth, vpMax))
  if (!Number.isFinite(numeric)) {
    return Math.min(effectiveMax, Math.max(minWidth, numeric || 0))
  }
  return Math.round(Math.min(effectiveMax, Math.max(minWidth, numeric)))
}

/**
 * 通用可拖拽调整宽度的侧边抽屉 composable。
 * 默认支持右侧抽屉（side='right'，向左拖变宽、向右拖变窄）、双击复位、键盘微调与 localStorage 宽度记忆。
 */
export function useResizableDrawer({
  storageKey = '',
  defaultWidth = 560,
  minWidth = 420,
  maxWidth = 1100,
  maxViewportRatio = 0.92,
  side = 'right',
  keyboardStep = 24,
} = {}) {
  const getViewportWidth = () => (typeof window !== 'undefined' ? window.innerWidth : 1440)
  const getEffectiveMax = () => Math.max(minWidth, Math.min(maxWidth, Math.floor(getViewportWidth() * maxViewportRatio)))

  const clamp = (val) =>
    clampDrawerWidth(val, {
      minWidth,
      maxWidth,
      maxViewportRatio,
      viewportWidth: getViewportWidth(),
    })

  const readStoredWidth = () => {
    if (!storageKey || typeof window === 'undefined') return null
    try {
      const raw = window.localStorage.getItem(storageKey)
      if (!raw) return null
      const parsed = Number(raw)
      return Number.isFinite(parsed) && parsed > 0 ? parsed : null
    } catch {
      return null
    }
  }

  const persistWidth = (val) => {
    if (!storageKey || typeof window === 'undefined') return
    try {
      window.localStorage.setItem(storageKey, String(Math.round(val)))
    } catch {
      // 忽略无痕模式或存储受限环境
    }
  }

  const initial = readStoredWidth()
  const drawerWidth = ref(clamp(initial ?? defaultWidth))
  const isResizing = ref(false)
  const drawerSize = computed(() => `${drawerWidth.value}px`)

  let dragStartX = 0
  let dragStartWidth = drawerWidth.value
  let prevBodyCursor = ''
  let prevBodyUserSelect = ''

  const applyWidth = (next, save = false) => {
    const clamped = clamp(next)
    drawerWidth.value = clamped
    if (save) persistWidth(clamped)
  }

  const handlePointerMove = (event) => {
    if (!isResizing.value) return
    const deltaX = event.clientX - dragStartX
    // 右侧抽屉向左拖（deltaX < 0）宽度增加；左侧抽屉相反
    const nextWidth = side === 'right' ? dragStartWidth - deltaX : dragStartWidth + deltaX
    applyWidth(nextWidth, false)
  }

  const stopResize = () => {
    if (!isResizing.value) return
    isResizing.value = false
    if (typeof window !== 'undefined') {
      window.removeEventListener('pointermove', handlePointerMove)
      window.removeEventListener('pointerup', stopResize)
      window.removeEventListener('pointercancel', stopResize)
    }
    if (typeof document !== 'undefined') {
      document.body.style.cursor = prevBodyCursor
      document.body.style.userSelect = prevBodyUserSelect
    }
    persistWidth(drawerWidth.value)
  }

  const startResize = (event) => {
    if (event.button !== undefined && event.button !== 0) return
    event.preventDefault()
    dragStartX = event.clientX
    dragStartWidth = drawerWidth.value
    isResizing.value = true
    if (typeof document !== 'undefined') {
      prevBodyCursor = document.body.style.cursor
      prevBodyUserSelect = document.body.style.userSelect
      document.body.style.cursor = 'col-resize'
      document.body.style.userSelect = 'none'
    }
    if (typeof window !== 'undefined') {
      window.addEventListener('pointermove', handlePointerMove)
      window.addEventListener('pointerup', stopResize)
      window.addEventListener('pointercancel', stopResize)
    }
  }

  const resetWidth = () => {
    applyWidth(defaultWidth, true)
  }

  const handleResizeKeydown = (event) => {
    const key = event.key
    if (key === 'ArrowLeft' || key === 'ArrowRight') {
      event.preventDefault()
      const grow = side === 'right' ? key === 'ArrowLeft' : key === 'ArrowRight'
      applyWidth(drawerWidth.value + (grow ? keyboardStep : -keyboardStep), true)
    } else if (key === 'Home') {
      event.preventDefault()
      applyWidth(minWidth, true)
    } else if (key === 'End') {
      event.preventDefault()
      applyWidth(getEffectiveMax(), true)
    } else if (key === 'Enter' || key === ' ') {
      event.preventDefault()
      resetWidth()
    }
  }

  const handleWindowResize = () => {
    applyWidth(drawerWidth.value, false)
  }

  onMounted(() => {
    if (typeof window !== 'undefined') {
      window.addEventListener('resize', handleWindowResize)
      handleWindowResize()
    }
  })

  onBeforeUnmount(() => {
    stopResize()
    if (typeof window !== 'undefined') {
      window.removeEventListener('resize', handleWindowResize)
    }
  })

  return {
    drawerWidth,
    drawerSize,
    isResizing,
    minWidth,
    maxWidth,
    getEffectiveMax,
    startResize,
    resetWidth,
    handleResizeKeydown,
  }
}
