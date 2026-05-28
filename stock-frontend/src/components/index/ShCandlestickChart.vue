<template>
  <div class="candlestick-wrapper" style="position: relative; width: 100%; height: 600px;">
    <!-- ECharts 图表容器 -->
    <div ref="chartRef" style="width: 100%; height: 100%;"></div>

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
      
      <!-- 涨停热点按钮模拟占位 -->
      <div class="tooltip-footer">
        <el-button type="danger" plain class="btn-block" @click="handleHotspotClick(1, $event)">
          涨停热点: 光通信 (9只)
        </el-button>
        <el-button type="primary" plain class="btn-block" style="margin-top: 8px; margin-left: 0;" @click="handleHotspotClick(2, $event)">
          涨停热点2: 国产芯片 (9只)
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch, shallowRef } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  data: {
    type: Array,
    required: true,
    default: () => []
  }
})

const emit = defineEmits(['range-change'])

const chartRef = ref(null)
const chartInstance = shallowRef(null)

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

const splitData = (rawData) => {
  const categoryData = []
  const values = []
  const volumes = []
  const ma5 = []
  const ma10 = []
  const ma20 = []
  
  for (let i = 0; i < rawData.length; i++) {
    categoryData.push(rawData[i].date)
    // K线图数据: [open, close, low, high] (echarts格式, 注意通常是 [open, close, lowest, highest])
    values.push([
      rawData[i].open,
      rawData[i].close,
      rawData[i].low,
      rawData[i].high,
      rawData[i] // 保留原始数据用于获取 change 等
    ])
    volumes.push([
      i, 
      rawData[i].volumeVal, 
      rawData[i].open > rawData[i].close ? -1 : 1 // 用于区分红绿柱
    ])
    ma5.push(rawData[i].ma5)
    ma10.push(rawData[i].ma10)
    ma20.push(rawData[i].ma20)
  }
  return { categoryData, values, volumes, ma5, ma10, ma20 }
}

const renderChart = () => {
  if (!chartInstance.value) {
    chartInstance.value = echarts.init(chartRef.value)
    
    chartInstance.value.on('dataZoom', (params) => {
      const option = chartInstance.value.getOption()
      const xAxis = option.xAxis[0]
      const startIdx = xAxis.rangeStart
      const endIdx = xAxis.rangeEnd
      
      const { categoryData } = splitData(props.data)
      const startDate = categoryData[startIdx]
      const endDate = categoryData[endIdx]
      
      emit('range-change', {
        days: endIdx - startIdx + 1,
        startDate,
        endDate
      })
      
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
  
  const candlestickData = values.map(val => ({ value: val }))
  const startRatio = props.data.length > 50 ? (1 - 50 / props.data.length) * 100 : 0

  const option = {
    tooltip: { show: false }, // 关闭原生 tooltip
    axisPointer: {
      link: { xAxisIndex: 'all' },
      label: { backgroundColor: '#777' }
    },
    dataZoom: [
      {
        type: 'inside',
        xAxisIndex: [0, 1],
        start: startRatio,
        end: 100
      },
      {
        show: true,
        xAxisIndex: [0, 1],
        type: 'slider',
        bottom: '5%',
        height: '24px',
        start: startRatio,
        end: 100,
        backgroundColor: '#e6f2ff', // 浅蓝条背景
        fillerColor: 'rgba(64,158,255,0.4)', // 蓝条主色
        borderColor: '#90bbed',
        handleIcon: 'path://M10.7,0C10.7,0,10.7,1,10.7,1C11.5,1,12,1.5,12,2.3L12,16.7C12,17.5,11.5,18,10.7,18C10.7,18,10.7,19,10.7,19L1.3,19C1.3,19,1.3,18,1.3,18C0.5,18,0,17.5,0,16.7L0,2.3C0,1.5,0.5,1,1.3,1C1.3,1,1.3,0,1.3,0L10.7,0z M9.3,2L2.7,2L2.7,17L9.3,17L9.3,2z',
        handleSize: '80%',
        handleStyle: {
          color: '#409EFF',
          shadowBlur: 3,
          shadowColor: 'rgba(0, 0, 0, 0.6)',
          shadowOffsetX: 2,
          shadowOffsetY: 2
        }
      }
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
        height: '20%'
      }
    ],
    xAxis: [
      {
        type: 'category',
        data: categoryData,
        boundaryGap: false,
        axisLine: { onZero: false },
        splitLine: { show: true, lineStyle: { type: 'dashed', color: '#eee' } },
        min: 'dataMin',
        max: 'dataMax'
      },
      {
        type: 'category',
        gridIndex: 1,
        data: categoryData,
        boundaryGap: false,
        axisLine: { onZero: false },
        axisTick: { show: false },
        splitLine: { show: true, lineStyle: { type: 'dashed', color: '#eee' } },
        axisLabel: { show: false },
        min: 'dataMin',
        max: 'dataMax'
      }
    ],
    yAxis: [
      {
        scale: true,
        splitArea: { show: false },
        splitLine: { show: true, lineStyle: { type: 'dashed', color: '#eee' } }
      },
      {
        scale: true,
        gridIndex: 1,
        splitNumber: 2,
        axisLabel: { show: false },
        axisLine: { show: false },
        axisTick: { show: false },
        splitLine: { show: true, lineStyle: { type: 'dashed', color: '#eee' } }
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
  const xAxisInfo = chartInstance.value.getOption().xAxis[0]
  if (xAxisInfo) {
    const startIdx = xAxisInfo.rangeStart
    const endIdx = xAxisInfo.rangeEnd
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
})

onBeforeUnmount(() => {
  if (chartInstance.value) {
    chartInstance.value.dispose()
    chartInstance.value = null
  }
  window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.custom-tooltip {
  position: absolute;
  z-index: 999;
  background: white;
  border-radius: 4px;
  box-shadow: 0 4px 16px rgba(0,0,0,0.15);
  border: 1px solid #ebeeef;
  width: 200px;
  padding: 12px;
  pointer-events: auto; /* 允许点击内部按钮 */
}

.tooltip-header {
  font-weight: bold;
  font-size: 14px;
  border-bottom: 1px solid #ebeef5;
  padding-bottom: 8px;
  margin-bottom: 8px;
  display: flex;
  justify-content: space-between;
}

.tooltip-body {
  font-size: 13px;
}

.info-row {
  display: flex;
  justify-content: space-between;
  margin-bottom: 6px;
}

.info-row .label {
  color: #666;
}

.info-row .value {
  font-weight: 500;
}

.default-color {
  color: #333;
}

.text-danger {
  color: #ec0000;
}

.text-success {
  color: #00da3c;
}

.tooltip-footer {
  margin-top: 12px;
  border-top: 1px solid #ebeef5;
  padding-top: 12px;
}

.btn-block {
  width: 100%;
  display: block;
}
</style>
