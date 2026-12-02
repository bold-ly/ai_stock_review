import { ref, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'

const HOME_TAB_PATH = '/dashboard'

const tabs = ref([])
const activeTab = ref(HOME_TAB_PATH)

const STORAGE_KEY = 'stock_tabs_state'

function normalizePath(path) {
  if (!path || path === '/') return HOME_TAB_PATH
  return path
}

function findTab(path) {
  const normalized = normalizePath(path)
  return tabs.value.find(t => normalizePath(t.path) === normalized)
}

function dedupeAndNormalizeTabs() {
  const seen = new Set()
  const normalized = []

  for (const tab of tabs.value) {
    const path = normalizePath(tab.path)
    if (seen.has(path)) continue
    seen.add(path)
    normalized.push({
      ...tab,
      path,
      label: path === HOME_TAB_PATH ? '首页' : tab.label,
      closable: path !== HOME_TAB_PATH,
    })
  }

  const homeIdx = normalized.findIndex(t => t.path === HOME_TAB_PATH)
  if (homeIdx > 0) {
    const [home] = normalized.splice(homeIdx, 1)
    normalized.unshift(home)
  }
  if (homeIdx === -1) {
    normalized.unshift({ path: HOME_TAB_PATH, label: '首页', closable: false })
  }

  tabs.value = normalized
  activeTab.value = normalizePath(activeTab.value)
}

// Restore from sessionStorage
function loadTabs() {
  try {
    const stored = sessionStorage.getItem(STORAGE_KEY)
    if (stored) {
      const parsed = JSON.parse(stored)
      tabs.value = parsed.tabs || []
      activeTab.value = parsed.activeTab || HOME_TAB_PATH
    }
  } catch {
    // ignore
  }
  dedupeAndNormalizeTabs()
}

function saveTabs() {
  sessionStorage.setItem(STORAGE_KEY, JSON.stringify({
    tabs: tabs.value,
    activeTab: activeTab.value,
  }))
}

// Route label lookup
const routeLabels = {}

function registerRouteLabel(path, label) {
  routeLabels[normalizePath(path)] = label
}

function addTab(route) {
  const path = normalizePath(route.path)
  const label = (route.meta && route.meta.title) || routeLabels[path] || path
  const existing = findTab(path)
  if (!existing) {
    tabs.value.push({ path, label, closable: path !== HOME_TAB_PATH })
  } else if (label && existing.label !== label) {
    existing.label = label
  }
  activeTab.value = path
  saveTabs()
}

function removeTab(path) {
  const normalized = normalizePath(path)
  const idx = tabs.value.findIndex(t => normalizePath(t.path) === normalized)
  if (idx === -1) return
  const tab = tabs.value[idx]
  if (!tab.closable) return

  tabs.value.splice(idx, 1)

  if (activeTab.value === normalized) {
    if (tabs.value.length === 0) {
      activeTab.value = HOME_TAB_PATH
      tabs.value.push({ path: HOME_TAB_PATH, label: '首页', closable: false })
    } else {
      const newIdx = Math.min(idx, tabs.value.length - 1)
      activeTab.value = tabs.value[newIdx].path
    }
  }
  saveTabs()
}

function setActiveTab(path) {
  activeTab.value = normalizePath(path)
  saveTabs()
}

function closeOtherTabs(path) {
  const normalized = normalizePath(path)
  tabs.value = tabs.value.filter(t => !t.closable || normalizePath(t.path) === normalized)
  activeTab.value = normalized
  saveTabs()
}

function closeAllTabs() {
  tabs.value = tabs.value.filter(t => !t.closable)
  activeTab.value = HOME_TAB_PATH
  dedupeAndNormalizeTabs()
  saveTabs()
}

/** 退出登录或切换账号时重置标签页状态 */
export function resetTabsState() {
  tabs.value = [{ path: HOME_TAB_PATH, label: '首页', closable: false }]
  activeTab.value = HOME_TAB_PATH
  try {
    sessionStorage.removeItem(STORAGE_KEY)
  } catch {
    // ignore
  }
}

/** 拖拽重排（首页固定在第一位） */
function reorderTabs(fromIndex, toIndex) {
  if (fromIndex === toIndex) return
  if (fromIndex < 0 || toIndex < 0) return
  if (fromIndex >= tabs.value.length || toIndex >= tabs.value.length) return
  if (fromIndex === 0 || toIndex === 0) return

  const list = [...tabs.value]
  const [moved] = list.splice(fromIndex, 1)
  const insertAt = fromIndex < toIndex ? toIndex - 1 : toIndex
  list.splice(insertAt, 0, moved)
  tabs.value = list
  saveTabs()
}

// Initialize
loadTabs()

export function useTabs() {
  const router = useRouter()
  const route = useRoute()

  // 启动时将 sessionStorage 恢复的旧标签名称与最新路由 meta.title 同步
  const routeTitleMap = new Map(
    router.getRoutes()
      .filter(r => r.path && r.meta?.title)
      .map(r => [normalizePath(r.path), r.meta.title])
  )
  let synced = false
  for (const tab of tabs.value) {
    const latestTitle = routeTitleMap.get(normalizePath(tab.path))
    if (latestTitle && tab.label !== latestTitle) {
      tab.label = latestTitle
      synced = true
    }
  }
  if (synced) saveTabs()

  watch(() => route.path, (path) => {
    const normalized = normalizePath(path)
    const label = route.meta && route.meta.title
    if (activeTab.value !== normalized) {
      activeTab.value = normalized
      const existing = findTab(normalized)
      if (!existing) {
        tabs.value.push({ path: normalized, label: label || normalized, closable: normalized !== HOME_TAB_PATH })
      } else if (label && existing.label !== label) {
        existing.label = label
      }
      saveTabs()
    } else {
      const existing = findTab(normalized)
      if (existing && label && existing.label !== label) {
        existing.label = label
        saveTabs()
      }
    }
  }, { immediate: true })

  watch(activeTab, (path) => {
    const normalized = normalizePath(path)
    if (route.path !== normalized && normalizePath(route.path) !== normalized) {
      router.push(normalized)
    }
  })

  return {
    tabs,
    activeTab,
    addTab,
    removeTab,
    setActiveTab,
    closeOtherTabs,
    closeAllTabs,
    reorderTabs,
    findTab,
    registerRouteLabel,
    HOME_TAB_PATH,
  }
}
