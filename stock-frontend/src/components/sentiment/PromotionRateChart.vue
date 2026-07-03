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

  // ── 计算初始可见数据的最大值，用于动态 Y 轴 ──
  const seriesConfigs = [
    { name: '1→2板',     key: 'rate1to2', color: '#409eff' },
    { name: '2→3板',     key: 'rate2to3', color: '#f56c6c' },
    { name: '3→4板',     key: 'rate3to4', color: '#9c27b0' },
    { name: '4→5板',     key: 'rate4to5', color: '#00bcd4' },
    { name: '5→6板',     key: 'rate5to6', color: '#67c23a' },
    { name: '6→7板以上', key: 'rate6to7', color: '#3f51b5' },
    { name: '平均晋级率', key: 'avgRate',  color: '#e6a23c', thick: true },
  ]

  const getVisibleMax = (selected = null) => {
    let maxVal = 0
    seriesConfigs.forEach(cfg => {
      if (selected && !selected[cfg.name]) return // legend 已关闭
      const vals = props.data.map(d => d.rates[cfg.key]).filter(v => v != null)
      if (vals.length) {
        const m = Math.max(...vals)
        if (m > maxVal) maxVal = m
      }
    })
    // 上限 110，但至少给 30 的刻度范围避免太压缩
    return Math.min(110, Math.max(30, Math.ceil(maxVal * 1.2)))
  }

  const series = seriesConfigs.map(cfg => {
    const s = {
      name: cfg.name,
      type: 'line',
      smooth: true,
      data: props.data.map(d => d.rates[cfg.key]),
      itemStyle: { color: cfg.color },
    }
    if (cfg.thick) {
      s.lineStyle = { width: 3 }
      s.symbol = 'circle'
      s.symbolSize = 8
      s.label = {
        show: true,
        position: 'top',
        color: cfg.color,
        formatter: (p) => p.value != null ? p.value + '' : '',
      }
    }
    return s
  })
  
  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      backgroundColor: 'rgba(50,50,50,0.9)',
      borderColor: '#333',
      textStyle: { color: '#fff', fontSize: 12 },
      formatter: function (params) {
        let date = params[0].axisValue
        const fullData = props.data.find(d => d.date === date)
        let dateStr = `2026-${date}`
        let html = `<div style="font-weight:bold;margin-bottom:5px;">${dateStr}</div>`
        params.forEach(param => {
          let val = param.value
          if (val === undefined || val === null) val = '-'
          html += `<div style="line-height:20px;">
            <span style="display:inline-block;margin-right:5px;border-radius:10px;width:10px;height:10px;background-color:${param.color}"></span>
            ${param.seriesName}: ${val}%
          </div>`
        })
        if (fullData && fullData.details) {
          html += `<div style="margin-top:8px;border-top:1px solid #777;padding-top:8px;font-weight:bold;">详细数据</div>`
          Object.keys(fullData.details).forEach(key => {
            html += `<div style="line-height:18px;">${key}: ${fullData.details[key]}只</div>`
          })
        }
        return html
      }
    },
    legend: {
      top: 0,
      icon: 'circle',
      selected: seriesConfigs.reduce((acc, cfg) => { acc[cfg.name] = true; return acc }, {}),
      data: seriesConfigs.map(c => c.name),
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '5%',
      top: '15%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: xAxisData,
      boundaryGap: false,
      axisLabel: { color: '#666' },
      axisLine: { lineStyle: { color: '#ddd' } },
      axisTick: { show: false }
    },
    yAxis: {
      type: 'value',
      name: '晋级率 (%)',
      max: getVisibleMax(),
      min: 0,
      splitLine: { show: true, lineStyle: { type: 'dashed', color: '#eee' } },
      axisLine: { show: true, lineStyle: { color: '#ccc' } },
      axisLabel: { color: '#666' }
    },
    series,
  }

  chartInstance.value.setOption(option)

  // ── 监听 legend 切换，动态调整 Y 轴 ──
  chartInstance.value.off('legendselectchanged')
  chartInstance.value.on('legendselectchanged', (e) => {
    const newMax = getVisibleMax(e.selected)
    chartInstance.value.setOption({
      yAxis: { max: newMax },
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
