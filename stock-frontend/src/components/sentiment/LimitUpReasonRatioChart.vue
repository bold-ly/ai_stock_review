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
    type: 'line',
    smooth: true,
    stack: 'Total',
    areaStyle: {},
    emphasis: { focus: 'series' },
    data: item.data
  }))

  const legendData = (props.data.series || []).map(item => item.name)

  const option = {
    color: [
      '#ff4d4f', '#ff9f40', '#ffc53d', '#a0d911', '#36cfc9', 
      '#40a9ff', '#9254de', '#f759ab', '#b3e19d', '#722ed1', 
      '#69c0ff', '#ff9c6e', '#d3adf7', '#ffadd2', '#87e8de'
    ],
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross', label: { backgroundColor: '#6a7985' } },
      formatter: function (params) {
        let res = `<div>${params[0].axisValue}</div>`
        params.forEach(param => {
          const val = Number(param.value).toFixed(2)
          res += `<div>${param.marker} ${param.seriesName}: ${val}%</div>`
        })
        return res
      }
    },
    legend: {
      data: legendData,
      bottom: 0,
      type: 'scroll'
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '15%',
      containLabel: true
    },
    xAxis: [
      {
        type: 'category',
        boundaryGap: false,
        data: props.data.dates,
        axisLabel: { rotate: 45 }
      }
    ],
    yAxis: [
      {
        type: 'value',
        name: '占比',
        max: 100,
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
