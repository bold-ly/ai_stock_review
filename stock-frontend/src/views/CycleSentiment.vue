<template>
  <div class="cycle-sentiment-page">
    <div class="page-header">
      <h1 class="page-title">
        <el-icon><DataLine /></el-icon>
        情绪周期
      </h1>
      <div class="header-desc">洞察市场情绪冰点与高潮，精准把握情绪周期演变</div>
    </div>
    
    <!-- 顶部概览卡片 (玻璃拟物风) -->
    <el-row :gutter="24" class="summary-cards">
      <!-- 上涨分布卡片 -->
      <el-col :span="8">
        <div class="glass-card metric-card">
          <div class="metric-header">
            <span>沪深个股上涨数</span>
            <el-tag size="small" type="danger" effect="dark">实时</el-tag>
          </div>
          <div class="metric-content">
            <div class="main-val up">{{ summary.totalUp.toLocaleString() }}</div>
            <div class="progress-bar-container">
              <div class="progress-bar up-bar" :style="{ width: upRatio + '%' }"></div>
              <div class="progress-bar down-bar" :style="{ width: downRatio + '%' }"></div>
            </div>
            <div class="metric-sub flex-between">
              <span>涨 <span class="up">{{ summary.totalUp }}</span></span>
              <span>跌 <span class="down">{{ summary.totalDown }}</span></span>
            </div>
          </div>
        </div>
      </el-col>
      
      <!-- 涨停数卡片 -->
      <el-col :span="8">
        <div class="glass-card metric-card">
          <div class="metric-header">
            <span>沪深个股涨停数</span>
            <el-tag size="small" type="warning" effect="dark">活跃度</el-tag>
          </div>
          <div class="metric-content">
            <div class="main-val limit-up">{{ summary.limitUpCount }} <span class="unit">家</span></div>
            <div class="trend-indicator">
              <el-icon :class="limitUpDelta >= 0 ? 'up' : 'down'"><Top /></el-icon>
              <span :class="limitUpDelta >= 0 ? 'up' : 'down'">较昨日 {{ limitUpDelta >= 0 ? '+' : '' }}{{ limitUpDelta }}家</span>
            </div>
            <div class="mini-chart-container" ref="miniChartRef"></div>
          </div>
        </div>
      </el-col>

      <!-- 情绪温度计卡片 -->
      <el-col :span="8">
        <div class="glass-card metric-card gauge-card">
          <div class="metric-header">
            <span>市场情绪温度</span>
            <el-tooltip content="基于涨跌分布、连板高度等综合计算" placement="top">
              <el-icon><QuestionFilled /></el-icon>
            </el-tooltip>
          </div>
          <div class="gauge-container" ref="gaugeChartRef"></div>
          <div class="gauge-status" :class="gaugeStatusClass">状态：{{ gaugeStatusText }}</div>
        </div>
      </el-col>
    </el-row>

    <!-- 核心大图表 (情绪周期演变) -->
    <div class="glass-card chart-card">
      <div class="card-header">
        <div class="card-title">
          <div class="color-dot"></div>
          情绪周期演变趋势
        </div>
        <div class="glass-tabs">
          <div class="glass-tab" :class="{ active: timeRange === '1w' }" @click="timeRange = '1w'; renderMainChart()">近1周</div>
          <div class="glass-tab" :class="{ active: timeRange === '1m' }" @click="timeRange = '1m'; renderMainChart()">近1月</div>
          <div class="glass-tab" :class="{ active: timeRange === '3m' }" @click="timeRange = '3m'; renderMainChart()">近3月</div>
        </div>
      </div>
      <div ref="mainChartRef" class="main-chart" v-loading="loading"></div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, watch, onMounted, onActivated, onBeforeUnmount, nextTick } from 'vue'
import { DataLine, Top, QuestionFilled } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getSentimentData, getSentimentCycleData } from '@/api/sentiment'
import { getDistributionDataFromDB } from '@/api/distribution'

const timeRange = ref('1m')
const loading = ref(false)

const miniChartRef = ref(null)
const gaugeChartRef = ref(null)
const mainChartRef = ref(null)

let miniChartInstance = null
let gaugeChartInstance = null
let mainChartInstance = null

// 顶部卡片数据
const summary = reactive({ totalUp: 0, totalDown: 0, limitUpCount: 0, sentimentScore: 0, prevLimitUpCount: 0 })
const cycleData = ref([])

const upRatio = computed(() => {
  const total = summary.totalUp + summary.totalDown
  return total > 0 ? Math.round((summary.totalUp / total) * 100) : 50
})
const downRatio = computed(() => 100 - upRatio.value)

const limitUpDelta = computed(() => summary.limitUpCount - summary.prevLimitUpCount)

const gaugeStatusText = computed(() => {
  const s = summary.sentimentScore
  if (s >= 80) return '过热活跃'
  if (s >= 60) return '偏暖'
  if (s >= 40) return '中性'
  if (s >= 20) return '偏冷'
  return '冰点'
})
const gaugeStatusClass = computed(() => {
  const s = summary.sentimentScore
  if (s >= 80) return 'over-heat'
  if (s >= 60) return 'warm'
  if (s >= 40) return 'neutral'
  return 'cold'
})

const resizeCharts = () => {
  miniChartInstance?.resize()
  gaugeChartInstance?.resize()
  mainChartInstance?.resize()
}

// 从 API 获取顶部卡片数据
const fetchSummary = async () => {
  try {
    const [sentRes, distRes] = await Promise.all([
      getSentimentData({ t: Date.now() }),
      getDistributionDataFromDB({ t: Date.now() }),
    ])
    if (sentRes?.success && sentRes.data) {
      summary.limitUpCount = sentRes.data.limitUpCount || 0
      summary.sentimentScore = sentRes.data.sentimentScore || 0
    }
    if (distRes?.success && distRes.data) {
      summary.totalUp = distRes.data.totalUp || 0
      summary.totalDown = distRes.data.totalDown || 0
    }
  } catch (e) { console.warn('获取情绪摘要失败:', e) }
}

// 从 API 获取多日趋势数据
const fetchCycleData = async (days) => {
  const end = new Date()
  const start = new Date()
  start.setDate(start.getDate() - days)
  try {
    const res = await getSentimentCycleData({
      startDate: start.toISOString().split('T')[0],
      endDate: end.toISOString().split('T')[0],
    })
    if (res?.success) {
      cycleData.value = res.data || []
      // 计算昨日涨停数用于对比
      if (cycleData.value.length >= 2) {
        summary.prevLimitUpCount = cycleData.value[cycleData.value.length - 2]?.upCount || 0
      }
    }
  } catch (e) { console.warn('获取情绪周期数据失败:', e) }
}

// 迷你涨停图表
const renderMiniChart = () => {
  if (!miniChartInstance) miniChartInstance = echarts.init(miniChartRef.value)
  const data = cycleData.value.slice(-7).map(d => d.upCount)
  miniChartInstance.setOption({
    grid: { top: 5, bottom: 5, left: 0, right: 0 },
    xAxis: { type: 'category', show: false, data: data.map((_, i) => i + 1) },
    yAxis: { type: 'value', show: false },
    series: [{
      data, type: 'bar', barWidth: '60%',
      itemStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: '#ff9900' }, { offset: 1, color: 'rgba(255,153,0,0.2)' }
        ]), borderRadius: [4, 4, 0, 0]
      }
    }]
  })
}

// 情绪仪表盘
const renderGaugeChart = () => {
  if (!gaugeChartInstance) gaugeChartInstance = echarts.init(gaugeChartRef.value)
  gaugeChartInstance.setOption({
    series: [{
      type: 'gauge', center: ['50%', '65%'], radius: '110%',
      startAngle: 200, endAngle: -20, min: 0, max: 100, splitNumber: 10,
      itemStyle: { color: '#ff4949' },
      progress: { show: true, width: 15 },
      pointer: { show: false },
      axisLine: { lineStyle: { width: 15, color: [[1, 'rgba(128,128,128,0.2)']] } },
      axisTick: { show: false }, splitLine: { show: false }, axisLabel: { show: false },
      detail: { valueAnimation: true, offsetCenter: [0, '0%'], fontSize: 28, fontWeight: 'bold', color: 'var(--text-color-primary)', formatter: '{value}°C' },
      data: [{ value: summary.sentimentScore }]
    }]
  })
}

// 主图表演变趋势
const renderMainChart = () => {
  loading.value = true
  if (!mainChartInstance) mainChartInstance = echarts.init(mainChartRef.value)

  const data = cycleData.value
  if (!data.length) { loading.value = false; return }

  const option = {
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(25,25,25,0.8)', borderColor: 'rgba(255,255,255,0.1)', textStyle: { color: '#fff' },
      axisPointer: { type: 'cross', crossStyle: { color: '#999' } }
    },
    legend: { data: ['个股上涨数', '涨停数', '市场情绪分'], bottom: 0, textStyle: { color: 'var(--text-color-secondary)' } },
    grid: { left: '2%', right: '2%', bottom: '10%', top: '15%', containLabel: true },
    xAxis: {
      type: 'category', data: data.map(d => d.date),
      axisLine: { lineStyle: { color: 'rgba(128,128,128,0.3)' } },
      axisLabel: { color: 'var(--text-color-secondary)' }
    },
    yAxis: [
      { type: 'value', name: '家数', position: 'left', splitLine: { lineStyle: { type: 'dashed', color: 'rgba(128,128,128,0.1)' } }, axisLabel: { color: 'var(--text-color-secondary)' }, nameTextStyle: { color: 'var(--text-color-secondary)' } },
      { type: 'value', name: '情绪分', position: 'right', max: 100, splitLine: { show: false }, axisLabel: { color: 'var(--text-color-secondary)' }, nameTextStyle: { color: 'var(--text-color-secondary)' } }
    ],
    series: [
      {
        name: '个股上涨数', type: 'bar', data: data.map(d => d.marketUpCount),
        itemStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(245,108,108,0.9)' }, { offset: 1, color: 'rgba(245,108,108,0.2)' }]), borderRadius: [4, 4, 0, 0] }
      },
      {
        name: '涨停数', type: 'line', data: data.map(d => d.upCount),
        smooth: true, symbol: 'emptyCircle', symbolSize: 8,
        itemStyle: { color: '#ff9900' }, lineStyle: { width: 3, shadowColor: 'rgba(255,153,0,0.5)', shadowBlur: 10 }
      },
      {
        name: '市场情绪分', type: 'line', yAxisIndex: 1, data: data.map(d => d.sentimentScore),
        smooth: true, showSymbol: false, itemStyle: { color: '#00e5ff' }, lineStyle: { width: 3, color: '#00e5ff' },
        areaStyle: { color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(0,229,255,0.4)' }, { offset: 1, color: 'rgba(0,229,255,0)' }]) }
      }
    ]
  }
  mainChartInstance.setOption(option)
  loading.value = false
}

// 刷新所有
const refreshAll = async () => {
  const days = timeRange.value === '1w' ? 14 : timeRange.value === '1m' ? 35 : 95
  await Promise.all([fetchSummary(), fetchCycleData(days)])
  renderMiniChart()
  renderGaugeChart()
  renderMainChart()
}

onMounted(() => {
  refreshAll()
  window.addEventListener('resize', resizeCharts)
})

// 时间范围切换时重新拉数据
watch(timeRange, () => refreshAll())

onActivated(() => { nextTick(() => resizeCharts()) })
onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeCharts)
  miniChartInstance?.dispose(); gaugeChartInstance?.dispose(); mainChartInstance?.dispose()
})
</script>

<style scoped>
.cycle-sentiment-page {
  padding: 24px;
  min-height: 100vh;
  /* 加入科幻/暗黑渐变背景，同时适配亮色系 */
  background: linear-gradient(135deg, var(--page-bg-color) 0%, rgba(30, 40, 60, 0.05) 100%);
}

.page-header {
  margin-bottom: 24px;
}

.page-title {
  margin: 0 0 8px 0;
  font-size: 24px;
  font-weight: 700;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 10px;
}

.header-desc {
  font-size: 14px;
  color: var(--text-color-secondary);
  opacity: 0.8;
}

/* 玻璃拟物风格通用卡片 */
.glass-card {
  background: var(--card-bg-color);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.05);
  border-radius: 16px;
  overflow: hidden;
  transition: transform 0.3s ease, box-shadow 0.3s ease;
}

.glass-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 40px 0 rgba(0, 0, 0, 0.08);
}

.summary-cards {
  margin-bottom: 24px;
}

.metric-card {
  padding: 20px;
  height: 100%;
  display: flex;
  flex-direction: column;
}

.metric-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 15px;
  font-weight: 600;
  color: var(--text-color-regular);
  margin-bottom: 16px;
}

.metric-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.main-val {
  font-size: 40px;
  font-weight: 800;
  line-height: 1;
  margin-bottom: 16px;
  font-family: 'Inter', 'Roboto', sans-serif;
}

.main-val.unit {
  font-size: 16px;
  font-weight: normal;
  margin-left: 4px;
}

.main-val.up { color: #f56c6c; }
.main-val.limit-up { color: #ff9900; }
.main-val.highlight { color: #00e5ff; }

/* 进度条设计 */
.progress-bar-container {
  height: 8px;
  width: 100%;
  background: var(--border-color);
  border-radius: 4px;
  display: flex;
  overflow: hidden;
  margin-bottom: 12px;
}
.up-bar { background: linear-gradient(90deg, #f56c6c, #f89898); }
.down-bar { background: linear-gradient(90deg, #95d475, #67c23a); }

.flex-between {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.metric-sub {
  font-size: 14px;
  color: var(--text-color-secondary);
}
.metric-sub span.up { color: #f56c6c; font-weight: bold; }
.metric-sub span.down { color: #67c23a; font-weight: bold; }

.trend-indicator {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 14px;
  margin-bottom: 12px;
}
.trend-indicator .up { color: #f56c6c; font-weight: 600; }

.mini-chart-container {
  height: 60px;
  width: 100%;
  margin-top: auto;
}

/* 仪表盘设计 */
.gauge-card {
  position: relative;
}
.gauge-container {
  height: 140px;
  width: 100%;
  margin-top: -10px;
}
.gauge-status {
  text-align: center;
  font-size: 14px;
  font-weight: 600;
  margin-top: -10px;
}
.gauge-status.over-heat { color: #ff4949; }

/* 底部图表卡片 */
.chart-card {
  padding: 24px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.card-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 10px;
}

.color-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #00e5ff;
  box-shadow: 0 0 10px #00e5ff;
}

/* 拟物风格 Tabs */
.glass-tabs {
  display: flex;
  background: rgba(128, 128, 128, 0.1);
  border-radius: 8px;
  padding: 4px;
}

.glass-tab {
  padding: 6px 16px;
  font-size: 13px;
  color: var(--text-color-secondary);
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.3s;
}

.glass-tab.active {
  background: var(--bg-color);
  color: var(--text-color-primary);
  font-weight: 600;
  box-shadow: 0 2px 8px rgba(0,0,0,0.1);
}

.main-chart {
  height: 500px;
  width: 100%;
}
</style>
