<template>
  <div class="panel-card theme-distribution">
    <div class="panel-header">
      <el-icon class="panel-icon"><Histogram /></el-icon>
      全市场涨停题材分布
      <span class="sub-desc">共 {{ data.length }} 个题材 · 红球=强度Top5（单击切换 / 双击穿透详情）</span>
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
  },
  activeTheme: {
    type: String,
    default: ''
  }
})
const emit = defineEmits(['select', 'drill-down'])

const chartRef = ref(null)
let chart = null

function initChart() {
  if (!chartRef.value || !props.data) return
  if (!chart) {
    chart = echarts.init(chartRef.value)
    chart.on('click', (params) => {
      const name = params?.data?.name
      if (name) emit('select', { name })
    })
    chart.on('dblclick', (params) => {
      const name = params?.data?.name
      if (name) emit('drill-down', { name })
    })
  }

  const top5Names = new Set(
    [...props.data]
      .sort((a, b) => (b.score || 0) - (a.score || 0))
      .slice(0, 5)
      .map(d => d.name)
  )
  const coordsMap = {}

  const seriesData = props.data.map((item) => {
    const isCurrent = props.activeTheme ? item.name === props.activeTheme : Boolean(item.isCurrent)
    let color = '#909399' // 默认灰色
    if (isCurrent) color = '#E6A23C' // 当前题材橙色
    else if (top5Names.has(item.name)) color = '#F56C6C' // 严格 Top5 红色

    // 黄金角螺旋防重叠偏移（保留原始值供 tooltip 展示）
    const key = `${item.x}_${item.y}`
    coordsMap[key] = (coordsMap[key] || 0) + 1
    const offsetIndex = coordsMap[key] - 1

    let jx = Number(item.x || 0)
    let jy = Number(item.y || 0)
    if (offsetIndex > 0) {
      const angle = offsetIndex * 2.39996
      const radius = Math.sqrt(offsetIndex)
      jx = Math.max(0.3, jx + Math.cos(angle) * 0.45 * radius)
      jy = Math.max(0.4, jy + Math.sin(angle) * 0.22 * radius)
    }

    const isHighlight = isCurrent || top5Names.has(item.name)
    return {
      name: item.name,
      rawX: item.x,
      rawY: item.y,
      value: [jx, jy, item.score],
      itemStyle: {
        color,
        opacity: isHighlight ? 0.85 : 0.65,
        borderColor: '#fff',
        borderWidth: 1,
      },
      label: {
        show: true,
        formatter: '{b}',
        position: 'top',
        color: '#303133',
        fontSize: 12,
      },
    }
  })

  const option = {
    grid: {
      left: '3%',
      right: '8%',
      bottom: '8%',
      top: '15%',
      containLabel: true,
    },
    tooltip: {
      formatter: function (param) {
        const d = param.data || {}
        return `${d.name}<br/>涨停家数: ${d.rawX ?? Math.round(d.value[0])}<br/>龙头高度: ${d.rawY ?? Math.round(d.value[1])}板<br/>强度分: ${d.value[2]}`
      },
    },
    dataZoom: [
      {
        type: 'inside',
        xAxisIndex: 0,
        zoomOnMouseWheel: true,
        moveOnMouseMove: true,
      },
    ],
    xAxis: {
      type: 'value',
      name: '涨停家数',
      min: 0,
      nameTextStyle: { color: '#909399' },
      splitLine: {
        lineStyle: { type: 'dashed', color: '#ebeef5' },
      },
      axisLine: { lineStyle: { color: '#dcdfe6' } },
      axisLabel: {
        color: '#909399',
        formatter: (value) => Math.round(value),
      },
    },
    yAxis: {
      type: 'value',
      name: '龙头高度',
      min: 0,
      max: (val) => Math.ceil((val.max || 6) + 1),
      nameTextStyle: { color: '#909399' },
      splitLine: {
        lineStyle: { type: 'dashed', color: '#ebeef5' },
      },
      axisLine: { lineStyle: { color: '#dcdfe6' } },
      axisLabel: {
        color: '#909399',
        formatter: (value) => Math.round(value),
      },
      minInterval: 1,
    },
    series: [{
      type: 'scatter',
      cursor: 'pointer',
      labelLayout: {
        hideOverlap: true,
      },
      symbolSize: function (data) {
        return Math.max(14, Math.min(34, 10 + (data[2] || 0) * 0.28))
      },
      data: seriesData,
    }],
  }

  chart.setOption(option, true)
}

function handleResize() {
  chart?.resize()
}

watch([() => props.data, () => props.activeTheme], initChart, { deep: true })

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
