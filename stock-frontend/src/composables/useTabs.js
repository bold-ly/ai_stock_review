import { ref, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'

const tabs = ref([])
const activeTab = ref('/')

const STORAGE_KEY = 'stock_tabs_state'

// Restore from sessionStorage
function loadTabs() {
  try {
    const stored = sessionStorage.getItem(STORAGE_KEY)
    if (stored) {
      const parsed = JSON.parse(stored)
      tabs.value = parsed.tabs || []
      activeTab.value = parsed.activeTab || '/'
    }
  } catch {
    // ignore
  }
  // Ensure home tab always exists
  if (!tabs.value.find(t => t.path === '/')) {
    tabs.value.unshift({ path: '/', label: '首页', closable: false })
  }
  if (!activeTab.value) activeTab.value = '/'
}

function saveTabs() {
  sessionStorage.setItem(STORAGE_KEY, JSON.stringify({
    tabs: tabs.value,
    activeTab: activeTab.value,
  }))
}

function findTab(path) {
  return tabs.value.find(t => t.path === path)
}

// Route label lookup
const routeLabels = {}

function registerRouteLabel(path, label) {
  routeLabels[path] = label
}

function addTab(route) {
  const { path, meta } = route
  const label = (meta && meta.title) || routeLabels[path] || path
  const existing = findTab(path)
  if (!existing) {
    tabs.value.push({ path, label, closable: path !== '/' })
  } else if (label && existing.label !== label) {
    existing.label = label
  }
  activeTab.value = path
  saveTabs()
}

function removeTab(path) {
  const idx = tabs.value.findIndex(t => t.path === path)
  if (idx === -1) return
  const tab = tabs.value[idx]
  if (!tab.closable) return

  tabs.value.splice(idx, 1)

  // If closing the active tab, switch to the nearest
  if (activeTab.value === path) {
    if (tabs.value.length === 0) {
      activeTab.value = '/'
      tabs.value.push({ path: '/', label: '首页', closable: false })
    } else {
      const newIdx = Math.min(idx, tabs.value.length - 1)
      activeTab.value = tabs.value[newIdx].path
    }
  }
  saveTabs()
}

function setActiveTab(path) {
  activeTab.value = path
  saveTabs()
}

function closeOtherTabs(path) {
  tabs.value = tabs.value.filter(t => !t.closable || t.path === path)
  activeTab.value = path
  saveTabs()
}

function closeAllTabs() {
  tabs.value = tabs.value.filter(t => !t.closable)
  activeTab.value = '/'
  saveTabs()
}

// Initialize
loadTabs()

export function useTabs() {
  const router = useRouter()
  const route = useRoute()

  // Sync activeTab from route changes (e.g. sidebar menu click via router-link)
  watch(() => route.path, (path) => {
    const label = route.meta && route.meta.title
    if (activeTab.value !== path) {
      activeTab.value = path
      const existing = findTab(path)
      if (!existing) {
        tabs.value.push({ path, label: label || path, closable: path !== '/' })
      } else if (label && existing.label !== label) {
        existing.label = label
      }
      saveTabs()
    } else {
      const existing = findTab(path)
      if (existing && label && existing.label !== label) {
        existing.label = label
        saveTabs()
      }
    }
  })

  // Navigate when activeTab changes
  watch(activeTab, (path) => {
    if (route.path !== path) {
      router.push(path)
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
    findTab,
    registerRouteLabel,
  }
}
