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

// ── series 配置 ──
const seriesConfigs = [
  { name: '封板金额', key: 'sealAmount',  type: 'bar',  yAxisIndex: 1, color: '#ff69b4', opacity: 0.8, barMaxWidth: 30, labelPos: 'top', labelColor: '#f56c6c' },
  { name: '挣钱效应', key: 'earnEffect',  type: 'line', yAxisIndex: 0, color: '#e6a23c', symbol: 'circle',  width: 2, label: true },
  { name: '砸盘系数', key: 'dumpFactor',  type: 'line', yAxisIndex: 0, color: '#d32f2f', symbol: 'triangle', width: 2, label: true },
  { name: '辅助线',   key: 'supportLine', type: 'line', yAxisIndex: 0, color: '#409eff', symbol: 'diamond',  width: 2, label: true },
]

const axisNames = { 0: '左轴指标', 1: '封板金额' }

// ── 计算各可见 series 对应 Y 轴的动态 max ──
const getAxisMax = (selected) => {
  const maxByAxis = { 0: 0, 1: 0 }
  seriesConfigs.forEach(cfg => {
    if (selected && !selected[cfg.name]) return
    const vals = props.data.map(d => d[cfg.key]).filter(v => v != null)
    if (vals.length) {
      const m = Math.max(...vals)
      if (m > (maxByAxis[cfg.yAxisIndex] || 0)) {
        maxByAxis[cfg.yAxisIndex] = m
      }
    }
  })
  // 左轴：下限 10，上限不变；右轴：下限 0，给 20% 余量
  return {
    0: Math.max(10, Math.ceil((maxByAxis[0] || 10) * 1.2)),
    1: Math.ceil((maxByAxis[1] || 10) * 1.2),
  }
}

const renderChart = () => {
  if (!chartRef.value) return
  if (!chartInstance.value) {
    chartInstance.value = echarts.init(chartRef.value)
  }

  const xAxisData = props.data.map(item => item.date)
  const axisMax = getAxisMax(null)

  const series = seriesConfigs.map(cfg => {
    const s = {
      name: cfg.name,
      type: cfg.type,
      yAxisIndex: cfg.yAxisIndex,
      data: props.data.map(d => d[cfg.key]),
      itemStyle: { color: cfg.color },
    }
    if (cfg.type === 'bar') {
      s.itemStyle = { ...s.itemStyle, opacity: cfg.opacity }
      s.barMaxWidth = cfg.barMaxWidth
      s.label = { show: true, position: cfg.labelPos, color: cfg.labelColor, formatter: (p) => p.value ? p.value.toFixed(0) : '' }
    } else {
      s.smooth = true
      s.symbol = cfg.symbol || 'circle'
      s.symbolSize = 6
      s.lineStyle = { width: cfg.width || 2 }
      if (cfg.label) {
        s.label = { show: true, position: 'top', color: cfg.color, formatter: (p) => p.value ? p.value.toFixed(1) : '' }
      }
    }
    return s
  })

  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' }
    },
    legend: {
      bottom: 0,
      data: [
        { name: '挣钱效应', icon: 'path://M0,5 L10,5 L10,7 L0,7 Z', itemStyle: { color: '#e6a23c' } },
        { name: '砸盘系数', icon: 'path://M0,5 L10,5 L10,7 L0,7 Z', itemStyle: { color: '#d32f2f' } },
        { name: '辅助线',   icon: 'path://M0,5 L10,5 L10,7 L0,7 Z', itemStyle: { color: '#409eff' } },
        { name: '封板金额', icon: 'rect', itemStyle: { color: '#ff69b4' } }
      ],
      selected: seriesConfigs.reduce((acc, cfg) => { acc[cfg.name] = true; return acc }, {}),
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
      axisLabel: { rotate: 45, color: '#666' },
      axisLine: { lineStyle: { color: '#ddd' } },
      axisTick: { alignWithLabel: true }
    },
    yAxis: [
      {
        type: 'value',
        position: 'left',
        max: axisMax[0],
        min: 0,
        splitLine: { show: true, lineStyle: { type: 'dashed', color: '#eee' } },
        axisLine: { show: true, lineStyle: { color: '#ccc' } },
        axisLabel: { color: '#666' }
      },
      {
        type: 'value',
        position: 'right',
        max: axisMax[1],
        min: 0,
        splitLine: { show: false },
        axisLine: { show: false },
        axisLabel: { show: false }
      }
    ],
    series,
  }

  chartInstance.value.setOption(option)

  // ── 监听 legend 切换，动态调整 Y 轴 ──
  chartInstance.value.off('legendselectchanged')
  chartInstance.value.on('legendselectchanged', (e) => {
    const newMax = getAxisMax(e.selected)
    chartInstance.value.setOption({
      yAxis: [
        { max: newMax[0] },
        { max: newMax[1] },
      ],
    })
  })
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
