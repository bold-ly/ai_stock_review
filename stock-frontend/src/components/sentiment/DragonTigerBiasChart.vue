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

  const series = (props.data.series || []).map(item => ({
    name: item.name,
    type: 'bar',
    stack: 'Ad',
    emphasis: { focus: 'series' },
    data: item.data,
    barMaxWidth: 24,
  }))

  series.push({
    name: '机构净额偏向',
    type: 'line',
    yAxisIndex: 1,
    data: props.data.institutionBias,
    itemStyle: { color: '#8e24aa' },
    lineStyle: { width: 2 },
  })

  const legendData = (props.data.series || []).map(item => item.name).concat(['机构净额偏向'])

  chartInstance.value.setOption(wrapSentimentOption({
    tooltip: sentimentTooltip({
      axisPointer: { type: 'shadow' },
      formatter(params) {
        if (!params?.length) return ''
        const date = params[0].axisValue
        let html = `<div style="font-weight:700;margin-bottom:6px;">${date}</div>`
        params.forEach(param => {
          const val = param.value
          if (val !== 0 && val != null) {
            const displayVal = param.seriesName === '机构净额偏向'
              ? `${Number(val).toFixed(2)}%`
              : `${Number(val).toFixed(2)} 亿`
            html += `<div style="line-height:22px;font-size:14px;">${param.marker} ${param.seriesName}: ${displayVal}</div>`
          }
        })
        if (!html.includes('line-height')) {
          html += '<div style="font-size:13px;opacity:0.8;">当日无显著数据</div>'
        }
        return html
      },
    }),
    legend: sentimentLegend(legendData),
    grid: sentimentGrid({ bottom: '26%', top: '10%' }),
    xAxis: sentimentXAxis(props.data.dates),
    yAxis: [
      sentimentYAxis({ name: '亿元' }),
      sentimentYAxis({ name: '偏向%', position: 'right', axisLabel: { formatter: '{value}%' } }),
    ],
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
