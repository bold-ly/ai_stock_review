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

// ── series 配置（标注 yAxisIndex 用于动态缩放） ──
const seriesConfigs = [
  { name: '涨停家数',     key: 'limitUpCounts',   type: 'bar',  yAxisIndex: 0, color: '#e53935' },
  { name: '跌停家数(线)',  key: 'limitDownCounts', type: 'line', yAxisIndex: 0, color: '#4fc3f7', lineWidth: 2 },
  { name: '最高连板',      key: 'maxBoards',       type: 'line', yAxisIndex: 1, color: '#ff9800', lineType: 'dashed' },
  { name: '炸板率%',       key: 'boomRates',       type: 'line', yAxisIndex: 1, color: '#ffb300', lineWidth: 2 },
]

// ── 按可见 series 计算各 Y 轴动态 max ──
const getAxisMax = (selected) => {
  const maxByAxis = { 0: 0, 1: 0 }
  seriesConfigs.forEach(cfg => {
    if (selected && !selected[cfg.name]) return
    const vals = (props.data[cfg.key] || []).filter(v => v != null)
    if (vals.length) {
      const m = Math.max(...vals)
      if (m > (maxByAxis[cfg.yAxisIndex] || 0)) {
        maxByAxis[cfg.yAxisIndex] = m
      }
    }
  })
  return {
    0: Math.max(10, Math.ceil((maxByAxis[0] || 10) * 1.15)),  // 左轴（家数）
    1: Math.max(5,  Math.ceil((maxByAxis[1] || 5)  * 1.2)),   // 右轴（高度/比率）
  }
}

const initChart = () => {
  if (!chartRef.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }
  
  if (!props.data || !props.data.dates) {
    chartInstance.clear()
    return
  }

  const axisMax = getAxisMax(null)

  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' }
    },
    legend: {
      data: ['涨停家数', '最高连板', '炸板率%', '跌停家数(线)'],
      selected: seriesConfigs.reduce((acc, cfg) => { acc[cfg.name] = true; return acc }, {}),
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
      axisLabel: { rotate: 45 }
    },
    yAxis: [
      {
        type: 'value',
        name: '家数',
        position: 'left',
        min: 0,
        max: axisMax[0],
      },
      {
        type: 'value',
        name: '高度 / 比率(%)',
        position: 'right',
        min: 0,
        max: axisMax[1],
        axisLabel: { formatter: '{value}' }
      }
    ],
    series: [
      {
        name: '涨停家数',
        type: 'bar',
        yAxisIndex: 0,
        data: props.data.limitUpCounts,
        itemStyle: { color: '#e53935' }
      },
      {
        name: '跌停家数(线)',
        type: 'line',
        yAxisIndex: 0,
        data: props.data.limitDownCounts,
        itemStyle: { color: '#4fc3f7' },
        lineStyle: { width: 2 }
      },
      {
        name: '最高连板',
        type: 'line',
        yAxisIndex: 1,
        data: props.data.maxBoards,
        itemStyle: { color: '#ff9800' },
        lineStyle: { type: 'dashed', width: 2 }
      },
      {
        name: '炸板率%',
        type: 'line',
        yAxisIndex: 1,
        data: props.data.boomRates,
        itemStyle: { color: '#ffb300' },
        lineStyle: { width: 2 }
      }
    ]
  }

  chartInstance.setOption(option)

  // ── 监听 legend 切换，动态调整 Y 轴 ──
  chartInstance.off('legendselectchanged')
  chartInstance.on('legendselectchanged', (e) => {
    const newMax = getAxisMax(e.selected)
    chartInstance.setOption({
      yAxis: [
        { max: newMax[0] },
        { max: newMax[1] },
      ],
    })
  })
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
