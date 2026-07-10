<template>
  <div class="panel-card theme-distribution">
    <div class="panel-header">
      <el-icon class="panel-icon"><Histogram /></el-icon>
      全市场涨停题材分布
      <span class="sub-desc">共 20 个题材，涨停 88 只 · 红球=强度Top5，X:涨停家数，Y:龙头高度</span>
    </div>
    
    <div class="chart-container" ref="chartRef"></div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch, onBeforeUnmount } from 'vue'
import { Histogram } from '@element-plus/icons-vue'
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
  
  const seriesData = props.data.map(item => {
    let color = '#909399' // 默认灰色
    if (item.isCurrent) color = '#E6A23C' // 当前题材橙色
    else if (item.score >= 29) color = '#F56C6C' // Top5红色（简易判断）
    
    return {
      name: item.name,
      value: [item.x, item.y, item.score],
      itemStyle: { color, opacity: 0.8 },
      label: {
        show: true,
        formatter: '{b}',
        position: 'top',
        color: '#303133',
        fontSize: 12
      }
    }
  })

  const option = {
    grid: {
      left: '3%',
      right: '8%',
      bottom: '3%',
      top: '15%',
      containLabel: true
    },
    tooltip: {
      formatter: function (param) {
        return `${param.data.name}<br/>涨停家数: ${param.data.value[0]}<br/>龙头高度: ${param.data.value[1]}板<br/>强度分: ${param.data.value[2]}`
      }
    },
    xAxis: {
      type: 'value',
      name: '涨停家数',
      nameTextStyle: { color: '#909399' },
      splitLine: {
        lineStyle: { type: 'dashed', color: '#ebeef5' }
      },
      axisLine: { lineStyle: { color: '#dcdfe6' } },
      axisLabel: { color: '#909399' }
    },
    yAxis: {
      type: 'value',
      name: '龙头高度',
      nameTextStyle: { color: '#909399' },
      splitLine: {
        lineStyle: { type: 'dashed', color: '#ebeef5' }
      },
      axisLine: { lineStyle: { color: '#dcdfe6' } },
      axisLabel: { color: '#909399' },
      minInterval: 1
    },
    series: [{
      type: 'scatter',
      symbolSize: function (data) {
        return Math.max(20, Math.min(60, data[2] * 0.8)) // 根据分数算大小
      },
      data: seriesData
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
.theme-distribution {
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
