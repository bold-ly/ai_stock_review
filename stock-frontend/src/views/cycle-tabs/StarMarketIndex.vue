<template>
  <div class="premium-chart-container star-theme" v-loading="loading">
    <div ref="chartRef" class="echarts-canvas"></div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  data: {
    type: Array,
    required: true,
    default: () => []
  }
})

const chartRef = ref(null)
let chartInstance = null
const loading = ref(false)

// 科创板专属配色：硬核科技风，亮橙/亮金 与 电光蓝
const upColor = '#ff6b00' 
const upBorderColor = '#ff8833'
const downColor = '#00aaff' 
const downBorderColor = '#33bbff'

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

  const categoryData = []
  const values = []
  const volumes = []

  // 模拟科创指数数值范围 (约 800-1100)
  // 原 Mock 数据（如上证3000点），做一下换算 0.3 左右
  const multiplier = 0.3 

  props.data.forEach((item, index) => {
    categoryData.push(item.date)
    const open = (parseFloat(item.open) * multiplier).toFixed(2)
    const close = (parseFloat(item.close) * multiplier).toFixed(2)
    const low = (parseFloat(item.low) * multiplier).toFixed(2)
    const high = (parseFloat(item.high) * multiplier).toFixed(2)
    
    values.push([open, close, low, high])
    volumes.push([index, (item.vol || item.volume || 0), parseFloat(close) > parseFloat(open) ? 1 : -1])
  })

  const ma5Data = calculateMA(5, props.data).map(v => v !== '-' ? (v * multiplier).toFixed(2) : '-')
  const ma10Data = calculateMA(10, props.data).map(v => v !== '-' ? (v * multiplier).toFixed(2) : '-')
  const ma20Data = calculateMA(20, props.data).map(v => v !== '-' ? (v * multiplier).toFixed(2) : '-')

  const option = {
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'cross',
        crossStyle: {
          color: 'rgba(255,255,255,0.4)'
        }
      },
      backgroundColor: 'rgba(15, 25, 45, 0.85)',
      borderColor: 'rgba(0, 170, 255, 0.3)',
      textStyle: { color: '#fff' },
      padding: 16,
      borderRadius: 12,
      backdropFilter: 'blur(10px)',
      formatter: function (params) {
        let res = `<div style="font-weight:bold;margin-bottom:8px;font-size:14px;color:#00aaff;">科创指数: ${params[0].name}</div>`
        params.forEach(param => {
          if (param.seriesName === '科创指数') {
            const data = param.data
            const isUp = data[2] >= data[1]
            const color = isUp ? upColor : downColor
            res += `<div style="display:flex;justify-content:space-between;min-width:140px;">
                      <span style="color:#aaa">开盘:</span><span style="color:${color}">${data[1]}</span>
                    </div>`
            res += `<div style="display:flex;justify-content:space-between;">
                      <span style="color:#aaa">收盘:</span><span style="color:${color}">${data[2]}</span>
                    </div>`
            res += `<div style="display:flex;justify-content:space-between;">
                      <span style="color:#aaa">最低:</span><span style="color:${color}">${data[3]}</span>
                    </div>`
            res += `<div style="display:flex;justify-content:space-between;">
                      <span style="color:#aaa">最高:</span><span style="color:${color}">${data[4]}</span>
                    </div>`
          } else if (param.seriesName.includes('MA')) {
            res += `<div style="display:flex;justify-content:space-between;">
                      <span style="color:${param.color}">${param.seriesName}:</span><span style="color:#fff">${param.value}</span>
                    </div>`
          } else if (param.seriesName === '成交量') {
            res += `<div style="display:flex;justify-content:space-between;">
                      <span style="color:#aaa">成交量:</span><span style="color:#fff">${param.data[1]}</span>
                    </div>`
          }
        })
        return res
      }
    },
    axisPointer: {
      link: { xAxisIndex: 'all' },
      label: { backgroundColor: '#112233' }
    },
    grid: [
      {
        left: '6%',
        right: '3%',
        top: '8%',
        height: '60%',
        containLabel: false
      },
      {
        left: '6%',
        right: '3%',
        top: '73%',
        height: '18%',
        containLabel: false
      }
    ],
    xAxis: [
      {
        type: 'category',
        data: categoryData,
        boundaryGap: false,
        axisLine: { lineStyle: { color: 'rgba(255,255,255,0.1)' } },
        axisLabel: { show: false },
        axisTick: { show: false },
        splitLine: { show: false }
      },
      {
        type: 'category',
        gridIndex: 1,
        data: categoryData,
        boundaryGap: false,
        axisLine: { lineStyle: { color: 'rgba(255,255,255,0.1)' } },
        axisTick: { show: false },
        axisLabel: { color: 'rgba(255,255,255,0.5)', margin: 16 },
        splitLine: { show: false }
      }
    ],
    yAxis: [
      {
        scale: true,
        splitArea: { show: false },
        axisLine: { show: false },
        axisTick: { show: false },
        splitLine: { lineStyle: { color: 'rgba(255,255,255,0.05)', type: 'dashed' } },
        axisLabel: { color: 'rgba(255,255,255,0.6)' }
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
        bottom: '2%',
        height: 16,
        borderColor: 'transparent',
        backgroundColor: 'rgba(255,255,255,0.02)',
        fillerColor: 'rgba(0, 170, 255, 0.2)',
        handleStyle: {
          color: '#00aaff',
          shadowBlur: 3,
          shadowColor: 'rgba(0, 0, 0, 0.6)'
        },
        textStyle: { color: 'transparent' }
      }
    ],
    visualMap: {
      show: false,
      seriesIndex: 4,
      dimension: 2,
      pieces: [
        { value: 1, color: 'rgba(255, 107, 0, 0.6)' },
        { value: -1, color: 'rgba(0, 170, 255, 0.6)' }
      ]
    },
    series: [
      {
        name: '科创指数',
        type: 'candlestick',
        data: values,
        itemStyle: {
          color: upColor,
          color0: downColor,
          borderColor: upBorderColor,
          borderColor0: downBorderColor,
          borderWidth: 2,
          shadowBlur: 6,
          shadowColor: 'rgba(255, 255, 255, 0.2)'
        }
      },
      {
        name: 'MA5',
        type: 'line',
        data: ma5Data,
        smooth: true,
        showSymbol: false,
        lineStyle: { width: 2, color: '#e6a23c', shadowBlur: 8, shadowColor: 'rgba(230,162,60,0.5)' },
        itemStyle: { color: '#e6a23c' }
      },
      {
        name: 'MA10',
        type: 'line',
        data: ma10Data,
        smooth: true,
        showSymbol: false,
        lineStyle: { width: 2, color: '#409eff', shadowBlur: 8, shadowColor: 'rgba(64,158,255,0.5)' },
        itemStyle: { color: '#409eff' }
      },
      {
        name: 'MA20',
        type: 'line',
        data: ma20Data,
        smooth: true,
        showSymbol: false,
        lineStyle: { width: 2, color: '#00fa9a', shadowBlur: 8, shadowColor: 'rgba(0,250,154,0.5)' },
        itemStyle: { color: '#00fa9a' }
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

  chartInstance.setOption(option)
}

const resizeChart = () => {
  chartInstance?.resize()
}

watch(() => props.data, () => {
  renderChart()
}, { deep: true })

onMounted(() => {
  if (props.data && props.data.length > 0) {
    renderChart()
  }
  window.addEventListener('resize', resizeChart)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeChart)
  chartInstance?.dispose()
})
</script>

<style scoped>
.premium-chart-container.star-theme {
  width: 100%;
  height: 100%;
  /* 专属科创板背景：代表硬科技的深邃冷灰蓝色 */
  background: radial-gradient(circle at top right, rgba(15, 35, 60, 0.8) 0%, rgba(5, 10, 15, 0.95) 100%);
  border-radius: 12px;
  border: 1px solid rgba(0, 170, 255, 0.2);
  box-shadow: inset 0 0 50px rgba(0, 170, 255, 0.05);
  position: relative;
  overflow: hidden;
}

.echarts-canvas {
  width: 100%;
  height: 100%;
  position: absolute;
  top: 0;
  left: 0;
}
</style>
