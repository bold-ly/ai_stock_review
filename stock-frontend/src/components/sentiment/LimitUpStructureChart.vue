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
  sentimentTooltip,
  sentimentGrid,
  setupSentimentChart,
  wrapSentimentOption,
} from './chartCommon'

const props = defineProps({
  data: {
    type: Object,
    default: () => ({})
  }
})

const chartRef = ref(null)
const chartInstance = shallowRef(null)

const COLOR_MAX_BOARD = '#d500f9'
const COLOR_BOOM_RATE = '#00e676'

const seriesConfigs = [
  { name: '涨停家数', key: 'limitUpCounts', type: 'bar', yAxisIndex: 0, color: '#e53935' },
  { name: '跌停家数(线)', key: 'limitDownCounts', type: 'line', yAxisIndex: 0, color: '#4fc3f7', lineWidth: 2 },
  { name: '最高连板', key: 'maxBoards', type: 'line', yAxisIndex: 1, color: COLOR_MAX_BOARD, lineType: 'dashed' },
  { name: '炸板率%', key: 'boomRates', type: 'line', yAxisIndex: 1, color: COLOR_BOOM_RATE, lineWidth: 2.5 },
]

const getAxisMax = (selected) => {
  const maxByAxis = { 0: 0, 1: 0 }
  seriesConfigs.forEach(cfg => {
    if (selected && !selected[cfg.name]) return
    const vals = (props.data[cfg.key] || []).filter(v => v != null)
    if (vals.length) {
      const m = Math.max(...vals)
      if (m > (maxByAxis[cfg.yAxisIndex] || 0)) maxByAxis[cfg.yAxisIndex] = m
    }
  })
  return {
    0: Math.max(10, Math.ceil((maxByAxis[0] || 10) * 1.15)),
    1: Math.max(5, Math.ceil((maxByAxis[1] || 5) * 1.2)),
  }
}

const renderChart = () => {
  if (!chartRef.value) return
  if (!chartInstance.value) {
    chartInstance.value = echarts.init(chartRef.value)
  }

  if (!props.data?.dates?.length) {
    chartInstance.value.clear()
    return
  }

  const axisMax = getAxisMax(null)

  chartInstance.value.setOption(wrapSentimentOption({
    tooltip: sentimentTooltip(),
    legend: sentimentLegend(['涨停家数', '最高连板', '炸板率%', '跌停家数(线)'], {
      selected: seriesConfigs.reduce((acc, cfg) => { acc[cfg.name] = true; return acc }, {}),
    }),
    grid: sentimentGrid(),
    xAxis: sentimentXAxis(props.data.dates),
    yAxis: [
      sentimentYAxis({ name: '家数', position: 'left', min: 0, max: axisMax[0] }),
      sentimentYAxis({ name: '高度 / 比率(%)', position: 'right', min: 0, max: axisMax[1] }),
    ],
    series: [
      { name: '涨停家数', type: 'bar', yAxisIndex: 0, data: props.data.limitUpCounts, itemStyle: { color: '#e53935' }, barMaxWidth: 28 },
      { name: '跌停家数(线)', type: 'line', yAxisIndex: 0, data: props.data.limitDownCounts, itemStyle: { color: '#4fc3f7' }, lineStyle: { width: 2 } },
      { name: '最高连板', type: 'line', yAxisIndex: 1, data: props.data.maxBoards, itemStyle: { color: COLOR_MAX_BOARD }, lineStyle: { type: 'dashed', width: 2.5, color: COLOR_MAX_BOARD }, symbol: 'circle', symbolSize: 6 },
      { name: '炸板率%', type: 'line', yAxisIndex: 1, data: props.data.boomRates, itemStyle: { color: COLOR_BOOM_RATE }, lineStyle: { width: 2.5, color: COLOR_BOOM_RATE }, symbol: 'diamond', symbolSize: 7 },
    ],
  }), true)

  chartInstance.value.off('legendselectchanged')
  chartInstance.value.on('legendselectchanged', (e) => {
    const newMax = getAxisMax(e.selected)
    chartInstance.value.setOption({ yAxis: [{ max: newMax[0] }, { max: newMax[1] }] })
  })
}

watch(() => props.data, () => renderAndResize(), { deep: true })

const { renderAndResize } = setupSentimentChart(chartRef, () => chartInstance.value, renderChart)
</script>

<style scoped>
.sentiment-chart-root {
  width: 100%;
  height: 420px;
  min-height: 420px;
  border-radius: 8px;
}
</style>
