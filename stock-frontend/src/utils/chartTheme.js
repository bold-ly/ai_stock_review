import { chartTheme } from '@/composables/useTheme'

const CHART_FONT = {
  axis: 15,
  tooltip: 16,
  legend: 16,
  label: 14,
}

export function getChartTheme() {
  return chartTheme.value
}

export function getChartFontSize(key = 'axis') {
  return CHART_FONT[key] ?? CHART_FONT.axis
}

/** 按图表类型返回留白充足的 grid 配置（字号放大后避免裁切） */
export function chartGrid(type = 'default') {
  const grids = {
    default: { left: '2%', right: '4%', bottom: '10%', top: '12%', containLabel: true },
    intraday: { left: '6%', right: '6%', bottom: '12%', top: '8%', containLabel: true },
    legend: { left: '4%', right: '12%', bottom: '10%', top: '26%', containLabel: true },
    category: { left: '2%', right: '2%', bottom: '22%', top: '20%', containLabel: true },
    compact: { left: '2%', right: '4%', bottom: '12%', top: '14%', containLabel: true },
  }
  return grids[type] || grids.default
}

export function chartTooltip(extra = {}) {
  const t = getChartTheme()
  return {
    trigger: 'axis',
    backgroundColor: t.backgroundColor,
    borderColor: t.axisLineColor,
    borderWidth: 1,
    textStyle: { color: t.textColor, fontSize: CHART_FONT.tooltip },
    ...extra,
  }
}

export function chartLegend(data, extra = {}) {
  const t = getChartTheme()
  return {
    data,
    textStyle: { color: t.textColor, fontSize: CHART_FONT.legend },
    ...extra,
  }
}

export function chartXAxis(extra = {}) {
  const t = getChartTheme()
  return {
    type: 'category',
    axisLine: { lineStyle: { color: t.axisLineColor } },
    axisTick: { show: false },
    axisLabel: { color: t.textColor, fontSize: CHART_FONT.axis },
    ...extra,
  }
}

export function chartYAxis(extra = {}) {
  const t = getChartTheme()
  return {
    type: 'value',
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { color: t.textColor, fontSize: CHART_FONT.axis },
    splitLine: { lineStyle: { color: t.splitLineColor, type: 'dashed' } },
    ...extra,
  }
}

export function onChartThemeChange(handler) {
  window.addEventListener('theme-change', handler)
  return () => window.removeEventListener('theme-change', handler)
}

/** 管理后台 ECharts 双主题配色（科技风隐藏横向网格线，简约风保留淡色虚线） */
export function getAdminChartPalette(themeId) {
  const isDark = themeId === 'tech'
  const cs = typeof document !== 'undefined' ? getComputedStyle(document.documentElement) : null
  const textColor =
    cs?.getPropertyValue('--dash-text-sub').trim() || (isDark ? '#94a3b8' : '#606266')
  const strongTextColor =
    cs?.getPropertyValue('--dash-text-label').trim() || (isDark ? '#f1f5f9' : '#17243a')
  const borderColor = isDark
    ? 'rgba(148, 163, 184, 0.22)'
    : cs?.getPropertyValue('--dash-grid-divider').trim() || '#e4e7ed'

  return {
    isDark,
    textColor,
    strongTextColor,
    borderColor,
    pieBorderColor: isDark ? '#0d1324' : '#ffffff',
    splitLine: isDark
      ? { show: false }
      : { show: true, lineStyle: { color: borderColor, type: 'dashed' } },
    tooltip: {
      backgroundColor: isDark ? 'rgba(13, 19, 36, 0.94)' : 'rgba(255, 255, 255, 0.96)',
      borderColor,
      borderWidth: 1,
      textStyle: { color: strongTextColor, fontSize: 12 },
    },
  }
}
