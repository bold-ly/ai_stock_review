<template>
  <div ref="chartRef" style="width: 100%; height: 100%;"></div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  data: {
    type: Object,
    default: () => ({})
  }
})

const chartRef = ref(null)
let chartInstance = null
let resizeObserver = null

const initChart = () => {
  if (!chartRef.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }
  
  if (!props.data || !props.data.dates) {
    chartInstance.clear()
    return
  }

  const series = (props.data.series || []).map(item => ({
    name: item.name,
    type: 'bar',
    stack: 'Ad',
    emphasis: { focus: 'series' },
    data: item.data
  }))

  series.push({
    name: '机构净额偏向',
    type: 'line',
    yAxisIndex: 1,
    data: props.data.institutionBias,
    itemStyle: { color: '#8e24aa' },
    lineStyle: { width: 2 }
  })

  const legendData = (props.data.series || []).map(item => item.name).concat(['机构净额偏向'])

  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' }
    },
    legend: {
      data: legendData,
      top: 0,
      type: 'scroll'
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '10%',
      containLabel: true
    },
    xAxis: [
      {
        type: 'category',
        data: props.data.dates,
        axisLabel: { rotate: 45 }
      }
    ],
    yAxis: [
      {
        type: 'value',
        name: '亿元'
      },
      {
        type: 'value',
        name: '偏向%',
        position: 'right',
        axisLabel: { formatter: '{value}%' }
      }
    ],
    series: series
  }

  chartInstance.setOption(option)
}

watch(() => props.data, () => {
  initChart()
}, { deep: true })

onMounted(() => {
  initChart()
  resizeObserver = new ResizeObserver(() => {
    if (chartInstance) chartInstance.resize()
  })
  if (chartRef.value) {
    resizeObserver.observe(chartRef.value)
  }
})

onUnmounted(() => {
  if (resizeObserver) resizeObserver.disconnect()
  if (chartInstance) chartInstance.dispose()
})
</script>
