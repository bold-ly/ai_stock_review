import { chartTheme } from '@/composables/useTheme'

export function getChartTheme() {
  return chartTheme.value
}

export function chartTooltip(extra = {}) {
  const t = getChartTheme()
  return {
    trigger: 'axis',
    backgroundColor: t.backgroundColor,
    borderColor: t.axisLineColor,
    borderWidth: 1,
    textStyle: { color: t.textColor, fontSize: 14 },
    ...extra,
  }
}

export function chartLegend(data, extra = {}) {
  const t = getChartTheme()
  return {
    data,
    textStyle: { color: t.textColor, fontSize: 14 },
    ...extra,
  }
}

export function chartXAxis(extra = {}) {
  const t = getChartTheme()
  return {
    type: 'category',
    axisLine: { lineStyle: { color: t.axisLineColor } },
    axisTick: { show: false },
    axisLabel: { color: t.textColor, fontSize: 13 },
    ...extra,
  }
}

export function chartYAxis(extra = {}) {
  const t = getChartTheme()
  return {
    type: 'value',
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { color: t.textColor, fontSize: 13 },
    splitLine: { lineStyle: { color: t.splitLineColor, type: 'dashed' } },
    ...extra,
  }
}

export function onChartThemeChange(handler) {
  window.addEventListener('theme-change', handler)
  return () => window.removeEventListener('theme-change', handler)
}
