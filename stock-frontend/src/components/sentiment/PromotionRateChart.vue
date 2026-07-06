<template>
  <div class="sentiment-chart-root" ref="chartRef"></div>
</template>

<script setup>
import { ref, watch, shallowRef } from 'vue'
import * as echarts from 'echarts'
import {
  sentimentXAxis,
  sentimentYAxis,
  sentimentLegend,
  sentimentStackedTooltip,
  sentimentGrid,
  setupSentimentChart,
  wrapSentimentOption,
} from './chartCommon'

const props = defineProps({
  data: {
    type: Array,
    default: () => []
  }
})

const chartRef = ref(null)
const chartInstance = shallowRef(null)

const seriesConfigs = [
  { name: '1→2板', key: 'rate1to2', color: '#409eff' },
  { name: '2→3板', key: 'rate2to3', color: '#f56c6c' },
  { name: '3→4板', key: 'rate3to4', color: '#9c27b0' },
  { name: '4→5板', key: 'rate4to5', color: '#00bcd4' },
  { name: '5→6板', key: 'rate5to6', color: '#67c23a' },
  { name: '6→7板以上', key: 'rate6to7', color: '#3f51b5' },
  { name: '平均晋级率', key: 'avgRate', color: '#e6a23c', thick: true },
]

function niceCeil(val, minVal = 10) {
  if (!val || val <= 0) return minVal
  const exp = 10 ** Math.floor(Math.log10(val))
  const step = val / exp <= 2 ? exp : val / exp <= 5 ? 2 * exp : 5 * exp
  return Math.max(minVal, Math.ceil(val / step) * step)
}

function isLegendSelected(selected, name) {
  if (!selected || !Object.keys(selected).length) return true
  return selected[name] !== false
}

/** 按当前图例选中项计算 Y 轴范围 */
function computeYAxisBounds(selected = null) {
  let maxVal = 0
  let hasActive = false

  seriesConfigs.forEach((cfg) => {
    if (!isLegendSelected(selected, cfg.name)) return
    hasActive = true
    const vals = props.data
      .map((d) => d.rates?.[cfg.key])
      .filter((v) => v != null && Number.isFinite(Number(v)))
      .map(Number)
    if (vals.length) {
      maxVal = Math.max(maxVal, ...vals)
    }
  })

  if (!hasActive) {
    return { max: 20, interval: 4 }
  }
  if (maxVal <= 0) {
    return { max: 10, interval: 2 }
  }

  const padded = Math.min(100, maxVal * 1.12)
  const floor = Math.max(8, Math.ceil(maxVal * 0.2) || 8)
  const max = niceCeil(padded, floor)
  return { max, interval: max / 5 }
}

function buildPromotionYAxis(bounds) {
  return sentimentYAxis({
    name: '晋级率 (%)',
    max: bounds.max,
    min: 0,
    interval: bounds.interval,
  })
}

function refreshYAxis(selected = null) {
  if (!chartInstance.value) return
  const bounds = computeYAxisBounds(selected)
  chartInstance.value.setOption(
    { yAxis: buildPromotionYAxis(bounds) },
    { replaceMerge: ['yAxis'] },
  )
}

function bindLegendAdaptiveYAxis() {
  if (!chartInstance.value) return
  chartInstance.value.off('legendselectchanged')
  chartInstance.value.on('legendselectchanged', (e) => {
    refreshYAxis(e.selected)
  })
}

function formatPromotionTooltip(params) {
  if (!params?.length) return ''
  const date = params[0].axisValue
  const fullData = props.data.find((d) => d.date === date)

  const rateRows = params.map((param) => {
    const val = param.value ?? '-'
    const text = val === '-' ? '-' : `${val}%`
    return `<div style="line-height:20px;font-size:13px;white-space:nowrap;">${param.marker} ${param.seriesName}: <b>${text}</b></div>`
  }).join('')

  let detailBlock = '<div style="color:#999;font-size:12px;">暂无分布数据</div>'
  if (fullData?.details) {
    detailBlock = Object.keys(fullData.details).map((key) => (
      `<div style="line-height:20px;font-size:13px;white-space:nowrap;">${key}: <b>${fullData.details[key]}只</b></div>`
    )).join('')
  }

  return `<div style="font-weight:700;margin-bottom:8px;font-size:14px;">${date}</div>
    <div style="display:flex;gap:14px;align-items:flex-start;">
      <div style="flex:1;min-width:118px;">
        <div style="font-weight:700;margin-bottom:4px;font-size:13px;">晋级率</div>
        ${rateRows}
      </div>
      <div style="width:1px;align-self:stretch;background:rgba(128,128,128,0.45);flex-shrink:0;"></div>
      <div style="flex:1;min-width:118px;">
        <div style="font-weight:700;margin-bottom:4px;font-size:13px;">当日板数分布</div>
        ${detailBlock}
      </div>
    </div>`
}

const renderChart = () => {
  if (!chartRef.value) return
  if (!chartInstance.value) {
    chartInstance.value = echarts.init(chartRef.value)
  }

  if (!props.data?.length) {
    chartInstance.value.clear()
    return
  }

  const xAxisData = props.data.map((item) => item.date)
  const yBounds = computeYAxisBounds()

  const series = seriesConfigs.map((cfg) => {
    const s = {
      name: cfg.name,
      type: 'line',
      smooth: true,
      data: props.data.map((d) => d.rates?.[cfg.key]),
      itemStyle: { color: cfg.color },
      label: { show: false },
      z: cfg.thick ? 4 : 2,
    }
    if (cfg.thick) {
      s.lineStyle = { width: 3, color: cfg.color }
      s.symbol = 'circle'
      s.symbolSize = 7
    } else {
      s.lineStyle = { width: 2, color: cfg.color }
      s.symbol = 'circle'
      s.symbolSize = 5
    }
    return s
  })

  chartInstance.value.setOption(wrapSentimentOption({
    tooltip: sentimentStackedTooltip({
      formatter: formatPromotionTooltip,
    }),
    legend: sentimentLegend(seriesConfigs.map((c) => c.name), {
      icon: 'circle',
      selected: seriesConfigs.reduce((acc, cfg) => { acc[cfg.name] = true; return acc }, {}),
    }),
    grid: sentimentGrid({ top: '10%', bottom: '22%', left: '4%', right: '4%' }),
    xAxis: sentimentXAxis(xAxisData, { boundaryGap: false, axisLabel: { rotate: 35 } }),
    yAxis: buildPromotionYAxis(yBounds),
    series,
  }), true)

  bindLegendAdaptiveYAxis()
}

watch(() => props.data, () => renderAndResize(), { deep: true })

const { renderAndResize } = setupSentimentChart(chartRef, () => chartInstance.value, renderChart)
</script>

<style scoped>
.sentiment-chart-root {
  width: 100%;
  height: 440px;
  min-height: 440px;
  border-radius: 8px;
}
</style>
