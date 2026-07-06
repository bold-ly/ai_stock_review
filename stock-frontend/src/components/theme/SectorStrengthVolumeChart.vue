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
  padding: 10,
  borderWidth: 1,
  borderColor: t.axisLineColor,
  borderRadius: 4,
})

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

  const option = {
    backgroundColor: 'transparent',
    title: {
      text: `板块强度/量能 - ${sectorName}`,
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
          const unit = p.seriesName === '板块量能' ? '亿' : ''
          res += `<div style="display:flex;align-items:center;margin-bottom:3px;color:${t.textColor};">
                    <span style="display:inline-block;margin-right:5px;border-radius:10px;width:10px;height:10px;background-color:${p.color};"></span>
                    <span style="flex:1;">${p.seriesName === '板块强度' ? '强度' : '成交额'}:</span>
                    <span style="margin-left:10px;color:${p.color};font-weight:700;">${p.value}${unit}</span>
                  </div>`
        })
        return res
      },
    },
    grid: [
      { left: '10%', right: '5%', top: '15%', height: '40%' },
      { left: '10%', right: '5%', top: '60%', height: '30%' },
    ],
    xAxis: [
      {
        type: 'category',
        data: dates,
        gridIndex: 0,
        axisLabel: { show: false },
        axisTick: { show: false },
        axisLine: { lineStyle: { color: t.axisLineColor } },
      },
      {
        type: 'category',
        data: dates,
        gridIndex: 1,
        axisLabel: {
          color: t.textColor,
          fontSize: axisFont,
          fontWeight: 600,
        },
        axisLine: { lineStyle: { color: t.axisLineColor } },
      },
    ],
    yAxis: [
      {
        type: 'value',
        gridIndex: 0,
        name: '板块\n强度',
        nameLocation: 'middle',
        nameGap: 40,
        nameTextStyle: buildYAxisNameStyle(t),
        axisLabel: { color: t.textColor, fontSize: axisFont, fontWeight: 600 },
        splitLine: { lineStyle: { type: 'dashed', color: t.splitLineColor } },
      },
      {
        type: 'value',
        gridIndex: 1,
        name: '板块\n量能',
        nameLocation: 'middle',
        nameGap: 40,
        nameTextStyle: buildYAxisNameStyle(t),
        axisLabel: { color: t.textColor, fontSize: axisFont, fontWeight: 600 },
        splitLine: { lineStyle: { type: 'dashed', color: t.splitLineColor } },
      },
    ],
    dataZoom: [
      { type: 'inside', xAxisIndex: [0, 1], start: 0, end: 100 },
      {
        type: 'slider',
        show: true,
        xAxisIndex: [0, 1],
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
        name: '板块强度',
        type: props.isSingleDay ? 'scatter' : 'line',
        xAxisIndex: 0,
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
        name: '板块量能',
        type: 'bar',
        xAxisIndex: 1,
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
