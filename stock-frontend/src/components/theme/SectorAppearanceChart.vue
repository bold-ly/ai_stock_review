<template>
  <div class="chart-container" ref="chartRef"></div>
</template>

<script setup>
import { ref, onMounted, watch, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  data: {
    type: Object,
    default: () => ({ isSingleDay: true, list: [], dates: [], series: [] })
  },
  isSingleDay: {
    type: Boolean,
    default: true
  }
})

const chartRef = ref(null)
let chartInstance = null
let resizeObserver = null

const resizeChart = () => {
  if (!chartInstance || !chartRef.value) return
  const { clientWidth, clientHeight } = chartRef.value
  if (clientWidth > 0 && clientHeight > 0) {
    chartInstance.resize({ width: clientWidth, height: clientHeight })
  }
}

const colors = ['#d32f2f', '#f57c00', '#1976d2', '#7b1fa2', '#388e3c', '#009688', '#795548', '#ff9800']

const renderSingleDay = (list) => {
  const dates = [...new Set(list.map(item => item.date))]
  
  const series = list.map((item, index) => ({
    name: item.name,
    type: 'scatter',
    symbolSize: 15,
    data: [[item.date, item.rank]],
    itemStyle: {
      color: colors[index % colors.length]
    }
  }))

  return {
    title: {
      text: '上榜次数',
      left: 'center',
      textStyle: {
        fontSize: 14,
        fontWeight: 'normal'
      }
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'line' },
      formatter: function (params) {
        let res = `<div style="text-align:center;margin-bottom:5px;">${params[0].axisValue}</div>`
        params.forEach(p => {
          res += `<div style="color:${p.color};">${p.seriesName}: 第${p.value[1]}名</div>`
        })
        return res
      }
    },
    legend: {
      data: list.map(item => item.name),
      top: 30,
      left: 20,
      icon: 'rect',
      itemWidth: 12,
      itemHeight: 2,
      formatter: function(name) {
        const item = list.find(d => d.name === name)
        return `{name|${name}}\n{count|上榜${item ? item.count : 0}次}`
      },
      textStyle: {
        rich: {
          name: { fontSize: 12, color: '#333', align: 'center' },
          count: { fontSize: 10, color: '#999', align: 'center' }
        }
      }
    },
    grid: {
      left: '5%',
      right: '5%',
      bottom: '15%',
      top: '25%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: { rotate: 45, color: '#999' },
      axisLine: { lineStyle: { color: '#eee' } }
    },
    yAxis: {
      type: 'value',
      name: '排名',
      nameLocation: 'middle',
      nameGap: 30,
      inverse: true,
      min: 0,
      max: 6,
      interval: 1,
      axisLabel: {
        formatter: function(value) {
          return value === 0 ? '无' : value
        }
      },
      splitLine: { lineStyle: { type: 'dashed' } }
    },
    dataZoom: [
      { type: 'inside', xAxisIndex: 0, start: 0, end: 100 },
      { type: 'slider', show: true, xAxisIndex: 0, bottom: 0, height: 10 }
    ],
    series
  }
}

const renderMultiDay = (seriesData, dates) => {
  // Build bump chart: line series for each sector
  // If rank is 0, connect with dashed line (need to split segments manually)
  
  const buildSegmentData = (rawData) => {
    // Convert rank data into connected segments: when rank is 0, treat as gap (null)
    return rawData.map(r => r === 0 ? '-' : r)
  }
  
  const series = seriesData.map((item, index) => {
    const displayData = buildSegmentData(item.data)
    
    return {
      name: item.name,
      type: 'line',
      symbol: 'circle',
      symbolSize: 8,
      data: displayData,
      itemStyle: {
        color: colors[index % colors.length]
      },
      lineStyle: {
        width: 2,
        color: colors[index % colors.length]
      },
      connectNulls: true,
      // Use markLine or visualMap to distinguish valid/invalid points?
      // Better: split into segments manually for dashed effect on missing
      label: {
        show: true,
        position: 'top',
        formatter: function(p) {
          return p.value === '-' || p.value === 0 ? '' : p.value
        },
        color: '#333',
        fontSize: 11
      }
    }
  })

  return {
    title: {
      text: '上榜次数',
      left: 'center',
      textStyle: {
        fontSize: 14,
        fontWeight: 'normal'
      }
    },
    tooltip: {
      trigger: 'axis',
      formatter: function (params) {
        let res = `<div style="font-weight:bold;margin-bottom:5px;">${params[0].axisValue}</div>`
        params
          .filter(p => p.value !== '-' && p.value !== 0)
          .sort((a, b) => a.value - b.value)
          .forEach(p => {
            res += `<div style="display:flex;align-items:center;margin-bottom:3px;">
                      <span style="display:inline-block;margin-right:5px;border-radius:10px;width:10px;height:10px;background-color:${p.color};"></span>
                      <span style="flex:1;">${p.seriesName}:</span>
                      <span style="margin-left:10px;">第${p.value}名</span>
                    </div>`
          })
        if (params.every(p => p.value === '-' || p.value === 0)) {
          res += `<div style="color:#909399;">无上榜</div>`
        }
        return res
      }
    },
    legend: {
      data: seriesData.map(item => item.name),
      top: 30,
      left: 20,
      icon: 'rect',
      itemWidth: 12,
      itemHeight: 2,
      formatter: function(name) {
        const item = seriesData.find(d => d.name === name)
        return `{name|${name}}\n{count|上榜${item ? item.count : 0}次}`
      },
      textStyle: {
        rich: {
          name: { fontSize: 12, color: '#333', align: 'center' },
          count: { fontSize: 10, color: '#999', align: 'center' }
        }
      }
    },
    grid: {
      left: '8%',
      right: '5%',
      bottom: '15%',
      top: '25%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: { rotate: 45, color: '#999' },
      axisLine: { lineStyle: { color: '#eee' } },
      boundaryGap: false
    },
    yAxis: {
      type: 'value',
      name: '排名',
      nameLocation: 'middle',
      nameGap: 35,
      inverse: true,
      min: 0,
      max: 8,
      interval: 1,
      axisLabel: {
        formatter: function(value) {
          return value === 0 ? '无' : value
        }
      },
      splitLine: { lineStyle: { type: 'dashed' } }
    },
    dataZoom: [
      { type: 'inside', xAxisIndex: 0, start: 0, end: 100 },
      { type: 'slider', show: true, xAxisIndex: 0, bottom: 0, height: 10 }
    ],
    series
  }
}

const renderChart = async () => {
  await nextTick()
  if (!chartRef.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }

  const { isSingleDay, list, dates, series } = props.data

  let option
  if (isSingleDay) {
    option = renderSingleDay(list || [])
  } else {
    option = renderMultiDay(series || [], dates || [])
  }

  chartInstance.setOption(option, true)
  requestAnimationFrame(() => {
    resizeChart()
    requestAnimationFrame(resizeChart)
  })
}

watch([() => props.data, () => props.isSingleDay], renderChart, { deep: true })

onMounted(() => {
  renderChart()
  window.addEventListener('resize', resizeChart)
  resizeObserver = new ResizeObserver(resizeChart)
  if (chartRef.value) resizeObserver.observe(chartRef.value)
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  window.removeEventListener('resize', resizeChart)
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = null
  }
})
</script>

<style scoped>
.chart-container {
  width: 100%;
  height: 100%;
  min-height: 320px;
}
</style>
