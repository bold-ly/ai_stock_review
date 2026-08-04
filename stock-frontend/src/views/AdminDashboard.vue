<template>
  <div class="admin-dashboard-container">
    
    <!-- 顶部操作区 -->
    <div class="page-header">
      <div class="header-left">
        <h2 class="page-title">站长自用</h2>
        <span class="page-subtitle">情绪总览 - 单主图 + 指标墙</span>
      </div>
      <div class="header-right">
        <el-radio-group v-model="timeRange" size="small" @change="updateCharts">
          <el-radio-button label="20">20日</el-radio-button>
          <el-radio-button label="60">60日</el-radio-button>
          <el-radio-button label="all">全部</el-radio-button>
        </el-radio-group>
        <el-date-picker
          v-model="currentDate"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          :clearable="false"
          size="small"
          style="width: 140px; margin: 0 12px"
          @change="fetchData"
        />
        <el-button type="primary" size="small" :icon="Refresh" @click="fetchData" :loading="loading">
          刷新数据
        </el-button>
      </div>
    </div>

    <!-- 超大主图区 -->
    <el-card class="main-chart-card" shadow="never">
      <div class="main-chart-header">
        <div class="chart-info-left">
          <div class="metric-title-wrap">
            <span class="dot" :style="{ backgroundColor: currentMetric.color || '#409EFF' }"></span>
            <span class="metric-title">{{ currentMetric.name }}</span>
          </div>
          
          <div v-if="activeMetricId === 'price_sentiment'" class="metric-value-wrap">
            <div class="combined-value">
              <span class="huge-value">{{ latestData['averagePrice'] || '-' }}</span>
              <span class="huge-unit">元</span>
              <span class="huge-change" :class="getChangeColor(changeData['averagePrice'])">
                <el-icon v-if="changeData['averagePrice'] > 0"><TopRight /></el-icon>
                <el-icon v-else-if="changeData['averagePrice'] < 0"><BottomRight /></el-icon>
                {{ formatChange(changeData['averagePrice']) }}
              </span>
            </div>
            <div class="combined-value" style="margin-left: 20px;">
              <span class="huge-value" style="color: #E6A23C">{{ latestData['sentimentScore'] || '-' }}</span>
              <span class="huge-unit">分</span>
              <span class="huge-change" :class="getChangeColor(changeData['sentimentScore'])">
                <el-icon v-if="changeData['sentimentScore'] > 0"><TopRight /></el-icon>
                <el-icon v-else-if="changeData['sentimentScore'] < 0"><BottomRight /></el-icon>
                {{ formatChange(changeData['sentimentScore']) }}
              </span>
            </div>
          </div>
          <div v-else class="metric-value-wrap">
            <span class="huge-value">{{ latestData[activeMetricId] || '-' }}</span>
            <span class="huge-unit">{{ currentMetric.unit }}</span>
            <span class="huge-change" :class="getChangeColor(changeData[activeMetricId])">
              <el-icon v-if="changeData[activeMetricId] > 0"><TopRight /></el-icon>
              <el-icon v-else-if="changeData[activeMetricId] < 0"><BottomRight /></el-icon>
              {{ formatChange(changeData[activeMetricId]) }}
            </span>
          </div>
          <div class="metric-desc">{{ currentMetric.desc }}</div>
        </div>

        <div class="chart-stats-right">
          <div class="stat-item">
            <div class="stat-label">区间最高</div>
            <div class="stat-value">{{ rangeStats.max }}</div>
          </div>
          <div class="stat-item">
            <div class="stat-label">区间最低</div>
            <div class="stat-value">{{ rangeStats.min }}</div>
          </div>
          <div class="stat-item">
            <div class="stat-label">区间均值</div>
            <div class="stat-value">{{ rangeStats.avg }}</div>
          </div>
        </div>
      </div>
      
      <div class="chart-container large" ref="mainChartRef"></div>
    </el-card>

    <!-- 下方指标墙 (10 张迷你卡片) -->
    <div class="indicator-wall">
      <div 
        v-for="itemId in indicatorKeys" 
        :key="itemId"
        class="indicator-card"
        :class="{ active: activeMetricId === itemId }"
        @click="activeMetricId = itemId"
      >
        <div class="ind-header">
          <div class="ind-title">{{ metricsConfig[itemId].name }}</div>
          
          <div v-if="itemId === 'price_sentiment'" class="ind-change-wrap">
             <span class="ind-change" :class="getChangeColor(changeData['averagePrice'])">{{ formatChange(changeData['averagePrice']) }}</span>
             <span style="color:#eee; margin:0 4px">|</span>
             <span class="ind-change" :class="getChangeColor(changeData['sentimentScore'])">{{ formatChange(changeData['sentimentScore']) }}</span>
          </div>
          <div v-else class="ind-change" :class="getChangeColor(changeData[itemId])">
            <el-icon v-if="changeData[itemId] > 0"><TopRight /></el-icon>
            <el-icon v-else-if="changeData[itemId] < 0"><BottomRight /></el-icon>
            {{ formatChange(changeData[itemId]) }}
          </div>
        </div>
        
        <div class="ind-body">
          <div v-if="itemId === 'price_sentiment'" class="ind-val-wrap">
             <span class="ind-val">{{ latestData['averagePrice'] || '-' }}</span><span class="ind-unit">元</span>
             <span style="margin:0 4px; color:#ddd">/</span>
             <span class="ind-val">{{ latestData['sentimentScore'] || '-' }}</span><span class="ind-unit">分</span>
          </div>
          <div v-else class="ind-val-wrap">
            <span class="ind-val">{{ latestData[itemId] || '-' }}</span>
            <span class="ind-unit">{{ metricsConfig[itemId].unit }}</span>
          </div>
        </div>
        
        <div class="spark-chart-container" :ref="(el) => setSparklineRef(el, itemId)"></div>
      </div>
    </div>
    
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { TopRight, BottomRight } from '@element-plus/icons-vue'
import { Refresh } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { ElMessage } from 'element-plus'

import { getSentimentCycleData } from '@/api/sentiment'
import { getVolumeTrend } from '@/api/volume'
import { getShortTermSentiment } from '@/api/limitBoard'
import { getIndexKline } from '@/api/cycleIndex'

const currentDate = ref(new Date().toISOString().split('T')[0])
const timeRange = ref('60')
const activeMetricId = ref('price_sentiment')
const loading = ref(false)

const metricsConfig = {
  price_sentiment: { id: 'price_sentiment', name: 'A股平均股价 & 市场情绪', unit: '', type: 'line', color: '#409EFF', color2: '#E6A23C', area: true, desc: '蓝色为平均股价(元)，橙色为市场综合情绪(0~100)' },
  marketVolume: { id: 'marketVolume', name: '市场成交额', unit: '亿', type: 'line', color: '#8A2BE2', area: true, desc: '增量资金强弱的最直接读数' },
  upCount: { id: 'upCount', name: '市场温度 (上涨家数)', unit: '家', type: 'bar', color: '#F56C6C', area: false, desc: '市场整体赚钱效应的最直观体现' },
  limitUpCount: { id: 'limitUpCount', name: '涨停数', unit: '家', type: 'bar', color: '#F56C6C', area: false, desc: '投机情绪和短线活跃度的核心风向标' },
  yesterdayPerformance: { id: 'yesterdayPerformance', name: '昨日涨停表现', unit: '%', type: 'bar', color: '#F56C6C', area: false, desc: '打板盈亏比，正值代表短线赚钱效应良好' }, 
  maxContinuousBoard: { id: 'maxContinuousBoard', name: '连板高度', unit: '连板', type: 'line', color: '#8A2BE2', area: true, desc: '短线龙头的极限界限，代表资金最高攻击意愿' },
  continuousBoardCount: { id: 'continuousBoardCount', name: '连扳数 (≥2板)', unit: '家', type: 'bar', color: '#8A2BE2', area: false, desc: '接力生态健康度，家数越多短线容错率越高' },
  bombCount: { id: 'bombCount', name: '涨停开板数 (炸板数)', unit: '家', type: 'bar', color: '#E6A23C', area: false, desc: '高位抛压和分歧程度的直接体现' },
  sealRate: { id: 'sealRate', name: '涨停封板率', unit: '%', type: 'line', color: '#67C23A', area: true, desc: '封板率越高，打板资金被埋风险越小' },
  bombRate: { id: 'bombRate', name: '炸板率', unit: '%', type: 'line', color: '#E6A23C', area: true, desc: '炸板率飙升通常是短线情绪退潮的前兆' },
}

const indicatorKeys = [
  'price_sentiment', 'marketVolume', 'upCount', 'limitUpCount', 'yesterdayPerformance',
  'maxContinuousBoard', 'continuousBoardCount', 'bombCount', 'sealRate', 'bombRate'
]

const currentMetric = computed(() => metricsConfig[activeMetricId.value])

// Mock Data State
const historyData = ref([])
const latestData = ref({})
const changeData = ref({})
const rangeStats = ref({ max: '-', min: '-', avg: '-' })

// Chart Refs
const mainChartRef = ref(null)
let mainChart = null

const sparklineRefs = {}
const sparklineCharts = {}

const setSparklineRef = (el, itemId) => {
  if (el) {
    sparklineRefs[itemId] = el
  }
}

const fetchData = async () => {
  loading.value = true
  try {
    const endDate = currentDate.value
    // Default fetch 60 days
    const days = 60
    
    // Calculate startDate for cycle data
    const d = new Date(endDate)
    d.setDate(d.getDate() - 100)
    const startDate = d.toISOString().split('T')[0]

    const [cycleRes, volumeRes, shortTermRes, klineRes] = await Promise.all([
      getSentimentCycleData({ startDate, endDate }),
      getVolumeTrend({ days }),
      getShortTermSentiment({ days, end_date: endDate }),
      getIndexKline('800005', 3)
    ])

    const cycleData = cycleRes.data || []
    const volumeData = volumeRes.data || []
    const shortTermData = shortTermRes.data || []
    const klineData = klineRes.data || []

    const dataMap = {}

    // Process kline data for average price (A股平均股价 800005)
    klineData.forEach(item => {
       const date = item.trade_date || item.date
       if (date) {
         if (!dataMap[date]) dataMap[date] = { date }
         dataMap[date].averagePrice = parseFloat(item.close).toFixed(2)
       }
    })

    // Process cycle data
    cycleData.forEach(item => {
      const date = item.date // Now returns YYYY-MM-DD from backend
      if (!dataMap[date]) dataMap[date] = { date }
      dataMap[date].sentimentScore = Math.round(item.sentimentScore || 0)
      dataMap[date].upCount = item.marketUpCount || 0 // marketUpCount 是个股上涨数，upCount 是涨停数
    })

    // Process volume data
    volumeData.forEach(item => {
      const date = item.date
      if (!dataMap[date]) dataMap[date] = { date }
      // Assuming total_volume is in billion (亿) or needs conversion. If it's already in 亿:
      dataMap[date].marketVolume = Math.round(item.total_volume || item.total_amount / 100000000 || 0)
    })

    // Process short term data
    shortTermData.forEach(item => {
      const date = item.date
      if (!dataMap[date]) dataMap[date] = { date }
      dataMap[date].limitUpCount = item.limit_up_count || 0
      dataMap[date].bombCount = item.bomb_count || 0
      dataMap[date].sealRate = parseFloat(item.seal_rate || 0).toFixed(1)
      dataMap[date].bombRate = parseFloat(item.bomb_rate || 0).toFixed(1)
      dataMap[date].yesterdayPerformance = parseFloat(item.yesterday_performance || 0).toFixed(2)
      dataMap[date].maxContinuousBoard = item.max_continuous_board || 0
      dataMap[date].continuousBoardCount = item.continuous_board_count || 0
    })

    const sortedDates = Object.keys(dataMap).sort()
    
    let lastValid = {
      averagePrice: '0.00',
      marketVolume: 0,
      sentimentScore: 0,
      upCount: 0,
      limitUpCount: 0,
      yesterdayPerformance: '0.00',
      maxContinuousBoard: 0,
      continuousBoardCount: 0,
      bombCount: 0,
      sealRate: '0.0',
      bombRate: '0.0'
    }

    const finalData = sortedDates.map(date => {
      const current = dataMap[date]
      const merged = { ...lastValid, ...current, date }
      lastValid = { ...merged }
      return merged
    })

    historyData.value = finalData

    if (finalData.length > 0) {
      latestData.value = { ...finalData[finalData.length - 1] }
      const last = finalData[finalData.length - 1]
      const prev = finalData.length > 1 ? finalData[finalData.length - 2] : last
      
      Object.keys(last).forEach(key => {
        if(key !== 'date') {
          const currentVal = parseFloat(last[key]) || 0
          const prevVal = parseFloat(prev[key]) || 0
          if(prevVal === 0) {
            changeData.value[key] = 0
          } else {
            changeData.value[key] = ((currentVal - prevVal) / Math.abs(prevVal)) * 100
          }
        }
      })
    } else {
      latestData.value = {}
      changeData.value = {}
    }

    renderCharts()
    ElMessage.success('真实数据刷新成功')
  } catch (error) {
    console.error('获取真实数据失败:', error)
    ElMessage.error('获取数据失败，请检查网络或后台服务')
  } finally {
    loading.value = false
  }
}

const getChangeColor = (val) => {
  if (val > 0) return 'up-color'
  if (val < 0) return 'down-color'
  return ''
}

const formatChange = (val) => {
  if (val === undefined || isNaN(val)) return '0.0%'
  const prefix = val > 0 ? '+' : ''
  return prefix + val.toFixed(1) + '%'
}

// Chart Renderers
const getFilteredData = () => {
  const days = timeRange.value === 'all' ? historyData.value.length : parseInt(timeRange.value)
  return historyData.value.slice(-days)
}

const calculateStats = (data, metricId) => {
  if (data.length === 0) return { max: '-', min: '-', avg: '-' }
  
  // For the combined chart, use sentimentScore as the primary stat to show, or calculate both.
  // We'll show sentiment score stats to keep it simple, as it bounds 0-100 nicely.
  const targetKey = metricId === 'price_sentiment' ? 'sentimentScore' : metricId
  
  const values = data.map(d => parseFloat(d[targetKey]))
  const max = Math.max(...values)
  const min = Math.min(...values)
  const sum = values.reduce((a, b) => a + b, 0)
  const avg = sum / values.length
  
  let decimals = 0
  if (['averagePrice', 'yesterdayPerformance', 'sealRate', 'bombRate'].includes(targetKey)) {
    decimals = 2
  }
  
  rangeStats.value = {
    max: max.toFixed(decimals),
    min: min.toFixed(decimals),
    avg: avg.toFixed(decimals)
  }
}

const renderCharts = () => {
  const data = getFilteredData()
  const dates = data.map(d => d.date)
  
  calculateStats(data, activeMetricId.value)
  
  if (!mainChart) mainChart = echarts.init(mainChartRef.value)

  // Common X Axis
  const commonXAxis = {
    type: 'category',
    data: dates,
    axisLabel: { formatter: (val) => val.substring(5).replace('-', '/') },
    axisLine: { lineStyle: { color: '#e4e7ed' } },
    axisTick: { show: false },
    splitLine: { show: true, lineStyle: { color: '#f2f2f2' } },
    boundaryGap: false
  }

  const mConf = currentMetric.value
  
  // --- Special case: Combined Price & Sentiment ---
  if (activeMetricId.value === 'price_sentiment') {
    const prices = data.map(d => d.averagePrice)
    const sentiments = data.map(d => d.sentimentScore)
    
    mainChart.setOption({
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross', crossStyle: { color: '#999' } }
      },
      legend: { data: ['A股平均股价', '市场情绪'], top: 0 },
      grid: { top: 40, right: 50, bottom: 20, left: 50 },
      xAxis: commonXAxis,
      yAxis: [
        {
          type: 'value',
          name: '股价 (元)',
          scale: true,
          splitLine: { lineStyle: { type: 'dashed', color: '#f2f2f2' } }
        },
        {
          type: 'value',
          name: '情绪分',
          min: 0,
          max: 100,
          splitLine: { show: false }
        }
      ],
      series: [
        {
          name: 'A股平均股价',
          type: 'line',
          data: prices,
          smooth: true,
          symbol: 'none',
          itemStyle: { color: mConf.color },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: mConf.color + '33' },
              { offset: 1, color: mConf.color + '05' }
            ])
          }
        },
        {
          name: '市场情绪',
          type: 'line',
          yAxisIndex: 1,
          data: sentiments,
          smooth: true,
          symbol: 'none',
          itemStyle: { color: mConf.color2 },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: mConf.color2 + '33' },
              { offset: 1, color: mConf.color2 + '05' }
            ])
          }
        }
      ]
    }, true)
  } else {
    // --- Standard single metric chart ---
    commonXAxis.boundaryGap = mConf.type === 'bar'
    const mData = data.map(d => d[mConf.id])
    
    let itemStyle = { color: mConf.color }
    if (mConf.id === 'yesterdayPerformance') {
       itemStyle = {
         color: (params) => params.data >= 0 ? '#F56C6C' : '#67C23A'
       }
    }

    const series = {
      name: mConf.name,
      type: mConf.type,
      data: mData,
      smooth: true,
      symbol: 'none',
      itemStyle: itemStyle,
      barMaxWidth: 30
    }

    if (mConf.area) {
      series.areaStyle = {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: mConf.color + '33' },
          { offset: 1, color: mConf.color + '05' }
        ])
      }
    }

    mainChart.setOption({
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: mConf.type === 'bar' ? 'shadow' : 'line' }
      },
      legend: { show: false },
      grid: { top: 20, right: 20, bottom: 20, left: 50 },
      xAxis: commonXAxis,
      yAxis: { type: 'value', scale: true, splitLine: { lineStyle: { type: 'dashed', color: '#f2f2f2' } } },
      series: [series]
    }, true)
  }

  renderSparklines(data)
}

const renderSparklines = (data) => {
  const dates = data.map(d => d.date)
  
  indicatorKeys.forEach(itemId => {
    if (!sparklineCharts[itemId] && sparklineRefs[itemId]) {
      sparklineCharts[itemId] = echarts.init(sparklineRefs[itemId])
    }
    
    if (sparklineCharts[itemId]) {
      const conf = metricsConfig[itemId]
      
      const option = {
        grid: { top: 2, right: 0, bottom: 2, left: 0 },
        xAxis: { type: 'category', show: false, data: dates, boundaryGap: conf.type === 'bar' },
        yAxis: { type: 'value', show: false, scale: true },
        tooltip: { show: false }
      }

      if (itemId === 'price_sentiment') {
        // Render two lines for the sparkline
        const prices = data.map(d => d.averagePrice)
        const sentiments = data.map(d => d.sentimentScore)
        // Need dual Y axis for proper scaling in sparkline
        option.yAxis = [{ type: 'value', show: false, scale: true }, { type: 'value', show: false, min: 0, max: 100 }]
        option.series = [
          { type: 'line', data: prices, smooth: true, symbol: 'none', itemStyle: { color: conf.color } },
          { type: 'line', data: sentiments, yAxisIndex: 1, smooth: true, symbol: 'none', itemStyle: { color: conf.color2 } }
        ]
      } else {
        const sData = data.map(d => d[itemId])
        let itemStyle = { color: conf.color }
        if (itemId === 'yesterdayPerformance') {
          itemStyle = { color: (p) => p.data >= 0 ? '#F56C6C' : '#67C23A' }
        }

        const series = {
          type: conf.type,
          data: sData,
          smooth: true,
          symbol: 'none',
          itemStyle: itemStyle
        }
        
        if (conf.area && conf.type !== 'bar') {
           series.areaStyle = {
             color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
               { offset: 0, color: conf.color + '4D' },
               { offset: 1, color: conf.color + '00' }
             ])
           }
        }
        option.series = [series]
      }

      sparklineCharts[itemId].setOption(option, true)
    }
  })
}

const updateCharts = () => {
  renderCharts()
}

watch(activeMetricId, () => {
  renderCharts()
})

const handleResize = () => {
  mainChart?.resize()
  Object.values(sparklineCharts).forEach(c => c?.resize())
}

onMounted(() => {
  fetchData()
  nextTick(() => {
    window.addEventListener('resize', handleResize)
  })
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  mainChart?.dispose()
  Object.values(sparklineCharts).forEach(c => c?.dispose())
})
</script>

<style scoped>
.admin-dashboard-container {
  display: flex;
  flex-direction: column;
  min-height: 100vh;
  background-color: var(--page-bg-color, #f5f7fa);
  padding: 16px 24px;
  box-sizing: border-box;
}

/* Header */
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  flex-shrink: 0;
}

.header-left {
  display: flex;
  align-items: baseline;
}

.page-title {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  color: #303133;
}

.page-subtitle {
  margin-left: 12px;
  font-size: 14px;
  color: #909399;
}

.header-right {
  display: flex;
  align-items: center;
}

/* Main Chart Card */
.main-chart-card {
  border: none;
  border-radius: 12px;
  margin-bottom: 16px;
  flex-shrink: 0;
}

.main-chart-card :deep(.el-card__body) {
  padding: 24px;
}

.main-chart-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 16px;
}

.chart-info-left {
  display: flex;
  flex-direction: column;
}

.metric-title-wrap {
  display: flex;
  align-items: center;
  margin-bottom: 8px;
}

.metric-title-wrap .dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-right: 8px;
}

.metric-title {
  font-size: 14px;
  color: #606266;
}

.metric-value-wrap {
  display: flex;
  align-items: baseline;
  margin-bottom: 4px;
}

.combined-value {
  display: flex;
  align-items: baseline;
}

.huge-value {
  font-size: 36px;
  font-weight: 700;
  color: #303133;
}

.huge-unit {
  font-size: 14px;
  color: #909399;
  margin-left: 4px;
  margin-right: 12px;
}

.huge-change {
  font-size: 16px;
  font-weight: 500;
  display: flex;
  align-items: center;
}

.metric-desc {
  font-size: 12px;
  color: #909399;
}

.chart-stats-right {
  display: flex;
  gap: 32px;
}

.stat-item {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
}

.stat-label {
  font-size: 12px;
  color: #909399;
  margin-bottom: 4px;
}

.stat-value {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.chart-container.large {
  height: 380px;
  width: 100%;
}

/* Indicator Wall (10 Cards Grid) */
.indicator-wall {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: 16px;
  flex-shrink: 0;
}

.indicator-card {
  background-color: #fff;
  border-radius: 10px;
  padding: 16px;
  cursor: pointer;
  border: 1px solid transparent;
  transition: all 0.2s ease;
  display: flex;
  flex-direction: column;
  height: 120px;
  box-sizing: border-box;
}

.indicator-card:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
}

.indicator-card.active {
  border-color: #409EFF;
  box-shadow: 0 4px 16px rgba(64, 158, 255, 0.15);
}

.ind-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.ind-title {
  font-size: 13px;
  color: #606266;
}

.ind-change-wrap {
  display: flex;
  align-items: center;
}

.ind-change {
  font-size: 12px;
  display: flex;
  align-items: center;
}

.ind-body {
  margin-bottom: 8px;
  flex: 1;
}

.ind-val-wrap {
  display: flex;
  align-items: baseline;
}

.ind-val {
  font-size: 20px;
  font-weight: 600;
  color: #303133;
}

.ind-unit {
  font-size: 12px;
  color: #909399;
  margin-left: 2px;
}

.spark-chart-container {
  height: 32px;
  width: 100%;
}

/* Colors */
.up-color { color: #F56C6C; }
.down-color { color: #67C23A; }

@media (max-width: 1400px) {
  .indicator-wall {
    grid-template-columns: repeat(4, 1fr);
  }
}
@media (max-width: 1100px) {
  .indicator-wall {
    grid-template-columns: repeat(3, 1fr);
  }
}
</style>
