<template>
  <div class="chart-container" ref="chartRef"></div>
</template>

<script setup>
import { ref, onMounted, watch, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import { getChartTheme, onChartThemeChange } from '@/utils/chartTheme'

const props = defineProps({
  data: {
    type: Object,
    default: () => ({ times: [], seriesData: {}, sectors: [] })
  }
})

const chartRef = ref(null)
let chartInstance = null
let resizeObserver = null
let removeThemeListener = null

const resizeChart = () => {
  if (!chartInstance || !chartRef.value) return
  const { clientWidth, clientHeight } = chartRef.value
  if (clientWidth > 0 && clientHeight > 0) {
    chartInstance.resize({ width: clientWidth, height: clientHeight })
  }
}

const renderChart = async () => {
  await nextTick()
  if (!chartRef.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }

  const { times, seriesData, sectors } = props.data
  const t = getChartTheme()

  const series = (sectors || []).map(sector => ({
    name: sector,
    type: 'line',
    smooth: true,
    symbol: 'none',
    data: seriesData[sector]
  }))

  chartInstance.setOption({
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      backgroundColor: t.backgroundColor,
      borderColor: t.axisLineColor,
      textStyle: { color: t.textColor },
      formatter(params) {
        let res = `<div style="font-weight:bold;margin-bottom:5px;">${params[0].axisValue}</div>`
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
      itemHeight: 10,
      textStyle: { color: t.textColor }
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '15%',
      top: '15%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: times,
      axisLabel: { color: t.textColor, interval: 4 },
      axisLine: { lineStyle: { color: t.axisLineColor } },
      splitLine: { show: true, lineStyle: { type: 'dashed', color: t.splitLineColor } }
    },
    yAxis: {
      type: 'value',
      name: '强度',
      nameTextStyle: { color: t.textColor, padding: [0, 20, 0, 0] },
      axisLabel: { color: t.textColor },
      splitLine: { lineStyle: { type: 'dashed', color: t.splitLineColor } }
    },
    dataZoom: [{
      type: 'slider',
      show: true,
      xAxisIndex: [0],
      start: 0,
      end: 100,
      bottom: 0,
      height: 20
    }],
    series
  }, true)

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

    let minVal = Infinity
    let maxVal = -Infinity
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
    chartInstance.setOption({ yAxis: { min: minVal - padding, max: maxVal + padding } })
  })

  requestAnimationFrame(() => {
    resizeChart()
    requestAnimationFrame(resizeChart)
  })
}

watch(() => props.data, renderChart, { deep: true })

onMounted(() => {
  renderChart()
  window.addEventListener('resize', resizeChart)
  removeThemeListener = onChartThemeChange(renderChart)
  resizeObserver = new ResizeObserver(resizeChart)
  if (chartRef.value) resizeObserver.observe(chartRef.value)
})

onBeforeUnmount(() => {
  removeThemeListener?.()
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
  min-height: 360px;
}
</style>
