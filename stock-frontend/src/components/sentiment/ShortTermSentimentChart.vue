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
  wrapSentimentOption,
  setupSentimentChart,
} from './chartCommon'

const props = defineProps({
  data: {
    type: Array,
    default: () => []
  }
})

const chartRef = ref(null)
const chartInstance = shallowRef(null)

const COLORS = {
  sealAmount: '#26C6DA',
  earnEffect: '#E6A23C',
  dumpFactor: '#D84315',
  supportLine: '#409EFF',
}

const seriesConfigs = [
  {
    name: '封板金额',
    key: 'sealAmount',
    type: 'bar',
    yAxisIndex: 1,
    color: COLORS.sealAmount,
    opacity: 0.72,
    barMaxWidth: 28,
  },
  {
    name: '挣钱效应',
    key: 'earnEffect',
    type: 'line',
    yAxisIndex: 0,
    color: COLORS.earnEffect,
    symbol: 'circle',
    width: 2.5,
  },
  {
    name: '砸盘系数',
    key: 'dumpFactor',
    type: 'line',
    yAxisIndex: 0,
    color: COLORS.dumpFactor,
    symbol: 'triangle',
    width: 2.5,
  },
  {
    name: '辅助线',
    key: 'supportLine',
    type: 'line',
    yAxisIndex: 0,
    color: COLORS.supportLine,
    symbol: 'diamond',
    width: 2,
  },
]

function niceCeil(val, minVal = 10) {
  if (!val || val <= 0) return minVal
  const exp = 10 ** Math.floor(Math.log10(val))
  const step = val / exp <= 2 ? exp : val / exp <= 5 ? 2 * exp : 5 * exp
  return Math.max(minVal, Math.ceil(val / step) * step)
}

const getAxisMax = (selected) => {
  const maxByAxis = { 0: 0, 1: 0 }
  seriesConfigs.forEach((cfg) => {
    if (selected && !selected[cfg.name]) return
    const vals = props.data.map((d) => d[cfg.key]).filter((v) => v != null)
    if (vals.length) {
      const m = Math.max(...vals)
      if (m > (maxByAxis[cfg.yAxisIndex] || 0)) maxByAxis[cfg.yAxisIndex] = m
    }
  })
  return {
    0: niceCeil((maxByAxis[0] || 8) * 1.15, 8),
    1: niceCeil((maxByAxis[1] || 50) * 1.12, 50),
  }
}

const buildYAxes = (axisMax) => [
  sentimentYAxis({
    position: 'left',
    name: '情绪系数',
    max: axisMax[0],
    min: 0,
    interval: axisMax[0] / 5,
  }),
  sentimentYAxis({
    position: 'right',
    name: '封板金额(亿)',
    max: axisMax[1],
    min: 0,
    interval: axisMax[1] / 4,
    splitLine: { show: false },
    nameTextStyle: { align: 'left' },
    axisLabel: {
      show: true,
      formatter: (v) => String(Math.round(v)),
    },
  }),
]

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
  const axisMax = getAxisMax(null)

  const series = seriesConfigs.map((cfg) => {
    const s = {
      name: cfg.name,
      type: cfg.type,
      yAxisIndex: cfg.yAxisIndex,
      data: props.data.map((d) => d[cfg.key]),
      itemStyle: { color: cfg.color },
      label: { show: false },
      z: cfg.type === 'bar' ? 1 : 3,
    }
    if (cfg.type === 'bar') {
      s.itemStyle = { ...s.itemStyle, opacity: cfg.opacity, borderRadius: [3, 3, 0, 0] }
      s.barMaxWidth = cfg.barMaxWidth
    } else {
      s.smooth = true
      s.symbol = cfg.symbol || 'circle'
      s.symbolSize = 7
      s.lineStyle = { width: cfg.width || 2, color: cfg.color }
    }
    return s
  })

  chartInstance.value.setOption(wrapSentimentOption({
    tooltip: sentimentTooltip(),
    legend: sentimentLegend(
      ['挣钱效应', '砸盘系数', '辅助线', '封板金额'],
      {
        selected: seriesConfigs.reduce((acc, cfg) => { acc[cfg.name] = true; return acc }, {}),
        data: [
          { name: '挣钱效应', icon: 'path://M0,5 L10,5 L10,7 L0,7 Z', itemStyle: { color: COLORS.earnEffect } },
          { name: '砸盘系数', icon: 'path://M0,5 L10,5 L10,7 L0,7 Z', itemStyle: { color: COLORS.dumpFactor } },
          { name: '辅助线', icon: 'path://M0,5 L10,5 L10,7 L0,7 Z', itemStyle: { color: COLORS.supportLine } },
          { name: '封板金额', icon: 'rect', itemStyle: { color: COLORS.sealAmount } },
        ],
      }
    ),
    grid: sentimentGrid({ top: '14%', bottom: '14%', right: '6%', left: '4%' }),
    xAxis: sentimentXAxis(xAxisData),
    yAxis: buildYAxes(axisMax),
    series,
  }), true)

  chartInstance.value.off('legendselectchanged')
  chartInstance.value.on('legendselectchanged', (e) => {
    const newMax = getAxisMax(e.selected)
    chartInstance.value.setOption({ yAxis: buildYAxes(newMax) })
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
