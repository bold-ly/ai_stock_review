<template>
  <div class="chart-container" ref="chartRef"></div>
</template>

<script setup>
import { ref, onMounted, watch, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import { getChartTheme, getChartFontSize, onChartThemeChange } from '@/utils/chartTheme'

const props = defineProps({
  data: {
    type: Object,
    default: () => ({ dates: [], strengthData: [], volumeData: [], sectorName: '' })
  },
  isSingleDay: {
    type: Boolean,
    default: true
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

const buildYAxisNameStyle = (t) => ({
  color: t.textColor,
  fontSize: getChartFontSize('axis'),
  fontWeight: 600,
})

/** 强度轴按数据范围自适应，刻度取整避免异常小数 */
const calcStrengthAxisRange = (values) => {
  const nums = (values || []).filter(v => v != null && !Number.isNaN(Number(v))).map(Number)
  if (!nums.length) return { min: undefined, max: undefined }
  const minVal = Math.min(...nums)
  const maxVal = Math.max(...nums)
  const range = maxVal - minVal || Math.max(Math.abs(maxVal) * 0.02, 1)
  const padding = Math.max(range * 0.08, 1)
  let min = Math.floor(minVal - padding)
  let max = Math.ceil(maxVal + padding)
  if (min >= max) {
    min = Math.floor(minVal) - 1
    max = Math.ceil(maxVal) + 1
  }
  return { min, max }
}

const formatIntegerAxisLabel = (value) => {
  const n = Number(value)
  if (!Number.isFinite(n)) return ''
  return String(Math.round(n))
}

const renderChart = async () => {
  await nextTick()
  if (!chartRef.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }

  const { dates, strengthData, volumeData, sectorName } = props.data
  const t = getChartTheme()
  const axisFont = getChartFontSize('axis')
  const labelFont = getChartFontSize('label')
  const strengthRange = calcStrengthAxisRange(strengthData)

  const option = {
    backgroundColor: 'transparent',
    title: {
      text: `板块强度/成交额 - ${sectorName}`,
      left: 'center',
      textStyle: {
        fontSize: getChartFontSize('legend'),
        fontWeight: 700,
        color: t.textColor,
      },
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      backgroundColor: t.backgroundColor,
      borderColor: t.axisLineColor,
      textStyle: { color: t.textColor, fontSize: getChartFontSize('tooltip') },
      formatter(params) {
        let res = `<div style="font-weight:700;margin-bottom:5px;color:${t.textColor};">日期: ${params[0].axisValue}</div>`
        params.forEach(p => {
          const isVolume = p.seriesName === '成交额'
          const unit = isVolume ? '亿' : ''
          const label = isVolume ? '成交额' : '强度'
          res += `<div style="display:flex;align-items:center;margin-bottom:3px;color:${t.textColor};">
                    <span style="display:inline-block;margin-right:5px;border-radius:10px;width:10px;height:10px;background-color:${p.color};"></span>
                    <span style="flex:1;">${label}:</span>
                    <span style="margin-left:10px;color:${p.color};font-weight:700;">${p.value}${unit}</span>
                  </div>`
        })
        return res
      },
    },
    grid: {
      left: '8%',
      right: '8%',
      top: '15%',
      bottom: '18%',
      containLabel: true,
    },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: {
        color: t.textColor,
        fontSize: axisFont,
        fontWeight: 600,
      },
      axisLine: { lineStyle: { color: t.axisLineColor } },
    },
    yAxis: [
      {
        type: 'value',
        position: 'left',
        scale: true,
        min: strengthRange.min,
        max: strengthRange.max,
        minInterval: 1,
        name: '强度',
        nameTextStyle: buildYAxisNameStyle(t),
        axisLabel: {
          color: t.textColor,
          fontSize: axisFont,
          fontWeight: 600,
          formatter: formatIntegerAxisLabel,
        },
        splitLine: { lineStyle: { type: 'dashed', color: t.splitLineColor } },
      },
      {
        type: 'value',
        position: 'right',
        name: '成交额(亿)',
        nameTextStyle: buildYAxisNameStyle(t),
        axisLabel: {
          color: t.textColor,
          fontSize: axisFont,
          fontWeight: 600,
        },
        splitLine: { show: false },
      },
    ],
    dataZoom: [
      { type: 'inside', xAxisIndex: 0, start: 0, end: 100 },
      {
        type: 'slider',
        show: true,
        xAxisIndex: 0,
        bottom: 0,
        height: 18,
        borderColor: t.axisLineColor,
        backgroundColor: t.backgroundColor,
        fillerColor: 'rgba(59, 113, 255, 0.25)',
        handleStyle: { color: t.textColor, borderColor: t.axisLineColor },
        textStyle: { color: t.textColor, fontSize: axisFont },
      },
    ],
    series: [
      {
        name: '强度',
        type: props.isSingleDay ? 'scatter' : 'line',
        yAxisIndex: 0,
        data: strengthData,
        itemStyle: { color: '#1890ff' },
        symbolSize: 6,
        label: {
          show: true,
          position: 'top',
          color: '#f56c6c',
          fontSize: labelFont,
          fontWeight: 700,
        },
      },
      {
        name: '成交额',
        type: 'bar',
        yAxisIndex: 1,
        data: volumeData,
        itemStyle: { color: '#d32f2f' },
        label: {
          show: true,
          position: 'top',
          color: t.textColor,
          fontSize: labelFont,
          fontWeight: 700,
          formatter: '{c}亿',
        },
      },
    ],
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
  min-height: 320px;
}
</style>
