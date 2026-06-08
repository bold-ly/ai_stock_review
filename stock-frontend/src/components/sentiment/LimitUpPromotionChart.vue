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

  const option = {
    tooltip: {
      trigger: 'axis',
      formatter: function (params) {
        let res = `<div>${params[0].axisValue}</div>`
        params.forEach(param => {
          const val = Number(param.value).toFixed(2)
          res += `<div>${param.marker} ${param.seriesName}: ${val}%</div>`
        })
        return res
      }
    },
    legend: {
      data: ['昨涨停今均%', '一进二成功率%', '二进三成功率%'],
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
        name: '成功率%',
        position: 'right',
        axisLabel: { formatter: '{value}%' }
      },
      {
        type: 'value',
        name: '均率%',
        position: 'left',
        axisLabel: { formatter: '{value}%' }
      }
    ],
    series: [
      {
        name: '昨涨停今均%',
        type: 'line',
        yAxisIndex: 1,
        data: props.data.avgYields,
        itemStyle: { color: '#8e24aa' },
        lineStyle: { width: 2 }
      },
      {
        name: '一进二成功率%',
        type: 'line',
        data: props.data.oneToTwoRates,
        itemStyle: { color: '#00acc1' },
        lineStyle: { width: 2 }
      },
      {
        name: '二进三成功率%',
        type: 'line',
        data: props.data.twoToThreeRates,
        itemStyle: { color: '#fb8c00' },
        lineStyle: { width: 2 }
      }
    ]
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
