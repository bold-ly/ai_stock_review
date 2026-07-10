<template>
  <div class="panel-card theme-compare">
    <div class="panel-header">
      <el-icon class="panel-icon" color="#E6A23C"><DataAnalysis /></el-icon>
      同题材晋级对比
    </div>
    
    <div class="chart-container" ref="chartRef"></div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch, onBeforeUnmount } from 'vue'
import { DataAnalysis } from '@element-plus/icons-vue'
import * as echarts from 'echarts'

const props = defineProps({
  data: {
    type: Array,
    default: () => []
  }
})

const chartRef = ref(null)
let chart = null

function initChart() {
  if (!chartRef.value || !props.data) return
  if (!chart) chart = echarts.init(chartRef.value)
  
  const xData = props.data.map(item => item.name)
  const yData = props.data.map(item => item.score)

  const option = {
    grid: {
      left: '3%',
      right: '3%',
      bottom: '5%',
      top: '15%',
      containLabel: true
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' }
    },
    xAxis: {
      type: 'category',
      data: xData,
      axisLabel: {
        interval: 0,
        rotate: 30,
        color: '#909399',
        fontSize: 10
      },
      axisTick: { show: false },
      axisLine: { lineStyle: { color: '#ebeef5' } }
    },
    yAxis: {
      type: 'value',
      splitLine: {
        lineStyle: { type: 'dashed', color: '#ebeef5' }
      },
      axisLabel: { show: false },
      axisLine: { show: false },
      axisTick: { show: false }
    },
    series: [{
      type: 'bar',
      barWidth: 20,
      data: yData,
      itemStyle: { color: '#D32F2F' }, // 深红色
      label: {
        show: true,
        position: 'top',
        color: '#303133',
        fontSize: 11,
        fontWeight: 'bold'
      }
    }]
  }
  
  chart.setOption(option)
}

watch(() => props.data, initChart, { deep: true })

onMounted(() => {
  initChart()
  window.addEventListener('resize', () => chart?.resize())
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', () => chart?.resize())
  chart?.dispose()
})
</script>

<style scoped lang="scss">
.theme-compare {
  .chart-container {
    width: 100%;
    height: 100%;
    min-height: 180px;
  }
}
</style>
