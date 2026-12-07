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
  const needZoom = xData.length > 10

  const option = {
    grid: {
      left: '3%',
      right: '3%',
      bottom: needZoom ? 34 : '5%',
      top: '16%',
      containLabel: true
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' }
    },
    dataZoom: needZoom
      ? [
          {
            type: 'inside',
            xAxisIndex: 0,
            startValue: 0,
            endValue: 9,
            zoomOnMouseWheel: false,
            moveOnMouseWheel: true,
          },
          {
            type: 'slider',
            xAxisIndex: 0,
            bottom: 4,
            height: 14,
            startValue: 0,
            endValue: 9,
            showDataShadow: false,
            labelFormatter: '',
          },
        ]
      : [],
    xAxis: {
      type: 'category',
      data: xData,
      axisLabel: {
        interval: 0,
        rotate: 28,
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
      barMaxWidth: 22,
      barCategoryGap: '34%',
      data: yData,
      itemStyle: { color: '#D32F2F', borderRadius: [3, 3, 0, 0] },
      label: {
        show: true,
        position: 'top',
        color: '#303133',
        fontSize: 11,
        fontWeight: 'bold'
      },
      labelLayout: { hideOverlap: true }
    }]
  }
  
  chart.setOption(option, true)
}

function handleResize() {
  chart?.resize()
}

watch(() => props.data, initChart, { deep: true })

onMounted(() => {
  initChart()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  chart?.dispose()
})
</script>

<style scoped lang="scss">
.theme-compare {
  .chart-container {
    width: 100%;
    flex: 1;
    min-height: 180px;
  }
}
</style>
