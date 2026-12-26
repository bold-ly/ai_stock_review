<template>
  <div class="premium-chart-container">
    <div ref="chartRef" class="echarts-canvas"></div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import * as echarts from 'echarts'
import { useTheme } from '@/composables/useTheme'
import { getCycleChartPalette, formatCycleVolume } from './cycleChartTheme'

const props = defineProps({
  data: {
    type: Array,
    required: true,
    default: () => []
  }
})

const { currentTheme } = useTheme()
const chartRef = ref(null)
let chartInstance = null

const calculateMA = (dayCount, data) => {
  const result = []
  for (let i = 0, len = data.length; i < len; i++) {
    if (i < dayCount - 1) {
      result.push('-')
      continue
    }
    let sum = 0
    for (let j = 0; j < dayCount; j++) {
      sum += parseFloat(data[i - j].close)
    }
    result.push((sum / dayCount).toFixed(2))
  }
  return result
}

const renderChart = () => {
  if (!chartRef.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }

  const p = getCycleChartPalette(currentTheme.value)
  const categoryData = []
  const values = []
  const volumes = []

  props.data.forEach((item, index) => {
    categoryData.push(item.date)
    const o = parseFloat(item.open)
    const c = parseFloat(item.close)
    const l = parseFloat(item.low)
    const h = parseFloat(item.high)
    const open = Number.isNaN(o) ? 0 : o
    const close = Number.isNaN(c) ? 0 : c
    const low = Number.isNaN(l) ? close : l
    const high = Number.isNaN(h) ? close : h
    values.push([open, close, low, high])
    volumes.push([index, item.vol || item.volume || 0, close >= open ? 1 : -1])
  })

  const ma5Data = calculateMA(5, props.data)
  const ma10Data = calculateMA(10, props.data)
  const ma20Data = calculateMA(20, props.data)

  const option = {
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'cross',
        crossStyle: {
          color: p.crossColor
        },
        label: {
          backgroundColor: p.pointerLabelBg,
          color: p.pointerLabelText
        }
      },
      backgroundColor: p.tooltipBg,
      borderColor: p.tooltipBorder,
      borderWidth: 1,
      textStyle: { color: p.tooltipText, fontSize: 12 },
      padding: 14,
      borderRadius: 10,
      extraCssText: `box-shadow: ${p.tooltipShadow};`,
      formatter: function (params) {
        if (!params || !params.length) return ''
        let res = `<div style="font-weight:700;margin-bottom:8px;font-size:13px;color:${p.tooltipTitle};">科创50: ${params[0].name}</div>`
        params.forEach((param) => {
          if (param.seriesName === '科创50指数') {
            const data = param.data
            const openNum = Number(data[1])
            const closeNum = Number(data[2])
            const lowNum = Number(data[3])
            const highNum = Number(data[4])
            const color = closeNum >= openNum ? p.upColor : p.downColor
            res += `<div style="display:flex;justify-content:space-between;min-width:150px;font-variant-numeric:tabular-nums;">
                      <span style="color:${p.tooltipMuted}">开盘:</span><span style="color:${color}">${openNum.toFixed(2)}</span>
                    </div>`
            res += `<div style="display:flex;justify-content:space-between;font-variant-numeric:tabular-nums;">
                      <span style="color:${p.tooltipMuted}">收盘:</span><span style="color:${color};font-weight:700;">${closeNum.toFixed(2)}</span>
                    </div>`
            res += `<div style="display:flex;justify-content:space-between;font-variant-numeric:tabular-nums;">
                      <span style="color:${p.tooltipMuted}">最低:</span><span style="color:${color}">${lowNum.toFixed(2)}</span>
                    </div>`
            res += `<div style="display:flex;justify-content:space-between;font-variant-numeric:tabular-nums;">
                      <span style="color:${p.tooltipMuted}">最高:</span><span style="color:${color}">${highNum.toFixed(2)}</span>
                    </div>`
          } else if (param.seriesName.includes('MA')) {
            res += `<div style="display:flex;justify-content:space-between;font-variant-numeric:tabular-nums;">
                      <span style="color:${param.color}">${param.seriesName}:</span><span style="color:${p.tooltipText}">${param.value}</span>
                    </div>`
          } else if (param.seriesName === '成交量') {
            res += `<div style="display:flex;justify-content:space-between;margin-top:4px;border-top:1px dashed ${p.tooltipDivider};padding-top:4px;font-variant-numeric:tabular-nums;">
                      <span style="color:${p.tooltipMuted}">成交量:</span><span style="color:${p.tooltipText}">${formatCycleVolume(param.data[1])}</span>
                    </div>`
          }
        })
        return res
      }
    },
    axisPointer: {
      link: { xAxisIndex: 'all' },
      label: { backgroundColor: p.pointerLabelBg, color: p.pointerLabelText }
    },
    grid: [
      {
        left: 62,
        right: 18,
        top: '8%',
        height: '52%',
        containLabel: false
      },
      {
        left: 62,
        right: 18,
        top: '66%',
        height: '14%',
        containLabel: false
      }
    ],
    xAxis: [
      {
        type: 'category',
        data: categoryData,
        boundaryGap: false,
        axisLine: { lineStyle: { color: p.axisLineColor } },
        axisLabel: { show: false },
        axisTick: { show: false },
        splitLine: { show: false }
      },
      {
        type: 'category',
        gridIndex: 1,
        data: categoryData,
        boundaryGap: false,
        axisLine: { lineStyle: { color: p.axisLineColor } },
        axisTick: { show: false },
        axisLabel: { color: p.axisLabelColor, margin: 8 },
        splitLine: { show: false }
      }
    ],
    yAxis: [
      {
        scale: true,
        splitArea: { show: false },
        axisLine: { show: false },
        axisTick: { show: false },
        splitLine: { lineStyle: { color: p.splitLineColor, type: 'dashed' } },
        axisLabel: { color: p.axisLabelColor }
      },
      {
        scale: true,
        gridIndex: 1,
        splitNumber: 2,
        axisLabel: { show: false },
        axisLine: { show: false },
        axisTick: { show: false },
        splitLine: { show: false }
      }
    ],
    dataZoom: [
      {
        type: 'inside',
        xAxisIndex: [0, 1],
        start: 30,
        end: 100
      },
      {
        show: true,
        xAxisIndex: [0, 1],
        type: 'slider',
        bottom: 8,
        height: 16,
        borderColor: 'transparent',
        backgroundColor: p.sliderBg,
        fillerColor: p.sliderFiller,
        handleStyle: {
          color: p.sliderHandle,
          shadowBlur: 3,
          shadowColor: p.sliderHandleShadow
        },
        textStyle: { color: 'transparent' }
      }
    ],
    visualMap: {
      show: false,
      seriesIndex: 4,
      dimension: 2,
      pieces: [
        { value: 1, color: p.upVolColor },
        { value: -1, color: p.downVolColor }
      ]
    },
    series: [
      {
        name: '科创50指数',
        type: 'candlestick',
        data: values,
        itemStyle: {
          color: p.upColor,
          color0: p.downColor,
          borderColor: p.upBorderColor,
          borderColor0: p.downBorderColor,
          borderWidth: 1.5
        }
      },
      {
        name: 'MA5',
        type: 'line',
        data: ma5Data,
        smooth: true,
        showSymbol: false,
        lineStyle: { width: 1.6, color: p.ma5Color },
        itemStyle: { color: p.ma5Color }
      },
      {
        name: 'MA10',
        type: 'line',
        data: ma10Data,
        smooth: true,
        showSymbol: false,
        lineStyle: { width: 1.6, color: p.ma10Color },
        itemStyle: { color: p.ma10Color }
      },
      {
        name: 'MA20',
        type: 'line',
        data: ma20Data,
        smooth: true,
        showSymbol: false,
        lineStyle: { width: 1.6, color: p.ma20Color },
        itemStyle: { color: p.ma20Color }
      },
      {
        name: '成交量',
        type: 'bar',
        xAxisIndex: 1,
        yAxisIndex: 1,
        data: volumes,
        itemStyle: {
          borderRadius: [2, 2, 0, 0]
        }
      }
    ]
  }

  chartInstance.setOption(option, true)
}

const resizeChart = () => {
  chartInstance?.resize()
}

watch(() => props.data, () => {
  renderChart()
}, { deep: true })

watch(currentTheme, () => {
  renderChart()
})

onMounted(() => {
  if (props.data && props.data.length > 0) {
    renderChart()
  }
  window.addEventListener('resize', resizeChart)
  window.addEventListener('resize-echarts', resizeChart)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeChart)
  window.removeEventListener('resize-echarts', resizeChart)
  chartInstance?.dispose()
})
</script>

<style scoped>
.premium-chart-container {
  width: 100%;
  height: 100%;
  background: var(--dash-box-bg, #f7f9fc);
  border-radius: 10px;
  border: 1px solid var(--dash-grid-border, #e2e8f0);
  position: relative;
  overflow: hidden;
  transition: background-color 0.2s ease, border-color 0.2s ease;
}

.echarts-canvas {
  width: 100%;
  height: 100%;
  position: absolute;
  top: 0;
  left: 0;
}
</style>
