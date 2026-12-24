<template>
  <div class="macro-mini-chart" ref="chartRef"></div>
</template>

<script setup>
import { ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import {
  onChartThemeChange,
  hasChartContainerSize,
  observeChartContainer,
} from '@/utils/chartTheme'

const props = defineProps({
  dates: { type: Array, default: () => [] },
  fullDates: { type: Array, default: () => [] },
  values: { type: Array, default: () => [] },
  series: { type: Array, default: () => [] },
  color: { type: String, default: '#409eff' },
  height: { type: String, default: '120px' },
  unit: { type: String, default: '' },
  rightUnit: { type: String, default: '' },
  dualYAxis: { type: Boolean, default: false },
  ySplitNumber: { type: Number, default: 5 },
  yInterval: { type: Number, default: null },
  rightYInterval: { type: Number, default: null },
  area: { type: Boolean, default: true },
  showLegend: { type: Boolean, default: false },
  showXAxis: { type: Boolean, default: false },
  hideXAxisLabels: { type: Boolean, default: false },
  legendName: { type: String, default: '' },
  referenceLines: { type: Array, default: () => [] },
  large: { type: Boolean, default: false }
})

const chartRef = ref(null)
let chartInstance = null
let removeThemeListener = null
let cleanupChartObserver = null

const AXIS_FONT_BASE = 11.5
const AXIS_FONT_LARGE = 12.5

const getAxisFont = (large) => (large ? AXIS_FONT_LARGE : AXIS_FONT_BASE)

const formatValue = (val, unit = '') => {
  const num = resolveNumeric(val)
  if (num == null) return '-'
  return `${num.toFixed(2)}${unit}`
}

const resolveNumeric = (raw) => {
  if (raw == null || raw === '') return null
  if (typeof raw === 'number') return Number.isFinite(raw) ? raw : null
  if (Array.isArray(raw)) {
    if (raw.length === 1) return resolveNumeric(raw[0])
    return null
  }
  if (typeof raw === 'object' && 'value' in raw) return resolveNumeric(raw.value)
  const num = Number(raw)
  return Number.isFinite(num) ? num : null
}

const normalizeSeriesValues = (values) =>
  (values || []).map((v) => {
    const num = resolveNumeric(v)
    return num == null ? null : num
  })

const collectNumericValues = () => {
  const nums = []
  const push = (raw) => {
    const num = resolveNumeric(raw)
    if (num != null) nums.push(num)
  }
  ;(props.values || []).forEach(push)
  ;(props.series || []).forEach((s) => (s.values || []).forEach(push))
  ;(props.referenceLines || []).forEach((line) => push(line.value))
  return nums
}

const buildYAxisRange = (axisIndex = 0) => {
  const nums = []
  const push = (raw) => {
    const num = resolveNumeric(raw)
    if (num != null) nums.push(num)
  }
  if (props.dualYAxis && props.series?.length) {
    props.series.forEach((s) => {
      const idx = s.yAxisIndex ?? 0
      if (idx === axisIndex) (s.values || []).forEach(push)
    })
  } else {
    collectNumericValues().forEach(push)
  }
  if (!nums.length) return {}
  let min = Math.min(...nums)
  let max = Math.max(...nums)
  if (min === max) {
    min -= 1
    max += 1
  }
  const span = max - min
  const pad = Math.max(span * 0.08, span === 0 ? 1 : 0.01)
  let rangeMin = min - pad
  let rangeMax = max + pad
  const targetSplits = Math.min(6, Math.max(4, Number(props.ySplitNumber) || 5))
  let interval = axisIndex === 1 ? props.rightYInterval : props.yInterval
  if (!(interval > 0)) {
    interval = niceAxisInterval(rangeMax - rangeMin, targetSplits)
  }
  // 强制间隔过密（>8 格）则回退自动计算，避免标签重叠
  if (interval > 0 && (rangeMax - rangeMin) / interval > 8) {
    interval = niceAxisInterval(rangeMax - rangeMin, targetSplits)
  }
  if (interval > 0) {
    rangeMin = Math.floor(rangeMin / interval) * interval
    rangeMax = Math.ceil(rangeMax / interval) * interval
    if (rangeMax <= rangeMin) rangeMax = rangeMin + interval
  }
  return { min: rangeMin, max: rangeMax, interval }
}

/** 选清晰可读的刻度间隔，控制在约 4~6 格 */
const niceAxisInterval = (span, splitNumber = 5) => {
  if (!(span > 0) || !Number.isFinite(span)) return undefined
  const target = Math.min(6, Math.max(4, Number(splitNumber) || 5))
  const raw = span / target
  const mag = Math.pow(10, Math.floor(Math.log10(raw)))
  const candidates = [1, 2, 2.5, 5, 10].map((n) => n * mag)
  let best = candidates[0]
  let bestScore = Infinity
  candidates.forEach((c) => {
    if (!(c > 0)) return
    const splits = span / c
    const score = Math.abs(splits - target) + (splits < 3 || splits > 7 ? 10 : 0)
    if (score < bestScore) {
      bestScore = score
      best = c
    }
  })
  return best
}

const seriesUnit = (s) => s?.unit || ((s?.yAxisIndex === 1) ? props.rightUnit : props.unit) || ''

const getAxisColors = () => {
  const isDark = document.documentElement.getAttribute('data-theme') !== 'minimal'
  if (isDark) {
    return {
      isDark: true,
      axisLine: 'rgba(148, 163, 184, 0.25)',
      axisLabel: '#94A3B8',
      splitLine: 'rgba(148, 163, 184, 0.1)',
      text: '#CBD5E1',
    }
  }
  return {
    isDark: false,
    axisLine: '#CBD5E1',
    axisLabel: '#64748B',
    splitLine: '#EDF2F7',
    text: '#334155',
  }
}

const buildSeriesList = () => {
  const isDark = document.documentElement.getAttribute('data-theme') !== 'minimal'
  const markLine = props.referenceLines?.length ? {
    silent: true,
    symbol: 'none',
    lineStyle: { type: 'dashed', width: 1.2 },
    data: props.referenceLines.map((line) => ({
      yAxis: line.value,
      name: line.label || '',
      lineStyle: { color: line.color || (isDark ? '#F59E0B' : '#D97706'), type: 'dashed', width: 1.2 },
      label: {
        show: !!line.label,
        position: 'insideEndTop',
        formatter: line.label || '',
        color: line.color || (isDark ? '#FBBF24' : '#B45309'),
        fontSize: 11,
        fontWeight: 600,
      },
    })),
  } : undefined

  if (props.series?.length) {
    return props.series.map((s, i) => {
      const seriesColor = s.color || props.color
      if (s.type === 'bar') {
        const riseCol = isDark ? 'rgba(244, 63, 94, 0.72)' : 'rgba(217, 48, 37, 0.72)'
        const fallCol = isDark ? 'rgba(16, 185, 129, 0.72)' : 'rgba(15, 153, 96, 0.72)'
        return {
          name: s.name || `S${i + 1}`,
          type: 'bar',
          yAxisIndex: props.dualYAxis ? (s.yAxisIndex ?? 0) : 0,
          barMaxWidth: 10,
          data: normalizeSeriesValues(s.values || []).map((v) =>
            v == null ? null : { value: v, itemStyle: { color: s.signedColors ? (v >= 0 ? riseCol : fallCol) : seriesColor } },
          ),
          markLine: i === 0 ? markLine : undefined,
        }
      }
      return {
        name: s.name || `S${i + 1}`,
        type: 'line',
        smooth: 0.3,
        showSymbol: false,
        connectNulls: true,
        yAxisIndex: props.dualYAxis ? (s.yAxisIndex ?? 0) : 0,
        data: normalizeSeriesValues(s.values || []),
        lineStyle: {
          width: props.large ? 2 : 1.75,
          color: seriesColor,
          type: s.dashed ? 'dashed' : 'solid',
        },
        itemStyle: { color: seriesColor },
        markLine: i === 0 ? markLine : undefined,
        areaStyle: (s.area ?? props.area) ? {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: seriesColor + (isDark ? '28' : '1E') },
            { offset: 1, color: seriesColor + '00' },
          ]),
        } : undefined,
      }
    })
  }
  const lineName = props.legendName || ''
  return [{
    name: lineName,
    type: 'line',
    smooth: 0.3,
    showSymbol: false,
    yAxisIndex: 0,
    data: normalizeSeriesValues(props.values || []),
    lineStyle: {
      width: props.large ? 2 : 1.75,
      color: props.color,
    },
    itemStyle: { color: props.color },
    markLine,
    areaStyle: props.area ? {
      color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
        { offset: 0, color: props.color + (isDark ? '28' : '1E') },
        { offset: 1, color: props.color + '00' },
      ]),
    } : undefined,
  }]
}

const resolveDates = () => {
  if (props.dates?.length) return props.dates
  const maxLen = Math.max(
    props.values?.length || 0,
    ...(props.series || []).map((s) => s.values?.length || 0)
  )
  if (maxLen > 0) return Array.from({ length: maxLen }, (_, i) => `${i + 1}`)
  return []
}

const tooltipDate = (dataIndex) => {
  if (props.fullDates?.length && props.fullDates[dataIndex]) {
    return props.fullDates[dataIndex]
  }
  const axis = resolveDates()[dataIndex]
  if (!axis) return ''
  if (/^\d{4}-\d{2}-\d{2}$/.test(axis)) return axis
  if (/^\d{2}-\d{2}-\d{2}$/.test(axis)) return `20${axis}`
  if (/^\d{2}-\d{2}$/.test(axis)) {
    const y = new Date().getFullYear()
    return `${y}-${axis}`
  }
  return axis
}

/** 横轴固定 4 个等分刻度 */
const FIXED_X_TICKS = 4

const buildFixedTickIndices = (count) => {
  if (count <= 0) return []
  if (count === 1) return [0]
  const indices = []
  for (let i = 0; i < FIXED_X_TICKS; i += 1) {
    indices.push(Math.round((i * (count - 1)) / (FIXED_X_TICKS - 1)))
  }
  return indices
}

const parseChartDate = (raw) => {
  const s = String(raw || '')
  const m = s.match(/^(\d{4})-(\d{2})(?:-(\d{2}))?$/)
  if (!m) return null
  const year = Number(m[1])
  const month = Number(m[2])
  const day = Number(m[3] || 1)
  const date = new Date(year, month - 1, day)
  return Number.isNaN(date.getTime()) ? null : date
}

const getVisibleFullDates = () =>
  (props.fullDates?.length ? props.fullDates : resolveDates()).map((d) => String(d))

const getDateSpanDays = () => {
  const parsed = getVisibleFullDates()
    .map(parseChartDate)
    .filter(Boolean)
  if (parsed.length < 2) return 0
  const min = Math.min(...parsed.map((d) => d.getTime()))
  const max = Math.max(...parsed.map((d) => d.getTime()))
  return Math.max(Math.round((max - min) / 86400000), 0)
}

/** 横轴简化标签：随区间跨度切换日/月/年-月格式 */
const formatAxisLabel = (index) => {
  const allFull = getVisibleFullDates()
  const raw = allFull[index] || ''
  const s = String(raw)
  const m = s.match(/^(\d{4})-(\d{2})(?:-(\d{2}))?$/)
  if (m) {
    const years = new Set(allFull.map((d) => String(d).slice(0, 4)).filter((y) => /^\d{4}$/.test(y)))
    const spanDays = getDateSpanDays()
    const month = parseInt(m[2], 10)
    const day = m[3] ? parseInt(m[3], 10) : null
    if (spanDays > 0 && spanDays <= 45 && day != null) return `${String(month).padStart(2, '0')}/${String(day).padStart(2, '0')}`
    if (years.size > 1 || spanDays > 400) return `${m[1].slice(2)}/${m[2]}`
    return `${month}月`
  }
  if (/^\d{4}-\d{2}$/.test(s)) return `${parseInt(s.slice(5, 7), 10)}月`
  if (/^\d{2}-\d{2}$/.test(s)) return `${parseInt(s.slice(0, 2), 10)}月`
  return s
}

const renderChart = async () => {
  await nextTick()
  if (!hasChartContainerSize(chartRef.value)) return
  const dates = resolveDates()
  const fixedTickIndices = buildFixedTickIndices(dates.length)
  const fixedTickSet = new Set(fixedTickIndices)
  const hasData = dates.length && (
    (props.values && props.values.some((v) => v != null)) ||
    (props.series && props.series.some((s) => s.values?.some((v) => v != null)))
  )
  if (!hasData) {
    chartInstance?.clear()
    return
  }
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }
  const isDark = document.documentElement.getAttribute('data-theme') !== 'minimal'
  const axis = getAxisColors()
  const fontSize = getAxisFont(props.large)
  const hasLegend = props.showLegend && (props.series?.length || props.legendName)
  const top = hasLegend ? (props.large ? 34 : 30) : 14
  const bottom = props.showXAxis ? (props.large ? 28 : 24) : 10
  const gridLeft = props.dualYAxis ? 10 : 12
  const gridRight = props.dualYAxis ? 10 : 16
  const xLabelSize = props.large ? 11.5 : 11
  const leftRange = buildYAxisRange(0)
  const rightRange = props.dualYAxis ? buildYAxisRange(1) : {}
  const makeYAxis = (range, unit, position) => {
    const axisOpt = {
      type: 'value',
      position,
      min: range.min,
      max: range.max,
      interval: range.interval,
      axisLine: {
        show: true,
        lineStyle: {
          color: position === 'right'
            ? (props.series?.find((s) => (s.yAxisIndex ?? 0) === 1)?.color || axis.axisLine)
            : (props.series?.find((s) => (s.yAxisIndex ?? 0) === 0)?.color || axis.axisLine),
          width: 1.5,
        },
      },
      axisTick: { show: true, lineStyle: { color: axis.axisLine } },
      splitLine: position === 'left'
        ? { lineStyle: { color: axis.splitLine, type: 'dashed', width: 1 } }
        : { show: false },
      axisLabel: {
        color: axis.axisLabel,
        fontSize,
        hideOverlap: true,
        formatter: (value) => {
          const num = resolveNumeric(value)
          if (num == null) return ''
          if (Math.abs(num) >= 10000) return `${(num / 10000).toFixed(1)}万${unit || ''}`
          if (Math.abs(num) >= 100) return `${Math.round(num)}${unit || ''}`
          return `${num.toFixed(2)}${unit || ''}`
        },
      },
    }
    return axisOpt
  }
  const yAxis = props.dualYAxis
    ? [
        makeYAxis(leftRange, props.unit || props.series?.[0]?.unit || '', 'left'),
        makeYAxis(rightRange, props.rightUnit || props.series?.[1]?.unit || '', 'right'),
      ]
    : makeYAxis(leftRange, props.unit || '', 'left')

  chartInstance.setOption({
    backgroundColor: 'transparent',
    legend: hasLegend ? {
      top: 0,
      left: 'center',
      textStyle: { color: axis.text, fontSize, fontWeight: 600 },
      itemWidth: props.large ? 18 : 16,
      itemHeight: props.large ? 8 : 6,
      itemGap: props.large ? 20 : 16
    } : undefined,
    grid: { left: gridLeft, right: gridRight, top, bottom, containLabel: true },
    tooltip: {
      trigger: 'axis',
      backgroundColor: isDark ? 'rgba(13, 19, 36, 0.94)' : 'rgba(255, 255, 255, 0.98)',
      borderColor: isDark ? 'rgba(56, 189, 248, 0.28)' : '#CBD5E1',
      borderWidth: 1,
      padding: [8, 12],
      extraCssText: isDark
        ? 'box-shadow: 0 8px 24px rgba(0, 0, 0, 0.35); border-radius: 8px;'
        : 'box-shadow: 0 4px 16px rgba(15, 23, 42, 0.08); border-radius: 8px;',
      textStyle: { color: isDark ? '#F1F5F9' : '#0F172A', fontSize: 12 },
      formatter: (params) => {
        if (!params?.length) return ''
        const idx = params[0].dataIndex
        const header = `<div style="font-size:12px;font-family: var(--font-family-sans); font-variant-numeric: tabular-nums;color:${isDark ? '#94A3B8' : '#64748B'};margin-bottom:6px;">${tooltipDate(idx)}</div>`
        const lines = params.map((p) => {
          if (p.value == null || p.value === '') return ''
          const s = props.series?.[p.seriesIndex]
          const unit = seriesUnit(s) || props.unit || ''
          return `<div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin:2px 0;">
            <span>${p.marker} <span style="font-weight:600;">${p.seriesName || ''}</span></span>
            <span style="font-family: var(--font-family-sans); font-variant-numeric: tabular-nums;font-weight:700;color:${p.color || (isDark ? '#00F0FF' : '#2563EB')}">${formatValue(p.value, unit)}</span>
          </div>`
        }).filter(Boolean)
        return header + lines.join('')
      }
    },
    xAxis: {
      type: 'category',
      data: dates,
      boundaryGap: false,
      axisLine: { show: props.showXAxis, lineStyle: { color: axis.axisLine, width: 1.5 } },
      axisTick: {
        show: props.showXAxis,
        lineStyle: { color: axis.axisLine },
        alignWithLabel: true,
        interval: (index) => fixedTickSet.has(index),
      },
      axisLabel: {
        show: props.showXAxis && !props.hideXAxisLabels,
        color: axis.axisLabel,
        fontSize: xLabelSize,
        interval: 0,
        rotate: 0,
        margin: 12,
        formatter: (_value, index) => (
          fixedTickSet.has(index) ? formatAxisLabel(index) : ''
        ),
      }
    },
    yAxis,
    series: buildSeriesList()
  }, true)
  chartInstance.resize()
}

watch(
  () => [props.dates, props.fullDates, props.values, props.series, props.unit, props.rightUnit, props.dualYAxis, props.ySplitNumber, props.yInterval, props.rightYInterval, props.showLegend, props.showXAxis, props.hideXAxisLabels, props.legendName, props.referenceLines, props.large],
  renderChart,
  { deep: true }
)

onMounted(() => {
  if (chartRef.value) chartRef.value.style.height = props.height
  cleanupChartObserver = observeChartContainer(chartRef, {
    onEnsure: () => {
      if (chartInstance) return false
      renderChart()
      return Boolean(chartInstance)
    },
    onResize: () => {
      chartInstance?.resize()
    },
  })
  removeThemeListener = onChartThemeChange(renderChart)
})

onBeforeUnmount(() => {
  removeThemeListener?.()
  cleanupChartObserver?.()
  chartInstance?.dispose()
  chartInstance = null
})
</script>

<style scoped>
.macro-mini-chart {
  width: 100%;
  min-height: 100px;
}
</style>
