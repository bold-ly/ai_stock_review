<template>
  <div class="sentiment-chart-root sentiment-chart-root--sm" ref="chartRef"></div>
</template>

<script setup>
import { ref, watch, shallowRef } from 'vue'
import * as echarts from 'echarts'
import {
  sentimentXAxis,
  sentimentYAxis,
  sentimentLegend,
  sentimentStackedTooltip,
  formatMultiSeriesTooltip,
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

const palette = [
  '#ff4d4f', '#ff9f40', '#ffc53d', '#a0d911', '#36cfc9',
  '#40a9ff', '#9254de', '#f759ab', '#b3e19d', '#722ed1',
  '#69c0ff', '#ff9c6e', '#d3adf7', '#ffadd2', '#87e8de',
]

const renderChart = () => {
  if (!chartRef.value) return
  if (!chartInstance.value) {
    chartInstance.value = echarts.init(chartRef.value)
  }

  if (!props.data?.dates?.length) {
    chartInstance.value.clear()
    return
  }

  const series = (props.data.series || []).map(item => ({
    name: item.name,
    type: 'line',
    smooth: true,
    stack: 'Total',
    areaStyle: { opacity: 0.35 },
    emphasis: { focus: 'series' },
    data: item.data,
  }))

  const legendData = (props.data.series || []).map(item => item.name)

  chartInstance.value.setOption(wrapSentimentOption({
    color: palette,
    tooltip: sentimentStackedTooltip({
      axisPointer: { type: 'cross', label: { backgroundColor: '#6a7985' } },
      formatter: (params) => formatMultiSeriesTooltip(params, { unit: '%', columns: 2, minValue: 0.01 }),
    }),
    legend: sentimentLegend(legendData),
    grid: sentimentGrid({ bottom: '26%', top: '10%' }),
    xAxis: sentimentXAxis(props.data.dates, { boundaryGap: false }),
    yAxis: sentimentYAxis({ name: '占比', max: 100, axisLabel: { formatter: '{value}%' } }),
    series,
  }), true)
}

watch(() => props.data, () => renderAndResize(), { deep: true })

const { renderAndResize } = setupSentimentChart(chartRef, () => chartInstance.value, renderChart)
</script>

<style scoped>
.sentiment-chart-root {
  width: 100%;
  height: 380px;
  min-height: 380px;
  border-radius: 8px;
}
</style>
