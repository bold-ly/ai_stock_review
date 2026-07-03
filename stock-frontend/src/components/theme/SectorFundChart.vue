<template>
  <div class="chart-container" ref="chartRef" style="width: 100%; height: 100%;"></div>
</template>

<script setup>
import { ref, onMounted, watch, onBeforeUnmount } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  data: {
    type: Object,
    default: () => ({ times: [], seriesData: {}, sectors: [] })
  }
})

const chartRef = ref(null)
let chartInstance = null

const renderChart = () => {
  if (!chartRef.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }

  const { times, seriesData, sectors } = props.data

  const series = sectors.map(sector => ({
    name: sector,
    type: 'line',
    smooth: true,
    symbol: 'none',
    data: seriesData[sector]
  }))

  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'cross'
      },
      formatter: function (params) {
        let res = `<div style="font-weight:bold;margin-bottom:5px;">${params[0].axisValue}</div>`
        // Sort params by value descending
        params.sort((a, b) => b.value - a.value)
        params.forEach(p => {
          res += `<div style="display:flex;align-items:center;margin-bottom:3px;">
                    <span style="display:inline-block;margin-right:5px;border-radius:10px;width:10px;height:10px;background-color:${p.color};"></span>
                    <span style="flex:1;">${p.seriesName}:</span>
                    <span style="margin-left:10px;">${p.value}</span>
                  </div>`
        })
        return res
      }
    },
    legend: {
      data: sectors,
      top: 10,
      icon: 'circle',
      itemWidth: 10,
      itemHeight: 10
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '15%', // Leave space for dataZoom
      top: '15%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: times,
      axisLabel: {
        color: '#999',
        interval: 4 // Adjust based on data length to avoid crowding
      },
      axisLine: {
        lineStyle: {
          color: '#eee'
        }
      },
      splitLine: {
        show: true,
        lineStyle: {
          type: 'dashed',
          color: '#eee'
        }
      }
    },
    yAxis: {
      type: 'value',
      name: '强度',
      nameTextStyle: {
        color: '#666',
        padding: [0, 20, 0, 0]
      },
      axisLabel: {
        color: '#999'
      },
      splitLine: {
        lineStyle: {
          type: 'dashed',
          color: '#eee'
        }
      }
    },
    dataZoom: [
      {
        type: 'slider',
        show: true,
        xAxisIndex: [0],
        start: 0,
        end: 100,
        bottom: 0,
        height: 20
      }
    ],
    series: series
  }

  chartInstance.setOption(option)

  // 图例切换时自适应 Y 轴刻度
  chartInstance.off('legendselectchanged')
  chartInstance.on('legendselectchanged', () => {
    const option = chartInstance.getOption()
    const visibleSeries = option.series.filter(s => {
      const name = typeof s.name === 'string' ? s.name : ''
      const legend = option.legend[0]
      const selected = legend && legend.selected ? legend.selected[name] : true
      return selected !== false && s.data && s.data.length > 0
    })
    if (visibleSeries.length === 0) return

    let minVal = Infinity, maxVal = -Infinity
    visibleSeries.forEach(s => {
      const vals = s.data.filter(v => v != null && !isNaN(Number(v))).map(Number)
      if (vals.length > 0) {
        minVal = Math.min(minVal, ...vals)
        maxVal = Math.max(maxVal, ...vals)
      }
    })
    if (!isFinite(minVal) || !isFinite(maxVal)) return

    const range = maxVal - minVal || 1
    const padding = range * 0.08
    chartInstance.setOption({
      yAxis: { min: minVal - padding, max: maxVal + padding }
    })
  })
}

watch(() => props.data, () => {
  renderChart()
}, { deep: true })

const handleResize = () => {
  if (chartInstance) {
    chartInstance.resize()
  }
}

onMounted(() => {
  renderChart()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  if (chartInstance) {
    chartInstance.dispose()
  }
})
</script>
