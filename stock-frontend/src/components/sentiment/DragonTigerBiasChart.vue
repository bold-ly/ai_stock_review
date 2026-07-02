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

const initChart = () => {
  if (!chartRef.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }
  
  if (!props.data || !props.data.dates) {
    chartInstance.clear()
    return
  }

  const series = (props.data.series || []).map(item => ({
    name: item.name,
    type: 'bar',
    stack: 'Ad',
    emphasis: { focus: 'series' },
    data: item.data
  }))

  series.push({
    name: '机构净额偏向',
    type: 'line',
    yAxisIndex: 1,
    data: props.data.institutionBias,
    itemStyle: { color: '#8e24aa' },
    lineStyle: { width: 2 }
  })

  const legendData = (props.data.series || []).map(item => item.name).concat(['机构净额偏向'])

  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (params) => {
        if (!params || params.length === 0) return ''
        const date = params[0].axisValue
        let html = `<div style="font-weight:bold;margin-bottom:6px;">${date}</div>`
        // 仅展示非 0 的数值
        params.forEach(param => {
          const val = param.value
          if (val !== 0 && val != null && val !== undefined) {
            let displayVal = val
            // 机构净额偏向显示百分号
            if (param.seriesName === '机构净额偏向') {
              displayVal = (typeof val === 'number' ? val.toFixed(2) : val) + '%'
            } else {
              displayVal = (typeof val === 'number' ? val.toFixed(2) : val) + ' 亿'
            }
            html += `<div style="line-height:20px;">
              <span style="display:inline-block;margin-right:5px;border-radius:50%;width:8px;height:8px;background-color:${param.color}"></span>
              ${param.seriesName}: ${displayVal}
            </div>`
          }
        })
        // 如果全部为 0，显示一条提示
        if (html.indexOf('line-height') === -1) {
          html += '<div style="color:#909399;font-size:12px;">当日无显著数据</div>'
        }
        return html
      }
    },
    legend: {
      data: legendData,
      top: 0,
      type: 'scroll'
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '10%',
      containLabel: true
    },
    xAxis: [
      {
        type: 'category',
        data: props.data.dates,
        axisLabel: { rotate: 45 }
      }
    ],
    yAxis: [
      {
        type: 'value',
        name: '亿元'
      },
      {
        type: 'value',
        name: '偏向%',
        position: 'right',
        axisLabel: { formatter: '{value}%' }
      }
    ],
    series: series
  }

  chartInstance.setOption(option)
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
