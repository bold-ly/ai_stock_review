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

  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' }
    },
    legend: {
      data: ['涨停家数', '最高连板', '炸板率%', '跌停家数(线)'],
      bottom: 0
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '10%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: props.data.dates,
      axisLabel: {
        rotate: 45
      }
    },
    yAxis: [
      {
        type: 'value',
        name: '家数/高度',
        position: 'left'
      },
      {
        type: 'value',
        name: '炸板率%',
        position: 'right',
        axisLabel: {
          formatter: '{value}%'
        }
      }
    ],
    series: [
      {
        name: '涨停家数',
        type: 'bar',
        data: props.data.limitUpCounts,
        itemStyle: { color: '#e53935' }
      },
      {
        name: '跌停家数(线)',
        type: 'line',
        data: props.data.limitDownCounts,
        itemStyle: { color: '#4fc3f7' },
        lineStyle: { width: 2 }
      },
      {
        name: '炸板率%',
        type: 'line',
        yAxisIndex: 1,
        data: props.data.boomRates,
        itemStyle: { color: '#ffb300' },
        lineStyle: { width: 2 }
      },
      {
        name: '最高连板',
        type: 'line',
        data: props.data.maxBoards,
        itemStyle: { color: '#ff9800' },
        lineStyle: { type: 'dashed' }
      }
    ]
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
