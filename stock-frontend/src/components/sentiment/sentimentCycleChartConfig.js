import { getChartTheme } from '@/utils/chartTheme'
import {
  getSentimentAxisStyle,
  buildSentimentAxisLine,
  getSentimentChartBg,
  sentimentLegend,
} from './chartCommon'

export const CYCLE_CHART_GROUP = 'sentimentCycleGroup'

export const cycleColors = {
  upCount: '#DC2626',
  downCount: '#059669',
  streakCount: '#1E40AF',
  heightCount: '#7C3AED',
  brokenCount: '#D97706',
  marketUpCount: '#C2410C',
  marketDownCount: '#047857',
  sma5MarketUp: '#B91C1C',
  xma5MarketDown: '#0F766E',
  streakSuccessRate: '#CA8A04',
  brokenRate: '#DB2777',
  marketUpRate: '#6D28D9',
  volume: '#64748B',
}

export const cyclePanels = [
  {
    id: 'structure',
    title: '涨跌停结构',
    desc: '涨停 / 跌停 / 炸板 / 连板数 / 高度板 — 短线情绪底座',
  },
  {
    id: 'rate',
    title: '接力质量',
    desc: '连板晋级率 / 炸板率 / 市场涨幅 — 封板质量与环境温度',
  },
  {
    id: 'breadth',
    title: '市场广度',
    desc: '上涨家数 / 下跌家数 / SMA·XMA 平滑 — 普涨还是结构性',
  },
  {
    id: 'volume',
    title: '量能背景',
    desc: '全市场成交量（千亿）— 情绪变化的量能支撑',
  },
]

function _maxOf(arrays) {
  let m = 0
  for (const arr of arrays) {
    for (const v of arr) {
      const n = Number(v)
      if (Number.isFinite(n)) m = Math.max(m, n)
    }
  }
  return m
}

function _minOf(arrays) {
  let m = null
  for (const arr of arrays) {
    for (const v of arr) {
      const n = Number(v)
      if (Number.isFinite(n)) m = m === null ? n : Math.min(m, n)
    }
  }
  return m ?? 0
}

function _niceCeil(val, minVal = 5) {
  if (!val || val <= 0) return minVal
  const exp = 10 ** Math.floor(Math.log10(val))
  const step = val / exp <= 2 ? exp : val / exp <= 5 ? 2 * exp : 5 * exp
  return Math.ceil(val / step) * step
}

function _niceFloor(val) {
  if (val >= 0) return 0
  const abs = Math.abs(val)
  const exp = 10 ** Math.floor(Math.log10(abs))
  const step = abs / exp <= 2 ? exp : abs / exp <= 5 ? 2 * exp : 5 * exp
  return -Math.ceil(abs / step) * step
}

function buildCountYAxis(max, name = '数量/板高', position = 'left') {
  const axisStyle = getSentimentAxisStyle()
  return {
    type: 'value',
    name,
    min: 0,
    max,
    interval: max / 5,
    position,
    nameTextStyle: { color: axisStyle.nameColor, fontSize: 14, fontWeight: 700 },
    axisLine: buildSentimentAxisLine(axisStyle),
    axisTick: { show: true, lineStyle: { color: axisStyle.axisTickColor, width: 1.5 }, length: 5 },
    axisLabel: { color: axisStyle.nameColor, fontSize: 14, fontWeight: 600 },
    splitLine: { show: position === 'left', lineStyle: { type: 'dashed', color: axisStyle.splitLineColor, width: 1 } },
  }
}

function buildPercentYAxis(min, max, position = 'left') {
  const axisStyle = getSentimentAxisStyle()
  const span = Math.max(max - min, 1)
  return {
    type: 'value',
    name: position === 'right' ? '市场涨幅(%)' : '比率(%)',
    min,
    max,
    interval: span / 4,
    position,
    nameTextStyle: { color: axisStyle.nameColor, fontSize: 14, fontWeight: 700 },
    axisLine: buildSentimentAxisLine(axisStyle),
    axisTick: { show: true, lineStyle: { color: axisStyle.axisTickColor, width: 1.5 }, length: 5 },
    axisLabel: { color: axisStyle.nameColor, fontSize: 14, fontWeight: 600, formatter: '{value}%' },
    splitLine: { show: position === 'left', lineStyle: { type: 'dashed', color: axisStyle.splitLineColor, width: 1 } },
  }
}

function buildMarketYAxis(max, name = '涨跌家数', position = 'left') {
  const axisStyle = getSentimentAxisStyle()
  return {
    type: 'value',
    name: '涨跌家数',
    min: 0,
    max,
    interval: max / 4,
    position,
    nameTextStyle: { color: axisStyle.nameColor, fontSize: 14, fontWeight: 700 },
    axisLine: buildSentimentAxisLine(axisStyle),
    axisTick: { show: true, lineStyle: { color: axisStyle.axisTickColor, width: 1.5 }, length: 5 },
    axisLabel: {
      color: axisStyle.nameColor,
      fontSize: 14,
      fontWeight: 600,
      formatter: (v) => (v >= 1000 ? `${(v / 1000).toFixed(1)}k` : String(v)),
    },
    splitLine: { show: position === 'left', lineStyle: { type: 'dashed', color: axisStyle.splitLineColor, width: 1 } },
  }
}

function buildVolumeYAxis(max) {
  const axisStyle = getSentimentAxisStyle()
  return {
    type: 'value',
    name: '成交(千亿)',
    min: 0,
    max,
    interval: max / 4,
    position: 'left',
    nameTextStyle: { color: axisStyle.nameColor, fontSize: 14, fontWeight: 700 },
    axisLine: buildSentimentAxisLine(axisStyle),
    axisTick: { show: true, lineStyle: { color: axisStyle.axisTickColor, width: 1.5 }, length: 5 },
    axisLabel: { color: axisStyle.nameColor, fontSize: 14, fontWeight: 600 },
    splitLine: { show: true, lineStyle: { type: 'dashed', color: axisStyle.splitLineColor, width: 1 } },
  }
}

function buildXAxis(dates, { showLabel = true } = {}) {
  const axisStyle = getSentimentAxisStyle()
  return {
    type: 'category',
    data: dates,
    boundaryGap: true,
    axisLabel: {
      show: showLabel,
      rotate: showLabel ? 35 : 0,
      color: axisStyle.nameColor,
      fontSize: 13,
      fontWeight: 600,
      margin: 12,
      interval: Math.max(1, Math.floor(dates.length / 8)), // 强制显示约 8 个日期标签
      hideOverlap: true,
    },
    axisLine: buildSentimentAxisLine(axisStyle),
    axisTick: {
      show: showLabel,
      alignWithLabel: true,
      lineStyle: { color: axisStyle.axisTickColor, width: 1.5 },
      length: 6,
    },
  }
}

function buildTooltip(labelMap) {
  const t = getChartTheme()
  const axisStyle = getSentimentAxisStyle()
  return {
    trigger: 'axis',
    confine: true,
    axisPointer: {
      type: 'cross',
      crossStyle: { color: axisStyle.pointerColor, width: 1 },
      lineStyle: { color: axisStyle.pointerColor, type: 'dashed' },
    },
    backgroundColor: t.backgroundColor,
    borderColor: t.axisLineColor,
    borderWidth: 1,
    padding: [10, 14],
    textStyle: { color: t.textColor, fontSize: 13 },
    formatter(params) {
      if (!params?.length) return ''
      const date = params[0].axisValue
      let html = `<div style="font-weight:700;margin-bottom:6px;text-align:center;border-bottom:1px solid ${t.axisLineColor};padding-bottom:4px;">${date}</div>`
      params.forEach((param) => {
        const cfg = labelMap[param.seriesName]
        if (cfg) {
          html += `<div style="display:flex;justify-content:space-between;gap:16px;line-height:22px;min-width:160px;">
            <span style="color:${cfg.color};">${param.seriesName}</span>
            <span style="color:${cfg.color};font-weight:600;">${param.value}${cfg.suffix}</span>
          </div>`
        }
      })
      return html
    },
  }
}

function buildDataZoom(showSlider) {
  const zoom = [{ type: 'inside', xAxisIndex: 0, filterMode: 'none' }]
  if (showSlider) {
    zoom.push({
      type: 'slider',
      xAxisIndex: 0,
      height: 22,
      bottom: 16,
      borderColor: 'transparent',
      fillerColor: 'rgba(88, 166, 255, 0.15)',
      handleSize: '80%',
      showDetail: false,
      filterMode: 'none',
    })
  }
  return zoom
}

const countLabelMap = {
  涨停数: { color: cycleColors.upCount, suffix: '个' },
  跌停数: { color: cycleColors.downCount, suffix: '个' },
  连板数: { color: cycleColors.streakCount, suffix: '个' },
  高度板高度: { color: cycleColors.heightCount, suffix: '板' },
  炸板数: { color: cycleColors.brokenCount, suffix: '个' },
}

const rateLabelMap = {
  连板晋级率: { color: cycleColors.streakSuccessRate, suffix: '%' },
  炸板率: { color: cycleColors.brokenRate, suffix: '%' },
  市场涨幅: { color: cycleColors.marketUpRate, suffix: '%' },
}

const breadthLabelMap = {
  市场上涨数: { color: cycleColors.marketUpCount, suffix: '个' },
  市场下跌数: { color: cycleColors.marketDownCount, suffix: '个' },
  'SMA(5)市场上涨数': { color: cycleColors.sma5MarketUp, suffix: '个' },
  'XMA(5)市场下跌数': { color: cycleColors.xma5MarketDown, suffix: '个' },
}

const volumeLabelMap = {
  成交量: { color: cycleColors.volume, suffix: '千亿' },
}

/** 各图层字段映射（左右双轴分组，用于自适应 Y 轴） */
export const panelFieldMaps = {
  structure: {
    type: 'dualCount',
    left: { 涨停数: 'upCount', 跌停数: 'downCount', 炸板数: 'brokenCount' },
    right: { 连板数: 'streakCount', 高度板高度: 'heightCount' },
  },
  rate: {
    type: 'dualPercent',
    left: { 连板晋级率: 'streakSuccessRate', 炸板率: 'brokenRate' },
    right: { 市场涨幅: 'marketUpRate' },
  },
  breadth: {
    type: 'dualMarket',
    left: { 市场上涨数: 'marketUpCount', 市场下跌数: 'marketDownCount' },
    right: { 'SMA(5)市场上涨数': 'sma5MarketUp', 'XMA(5)市场下跌数': 'xma5MarketDown' },
  },
  volume: {
    type: 'volume',
    fields: { 成交量: 'volume' },
  },
}

function _activeKeysFromGroup(group, legendSelected) {
  const entries = Object.entries(group)
  if (!legendSelected || !Object.keys(legendSelected).length) {
    return entries.map(([, key]) => key)
  }
  const active = entries.filter(([name]) => legendSelected[name] !== false).map(([, key]) => key)
  return active.length ? active : entries.map(([, key]) => key)
}

function _boundsFromKeys(slice, keys, { ceilMin = 5, pad = 1.1 } = {}) {
  if (!keys.length) return ceilMin
  const max = _maxOf(keys.map((k) => slice.map((row) => row[k])))
  return _niceCeil(max * pad, Math.max(ceilMin, Math.ceil(max * 0.2) || ceilMin))
}

function _percentBoundsFromKeys(slice, keys) {
  if (!keys.length) return { min: 0, max: 10 }
  const lo = _minOf(keys.map((k) => slice.map((row) => row[k])))
  const hi = _maxOf(keys.map((k) => slice.map((row) => row[k])))
  const pad = Math.max((hi - lo) * 0.12, 1.5)
  return {
    min: lo >= 0 ? 0 : _niceFloor(lo - pad),
    max: _niceCeil(hi + pad, 5),
  }
}

/** 按可见区间 + 图例选中项计算单层 Y 轴范围 */
export function computePanelBounds(panelId, data, startIdx = 0, endIdx, legendSelected = null) {
  const d = data || []
  if (!d.length) {
    return {
      countLeftMax: 10, countRightMax: 5,
      pctLeftMin: 0, pctLeftMax: 10, pctRightMin: 0, pctRightMax: 5,
      marketLeftMax: 100, marketRightMax: 100, volMax: 5,
    }
  }
  const end = endIdx == null ? d.length - 1 : endIdx
  const slice = d.slice(Math.max(0, startIdx), Math.min(d.length - 1, end) + 1)
  const def = panelFieldMaps[panelId]

  if (def.type === 'dualCount') {
    return {
      countLeftMax: _boundsFromKeys(slice, _activeKeysFromGroup(def.left, legendSelected), { ceilMin: 10 }),
      countRightMax: _boundsFromKeys(slice, _activeKeysFromGroup(def.right, legendSelected), { ceilMin: 3 }),
    }
  }
  if (def.type === 'dualPercent') {
    const leftB = _percentBoundsFromKeys(slice, _activeKeysFromGroup(def.left, legendSelected))
    const rightB = _percentBoundsFromKeys(slice, _activeKeysFromGroup(def.right, legendSelected))
    return {
      pctLeftMin: leftB.min, pctLeftMax: leftB.max,
      pctRightMin: rightB.min, pctRightMax: rightB.max,
    }
  }
  if (def.type === 'dualMarket') {
    const leftKeys = _activeKeysFromGroup(def.left, legendSelected)
    const rightKeys = _activeKeysFromGroup(def.right, legendSelected)
    const leftMax = leftKeys.length ? _maxOf(leftKeys.map((k) => slice.map((row) => row[k]))) : 0
    const rightMax = rightKeys.length ? _maxOf(rightKeys.map((k) => slice.map((row) => row[k]))) : 0
    return {
      marketLeftMax: _niceCeil(leftMax * 1.08, Math.max(80, Math.ceil(leftMax * 0.15) || 80)),
      marketRightMax: _niceCeil(rightMax * 1.08, Math.max(80, Math.ceil(rightMax * 0.15) || 80)),
    }
  }
  if (def.type === 'volume') {
    return { volMax: _boundsFromKeys(slice, _activeKeysFromGroup(def.fields, legendSelected), { ceilMin: 5 }) }
  }
  return {}
}

export function getVisibleDataRange(chart, dataLength) {
  if (!chart || dataLength <= 0) return { start: 0, end: 0 }
  const opt = chart.getOption()
  const dzList = opt.dataZoom || []
  const dz = dzList.find((z) => z.xAxisIndex === 0 || z.xAxisIndex === '0') || dzList[0]
  if (!dz) return { start: 0, end: dataLength - 1 }

  let start = 0
  let end = dataLength - 1

  if (dz.startValue != null && dz.endValue != null) {
    const sv = dz.startValue
    const ev = dz.endValue
    if (typeof sv === 'number' && typeof ev === 'number') {
      start = sv
      end = ev
    } else {
      const cats = opt.xAxis?.[0]?.data || []
      start = Math.max(0, cats.indexOf(sv))
      end = cats.indexOf(ev)
      if (end < 0) end = dataLength - 1
    }
  } else {
    start = Math.floor(((dz.start ?? 0) / 100) * dataLength)
    end = Math.min(dataLength - 1, Math.ceil(((dz.end ?? 100) / 100) * dataLength) - 1)
  }

  start = Math.max(0, Math.min(start, dataLength - 1))
  end = Math.max(start, Math.min(end, dataLength - 1))
  return { start, end }
}

export function buildYAxisForPanel(panelId, bounds) {
  switch (panelId) {
    case 'structure':
      return [
        buildCountYAxis(bounds.countLeftMax ?? 10, '涨停/跌停/炸板', 'left'),
        buildCountYAxis(bounds.countRightMax ?? 5, '连板/板高', 'right'),
      ]
    case 'rate':
      return [
        buildPercentYAxis(bounds.pctLeftMin ?? 0, bounds.pctLeftMax ?? 10, 'left'),
        buildPercentYAxis(bounds.pctRightMin ?? 0, bounds.pctRightMax ?? 5, 'right'),
      ]
    case 'breadth':
      return [
        buildMarketYAxis(bounds.marketLeftMax ?? 100, '当日涨跌家数', 'left'),
        buildMarketYAxis(bounds.marketRightMax ?? 100, '均线家数', 'right'),
      ]
    case 'volume':
      return buildVolumeYAxis(bounds.volMax ?? 5)
    default:
      return buildCountYAxis(10)
  }
}

/** 根据当前缩放与图例刷新单层 Y 轴 */
export function refreshPanelYAxis(chart, panelId, data) {
  if (!chart || !data?.length) return
  const { start, end } = getVisibleDataRange(chart, data.length)
  const opt = chart.getOption()
  const selected = opt.legend?.[0]?.selected || {}
  const bounds = computePanelBounds(panelId, data, start, end, selected)
  chart.setOption({ yAxis: buildYAxisForPanel(panelId, bounds) }, { replaceMerge: ['yAxis'] })
}

/** 绑定 dataZoom / 图例切换时的 Y 轴自适应 */
export function bindAdaptiveYAxis(chart, panelId, getData) {
  const update = () => refreshPanelYAxis(chart, panelId, getData())

  chart.off('datazoom')
  chart.off('legendselectchanged')
  chart.on('datazoom', update)
  chart.on('legendselectchanged', update)
}

export function computeCycleBounds(data) {
  const s = computePanelBounds('structure', data)
  const r = computePanelBounds('rate', data)
  const b = computePanelBounds('breadth', data)
  const v = computePanelBounds('volume', data)
  return { ...s, ...r, ...b, ...v }
}

function baseChartOption({ dates, gridBottom, showXLabel, showSlider, legendData, dualAxis = false }) {
  return {
    backgroundColor: getSentimentChartBg(),
    grid: {
      top: 36,
      left: 52,
      right: dualAxis ? 56 : 24,
      bottom: gridBottom,
      containLabel: true,
    },
    xAxis: buildXAxis(dates, { showLabel: showXLabel }),
    dataZoom: buildDataZoom(showSlider),
    legend: sentimentLegend(legendData),
  }
}

export function buildStructureOption(data, bounds) {
  const dates = data.map((i) => i.date)
  return {
    ...baseChartOption({
      dates,
      gridBottom: 56,
      showXLabel: false,
      showSlider: false,
      legendData: ['涨停数', '跌停数', '炸板数', '连板数', '高度板高度'],
      dualAxis: true,
    }),
    tooltip: buildTooltip(countLabelMap),
    yAxis: buildYAxisForPanel('structure', bounds),
    series: [
      {
        name: '连板数',
        type: 'bar',
        yAxisIndex: 1,
        itemStyle: { color: cycleColors.streakCount, borderRadius: [3, 3, 0, 0] },
        data: data.map((i) => i.streakCount),
        barMaxWidth: 16,
      },
      {
        name: '高度板高度',
        type: 'bar',
        yAxisIndex: 1,
        itemStyle: { color: cycleColors.heightCount, borderRadius: [3, 3, 0, 0] },
        data: data.map((i) => i.heightCount),
        barMaxWidth: 16,
      },
      {
        name: '涨停数',
        type: 'line',
        yAxisIndex: 0,
        symbol: 'circle',
        symbolSize: 6,
        itemStyle: { color: cycleColors.upCount },
        lineStyle: { width: 2.5, color: cycleColors.upCount },
        data: data.map((i) => i.upCount),
        z: 3,
      },
      {
        name: '跌停数',
        type: 'line',
        yAxisIndex: 0,
        symbol: 'triangle',
        symbolSize: 5,
        itemStyle: { color: cycleColors.downCount },
        lineStyle: { width: 1.5, type: 'dashed', color: cycleColors.downCount },
        data: data.map((i) => i.downCount),
        z: 2,
      },
      {
        name: '炸板数',
        type: 'line',
        yAxisIndex: 0,
        symbol: 'diamond',
        symbolSize: 5,
        itemStyle: { color: cycleColors.brokenCount },
        lineStyle: { width: 1.5, type: 'dotted', color: cycleColors.brokenCount },
        data: data.map((i) => i.brokenCount),
        z: 2,
      },
    ],
  }
}

export function buildRateOption(data, bounds) {
  const dates = data.map((i) => i.date)
  return {
    ...baseChartOption({
      dates,
      gridBottom: 56,
      showXLabel: false,
      showSlider: false,
      legendData: ['连板晋级率', '炸板率', '市场涨幅'],
      dualAxis: true,
    }),
    tooltip: buildTooltip(rateLabelMap),
    yAxis: buildYAxisForPanel('rate', bounds),
    series: [
      {
        name: '连板晋级率',
        type: 'line',
        yAxisIndex: 0,
        symbol: 'circle',
        symbolSize: 4,
        itemStyle: { color: cycleColors.streakSuccessRate },
        lineStyle: { width: 2.5, color: cycleColors.streakSuccessRate },
        data: data.map((i) => i.streakSuccessRate),
      },
      {
        name: '炸板率',
        type: 'line',
        yAxisIndex: 0,
        symbol: 'circle',
        symbolSize: 4,
        itemStyle: { color: cycleColors.brokenRate },
        lineStyle: { width: 2, type: 'dashed', color: cycleColors.brokenRate },
        data: data.map((i) => i.brokenRate),
      },
      {
        name: '市场涨幅',
        type: 'line',
        yAxisIndex: 1,
        symbol: 'circle',
        symbolSize: 4,
        itemStyle: { color: cycleColors.marketUpRate },
        lineStyle: { width: 2, type: 'dotted', color: cycleColors.marketUpRate },
        areaStyle: { color: cycleColors.marketUpRate, opacity: 0.08 },
        data: data.map((i) => i.marketUpRate),
      },
    ],
  }
}

export function buildBreadthOption(data, bounds) {
  const dates = data.map((i) => i.date)
  return {
    ...baseChartOption({
      dates,
      gridBottom: 56,
      showXLabel: false,
      showSlider: false,
      legendData: ['市场上涨数', '市场下跌数', 'SMA(5)市场上涨数', 'XMA(5)市场下跌数'],
      dualAxis: true,
    }),
    tooltip: buildTooltip(breadthLabelMap),
    yAxis: buildYAxisForPanel('breadth', bounds),
    series: [
      {
        name: '市场上涨数',
        type: 'line',
        yAxisIndex: 0,
        symbol: 'none',
        itemStyle: { color: cycleColors.marketUpCount },
        lineStyle: { width: 1.5, color: cycleColors.marketUpCount },
        areaStyle: { color: cycleColors.marketUpCount, opacity: 0.18 },
        data: data.map((i) => i.marketUpCount),
        z: 1,
      },
      {
        name: '市场下跌数',
        type: 'line',
        yAxisIndex: 0,
        symbol: 'none',
        itemStyle: { color: cycleColors.marketDownCount },
        lineStyle: { width: 1.5, color: cycleColors.marketDownCount },
        areaStyle: { color: cycleColors.marketDownCount, opacity: 0.18 },
        data: data.map((i) => i.marketDownCount),
        z: 1,
      },
      {
        name: 'SMA(5)市场上涨数',
        type: 'line',
        yAxisIndex: 1,
        symbol: 'none',
        itemStyle: { color: cycleColors.sma5MarketUp },
        lineStyle: { width: 2.5, color: cycleColors.sma5MarketUp },
        data: data.map((i) => i.sma5MarketUp),
        z: 3,
      },
      {
        name: 'XMA(5)市场下跌数',
        type: 'line',
        yAxisIndex: 1,
        symbol: 'none',
        itemStyle: { color: cycleColors.xma5MarketDown },
        lineStyle: { width: 2, type: 'dashed', color: cycleColors.xma5MarketDown },
        data: data.map((i) => i.xma5MarketDown),
        z: 3,
      },
    ],
  }
}

export function buildVolumeOption(data, bounds) {
  const dates = data.map((i) => i.date)
  return {
    ...baseChartOption({
      dates,
      gridBottom: 84,
      showXLabel: true,
      showSlider: true,
      legendData: ['成交量'],
    }),
    tooltip: buildTooltip(volumeLabelMap),
    yAxis: buildVolumeYAxis(bounds.volMax),
    series: [
      {
        name: '成交量',
        type: 'bar',
        itemStyle: { color: cycleColors.volume, opacity: 0.55, borderRadius: [2, 2, 0, 0] },
        barMaxWidth: 16,
        data: data.map((i) => i.volume),
      },
    ],
  }
}

export const cycleOptionBuilders = {
  structure: buildStructureOption,
  rate: buildRateOption,
  breadth: buildBreadthOption,
  volume: buildVolumeOption,
}
