<template>
  <div class="panel-card limit-timeline">
    <div class="panel-header">
      <el-icon class="panel-icon"><Clock /></el-icon>
      {{ themeName }} · 封板时间线
      <span class="sub-desc">按首次封板时间排序</span>
    </div>
    
    <div class="chart-container" ref="chartRef"></div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch, onBeforeUnmount } from 'vue'
import { Clock } from '@element-plus/icons-vue'
import * as echarts from 'echarts'

const props = defineProps({
  data: { type: Array, default: () => [] },
  themeName: { type: String, default: '航天' },
})

const chartRef = ref(null)
let chart = null

// 将 "09:53:18" 转换为开盘后的分钟数
function timeToMinutes(timeStr) {
  if (!timeStr) return 0
  const [h, m] = timeStr.split(':').map(Number)
  const totalMins = h * 60 + m
  if (totalMins <= 11 * 60 + 30) {
    return Math.max(0, totalMins - (9 * 60 + 30))
  } else {
    // 下午盘，减去中午休息的 90 分钟 (11:30-13:00)
    return Math.max(120, totalMins - (9 * 60 + 30) - 90)
  }
}

function initChart() {
  if (!chartRef.value || !props.data) return
  if (!chart) chart = echarts.init(chartRef.value)
  
  // 截图是自上而下排序，ECharts 默认是从下往上，所以要 reverse
  const sourceData = [...props.data].reverse()

  const yAxisData = sourceData.map(item => item.name)
  const seriesData = sourceData.map(item => ({
    value: timeToMinutes(item.time),
    timeStr: item.time,
    itemStyle: { color: item.color || '#409EFF' }
  }))

  const needZoom = sourceData.length > 10
  const startIdx = needZoom ? sourceData.length - 10 : 0
  const endIdx = Math.max(0, sourceData.length - 1)

  const option = {
    grid: {
      left: '3%',
      right: needZoom ? '12%' : '8%',
      bottom: '6%',
      top: '8%',
      containLabel: true
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: function (params) {
        const param = Array.isArray(params) ? params[0] : params
        if (!param) return ''
        return `${param.name}<br/>封板时间: ${param.data.timeStr}`
      }
    },
    dataZoom: needZoom
      ? [
          {
            type: 'inside',
            yAxisIndex: 0,
            startValue: startIdx,
            endValue: endIdx,
            zoomOnMouseWheel: false,
            moveOnMouseWheel: true,
          },
          {
            type: 'slider',
            yAxisIndex: 0,
            right: 6,
            width: 12,
            startValue: startIdx,
            endValue: endIdx,
            showDataShadow: false,
            labelFormatter: '',
          },
        ]
      : [],
    xAxis: {
      type: 'value',
      name: '分钟(M)',
      nameTextStyle: { color: '#909399', padding: [0, 0, -28, -20] },
      max: 240,
      splitLine: { show: false },
      axisLine: { lineStyle: { color: '#dcdfe6' } },
      axisLabel: { color: '#909399' }
    },
    yAxis: {
      type: 'category',
      data: yAxisData,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: '#303133', fontWeight: 'bold', fontSize: 11 }
    },
    series: [{
      type: 'bar',
      barMaxWidth: 16,
      barCategoryGap: '32%',
      data: seriesData,
      label: {
        show: true,
        position: 'right',
        formatter: (params) => params.data.timeStr,
        color: '#606266',
        fontSize: 11
      },
      // 午盘线标记 (120分钟)
      markLine: {
        symbol: 'none',
        lineStyle: { type: 'dashed', color: '#909399' },
        label: { show: true, position: 'start', formatter: '午盘线', color: '#909399' },
        data: [{ xAxis: 120 }]
      }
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
.limit-timeline {
  height: 380px;

  .panel-header {
    .sub-desc {
      margin-left: auto;
      font-size: 12px;
      color: #909399;
      font-weight: normal;
    }
  }

  .chart-container {
    width: 100%;
    min-height: 320px;
    flex: 1;
  }
}
</style>
