export function getCycleChartPalette(themeId) {
  const isLight = themeId === 'minimal'

  if (isLight) {
    return {
      isLight: true,
      upColor: '#d93025',
      upBorderColor: '#b91c1c',
      downColor: '#059669',
      downBorderColor: '#047857',
      upVolColor: 'rgba(217, 48, 37, 0.55)',
      downVolColor: 'rgba(5, 150, 105, 0.55)',
      ma5Color: '#d97706',
      ma10Color: '#2563eb',
      ma20Color: '#7c3aed',
      axisLineColor: '#cbd5e1',
      axisLabelColor: '#475569',
      splitLineColor: '#e2e8f0',
      crossColor: 'rgba(100, 116, 139, 0.45)',
      pointerLabelBg: '#334155',
      pointerLabelText: '#ffffff',
      tooltipBg: 'rgba(255, 255, 255, 0.96)',
      tooltipBorder: '#e2e8f0',
      tooltipTitle: '#0f172a',
      tooltipText: '#0f172a',
      tooltipMuted: '#64748b',
      tooltipDivider: 'rgba(148, 163, 184, 0.35)',
      tooltipShadow: '0 8px 24px rgba(15, 23, 42, 0.12)',
      sliderBg: '#f1f5f9',
      sliderFiller: 'rgba(37, 99, 235, 0.16)',
      sliderHandle: '#2563eb',
      sliderHandleShadow: 'rgba(37, 99, 235, 0.25)',
      markMaxColor: '#d93025',
      markMinColor: '#059669',
      markLabelColor: '#ffffff',
      accentText: '#2563eb',
    }
  }

  return {
    isLight: false,
    upColor: '#ef4444',
    upBorderColor: '#f87171',
    downColor: '#10b981',
    downBorderColor: '#34d399',
    upVolColor: 'rgba(239, 68, 68, 0.58)',
    downVolColor: 'rgba(16, 185, 129, 0.58)',
    ma5Color: '#f59e0b',
    ma10Color: '#38bdf8',
    ma20Color: '#a78bfa',
    axisLineColor: 'rgba(148, 163, 184, 0.24)',
    axisLabelColor: '#94a3b8',
    splitLineColor: 'rgba(148, 163, 184, 0.14)',
    crossColor: 'rgba(148, 163, 184, 0.45)',
    pointerLabelBg: '#1e293b',
    pointerLabelText: '#f1f5f9',
    tooltipBg: 'rgba(15, 23, 42, 0.94)',
    tooltipBorder: 'rgba(56, 189, 248, 0.28)',
    tooltipTitle: '#38bdf8',
    tooltipText: '#f1f5f9',
    tooltipMuted: '#94a3b8',
    tooltipDivider: 'rgba(148, 163, 184, 0.22)',
    tooltipShadow: '0 10px 28px rgba(0, 0, 0, 0.4)',
    sliderBg: 'rgba(148, 163, 184, 0.08)',
    sliderFiller: 'rgba(34, 211, 238, 0.22)',
    sliderHandle: '#22d3ee',
    sliderHandleShadow: 'rgba(0, 0, 0, 0.45)',
    markMaxColor: '#ef4444',
    markMinColor: '#059669',
    markLabelColor: '#ffffff',
    accentText: '#38bdf8',
  }
}

export function formatCycleVolume(rawVol, unit = '手') {
  const num = Number(rawVol)
  if (!Number.isFinite(num) || num <= 0) return `0 ${unit}`
  if (num >= 1e8) return `${(num / 1e8).toFixed(2)} 亿${unit}`
  if (num >= 1e4) return `${(num / 1e4).toFixed(2)} 万${unit}`
  return `${Math.round(num)} ${unit}`
}
