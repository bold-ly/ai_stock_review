import { ref, computed } from 'vue'

export const THEMES = [
  { id: 'minimal', label: '简约风', icon: 'Sunny' },
  { id: 'tech', label: '科技风', icon: 'Monitor' },
]

const STORAGE_KEY = 'stock-theme'
const DEFAULT_THEME = 'minimal'

const CHART_THEMES = {
  minimal: {
    backgroundColor: '#ffffff',
    textColor: '#303133',
    axisLineColor: '#e4e7ed',
    splitLineColor: '#ebeef5',
    colors: ['#409eff', '#67c23a', '#e6a23c', '#f56c6c', '#909399'],
  },
  tech: {
    backgroundColor: '#161b22',
    textColor: '#c9d1d9',
    axisLineColor: '#8b949e',
    splitLineColor: 'rgba(139, 148, 158, 0.45)',
    colors: ['#58a6ff', '#3fb950', '#d29922', '#f85149', '#a371f7'],
  },
}

function getStoredTheme() {
  try {
    const stored = localStorage.getItem(STORAGE_KEY)
    if (stored && THEMES.some((t) => t.id === stored)) return stored
  } catch {
    // ignore
  }
  return DEFAULT_THEME
}

const currentTheme = ref(getStoredTheme())

function applyTheme(id) {
  const el = document.documentElement
  el.setAttribute('data-theme', id)
  if (id === 'tech') {
    el.classList.add('dark')
  } else {
    el.classList.remove('dark')
  }
  try {
    localStorage.setItem(STORAGE_KEY, id)
  } catch {
    // ignore
  }
}

function setTheme(id) {
  if (!THEMES.some((t) => t.id === id)) return
  currentTheme.value = id
  applyTheme(id)
  window.dispatchEvent(new CustomEvent('theme-change', { detail: { theme: id } }))
}

function initTheme() {
  applyTheme(currentTheme.value)
}

const chartTheme = computed(() => CHART_THEMES[currentTheme.value] || CHART_THEMES.minimal)

const currentThemeInfo = computed(
  () => THEMES.find((t) => t.id === currentTheme.value) || THEMES[0]
)

export function useTheme() {
  return {
    themes: THEMES,
    currentTheme,
    currentThemeInfo,
    chartTheme,
    setTheme,
    initTheme,
  }
}

export { initTheme, chartTheme }
