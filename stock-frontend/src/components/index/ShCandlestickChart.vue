<template>
  <div class="candlestick-wrapper">
    <div class="ma-legend">
      <button
        v-for="item in maLegendItems"
        :key="item.key"
        type="button"
        class="ma-item"
        :class="{ inactive: !maVisible[item.key] }"
        @click="toggleMa(item.key)"
      >
        <span class="ma-marker" :class="[item.markerClass, item.key]"></span>
        <span class="ma-label">{{ item.label }}</span>
      </button>
    </div>
    <!-- ECharts 图表容器 -->
    <div ref="chartRef" class="chart-canvas"></div>

    <!-- 自定义浮层 Tooltip -->
    <div
      v-if="tooltipInfo.visible"
      class="custom-tooltip"
      :class="{ 'volume-only': tooltipInfo.mode === 'volume' }"
      :style="{ left: tooltipInfo.x + 'px', top: tooltipInfo.y + 'px' }"
      @mouseenter="onTooltipEnter"
      @mouseleave="onTooltipLeave"
    >
      <div class="tooltip-header">
        <span class="tooltip-date">日期: {{ tooltipInfo.data.date }}</span>
      </div>

      <div v-if="tooltipInfo.mode === 'volume'" class="tooltip-body volume-body">
        <div class="info-row">
          <span class="label">成交量:</span>
          <span class="value volume-value">{{ formatVolume(tooltipInfo.data.volume) }}</span>
        </div>
      </div>

      <template v-else>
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
          <div v-if="maVisible.ma5" class="info-row">
            <span class="label ma5-label">MA5:</span>
            <span class="value ma5-value">{{ tooltipInfo.data.ma5 ?? '-' }}</span>
          </div>
          <div v-if="maVisible.ma10" class="info-row">
            <span class="label ma10-label">MA10:</span>
            <span class="value ma10-value">{{ tooltipInfo.data.ma10 ?? '-' }}</span>
          </div>
          <div v-if="maVisible.ma20" class="info-row">
            <span class="label ma20-label">MA20:</span>
            <span class="value ma20-value">{{ tooltipInfo.data.ma20 ?? '-' }}</span>
          </div>
          <div class="info-row">
            <span class="label">成交量:</span>
            <span class="value volume-value">{{ formatVolume(tooltipInfo.data.volume) }}</span>
          </div>
        </div>

        <div class="tooltip-footer">
          <div
            v-for="(hot, idx) in topHotspots"
            :key="hot.name"
            class="hotspot-item"
            :class="[`hotspot-${idx}`, { active: activeHotspotIdx === idx }]"
            @mouseenter="showHotspotPopover($event, idx)"
            @mouseleave="scheduleHideHotspotPopover"
          >
            <span class="hotspot-label">涨停热点: {{ hot.name }} ({{ hot.count }}只)</span>
          </div>
          <div v-if="topHotspots.length === 0" class="no-hotspot-tip">
            暂无涨停热点数据
          </div>
        </div>
      </template>
    </div>

    <Teleport to="body">
      <div
        v-if="activeHotspotIdx >= 0 && activeHotspot"
        ref="hotspotPanelRef"
        class="hotspot-popover-panel"
        :style="hotspotPopoverStyle"
        @mouseenter="onHotspotPopoverEnter"
        @mouseleave="onHotspotPopoverLeave"
      >
        <div class="popover-title">{{ activeHotspot.name }} · {{ activeHotspot.count }}只</div>
        <div class="hotspot-stock-list">
          <div
            v-for="stock in activeHotspot.stocks"
            :key="stock.code"
            class="hotspot-stock"
          >
            <span class="stock-main">{{ stock.name }}（{{ stock.code }}）</span>
            <span v-if="stock.changePct != null" class="stock-pct">{{ stock.changePct }}%</span>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch, shallowRef, computed, nextTick } from 'vue'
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

// 按行业分组统计涨停股，取 Top 2
const topHotspots = computed(() => {
  if (!props.ztPool || props.ztPool.length === 0) return []
  const industryMap = {}
  for (const item of props.ztPool) {
    const ind = item.industry || '其他'
    if (!industryMap[ind]) industryMap[ind] = []
    industryMap[ind].push(item)
  }
  return Object.entries(industryMap)
    .map(([name, stocks]) => ({ name, count: stocks.length, stocks }))
    .sort((a, b) => b.count - a.count)
    .slice(0, 2)
})

const chartRef = ref(null)
const hotspotPanelRef = ref(null)
const chartInstance = shallowRef(null)
let removeThemeListener = null
let resizeObserver = null

const maVisible = ref({
  ma5: true,
  ma10: true,
  ma20: true
})

const maLegendItems = [
  { key: 'ma5', label: 'MA5 五日均线', markerClass: 'marker-circle' },
  { key: 'ma10', label: 'MA10 十日均线', markerClass: 'marker-square' },
  { key: 'ma20', label: 'MA20 二十日均线', markerClass: 'marker-circle' }
]

const MA_NAME_MAP = {
  ma5: 'MA5',
  ma10: 'MA10',
  ma20: 'MA20'
}

const getMaLegendSelected = () => ({
  MA5: maVisible.value.ma5,
  MA10: maVisible.value.ma10,
  MA20: maVisible.value.ma20
})

const toggleMa = (key) => {
  maVisible.value[key] = !maVisible.value[key]
  applyMaVisibility(key)
}

const applyMaVisibility = (toggledKey) => {
  if (!chartInstance.value) return

  const { ma5, ma10, ma20 } = getSplitData()
  const buildMaSeries = (name, data, color, key) => {
    const visible = maVisible.value[key]
    return {
      name,
      type: 'line',
      data: data.map((val) => ({ value: val, symbolSize: 0 })),
      smooth: true,
      showSymbol: false,
      lineStyle: {
        color,
        width: visible ? 1.5 : 0,
        opacity: visible ? 1 : 0
      },
      itemStyle: {
        opacity: visible ? 1 : 0
      }
    }
  }

  chartInstance.value.setOption({
    legend: {
      selected: getMaLegendSelected()
    },
    series: [
      { name: 'K线' },
      buildMaSeries('MA5', ma5, '#FF9800', 'ma5'),
      buildMaSeries('MA10', ma10, '#9C27B0', 'ma10'),
      buildMaSeries('MA20', ma20, '#67C23A', 'ma20'),
      { name: '成交量' }
    ]
  })

  if (toggledKey && MA_NAME_MAP[toggledKey]) {
    chartInstance.value.dispatchAction({
      type: maVisible.value[toggledKey] ? 'legendSelect' : 'legendUnSelect',
      name: MA_NAME_MAP[toggledKey]
    })
  }
}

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
  mode: 'kline',
  x: 0,
  y: 0,
  data: {}
})
const tooltipPinned = ref(false)
const activeHotspotIdx = ref(-1)
const hotspotPopoverStyle = ref({})
let lastHoverDate = ''
let hoverDateTimer = null
let hideTooltipTimer = null
let hideHotspotTimer = null
let lastHoverKey = ''
let chartSplitCache = null
let chartSplitCacheKey = ''

const HOTSPOT_POPOVER_WIDTH = 360
const HOTSPOT_ROW_HEIGHT = 46
const HOTSPOT_TITLE_HEIGHT = 56
const VIEWPORT_PAD = 12

const activeHotspot = computed(() => {
  if (activeHotspotIdx.value < 0) return null
  return topHotspots.value[activeHotspotIdx.value] || null
})

const layoutHotspotPopover = (anchorEl) => {
  if (!anchorEl || !activeHotspot.value) return

  const itemRect = anchorEl.getBoundingClientRect()
  const vw = window.innerWidth
  const vh = window.innerHeight
  const gap = 6
  const stockCount = activeHotspot.value.stocks?.length || 0
  const idealHeight = HOTSPOT_TITLE_HEIGHT + stockCount * HOTSPOT_ROW_HEIGHT + 24
  const maxHeight = vh - VIEWPORT_PAD * 2
  const panelHeight = Math.min(idealHeight, maxHeight)

  let left = itemRect.right + gap
  if (left + HOTSPOT_POPOVER_WIDTH > vw - VIEWPORT_PAD) {
    left = itemRect.left - gap - HOTSPOT_POPOVER_WIDTH
  }
  left = Math.max(VIEWPORT_PAD, Math.min(left, vw - HOTSPOT_POPOVER_WIDTH - VIEWPORT_PAD))

  let top = itemRect.top + itemRect.height / 2 - panelHeight / 2
  top = Math.max(VIEWPORT_PAD, Math.min(top, vh - VIEWPORT_PAD - panelHeight))

  hotspotPopoverStyle.value = {
    position: 'fixed',
    left: `${left}px`,
    top: `${top}px`,
    width: `${HOTSPOT_POPOVER_WIDTH}px`,
    maxHeight: `${panelHeight}px`,
    zIndex: 10050
  }

  nextTick(() => {
    const panel = hotspotPanelRef.value
    if (!panel) return
    const rect = panel.getBoundingClientRect()
    let adjustedTop = rect.top
    if (rect.bottom > vh - VIEWPORT_PAD) {
      adjustedTop = vh - VIEWPORT_PAD - rect.height
    }
    if (adjustedTop < VIEWPORT_PAD) adjustedTop = VIEWPORT_PAD
    if (Math.abs(adjustedTop - rect.top) > 1) {
      hotspotPopoverStyle.value = {
        ...hotspotPopoverStyle.value,
        top: `${adjustedTop}px`,
        maxHeight: `${vh - VIEWPORT_PAD * 2}px`
      }
    }
  })
}

const getSplitData = () => {
  const data = props.data || []
  const key = data.length
    ? `${data.length}-${data[0]?.date}-${data[data.length - 1]?.date}`
    : 'empty'
  if (chartSplitCache && chartSplitCacheKey === key) {
    return chartSplitCache
  }
  chartSplitCacheKey = key
  chartSplitCache = splitData(data)
  return chartSplitCache
}

const invalidateSplitCache = () => {
  chartSplitCache = null
  chartSplitCacheKey = ''
}

const cancelHideTooltip = () => {
  clearTimeout(hideTooltipTimer)
}

const scheduleHideTooltip = () => {
  cancelHideTooltip()
  hideTooltipTimer = setTimeout(() => {
    if (!tooltipPinned.value) {
      tooltipInfo.value.visible = false
      selectedDataIndex.value = -1
      activeHotspotIdx.value = -1
      lastHoverKey = ''
      updateChartStyle()
    }
  }, 280)
}

const onTooltipEnter = () => {
  cancelHideTooltip()
  tooltipPinned.value = true
}

const onTooltipLeave = () => {
  tooltipPinned.value = false
  scheduleHideTooltip()
}

const showHotspotPopover = (event, idx) => {
  clearTimeout(hideHotspotTimer)
  cancelHideTooltip()
  tooltipPinned.value = true
  activeHotspotIdx.value = idx

  nextTick(() => {
    layoutHotspotPopover(event.currentTarget)
  })
}

const scheduleHideHotspotPopover = () => {
  clearTimeout(hideHotspotTimer)
  hideHotspotTimer = setTimeout(() => {
    activeHotspotIdx.value = -1
  }, 220)
}

const onHotspotPopoverEnter = () => {
  clearTimeout(hideHotspotTimer)
  cancelHideTooltip()
  tooltipPinned.value = true
}

const onHotspotPopoverLeave = () => {
  scheduleHideHotspotPopover()
}

const KLINE_SERIES = new Set(['K线', 'MA5', 'MA10', 'MA20'])

const formatVolume = (volume) => {
  const vol = Number(volume) || 0
  if (vol >= 100000000) return `${(vol / 100000000).toFixed(2)}亿手`
  if (vol >= 10000) return `${(vol / 10000).toFixed(2)}万手`
  return `${vol.toLocaleString()}手`
}

const positionTooltip = (offsetX, offsetY, narrow = false) => {
  const width = narrow ? 180 : 250
  let x = offsetX + 12
  let y = offsetY - 48
  if (chartRef.value) {
    if (x + width > chartRef.value.clientWidth - 4) {
      x = Math.max(4, offsetX - width - 8)
    }
    if (y < 4) y = offsetY + 12
    if (y + 360 > chartRef.value.clientHeight) {
      y = Math.max(4, chartRef.value.clientHeight - 360)
    }
  }
  return { x, y }
}

const emitDateHover = (date) => {
  if (!date || date === lastHoverDate) return
  clearTimeout(hoverDateTimer)
  hoverDateTimer = setTimeout(() => {
    lastHoverDate = date
    emit('date-click', date)
  }, 200)
}

const hideTooltip = () => {
  scheduleHideTooltip()
}

const handleSeriesHover = (params) => {
  if (params.componentType !== 'series' || params.dataIndex == null) return
  if (tooltipPinned.value && activeHotspotIdx.value >= 0) return

  const dataIndex = params.dataIndex
  const hoverKey = `${params.seriesName}-${dataIndex}`
  if (hoverKey === lastHoverKey && tooltipInfo.value.visible) return

  cancelHideTooltip()
  tooltipPinned.value = false
  activeHotspotIdx.value = -1

  const offsetX = params.event?.offsetX ?? 0
  const offsetY = params.event?.offsetY ?? 0
  const { categoryData, values } = getSplitData()
  const indexChanged = selectedDataIndex.value !== dataIndex

  if (params.seriesName === '成交量') {
    const volume = Array.isArray(params.data) ? params.data[1] : params.data?.value?.[1]
    const pos = positionTooltip(offsetX, offsetY, true)
    tooltipInfo.value = {
      visible: true,
      mode: 'volume',
      x: pos.x,
      y: pos.y,
      data: {
        date: categoryData[dataIndex],
        volume
      }
    }
    lastHoverKey = hoverKey
    if (indexChanged) {
      selectedDataIndex.value = dataIndex
      updateChartStyle()
    }
    return
  }

  if (!KLINE_SERIES.has(params.seriesName)) return

  const rawDataPoint = values[dataIndex]?.[4]
  if (!rawDataPoint) return

  const pos = positionTooltip(offsetX, offsetY, false)
  tooltipInfo.value = {
    visible: true,
    mode: 'kline',
    x: pos.x,
    y: pos.y,
    data: rawDataPoint
  }
  lastHoverKey = hoverKey
  if (indexChanged) {
    selectedDataIndex.value = dataIndex
    emitDateHover(rawDataPoint.date)
    updateChartStyle()
  }
}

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
        const { categoryData } = getSplitData()
        const startDate = categoryData[startIdx]
        const endDate = categoryData[endIdx]
        
        emit('range-change', {
          days: endIdx - startIdx + 1,
          startDate,
          endDate
        })
      }
      
      // 隐去 tooltip
      cancelHideTooltip()
      tooltipPinned.value = false
      tooltipInfo.value.visible = false
      selectedDataIndex.value = -1
      lastHoverDate = ''
      lastHoverKey = ''
      updateChartStyle()
    })

    chartInstance.value.on('mouseover', handleSeriesHover)
    chartInstance.value.on('globalout', hideTooltip)
    
    initFullOption()
  } else {
    // 数据变化时重新配置选项，但不摧毁实例
    initFullOption()
  }

  updateChartStyle()
  nextTick(() => {
    updateChartHeight()
  })
}

const initFullOption = () => {
  const { categoryData, values, volumes, ma5, ma10, ma20 } = getSplitData()
  const t = getChartTheme()
  const axisFont = getChartFontSize('axis')
  const labelFont = getChartFontSize('label')

  const candlestickData = values.map(val => ({ value: val }))
  const startRatio = props.data.length > 50 ? (1 - 50 / props.data.length) * 100 : 0

  const buildMaLineSeries = (name, data, color, key) => {
    const visible = maVisible.value[key]
    return {
      name,
      type: 'line',
      data: data.map((val) => ({ value: val, symbolSize: 0 })),
      smooth: true,
      lineStyle: {
        color,
        width: visible ? 1.5 : 0,
        opacity: visible ? 1 : 0
      },
      symbol: 'circle',
      showSymbol: false,
      itemStyle: {
        opacity: visible ? 1 : 0
      }
    }
  }

  const option = {
    backgroundColor: 'transparent',
    tooltip: { show: false },
    legend: {
      show: false,
      data: ['MA5', 'MA10', 'MA20'],
      selected: getMaLegendSelected()
    },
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
      buildMaLineSeries('MA5', ma5, '#FF9800', 'ma5'),
      buildMaLineSeries('MA10', ma10, '#9C27B0', 'ma10'),
      buildMaLineSeries('MA20', ma20, '#67C23A', 'ma20'),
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
  
  const { values, volumes, ma5, ma10, ma20 } = getSplitData()
  const highlightIdx = selectedDataIndex.value
  
  const candlestickData = values.map((val, index) => {
    return {
      value: val,
      itemStyle: index === highlightIdx ? {
        borderColor: '#fff',
        borderColor0: '#fff',
        borderWidth: 2,
        shadowBlur: 10,
        shadowColor: 'rgba(255, 255, 255, 0.8)'
      } : undefined
    }
  })

  const volumeData = volumes.map((vol, index) => {
    if (index !== highlightIdx) return vol
    const isUp = vol[2] === 1
    return {
      value: vol,
      itemStyle: {
        color: isUp ? upColor : downColor,
        opacity: 1,
        shadowBlur: 12,
        shadowColor: 'rgba(255, 255, 255, 0.7)',
        borderColor: '#fff',
        borderWidth: 2
      }
    }
  })

  const formatLineData = (lineArr, key) => {
    const visible = maVisible.value[key]
    return lineArr.map((val, index) => {
      return {
        value: val,
        symbolSize: visible && index === highlightIdx ? 6 : 0,
        itemStyle: visible && index === highlightIdx
          ? { opacity: 1, borderWidth: 2, borderColor: '#fff' }
          : { opacity: 0 }
      }
    })
  }

  const buildMaPatch = (name, data, color, key) => {
    const visible = maVisible.value[key]
    return {
      name,
      data: formatLineData(data, key),
      lineStyle: {
        color,
        width: visible ? 1.5 : 0,
        opacity: visible ? 1 : 0
      },
      itemStyle: {
        opacity: visible ? 1 : 0
      }
    }
  }

  chartInstance.value.setOption({
    legend: {
      selected: getMaLegendSelected()
    },
    series: [
      { name: 'K线', data: candlestickData },
      buildMaPatch('MA5', ma5, '#FF9800', 'ma5'),
      buildMaPatch('MA10', ma10, '#9C27B0', 'ma10'),
      buildMaPatch('MA20', ma20, '#67C23A', 'ma20'),
      { name: '成交量', data: volumeData }
    ]
  })
}

const updateChartHeight = () => {
  if (!chartRef.value) return
  const top = chartRef.value.getBoundingClientRect().top
  const height = Math.max(520, window.innerHeight - top - 24)
  chartRef.value.style.height = `${height}px`
  chartInstance.value?.resize()
}

const handleResize = () => {
  updateChartHeight()
}

const getColorClass = (val) => {
  if (!val) return 'default-color'
  const isUp = val.toString().startsWith('+') || parseFloat(val) > 0
  return isUp ? 'text-danger' : 'text-success'
}

watch(() => props.data, () => {
  invalidateSplitCache()
  tooltipInfo.value.visible = false
  selectedDataIndex.value = -1
  activeHotspotIdx.value = -1
  lastHoverDate = ''
  lastHoverKey = ''
  if (props.data && props.data.length > 0) {
    renderChart()
  }
}, { deep: true })

onMounted(() => {
  if (props.data && props.data.length > 0) {
    renderChart()
  }
  window.addEventListener('resize', handleResize)
  if (chartRef.value && typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(() => updateChartHeight())
    resizeObserver.observe(chartRef.value.parentElement || chartRef.value)
  }
  removeThemeListener = onChartThemeChange(() => {
    if (chartInstance.value && props.data?.length) {
      initFullOption()
      updateChartStyle()
      nextTick(updateChartHeight)
    }
  })
})

onBeforeUnmount(() => {
  clearTimeout(hoverDateTimer)
  clearTimeout(hideHotspotTimer)
  cancelHideTooltip()
  resizeObserver?.disconnect()
  resizeObserver = null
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
.candlestick-wrapper {
  position: relative;
  width: 100%;
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow: visible;
}

.ma-legend {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  margin-bottom: 12px;
  font-size: var(--dash-content-sm);
}

.ma-item {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 4px 10px;
  border: 1px solid transparent;
  border-radius: 6px;
  background: transparent;
  color: var(--text-color-primary);
  font-weight: 600;
  cursor: pointer;
  transition: opacity 0.2s ease, background 0.2s ease;

  &:hover {
    background: rgba(59, 113, 255, 0.08);
  }

  &.inactive {
    opacity: 0.45;

    .ma-marker {
      background: var(--dash-text-label) !important;
    }
  }
}

.ma-marker {
  flex-shrink: 0;

  &.marker-circle {
    width: 10px;
    height: 10px;
    border-radius: 50%;
  }

  &.marker-square {
    width: 10px;
    height: 10px;
    border-radius: 2px;
  }

  &.ma5 { background: #ff9800; }
  &.ma10 { background: #9c27b0; }
  &.ma20 { background: #67c23a; }
}

.ma-label {
  white-space: nowrap;
}

.chart-canvas {
  width: 100%;
  flex: 1;
  min-height: 520px;
}

.custom-tooltip {
  position: absolute;
  z-index: 999;
  background: var(--card-bg-color);
  color: var(--text-color-primary);
  border-radius: 8px;
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.14);
  border: 1px solid var(--dash-grid-border);
  width: 250px;
  padding: 14px 16px;
  pointer-events: auto;
  overflow: visible;

  &.volume-only {
    width: 180px;
  }
}

:global(html[data-theme="tech"]) .custom-tooltip {
  background: rgba(18, 22, 32, 0.96);
  box-shadow:
    0 0 0 1px rgba(88, 166, 255, 0.25),
    0 8px 24px rgba(0, 0, 0, 0.45);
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

.ma5-label, .ma5-value { color: #ff9800; }
.ma10-label, .ma10-value { color: #9c27b0; }
.ma20-label, .ma20-value { color: #67c23a; }
.volume-value { color: #00bcd4; }

.volume-body {
  padding-top: 2px;
}

.tooltip-footer {
  margin-top: 12px;
  border-top: 1px solid var(--dash-grid-border);
  padding-top: 10px;
  overflow: visible;
}

.hotspot-item {
  position: relative;
  padding: 12px 14px;
  border-radius: 8px;
  margin-bottom: 10px;
  cursor: default;

  &:last-child {
    margin-bottom: 0;
  }

  &:hover,
  &.active {
    filter: brightness(1.06);
  }

  &.hotspot-0 {
    background: linear-gradient(135deg, rgba(239, 68, 68, 0.1) 0%, rgba(220, 38, 38, 0.05) 100%);
    border: 1px solid rgba(239, 68, 68, 0.32);

    .hotspot-label {
      color: #b91c1c;
    }
  }

  &.hotspot-1 {
    background: linear-gradient(135deg, rgba(59, 130, 246, 0.1) 0%, rgba(37, 99, 235, 0.05) 100%);
    border: 1px solid rgba(59, 130, 246, 0.32);

    .hotspot-label {
      color: #1d4ed8;
    }
  }
}

:global(html[data-theme="tech"]) .hotspot-item {
  &.hotspot-0 {
    background: linear-gradient(135deg, rgba(236, 64, 64, 0.22) 0%, rgba(180, 40, 40, 0.12) 100%);
    border: 1px solid rgba(255, 120, 120, 0.45);

    .hotspot-label {
      color: #ffb4b4;
    }
  }

  &.hotspot-1 {
    background: linear-gradient(135deg, rgba(59, 113, 255, 0.2) 0%, rgba(40, 80, 180, 0.1) 100%);
    border: 1px solid rgba(120, 160, 255, 0.4);

    .hotspot-label {
      color: #a8c6ff;
    }
  }
}

.hotspot-label {
  font-size: 17px;
  font-weight: 600;
  line-height: 1.5;
}

.hotspot-popover-panel {
  display: flex;
  flex-direction: column;
  box-sizing: border-box;
  padding: 18px 20px;
  border-radius: 12px;
  background: var(--card-bg-color);
  color: var(--text-color-primary);
  border: 1px solid var(--dash-grid-border-accent);
  box-shadow: 0 16px 40px rgba(15, 23, 42, 0.16);
  pointer-events: auto;
  overflow: hidden;
}

:global(html[data-theme="tech"]) .hotspot-popover-panel {
  background: rgba(8, 12, 22, 0.98);
  border-color: rgba(120, 170, 255, 0.5);
  box-shadow: 0 16px 40px rgba(0, 0, 0, 0.55);
}

.hotspot-stock-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding-right: 6px;

  &::-webkit-scrollbar {
    width: 6px;
  }

  &::-webkit-scrollbar-thumb {
    background: rgba(120, 160, 255, 0.45);
    border-radius: 4px;
  }
}

.popover-title {
  flex-shrink: 0;
  font-size: 20px;
  font-weight: 700;
  color: var(--text-color-primary);
  margin-bottom: 14px;
  padding-bottom: 10px;
  border-bottom: 1px solid var(--dash-grid-border);
  text-align: center;
}

.hotspot-stock {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 18px;
  padding: 11px 8px;
  text-align: center;
  border-bottom: 1px dashed var(--dash-grid-border);

  &:last-child {
    border-bottom: none;
  }
}

.stock-main {
  color: var(--text-color-primary);
  font-weight: 700;
  font-size: 18px;
  line-height: 1.45;
  white-space: nowrap;
}

.stock-pct {
  color: #f56c6c;
  font-weight: 700;
  font-size: 18px;
  line-height: 1.45;
  white-space: nowrap;
  flex-shrink: 0;
}

.no-hotspot-tip {
  text-align: center;
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  padding: 4px 0;
}
</style>
