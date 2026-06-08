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
      axisPointer: { type: 'cross' },
      backgroundColor: 'rgba(50,50,50,0.9)',
      borderColor: '#333',
      textStyle: { color: '#fff', fontSize: 12 },
      formatter: function (params) {
        let date = params[0].axisValue
        // Find the full details for this date
        const fullData = props.data.find(d => d.date === date)
        
        // Custom string logic for relative date formatting could go here if needed
        // Since we only have the 'MM-DD', we'll simulate the "相对于" string in tooltip
        let dateStr = `2026-${date}`
        let html = `<div style="font-weight:bold;margin-bottom:5px;">${dateStr}</div>`
        
        // Show rates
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
      data: ['1→2板', '2→3板', '3→4板', '4→5板', '5→6板', '6→7板以上', '平均晋级率']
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
      max: 110,
      splitLine: { show: true, lineStyle: { type: 'dashed', color: '#eee' } },
      axisLine: { show: true, lineStyle: { color: '#ccc' } },
      axisLabel: { color: '#666' }
    },
    series: [
      { name: '1→2板', type: 'line', smooth: true, data: props.data.map(d => d.rates.rate1to2), itemStyle: { color: '#409eff' } },
      { name: '2→3板', type: 'line', smooth: true, data: props.data.map(d => d.rates.rate2to3), itemStyle: { color: '#f56c6c' } },
      { name: '3→4板', type: 'line', smooth: true, data: props.data.map(d => d.rates.rate3to4), itemStyle: { color: '#9c27b0' } },
      { name: '4→5板', type: 'line', smooth: true, data: props.data.map(d => d.rates.rate4to5), itemStyle: { color: '#00bcd4' } },
      { name: '5→6板', type: 'line', smooth: true, data: props.data.map(d => d.rates.rate5to6), itemStyle: { color: '#67c23a' } },
      { name: '6→7板以上', type: 'line', smooth: true, data: props.data.map(d => d.rates.rate6to7), itemStyle: { color: '#3f51b5' } },
      { 
        name: '平均晋级率', 
        type: 'line', 
        smooth: true, 
        data: props.data.map(d => d.rates.avgRate), 
        itemStyle: { color: '#e6a23c' },
        lineStyle: { width: 3 },
        symbol: 'circle',
        symbolSize: 8,
        label: {
          show: true,
          position: 'top',
          color: '#e6a23c',
          formatter: (p) => p.value ? p.value + '' : ''
        }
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
