import { nextTick, onMounted, onUnmounted } from 'vue'
import { useTheme } from '@/composables/useTheme'
import {
  getChartTheme,
  chartXAxis,
  chartYAxis,
  chartLegend,
  chartTooltip,
  chartGrid,
  onChartThemeChange,
} from '@/utils/chartTheme'

export const SENTIMENT_CHART_HEIGHT = 420
export const SENTIMENT_CHART_HEIGHT_SM = 380
export const SENTIMENT_AXIS_FONT = 16
export const SENTIMENT_LEGEND_FONT = 17
export const SENTIMENT_AXIS_WIDTH = 2.5

const SENTIMENT_AXIS_BY_THEME = {
  minimal: {
    axisLineColor: '#141414',
    axisTickColor: '#141414',
    splitLineColor: 'rgba(20, 20, 20, 0.14)',
    pointerColor: '#262626',
    nameColor: '#141414',
  },
}

/** 情绪图表坐标轴：简约风深黑加粗；科技风复用全局 chartTheme 配色 */
export function getSentimentAxisStyle() {
  const { currentTheme } = useTheme()
  if (currentTheme.value === 'tech') {
    const t = getChartTheme()
    return {
      axisLineColor: t.axisLineColor,
      axisTickColor: t.axisLineColor,
      splitLineColor: t.splitLineColor,
      pointerColor: '#64748b',
      nameColor: t.textColor,
    }
  }
  return SENTIMENT_AXIS_BY_THEME.minimal
}

/** 图表背景跟随主题，不强制浅色底 */
export function getSentimentChartBg() {
  return getChartTheme().backgroundColor
}

export function wrapSentimentOption(option) {
  return {
    backgroundColor: getSentimentChartBg(),
    ...option,
  }
}

/** 带箭头的坐标轴线（箭头在正方向末端） */
export function buildSentimentAxisLine(axisStyle, { hidden = false, onZero = true } = {}) {
  if (hidden) return { show: false }
  return {
    show: true,
    onZero,
    symbol: ['none', 'arrow'],
    symbolSize: [9, 13],
    lineStyle: {
      color: axisStyle.axisLineColor,
      width: SENTIMENT_AXIS_WIDTH,
    },
  }
}

export function sentimentXAxis(data, extra = {}) {
  const axis = getSentimentAxisStyle()
  const { axisLabel: extraAxisLabel, axisLine: extraAxisLine, axisTick: extraAxisTick, splitLine: _s, ...restExtra } = extra

  return chartXAxis({
    data,
    boundaryGap: true,
    ...restExtra,
    axisLabel: {
      rotate: 45,
      fontWeight: 600,
      margin: 14,
      color: axis.nameColor,
      fontSize: SENTIMENT_AXIS_FONT,
      ...(extraAxisLabel || {}),
    },
    axisLine: {
      ...buildSentimentAxisLine(axis),
      ...(extraAxisLine || {}),
    },
    axisTick: {
      show: true,
      alignWithLabel: true,
      length: 6,
      lineStyle: { color: axis.axisTickColor, width: 2 },
      ...(extraAxisTick || {}),
    },
  })
}

export function sentimentYAxis(extra = {}) {
  const axis = getSentimentAxisStyle()
  const hideSplit = extra.splitLine?.show === false
  const hideAxisLine = extra.axisLine?.show === false
  const hideAxisLabel = extra.axisLabel?.show === false
  const { axisLabel: extraAxisLabel, axisLine: extraAxisLine, axisTick: extraAxisTick, splitLine: extraSplitLine, nameTextStyle: extraNameStyle, ...restExtra } = extra

  return {
    ...chartYAxis(restExtra),
    nameTextStyle: {
      color: axis.nameColor,
      fontSize: SENTIMENT_AXIS_FONT,
      fontWeight: 700,
      ...(extraNameStyle || {}),
    },
    axisLine: hideAxisLine
      ? { show: false }
      : {
          ...buildSentimentAxisLine(axis),
          ...(extraAxisLine || {}),
        },
    axisTick: {
      show: !hideAxisLine,
      lineStyle: { color: axis.axisTickColor, width: 2 },
      length: 5,
      ...(extraAxisTick || {}),
    },
    axisLabel: hideAxisLabel
      ? { show: false }
      : {
          color: axis.nameColor,
          fontSize: SENTIMENT_AXIS_FONT,
          fontWeight: 600,
          ...(extraAxisLabel || {}),
        },
    splitLine: hideSplit
      ? { show: false, ...(extraSplitLine || {}) }
      : {
          show: true,
          lineStyle: { type: 'dashed', color: axis.splitLineColor, width: 1.2 },
          ...(extraSplitLine || {}),
        },
  }
}

export function sentimentLegend(data, extra = {}) {
  const axis = getSentimentAxisStyle()
  const manyItems = Array.isArray(data) && data.length > 6
  return chartLegend(data, {
    show: true,
    bottom: manyItems ? 4 : 8,
    left: 'center',
    orient: 'horizontal',
    type: 'scroll',
    width: '94%',
    itemWidth: 24,
    itemHeight: 13,
    itemGap: 22,
    textStyle: { color: axis.nameColor, fontSize: SENTIMENT_LEGEND_FONT, fontWeight: 600 },
    pageTextStyle: { color: axis.nameColor, fontSize: SENTIMENT_LEGEND_FONT },
    pageIconColor: axis.nameColor,
    pageIconInactiveColor: '#909399',
    pageIconSize: 14,
    pageButtonItemGap: 6,
    ...extra,
  })
}

export function formatMultiSeriesTooltip(params, { unit = '', columns = 2, minValue = 0 } = {}) {
  if (!params?.length) return ''
  const date = params[0].axisValue
  let items = params.map((p) => ({
    marker: p.marker,
    name: p.seriesName,
    value: Number(p.value),
  }))
  items.sort((a, b) => b.value - a.value)
  if (minValue > 0) items = items.filter((i) => i.value >= minValue)

  const cells = items.map((i) => {
    const val = unit === '%' ? `${i.value.toFixed(2)}%` : i.value.toFixed(2)
    return `<div style="line-height:20px;font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${i.marker} ${i.name}: <b>${val}</b></div>`
  }).join('')

  return `<div style="font-weight:700;margin-bottom:6px;font-size:14px;">${date}</div>
    <div style="display:grid;grid-template-columns:repeat(${columns},minmax(0,1fr));gap:2px 16px;max-height:200px;overflow-y:auto;">${cells}</div>`
}

/** 多系列堆叠图 tooltip：限制在图表内，双列展示避免纵向过长 */
export function sentimentStackedTooltip(extra = {}) {
  return sentimentTooltip({
    confine: true,
    appendToBody: false,
    extraCssText: 'border-radius:8px;padding:10px 12px;box-shadow:0 4px 14px rgba(0,0,0,0.22);',
    position(point, _params, _dom, _rect, size) {
      const pad = 10
      let x = point[0] + 16
      let y = point[1] - size.contentSize[1] * 0.4
      if (x + size.contentSize[0] > size.viewSize[0] - pad) {
        x = Math.max(pad, point[0] - size.contentSize[0] - 16)
      }
      if (y < pad) y = pad
      if (y + size.contentSize[1] > size.viewSize[1] - pad) {
        y = Math.max(pad, size.viewSize[1] - size.contentSize[1] - pad)
      }
      return [x, y]
    },
    ...extra,
  })
}

export function sentimentTooltip(extra = {}) {
  const axis = getSentimentAxisStyle()
  const t = getChartTheme()
  return chartTooltip({
    axisPointer: {
      type: 'cross',
      crossStyle: { color: axis.pointerColor, width: 1 },
      lineStyle: { color: axis.pointerColor, type: 'dashed', width: 1 },
      label: {
        color: axis.nameColor,
        backgroundColor: t.backgroundColor,
        borderColor: axis.pointerColor,
        borderWidth: 1,
        fontSize: SENTIMENT_AXIS_FONT,
        fontWeight: 600,
      },
    },
    ...extra,
  })
}

export function sentimentGrid(extra = {}) {
  return {
    ...chartGrid('compact'),
    left: '3%',
    right: '5%',
    bottom: '22%',
    top: '12%',
    containLabel: true,
    ...extra,
  }
}

export function setupSentimentChart(chartRef, getInstance, renderChart) {
  let resizeObserver = null
  let removeThemeListener = null

  const resize = () => {
    const inst = getInstance()
    if (inst) inst.resize()
  }

  const renderAndResize = async () => {
    renderChart()
    await nextTick()
    resize()
  }

  onMounted(async () => {
    await renderAndResize()
    resizeObserver = new ResizeObserver(() => resize())
    if (chartRef.value) resizeObserver.observe(chartRef.value)
    window.addEventListener('resize', resize)
    removeThemeListener = onChartThemeChange(() => renderAndResize())
  })

  onUnmounted(() => {
    window.removeEventListener('resize', resize)
    if (resizeObserver) resizeObserver.disconnect()
    if (removeThemeListener) removeThemeListener()
    const inst = getInstance()
    if (inst) inst.dispose()
  })

  return { resize, renderAndResize }
}
