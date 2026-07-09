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

const renderChart = () => {
  if (!chartRef.value) return
  if (!chartInstance.value) {
    chartInstance.value = echarts.init(chartRef.value)
  }

  if (!props.data?.dates?.length) {
    chartInstance.value.clear()
    return
  }

  chartInstance.value.setOption(wrapSentimentOption({
    tooltip: sentimentTooltip({
      formatter(params) {
        let res = `<div style="font-weight:700;margin-bottom:6px;">${params[0].axisValue}</div>`
        params.forEach(param => {
          const val = Number(param.value).toFixed(2)
          res += `<div style="line-height:22px;font-size:14px;">${param.marker} ${param.seriesName}: ${val}%</div>`
        })
        return res
      },
    }),
    legend: sentimentLegend(['昨涨停今均%', '一进二成功率%', '二进三成功率%']),
    grid: sentimentGrid(),
    xAxis: sentimentXAxis(props.data.dates),
    yAxis: [
      sentimentYAxis({ name: '成功率%', position: 'right', axisLabel: { formatter: '{value}%' } }),
      sentimentYAxis({ name: '均率%', position: 'left', axisLabel: { formatter: '{value}%' } }),
    ],
    series: [
      { name: '昨涨停今均%', type: 'line', yAxisIndex: 1, data: props.data.avgYields, itemStyle: { color: '#8e24aa' }, lineStyle: { width: 2 } },
      { name: '一进二成功率%', type: 'line', data: props.data.oneToTwoRates, itemStyle: { color: '#00acc1' }, lineStyle: { width: 2 } },
      { name: '二进三成功率%', type: 'line', data: props.data.twoToThreeRates, itemStyle: { color: '#fb8c00' }, lineStyle: { width: 2 } },
    ],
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
