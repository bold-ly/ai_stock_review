<template>
  <div class="chart-container" ref="chartRef"></div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch, shallowRef } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  data: {
    type: Array,
    default: () => []
  }
})

const chartRef = ref(null)
const chartInstance = shallowRef(null)

const renderChart = () => {
  if (!chartRef.value) return
  if (!chartInstance.value) {
    chartInstance.value = echarts.init(chartRef.value)
  }

  const xAxisData = props.data.map(item => item.date)
  
  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' }
    },
    legend: {
      bottom: 0,
      data: [
        { name: '挣钱效应', icon: 'path://M0,5 L10,5 L10,7 L0,7 Z', itemStyle: { color: '#e6a23c' } },
        { name: '砸盘系数', icon: 'path://M0,5 L10,5 L10,7 L0,7 Z', itemStyle: { color: '#f56c6c' } },
        { name: '辅助线', icon: 'path://M0,5 L10,5 L10,7 L0,7 Z', itemStyle: { color: '#409eff' } },
        { name: '封板金额', icon: 'rect', itemStyle: { color: '#ff69b4' } }
      ],
      textStyle: { fontSize: 12 }
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '12%',
      top: '15%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: xAxisData,
      axisLabel: {
        rotate: 45,
        color: '#666'
      },
      axisLine: { lineStyle: { color: '#ddd' } },
      axisTick: { alignWithLabel: true }
    },
    yAxis: [
      {
        type: 'value',
        position: 'left',
        max: 24,
        interval: 6,
        splitLine: { show: true, lineStyle: { type: 'dashed', color: '#eee' } },
        axisLine: { show: true, lineStyle: { color: '#ccc' } },
        axisLabel: { color: '#666' }
      },
      {
        type: 'value',
        position: 'right',
        splitLine: { show: false },
        axisLine: { show: false },
        axisLabel: { show: false }
      }
    ],
    series: [
      {
        name: '封板金额',
        type: 'bar',
        yAxisIndex: 1, 
        itemStyle: { color: '#ff69b4', opacity: 0.8 },
        barMaxWidth: 30,
        label: { show: true, position: 'top', color: '#f56c6c' },
        data: props.data.map(item => item.sealAmount)
      },
      {
        name: '挣钱效应',
        type: 'line',
        symbol: 'circle',
        symbolSize: 6,
        itemStyle: { color: '#e6a23c' },
        lineStyle: { width: 2 },
        data: props.data.map(item => item.earnEffect),
        label: { show: true, color: '#e6a23c', position: 'top', formatter: (p) => p.value || '' }
      },
      {
        name: '砸盘系数',
        type: 'line',
        symbol: 'triangle',
        symbolSize: 6,
        itemStyle: { color: '#f56c6c' },
        lineStyle: { width: 2 },
        data: props.data.map(item => item.dumpFactor),
        label: { show: true, color: '#f56c6c', position: 'top', formatter: (p) => p.value || '' }
      },
      {
        name: '辅助线',
        type: 'line',
        symbol: 'diamond',
        symbolSize: 6,
        itemStyle: { color: '#409eff' },
        lineStyle: { width: 2 },
        data: props.data.map(item => item.supportLine),
        label: { show: true, color: '#409eff', position: 'top', formatter: (p) => p.value || '' }
      }
    ]
  }

  chartInstance.value.setOption(option)
}

watch(() => props.data, () => {
  renderChart()
}, { deep: true })

const handleResize = () => {
  if (chartInstance.value) {
    chartInstance.value.resize()
  }
}

onMounted(() => {
  renderChart()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  if (chartInstance.value) {
    chartInstance.value.dispose()
    chartInstance.value = null
  }
})
</script>

<style scoped>
.chart-container {
  width: 100%;
  height: 100%;
}
</style>
