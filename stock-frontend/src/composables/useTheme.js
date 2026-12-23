import { ref, computed } from 'vue'

export const THEMES = [
  { id: 'tech', label: '科技风', icon: 'Monitor' },
  { id: 'minimal', label: '简约风', icon: 'Sunny' },
]

const STORAGE_KEY = 'stock-theme'
const DEFAULT_THEME = 'tech'

const CHART_THEMES = {
  minimal: {
    backgroundColor: '#ffffff',
    textColor: '#334155',
    axisLineColor: '#cbd5e1',
    splitLineColor: '#edf2f7',
    colors: ['#2563eb', '#059669', '#d97706', '#e11d48', '#4f46e5'],
  },
  tech: {
    backgroundColor: '#101728',
    textColor: '#cbd5e1',
    axisLineColor: '#475569',
    splitLineColor: 'rgba(148, 163, 184, 0.14)',
    colors: ['#22d3ee', '#10b981', '#f59e0b', '#f43f5e', '#818cf8'],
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

const chartTheme = computed(() => CHART_THEMES[currentTheme.value] || CHART_THEMES.tech)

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
