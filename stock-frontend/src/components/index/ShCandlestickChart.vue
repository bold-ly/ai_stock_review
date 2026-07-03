<template>
  <div class="candlestick-wrapper">
    <!-- ECharts 图表容器 -->
    <div ref="chartRef" class="chart-canvas"></div>

    <!-- 自定义浮层 Tooltip -->
    <div 
      v-if="tooltipInfo.visible" 
      class="custom-tooltip"
      :style="{ left: tooltipInfo.x + 'px', top: tooltipInfo.y + 'px' }"
    >
      <div class="tooltip-header">
        <span class="tooltip-date">日期: {{ tooltipInfo.data.date }}</span>
      </div>
      <div class="tooltip-body">
        <div class="info-row">
          <span class="label">开盘:</span>
          <span class="value default-color">{{ tooltipInfo.data.open }}</span>
        </div>
        <div class="info-row">
          <span class="label">收盘:</span>
          <span class="value" :class="getColorClass(tooltipInfo.data.changeVal)">{{ tooltipInfo.data.close }}</span>
        </div>
        <div class="info-row">
          <span class="label">最高:</span>
          <span class="value default-color">{{ tooltipInfo.data.high }}</span>
        </div>
        <div class="info-row">
          <span class="label">最低:</span>
          <span class="value default-color">{{ tooltipInfo.data.low }}</span>
        </div>
        <div class="info-row">
          <span class="label">涨跌:</span>
          <span class="value" :class="getColorClass(tooltipInfo.data.changeVal)">
            {{ tooltipInfo.data.changeVal }}({{ tooltipInfo.data.changePct }})
          </span>
        </div>
        <div class="info-row">
          <span class="label" style="color: #FF9800;">MA5:</span>
          <span class="value" style="color: #FF9800;">{{ tooltipInfo.data.ma5 }}</span>
        </div>
        <div class="info-row">
          <span class="label" style="color: #9C27B0;">MA10:</span>
          <span class="value" style="color: #9C27B0;">{{ tooltipInfo.data.ma10 }}</span>
        </div>
        <div class="info-row">
          <span class="label" style="color: #67C23A;">MA20:</span>
          <span class="value" style="color: #67C23A;">{{ tooltipInfo.data.ma20 }}</span>
        </div>
        <div class="info-row">
          <span class="label">成交量:</span>
          <span class="value" style="color: #00bcd4;">{{ tooltipInfo.data.volume }}</span>
        </div>
      </div>
      
      <!-- 涨停热点 -->
      <div class="tooltip-footer">
        <el-button
          v-for="(hot, idx) in topHotspots"
          :key="idx"
          :type="idx === 0 ? 'danger' : 'primary'"
          plain
          class="btn-block"
          :style="idx > 0 ? 'margin-top: 8px; margin-left: 0;' : ''"
          @click="handleHotspotClick(hot.name, $event)"
        >
          涨停热点: {{ hot.name }} ({{ hot.count }}只)
        </el-button>
        <div v-if="topHotspots.length === 0" class="no-hotspot-tip">
          暂无涨停热点数据
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch, shallowRef, computed } from 'vue'
import * as echarts from 'echarts'
import { getChartTheme, getChartFontSize, onChartThemeChange } from '@/utils/chartTheme'

const props = defineProps({
  data: {
    type: Array,
    required: true,
    default: () => []
  },
  ztPool: {
    type: Array,
    default: () => []
  }
})

const emit = defineEmits(['range-change', 'date-click'])

// 按行业分组统计涨停股数量，取 Top 2
const topHotspots = computed(() => {
  if (!props.ztPool || props.ztPool.length === 0) return []
  const industryMap = {}
  for (const item of props.ztPool) {
    const ind = item.industry || '其他'
    if (!industryMap[ind]) industryMap[ind] = 0
    industryMap[ind]++
  }
  return Object.entries(industryMap)
    .map(([name, count]) => ({ name, count }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 2)
})

const chartRef = ref(null)
const chartInstance = shallowRef(null)
let removeThemeListener = null

const buildDataZoomSlider = (startRatio) => {
  const isTech = document.documentElement.getAttribute('data-theme') === 'tech'
  const t = getChartTheme()

  if (isTech) {
    return {
      show: true,
      xAxisIndex: [0, 1],
      type: 'slider',
      brushSelect: false,
      bottom: '4%',
      height: 28,
      start: startRatio,
      end: 100,
      backgroundColor: 'rgba(13, 17, 23, 0.92)',
      borderColor: 'rgba(88, 166, 255, 0.35)',
      borderWidth: 1,
      fillerColor: {
        type: 'linear',
        x: 0,
        y: 0,
        x2: 1,
        y2: 0,
        colorStops: [
          { offset: 0, color: 'rgba(163, 113, 247, 0.42)' },
          { offset: 0.45, color: 'rgba(88, 166, 255, 0.55)' },
          { offset: 1, color: 'rgba(63, 185, 80, 0.38)' }
        ]
      },
      handleIcon: 'path://M10.7,0C10.7,0,10.7,1,10.7,1C11.5,1,12,1.5,12,2.3L12,16.7C12,17.5,11.5,18,10.7,18C10.7,18,10.7,19,10.7,19L1.3,19C1.3,19,1.3,18,1.3,18C0.5,18,0,17.5,0,16.7L0,2.3C0,1.5,0.5,1,1.3,1C1.3,1,1.3,0,1.3,0L10.7,0z M9.3,2L2.7,2L2.7,17L9.3,17L9.3,2z',
      handleSize: '90%',
      handleStyle: {
        color: {
          type: 'linear',
          x: 0,
          y: 0,
          x2: 0,
          y2: 1,
          colorStops: [
            { offset: 0, color: '#79b8ff' },
            { offset: 1, color: '#1f6feb' }
          ]
        },
        borderColor: '#58a6ff',
        borderWidth: 1,
        shadowBlur: 10,
        shadowColor: 'rgba(88, 166, 255, 0.65)'
      },
      moveHandleStyle: {
        color: '#a371f7',
        borderColor: '#bc8cff',
        borderWidth: 1
      },
      emphasis: {
        handleStyle: {
          shadowBlur: 14,
          shadowColor: 'rgba(163, 113, 247, 0.75)'
        }
      },
      dataBackground: {
        lineStyle: { color: 'rgba(88, 166, 255, 0.28)', width: 1 },
        areaStyle: { color: 'rgba(88, 166, 255, 0.06)' }
      },
      selectedDataBackground: {
        lineStyle: { color: 'rgba(163, 113, 247, 0.55)', width: 1.2 },
        areaStyle: { color: 'rgba(163, 113, 247, 0.12)' }
      },
      textStyle: { color: t.textColor, fontSize: getChartFontSize('label') }
    }
  }

  return {
    show: true,
    xAxisIndex: [0, 1],
    type: 'slider',
    brushSelect: false,
    bottom: '4%',
    height: 28,
    start: startRatio,
    end: 100,
    backgroundColor: 'rgba(30, 41, 59, 0.08)',
    borderColor: 'rgba(59, 113, 255, 0.35)',
    fillerColor: {
      type: 'linear',
      x: 0,
      y: 0,
      x2: 1,
      y2: 0,
      colorStops: [
        { offset: 0, color: 'rgba(128, 106, 245, 0.35)' },
        { offset: 0.5, color: 'rgba(59, 113, 255, 0.45)' },
        { offset: 1, color: 'rgba(16, 185, 129, 0.32)' }
      ]
    },
    handleIcon: 'path://M10.7,0C10.7,0,10.7,1,10.7,1C11.5,1,12,1.5,12,2.3L12,16.7C12,17.5,11.5,18,10.7,18C10.7,18,10.7,19,10.7,19L1.3,19C1.3,19,1.3,18,1.3,18C0.5,18,0,17.5,0,16.7L0,2.3C0,1.5,0.5,1,1.3,1C1.3,1,1.3,0,1.3,0L10.7,0z M9.3,2L2.7,2L2.7,17L9.3,17L9.3,2z',
    handleSize: '90%',
    handleStyle: {
      color: {
        type: 'linear',
        x: 0,
        y: 0,
        x2: 0,
        y2: 1,
        colorStops: [
          { offset: 0, color: '#5b8cff' },
          { offset: 1, color: '#3b71ff' }
        ]
      },
      borderColor: '#3b71ff',
      borderWidth: 1,
      shadowBlur: 8,
      shadowColor: 'rgba(59, 113, 255, 0.45)'
    },
    moveHandleStyle: {
      color: '#806af5',
      borderColor: '#9b87f5'
    },
    dataBackground: {
      lineStyle: { color: 'rgba(59, 113, 255, 0.22)' },
      areaStyle: { color: 'rgba(59, 113, 255, 0.05)' }
    },
    selectedDataBackground: {
      lineStyle: { color: 'rgba(128, 106, 245, 0.45)' },
      areaStyle: { color: 'rgba(128, 106, 245, 0.1)' }
    },
    textStyle: { color: t.textColor, fontSize: getChartFontSize('label') }
  }
}

const tooltipInfo = ref({
  visible: false,
  x: 0,
  y: 0,
  data: {}
})

const upColor = '#ec0000'
const upBorderColor = '#8A0000'
const downColor = '#00da3c'
const downBorderColor = '#008F28'

// 为了点击某日时只高亮那一天
const selectedDataIndex = ref(-1)

// 本地计算 N 日简单移动平均 (SMA)
const calcSMA = (data, field, period) => {
  const result = []
  for (let i = 0; i < data.length; i++) {
    if (i < period - 1) {
      result.push(null)
    } else {
      let sum = 0
      for (let j = i - period + 1; j <= i; j++) {
        sum += data[j][field]
      }
      result.push(Number((sum / period).toFixed(2)))
    }
  }
  return result
}

const splitData = (rawData) => {
  const categoryData = []
  const values = []
  const volumes = []
  
  // 本地计算 MA5, MA10, MA20
  const ma5 = calcSMA(rawData, 'close', 5)
  const ma10 = calcSMA(rawData, 'close', 10)
  const ma20 = calcSMA(rawData, 'close', 20)
  
  for (let i = 0; i < rawData.length; i++) {
    const item = rawData[i]
    categoryData.push(item.date)

    // 为每根 K 线附加 MA 值和涨跌信息
    const enrichedItem = {
      ...item,
      ma5: ma5[i],
      ma10: ma10[i],
      ma20: ma20[i],
      changeVal: item.changeVal != null ? item.changeVal : (item.close - item.open),
      changePct: item.changePct != null ? item.changePct : ((item.close - item.open) / item.open * 100)
    }

    // K线图数据: [open, close, low, high, enrichedItem]
    values.push([
      item.open,
      item.close,
      item.low,
      item.high,
      enrichedItem
    ])

    // 成交量柱状图: [index, volume_value, direction]
    // 成交量单位是手，直接使用即可；不需要 volumeVal 字段
    volumes.push([
      i,
      item.volume,
      item.open > item.close ? -1 : 1
    ])
  }
  return { categoryData, values, volumes, ma5, ma10, ma20 }
}

const renderChart = () => {
  if (!chartInstance.value) {
    chartInstance.value = echarts.init(chartRef.value)
    
    chartInstance.value.on('dataZoom', (params) => {
      const option = chartInstance.value.getOption()
      let startIdx, endIdx
      if (option && option.dataZoom && option.dataZoom.length > 0) {
        startIdx = option.dataZoom[0].startValue
        endIdx = option.dataZoom[0].endValue
      }
      
      if (startIdx !== undefined && endIdx !== undefined) {
        const { categoryData } = splitData(props.data)
        const startDate = categoryData[startIdx]
        const endDate = categoryData[endIdx]
        
        emit('range-change', {
          days: endIdx - startIdx + 1,
          startDate,
          endDate
        })
      }
      
      // 隐去 tooltip
      tooltipInfo.value.visible = false
      selectedDataIndex.value = -1
      updateChartStyle()
    })

    // 监听点击事件 -> 实现白色边框高亮和浮层 Tooltip
    chartInstance.value.on('click', (params) => {
      if (params.componentType === 'series') {
        const dataIndex = params.dataIndex
        const { values } = splitData(props.data)
        const rawDataPoint = values[dataIndex][4] // original data injected
        
        selectedDataIndex.value = dataIndex
        
        // Update tooltip info
        tooltipInfo.value = {
          visible: true,
          x: params.event.offsetX + 15,
          y: params.event.offsetY - 50,
          data: rawDataPoint
        }
        
        // 边界控制
        if (tooltipInfo.value.x + 220 > chartRef.value.clientWidth) {
          tooltipInfo.value.x = params.event.offsetX - 240
        }
        
        // 通知父组件加载该日的涨停热点数据
        emit('date-click', rawDataPoint.date)
        
        // 更新高亮边框样式
        updateChartStyle()
      }
    })
    
    // 点击空白处隐藏
    chartInstance.value.getZr().on('click', (params) => {
      if (!params.target) {
        tooltipInfo.value.visible = false
        selectedDataIndex.value = -1
        updateChartStyle()
      }
    })
    
    // 初始化配置
    initFullOption()
  } else {
    // 数据变化时重新配置选项，但不摧毁实例
    initFullOption()
  }

  updateChartStyle()
}

const initFullOption = () => {
  const { categoryData, values, volumes, ma5, ma10, ma20 } = splitData(props.data)
  const t = getChartTheme()
  const axisFont = getChartFontSize('axis')
  const labelFont = getChartFontSize('label')

  const candlestickData = values.map(val => ({ value: val }))
  const startRatio = props.data.length > 50 ? (1 - 50 / props.data.length) * 100 : 0

  const option = {
    backgroundColor: 'transparent',
    tooltip: { show: false },
    axisPointer: {
      link: { xAxisIndex: 'all' },
      label: {
        backgroundColor: t.backgroundColor,
        color: t.textColor,
        borderColor: t.axisLineColor,
        fontSize: labelFont
      }
    },
    dataZoom: [
      {
        type: 'inside',
        xAxisIndex: [0, 1],
        start: startRatio,
        end: 100
      },
      buildDataZoomSlider(startRatio)
    ],
    grid: [
      {
        left: '5%',
        right: '5%',
        top: '5%',
        height: '50%'
      },
      {
        left: '5%',
        right: '5%',
        top: '65%',
        height: '18%'
      }
    ],
    xAxis: [
      {
        type: 'category',
        data: categoryData,
        boundaryGap: false,
        axisLine: { onZero: false, lineStyle: { color: t.axisLineColor } },
        splitLine: { show: true, lineStyle: { type: 'dashed', color: t.splitLineColor } },
        axisLabel: { color: t.textColor, fontSize: axisFont },
        min: 'dataMin',
        max: 'dataMax'
      },
      {
        type: 'category',
        gridIndex: 1,
        data: categoryData,
        boundaryGap: false,
        axisLine: { onZero: false, lineStyle: { color: t.axisLineColor } },
        axisTick: { show: false },
        splitLine: { show: true, lineStyle: { type: 'dashed', color: t.splitLineColor } },
        axisLabel: { show: false },
        min: 'dataMin',
        max: 'dataMax'
      }
    ],
    yAxis: [
      {
        scale: true,
        splitArea: { show: false },
        splitLine: { show: true, lineStyle: { type: 'dashed', color: t.splitLineColor } },
        axisLabel: { color: t.textColor, fontSize: axisFont }
      },
      {
        scale: true,
        gridIndex: 1,
        splitNumber: 2,
        axisLabel: {
          show: true,
          color: t.textColor,
          fontSize: labelFont,
          formatter(value) {
            if (value === 0) return '0万'
            return `${Math.round(value / 10000)}万`
          }
        },
        axisLine: { show: false },
        axisTick: { show: false },
        splitLine: { show: true, lineStyle: { type: 'dashed', color: t.splitLineColor } }
      }
    ],
    series: [
      {
        name: 'K线',
        type: 'candlestick',
        data: candlestickData,
        itemStyle: {
          color: upColor,
          color0: downColor,
          borderColor: upColor,
          borderColor0: downColor
        }
      },
      {
        name: 'MA5',
        type: 'line',
        data: ma5.map(val => ({ value: val, symbolSize: 0 })),
        smooth: true,
        lineStyle: { color: '#FF9800', width: 1 },
        symbol: 'circle',
        showSymbol: true
      },
      {
        name: 'MA10',
        type: 'line',
        data: ma10.map(val => ({ value: val, symbolSize: 0 })),
        smooth: true,
        lineStyle: { color: '#9C27B0', width: 1 },
        symbol: 'circle',
        showSymbol: true
      },
      {
        name: 'MA20',
        type: 'line',
        data: ma20.map(val => ({ value: val, symbolSize: 0 })),
        smooth: true,
        lineStyle: { color: '#67C23A', width: 1 },
        symbol: 'circle',
        showSymbol: true
      },
      {
        name: '成交量',
        type: 'bar',
        xAxisIndex: 1,
        yAxisIndex: 1,
        data: volumes,
        itemStyle: {
          color: (params) => params.data[2] === 1 ? upColor : downColor
        }
      }
    ]
  }

  chartInstance.value.setOption(option, true) // 取代之前的配置
  
  // 初始化触发一下 range-change
  const currentOption = chartInstance.value.getOption()
  if (currentOption && currentOption.dataZoom && currentOption.dataZoom.length > 0) {
    const startIdx = currentOption.dataZoom[0].startValue
    const endIdx = currentOption.dataZoom[0].endValue
    if (startIdx !== undefined && endIdx !== undefined) {
      emit('range-change', {
        days: endIdx - startIdx + 1,
        startDate: categoryData[startIdx],
        endDate: categoryData[endIdx]
      })
    }
  }
}

const updateChartStyle = () => {
  if (!chartInstance.value) return
  
  const { values, ma5, ma10, ma20 } = splitData(props.data)
  
  const candlestickData = values.map((val, index) => {
    return {
      value: val,
      itemStyle: index === selectedDataIndex.value ? {
        borderColor: '#fff',
        borderColor0: '#fff',
        borderWidth: 2,
        shadowBlur: 10,
        shadowColor: 'rgba(255, 255, 255, 0.8)'
      } : undefined
    }
  })

  const formatLineData = (lineArr) => {
    return lineArr.map((val, index) => {
      return {
        value: val,
        symbolSize: index === selectedDataIndex.value ? 6 : 0,
        itemStyle: index === selectedDataIndex.value ? { opacity: 1, borderWidth: 2, borderColor: '#fff' } : { opacity: 0 }
      }
    })
  }

  // 仅增量更新 series 的数据和样式，不碰其他配置如 dataZoom 以免拉取重置
  chartInstance.value.setOption({
    series: [
      { name: 'K线', data: candlestickData },
      { name: 'MA5', data: formatLineData(ma5) },
      { name: 'MA10', data: formatLineData(ma10) },
      { name: 'MA20', data: formatLineData(ma20) }
    ]
  })
}

const handleResize = () => {
  chartInstance.value && chartInstance.value.resize()
}

const getColorClass = (val) => {
  if (!val) return 'default-color'
  const isUp = val.toString().startsWith('+') || parseFloat(val) > 0
  return isUp ? 'text-danger' : 'text-success'
}

const handleHotspotClick = (id, event) => {
  event.stopPropagation()
  console.log('Clicked hotspot placeholder:', id)
}

watch(() => props.data, () => {
  tooltipInfo.value.visible = false
  selectedDataIndex.value = -1
  if (props.data && props.data.length > 0) {
    renderChart()
  }
}, { deep: true })

onMounted(() => {
  if (props.data && props.data.length > 0) {
    renderChart()
  }
  window.addEventListener('resize', handleResize)
  removeThemeListener = onChartThemeChange(() => {
    if (chartInstance.value && props.data?.length) {
      initFullOption()
      updateChartStyle()
    }
  })
})

onBeforeUnmount(() => {
  removeThemeListener?.()
  removeThemeListener = null
  if (chartInstance.value) {
    chartInstance.value.dispose()
    chartInstance.value = null
  }
  window.removeEventListener('resize', handleResize)
})
</script>

<style scoped lang="scss">
.chart-canvas {
  width: 100%;
  height: 100%;
}

.custom-tooltip {
  position: absolute;
  z-index: 999;
  background: var(--card-bg-color);
  border-radius: 8px;
  box-shadow:
    0 0 0 1px rgba(88, 166, 255, 0.25),
    0 8px 24px rgba(0, 0, 0, 0.35);
  border: 1px solid var(--dash-grid-border);
  width: 240px;
  padding: 14px 16px;
  pointer-events: auto;
}

.tooltip-header {
  font-weight: 700;
  font-size: var(--dash-content);
  color: var(--text-color-primary);
  border-bottom: 1px solid var(--dash-grid-border);
  padding-bottom: 8px;
  margin-bottom: 8px;
}

.tooltip-body {
  font-size: var(--dash-content-sm);
}

.info-row {
  display: flex;
  justify-content: space-between;
  margin-bottom: 6px;
}

.info-row .label {
  color: var(--dash-text-label);
  font-weight: 600;
}

.info-row .value {
  font-weight: 700;
}

.default-color {
  color: var(--text-color-primary);
}

.text-danger {
  color: #f56c6c;
}

.text-success {
  color: #67c23a;
}

.tooltip-footer {
  margin-top: 12px;
  border-top: 1px solid var(--dash-grid-border);
  padding-top: 12px;

  :deep(.el-button) {
    font-size: var(--dash-content-sm);
  }
}

.btn-block {
  width: 100%;
  display: block;
}

.no-hotspot-tip {
  text-align: center;
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  padding: 4px 0;
}
</style>
