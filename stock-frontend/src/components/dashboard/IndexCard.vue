<template>
  <el-card class="index-card" shadow="hover" :body-style="{ padding: '20px' }">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon color="#3B71FF" :size="18"><TrendCharts /></el-icon>
          <span class="card-title">大盘指数</span>
        </div>
        <div class="header-right">
          <el-button
            :icon="Refresh"
            circle
            size="small"
            :loading="loading"
            @click="handleRefresh"
            class="refresh-btn"
          />
          <el-button type="primary" link size="small" @click="viewDetails" class="detail-link">
            详细 >
          </el-button>
        </div>
      </div>
    </template>

    <div v-loading="loading" class="card-content">
      <!-- 核心数据与控制区 -->
      <div class="index-stats-container">
        <!-- 左侧：指数数值与涨跌 -->
        <div class="index-left">
          <div class="index-value" :class="changeClass">
            {{ formattedCurrent }}
          </div>
          <div class="index-change" :class="changeClass">
            <span>{{ formattedChangePercent }}</span>
            <span>{{ formattedChange }}</span>
          </div>
        </div>

        <!-- 右侧：指数切换按钮 -->
        <div class="index-right">
          <div class="index-tabs">
            <div 
              v-for="index in indexOptions" 
              :key="index.code"
              class="index-tab-item"
              :class="{ active: selectedIndex === index.code }"
              @click="selectIndex(index.code)"
            >
              {{ index.name }}
            </div>
          </div>
        </div>
      </div>

      <!-- 分时图 -->
      <div class="chart-container">
        <div ref="chartRef" class="intraday-chart"></div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, shallowRef, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { TrendCharts, Refresh } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { chartTooltip, chartXAxis, chartYAxis, getChartTheme, onChartThemeChange } from '@/utils/chartTheme'
import { getIntradayData, getIntradayDataFromDB } from '@/api/intraday'
import { useDataSource } from '@/components/common/DataSourceMixin.js'

// 使用数据源混入
const { dataSourceInfo, loading, getDataSourceType, fetchWithFallback } = useDataSource()
const selectedIndex = ref('000001')
const chartRef = ref(null)
const chartInstance = shallowRef(null)

const indexData = ref({
  current: 0,
  change: 0,
  changePercent: 0,
  intradayData: []
})

// 指数选项
const indexOptions = [
  { code: '000001', name: '上证指数' },
  { code: '399001', name: '深证成指' },
  { code: '399006', name: '创业板指' },
  { code: '000688', name: '科创综指' }
]

// 安全格式化数据
const formattedCurrent = computed(() => {
  return Number(indexData.value.current || 0).toFixed(2)
})

const formattedChange = computed(() => {
  const val = Number(indexData.value.change || 0)
  return val > 0 ? `+${val.toFixed(2)}` : val.toFixed(2)
})

const formattedChangePercent = computed(() => {
  const val = Number(indexData.value.changePercent || 0)
  return val > 0 ? `+${val.toFixed(2)}%` : `${val.toFixed(2)}%`
})

const changeClass = computed(() => {
  const change = Number(indexData.value.change || 0)
  if (change > 0) return 'positive'
  if (change < 0) return 'negative'
  return 'neutral'
})

// 选择指数
const selectIndex = (code) => {
  if (selectedIndex.value === code) return
  selectedIndex.value = code
  fetchData()
}

// 初始化图表
const initChart = () => {
  if (!chartRef.value) return

  if (chartInstance.value) {
    chartInstance.value.dispose()
    chartInstance.value = null
  }
  chartInstance.value = echarts.init(chartRef.value)
  
  const option = {
    tooltip: {
      ...chartTooltip(),
      axisPointer: {
        type: 'cross',
        label: { backgroundColor: getChartTheme().axisLineColor }
      },
      formatter: (params) => {
        if (!params || params.length === 0) return ''
        const point = params[0]
        const val = point.value !== undefined && point.value !== null ? point.value : '-'
        return `<div style="font-weight:bold;margin-bottom:4px;">${point.axisValue}</div>
                <div>价格: <span style="font-weight:bold;">${val}</span></div>`
      }
    },
    grid: {
      left: '1%',
      right: '6%',
      bottom: '5%',
      top: '10%',
      containLabel: true
    },
    xAxis: {
      ...chartXAxis(),
      data: [],
      boundaryGap: false,
      axisLabel: {
        color: getChartTheme().textColor,
        fontSize: 13,
        showMinLabel: true,
        showMaxLabel: true,
        interval: (index, value) => ['09:30', '11:30', '15:00'].includes(value)
      }
    },
    yAxis: {
      ...chartYAxis(),
      scale: true,
      position: 'right',
      axisLabel: {
        color: getChartTheme().textColor,
        fontSize: 13,
        padding: [0, 0, 0, 8]
      }
    },
    series: [{
      type: 'line',
      data: [],
      smooth: true,
      symbol: 'none',
      lineStyle: {
        color: '#FF4D4F',
        width: 1.5
      },
      areaStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: 'rgba(255, 77, 79, 0.2)' },
          { offset: 1, color: 'rgba(255, 77, 79, 0.02)' }
        ])
      }
    }]
  }

  chartInstance.value.setOption(option)
}

// 更新图表数据
const updateChart = (data, current, change) => {
  if (!chartInstance.value) return
  if (!data || !data.length) {
    chartInstance.value.clear()
    initChart()
    return
  }

  // 1. 生成标准的 A 股分时时间轴 (共241个点)
  const fullTimes = []
  for (let h = 9; h <= 11; h++) {
    for (let m = 0; m < 60; m++) {
      if (h === 9 && m < 30) continue
      if (h === 11 && m > 30) break
      fullTimes.push(`${h < 10 ? '0'+h : h}:${m < 10 ? '0'+m : m}`)
    }
  }
  for (let h = 13; h <= 15; h++) {
    for (let m = 0; m < 60; m++) {
      if (h === 13 && m === 0) continue // 11:30 和 13:00 等位
      if (h === 15 && m > 0) break
      fullTimes.push(`${h}:${m < 10 ? '0'+m : m}`)
    }
  }

  // 2. 将后端数据按时间戳映射对齐
  const priceMap = {}
  data.forEach(item => {
    const t = item.time ? item.time.substring(0, 5) : ''
    if (t) priceMap[t] = item.close
  })

  // 3. 构造与时间轴等长的数据数组，没有数据的时刻填 null
  const prices = fullTimes.map(t => priceMap[t] !== undefined ? priceMap[t] : null)
  
  const currentPrice = Number(current)
  const changeValue = Number(change)
  const labelColor = changeValue > 0 ? '#E11B1B' : (changeValue < 0 ? '#52C41A' : '#909399')

  chartInstance.value.setOption({
    xAxis: { data: fullTimes },
    series: [{ 
      data: prices,
      markLine: {
        symbol: ['none', 'none'],
        data: [{
          yAxis: currentPrice,
          label: {
            position: 'end',
            formatter: (params) => params.value.toFixed(2),
            backgroundColor: labelColor,
            color: 'white',
            padding: [2, 4],
            borderRadius: 2,
            fontSize: 12
          },
          lineStyle: {
            color: labelColor,
            type: 'dashed',
            width: 1,
            opacity: 0.5
          }
        }]
      }
    }]
  })
}

// 获取数据
const fetchData = async () => {
  const processIntradayData = (data, isFromDatabase) => {
    console.log('处理分时数据:', data)
    
    // 统一处理数据格式
    const processedData = {
      current: data.current || 0,
      change: data.change || 0,
      changePercent: data.change_percent || data.changePercent || 0,
      intradayData: data.intraday_data || data.intradayData || []
    }
    
    indexData.value = processedData
    
    console.log('处理后的分时数据:', indexData.value)
    updateChart(processedData.intradayData, processedData.current, processedData.change)
    
    return indexData.value
  }
  
  return await fetchWithFallback(
    () => getIntradayData(selectedIndex.value),
    () => getIntradayDataFromDB(selectedIndex.value),
    processIntradayData
  )
}

const handleRefresh = async () => {
  if (loading.value) return
  await fetchData()
}

// 查看详情
const viewDetails = () => {
  const urlMap = {
    '000001': 'https://quote.eastmoney.com/zs000001.html',
    '399001': 'https://quote.eastmoney.com/sz399001.html',
    '399006': 'https://quote.eastmoney.com/sz399006.html',
    '000688': 'https://quote.eastmoney.com/sh000688.html'
  }
  const url = urlMap[selectedIndex.value]
  if (url) {
    window.open(url, '_blank')
  } else {
    console.warn('Unknown index code:', selectedIndex.value)
  }
}

// 刷新数据（供父组件调用）
const refreshData = async () => {
  await fetchData()
}

// 响应式处理
const handleResize = () => {
  if (chartInstance.value) {
    chartInstance.value.resize()
  }
}

const handleThemeChange = () => {
  initChart()
  const d = indexData.value
  if (d.intradayData?.length) {
    updateChart(d.intradayData, d.current, d.change)
  }
}

let removeThemeListener = null

// 生命周期
onMounted(async () => {
  await nextTick()
  initChart()
  window.addEventListener('resize', handleResize)
  removeThemeListener = onChartThemeChange(handleThemeChange)
})

onUnmounted(() => {
  removeThemeListener?.()
  if (chartInstance.value) {
    chartInstance.value.dispose()
  }
  window.removeEventListener('resize', handleResize)
})

// 暴露方法给父组件
defineExpose({
  refreshData
})
</script>

<style scoped>
.index-card {
  min-height: 400px;
  height: auto;
  border-radius: 8px;
  transition: all 0.3s ease;
  border: none;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
}

.index-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 25px rgba(0, 0, 0, 0.08);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.card-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-color-primary);
}

.data-source-tag {
  margin-left: 8px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.detail-link {
  font-size: 15px;
  color: var(--dash-link);
}

.refresh-btn {
  border: none;
  color: var(--text-color-secondary);
}
.refresh-btn:hover {
  background-color: transparent;
  color: var(--dash-link);
}

.card-content {
  min-height: 320px;
  height: auto;
  display: flex;
  flex-direction: column;
}

/* 核心数据与控制区 */
.index-stats-container {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

/* 左侧：数值与涨跌 */
.index-left {
  display: flex;
  flex-direction: column;
}

.index-value {
  font-size: 36px;
  font-weight: bold;
  line-height: 1.1;
}

.index-change {
  font-size: 16px;
  font-weight: 600;
  display: flex;
  gap: 12px;
  margin-top: 6px;
}

.positive {
  color: #E11B1B; /* 红色代表上涨 */
}

.negative {
  color: #52C41A; /* 绿色代表下跌 */
}

.neutral {
  color: #909399;
}

/* 右侧：指数切换标签 */
.index-right {
  display: flex;
}

.index-tabs {
  display: flex;
  gap: 8px;
}

.index-tab-item {
  padding: 6px 16px;
  border-radius: 4px;
  background-color: var(--dash-tab-bg);
  color: var(--text-color-regular);
  font-size: 15px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;
}

.index-tab-item:hover {
  background-color: var(--dash-tab-hover);
}

.index-tab-item.active {
  background-color: #E11B1B;
  color: #FFFFFF;
}

/* 图表区 */
.chart-container {
  min-height: 250px;
  height: 300px;
  width: 100%;
}

.intraday-chart {
  width: 100%;
  height: 100%;
}

/* 响应式适配 */
@media (max-width: 768px) {
  .index-stats-container {
    flex-direction: column;
    align-items: flex-start;
    gap: 16px;
  }
  
  .index-tabs {
    flex-wrap: wrap;
  }
}
</style>
