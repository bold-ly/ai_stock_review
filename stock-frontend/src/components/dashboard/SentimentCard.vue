<template>
  <el-card class="sentiment-card" shadow="never">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <span class="header-icon">&#128200;</span>
          <span class="card-title">市场情绪</span>
          <span class="update-badge" v-if="updateTime">
            <span class="pulse-dot"></span>{{ updateTime }}
          </span>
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
          <el-button type="primary" link size="small" @click="viewDetails" class="cycle-btn">
            情绪周期
            <el-icon><ArrowRight /></el-icon>
          </el-button>
        </div>
      </div>
    </template>

    <div v-loading="loading" class="card-content">
      <!-- 情绪温度区 -->
      <div class="temperature-section">
        <div class="temp-main">
          <div class="temp-number">
            <span class="temp-value">{{ animatedTemp }}</span>
            <span class="temp-unit">℃</span>
          </div>
          <div class="temp-info">
            <span class="phase-label">{{ marketPhase }}</span>
            <span class="phase-desc">{{ marketPhaseDesc }}</span>
          </div>
        </div>
        <!-- 渐变温度条 -->
        <div class="temp-bar-wrap">
          <div class="temp-bar">
            <div class="temp-fill" :style="{ width: sentimentData.sentimentScore + '%' }"></div>
            <div class="temp-marker" :style="{ left: sentimentData.sentimentScore + '%' }"></div>
          </div>
          <div class="temp-labels">
            <span>0</span><span>25</span><span>50</span><span>75</span><span>100</span>
          </div>
        </div>
      </div>

      <!-- 核心指标卡片 -->
      <div class="metrics-row">
        <div class="metric-card" :class="yesterdayClass">
          <div class="metric-value">
            <span ref="yesterdayVal">{{ formatChange(sentimentData.yesterdayAvgChange) }}</span>
          </div>
          <div class="metric-label">昨日涨停表现</div>
          <div class="metric-sub">
            {{ sentimentData.yesterdayUpCount || 0 }}涨 / {{ sentimentData.yesterdayDownCount || 0 }}跌
          </div>
        </div>
        <div class="metric-card board-card">
          <div class="metric-value">
            <em class="board-num">{{ sentimentData.maxContinuousBoard }}</em>
            <span class="board-unit">板</span>
          </div>
          <div class="metric-label">连板高度</div>
          <div class="metric-sub">
            晋级率 {{ formatPercent(sentimentData.continuousBoardRate) }}
          </div>
        </div>
        <div class="metric-card limit-card">
          <div class="metric-value limit-split">
            <span class="up-num">{{ sentimentData.limitUpCount }}</span>
            <span class="split">/</span>
            <span class="down-num">{{ sentimentData.limitDownCount }}</span>
          </div>
          <div class="metric-label">涨停 / 跌停</div>
          <div class="metric-sub">
            炸板率 {{ formatPercent(sentimentData.bombRate) }}
          </div>
        </div>
      </div>

      <!-- 分时趋势图 -->
      <div class="chart-section">
        <div class="chart-title">
          <span class="chart-dot up-dot"></span> 涨停
          <span class="chart-dot down-dot"></span> 跌停
          <span class="chart-hint">· 盘中实时</span>
        </div>
        <div class="chart-container">
          <div ref="chartRef" class="sentiment-chart"></div>
        </div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { Refresh, ArrowRight } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getSentimentData, getSentimentDataFromDB } from '@/api/sentiment'
import { useDataSource } from '@/components/common/DataSourceMixin.js'

// 使用数据源混入
const { dataSourceInfo, loading, getDataSourceType, fetchWithFallback } = useDataSource()
const chartRef = ref(null)
let chartInstance = null
const updateTime = ref('')

const sentimentData = ref({
  sentimentScore: 0,
  yesterdayAvgChange: 0,
  maxContinuousBoard: 0,
  limitUpCount: 0,
  limitDownCount: 0,
  continuousBoardRate: 0,
  bombRate: 0,
  yesterdayUpCount: 0,
  yesterdayDownCount: 0,
  timeseriesData: []
})

// 温度数字滚动动画
const animatedTemp = ref(0)
let tempAnimFrame = null

function animateTemp(target) {
  if (tempAnimFrame) cancelAnimationFrame(tempAnimFrame)
  const start = animatedTemp.value
  const diff = target - start
  if (Math.abs(diff) < 0.5) {
    animatedTemp.value = Math.round(target)
    return
  }
  const duration = 600
  const startTime = performance.now()
  function step(ts) {
    const p = Math.min((ts - startTime) / duration, 1)
    const ease = 1 - Math.pow(1 - p, 3)
    animatedTemp.value = Math.round(start + diff * ease)
    if (p < 1) {
      tempAnimFrame = requestAnimationFrame(step)
    }
  }
  tempAnimFrame = requestAnimationFrame(step)
}

// 市场阶段判断
const marketPhase = computed(() => {
  const s = sentimentData.value.sentimentScore
  if (s >= 80) return '激昂区'
  if (s >= 65) return '高涨区'
  if (s >= 45) return '中混区'
  if (s >= 25) return '冰点区'
  return '极寒区'
})

const marketPhaseDesc = computed(() => {
  const s = sentimentData.value.sentimentScore
  if (s >= 80) return '情绪过热，警惕分歧'
  if (s >= 65) return '结构性机会为主'
  if (s >= 45) return '结构性机会为主'
  if (s >= 25) return '等待新主线诞生'
  return '冰点博弈，关注转势'
})

const yesterdayClass = computed(() => {
  const v = sentimentData.value.yesterdayAvgChange
  if (v > 1) return 'card-up'
  if (v < -1) return 'card-down'
  return 'card-flat'
})

// 格式化
function formatChange(v) {
  if (v == null) return '--'
  const sign = v > 0 ? '+' : ''
  return sign + parseFloat(v).toFixed(2) + '%'
}

function formatPercent(v) {
  if (v == null) return '--'
  return parseFloat(v).toFixed(1) + '%'
}

function formatTime(ts) {
  if (!ts) return ''
  try {
    const parts = ts.split(' ')
    return parts.length >= 2 ? parts[1].substring(0, 5) : ts
  } catch { return ts }
}

// 图表
function initChart() {
  if (!chartRef.value) return
  try {
    chartInstance = echarts.init(chartRef.value)
  } catch (e) {
    console.error('ECharts init failed:', e)
    return
  }

  chartInstance.setOption({
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(26, 26, 46, 0.9)',
      borderColor: 'transparent',
      textStyle: { color: '#e0e0e0', fontSize: 12, fontFamily: 'DIN, Consolas, monospace' },
      axisPointer: { type: 'cross', label: { backgroundColor: '#6a7985' } },
      formatter: (p) => {
        if (!p || !p.length) return ''
        let r = `<span style="font-weight:600">${p[0].axisValue}</span><br/>`
        p.forEach(i => {
          r += `<span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${i.color};margin-right:6px"></span>`
          r += `${i.seriesName}：<b>${i.value}</b> 只<br/>`
        })
        return r
      }
    },
    legend: {
      bottom: 0,
      textStyle: { color: '#909399', fontSize: 11 }
    },
    grid: { left: 10, right: 20, bottom: 32, top: 10, containLabel: true },
    xAxis: {
      type: 'category',
      data: [],
      axisLine: { lineStyle: { color: '#e8eaed' } },
      axisTick: { show: false },
      axisLabel: { color: '#909399', fontSize: 10, interval: 'auto' }
    },
    yAxis: {
      type: 'value',
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: '#f5f6f8' } },
      axisLabel: { color: '#909399', fontSize: 11 }
    },
    series: [
      {
        name: '涨停',
        type: 'line',
        data: [],
        smooth: true,
        symbol: 'none',
        lineStyle: { color: '#e8422d', width: 2.5 },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(232,66,45,0.18)' },
            { offset: 1, color: 'rgba(232,66,45,0.02)' }
          ])
        }
      },
      {
        name: '跌停',
        type: 'line',
        data: [],
        smooth: true,
        symbol: 'none',
        lineStyle: { color: '#2E9E44', width: 2.5 },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(46,158,68,0.18)' },
            { offset: 1, color: 'rgba(46,158,68,0.02)' }
          ])
        }
      }
    ]
  })
}

function updateChart(data) {
  if (!chartInstance) {
    initChart()
    if (!chartInstance) return
  }
  if (!data || !data.length) return

  const times = data.map(d => d.time)
  const ups = data.map(d => d.limitUpCount)
  const downs = data.map(d => d.limitDownCount)

  chartInstance.setOption({
    xAxis: { data: times },
    series: [{ data: ups }, { data: downs }]
  })
}

// 数据获取
async function fetchData() {
  const processSentimentData = (data, isFromDatabase) => {
    sentimentData.value = {
      sentimentScore: data.sentimentScore || 0,
      yesterdayAvgChange: data.yesterdayAvgChange || 0,
      maxContinuousBoard: data.maxContinuousBoard || 0,
      limitUpCount: data.limitUpCount || 0,
      limitDownCount: data.limitDownCount || 0,
      continuousBoardRate: data.continuousBoardRate || 0,
      bombRate: data.bombRate || 0,
      yesterdayUpCount: data.yesterdayUpCount || 0,
      yesterdayDownCount: data.yesterdayDownCount || 0,
      timeseriesData: data.timeseriesData || []
    }
    animateTemp(data.sentimentScore || 0)
    updateChart(data.timeseriesData || [])
    updateTime.value = formatTime(data.updateTime || data.date || '')
    return sentimentData.value
  }

  return await fetchWithFallback(
    () => getSentimentData(),
    () => getSentimentDataFromDB(),
    processSentimentData
  )
}

function handleRefresh() {
  if (loading.value) return
  fetchData()
}

function viewDetails() {
  // 跳转情绪周期详情页
}

// 响应式
function handleResize() {
  chartInstance?.resize()
}

onMounted(async () => {
  await nextTick()
  initChart()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  chartInstance?.dispose()
  window.removeEventListener('resize', handleResize)
  if (tempAnimFrame) cancelAnimationFrame(tempAnimFrame)
})

defineExpose({ refreshData: fetchData })
</script>

<style scoped>
/* ======== Card ======== */
.sentiment-card {
  border-radius: 8px;
  border: 1px solid #e8eaed;
  background: #fff;
  min-height: 480px;
  transition: box-shadow 0.3s ease;
}

.sentiment-card:hover {
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.06);
}

.sentiment-card :deep(.el-card__header) {
  padding: 16px 20px 12px;
  border-bottom: 1px solid #f0f2f5;
}

.sentiment-card :deep(.el-card__body) {
  padding: 12px 20px 16px;
}

/* ======== Header ======== */
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.header-icon {
  font-size: 18px;
  filter: drop-shadow(0 2px 4px rgba(64, 158, 255, 0.3));
}

.card-title {
  font-size: 16px;
  font-weight: 700;
  color: #1a1a2e;
  letter-spacing: 0.5px;
}

.update-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: #909399;
  background: #f5f7fa;
  padding: 2px 8px;
  border-radius: 10px;
}

.pulse-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #67C23A;
  animation: dotPulse 2s infinite;
}

@keyframes dotPulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.4; transform: scale(1.4); }
}

.header-right {
  display: flex;
  align-items: center;
  gap: 6px;
}

.refresh-btn {
  border: 1px solid #e8eaed;
  transition: transform 0.3s;
}

.refresh-btn:active {
  transform: rotate(180deg);
}

.cycle-btn {
  font-size: 12px;
  color: #409EFF;
}

.cycle-btn:hover {
  color: #337ECC;
}

/* ======== Temperature ======== */
.temperature-section {
  background: linear-gradient(135deg, #fafbfc 0%, #f5f7fa 100%);
  border-radius: 10px;
  padding: 16px 18px;
  margin-bottom: 14px;
}

.temp-main {
  display: flex;
  align-items: center;
  gap: 20px;
  margin-bottom: 14px;
}

.temp-number {
  display: flex;
  align-items: baseline;
}

.temp-value {
  font-size: 40px;
  font-weight: 800;
  color: #e8422d;
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
  line-height: 1;
  transition: color 0.5s ease;
}

.temp-unit {
  font-size: 16px;
  color: #909399;
  margin-left: 2px;
  font-weight: 500;
}

.temp-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.phase-label {
  font-size: 15px;
  font-weight: 600;
  color: #1a1a2e;
}

.phase-desc {
  font-size: 12px;
  color: #909399;
}

/* 渐变温度条 */
.temp-bar-wrap {
  position: relative;
}

.temp-bar {
  height: 8px;
  border-radius: 4px;
  background: linear-gradient(90deg, #67c23a 0%, #a7e8b8 15%, #409EFF 35%, #e6a23c 55%, #ffa39e 75%, #e8422d 100%);
  position: relative;
  overflow: visible;
}

.temp-fill {
  display: none;
}

.temp-marker {
  position: absolute;
  top: -3px;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: #fff;
  border: 3px solid #e8422d;
  box-shadow: 0 0 10px rgba(232, 66, 45, 0.3);
  transform: translateX(-50%);
  transition: left 0.6s cubic-bezier(0.4, 0, 0.2, 1);
  z-index: 2;
}

.temp-labels {
  display: flex;
  justify-content: space-between;
  font-size: 10px;
  color: #c0c4cc;
  margin-top: 4px;
}

/* ======== Metrics Row ======== */
.metrics-row {
  display: flex;
  gap: 10px;
  margin-bottom: 14px;
}

.metric-card {
  flex: 1;
  text-align: center;
  padding: 12px 8px;
  border-radius: 8px;
  background: #fafbfc;
  border: 1px solid #f0f2f5;
  transition: all 0.25s ease;
}

.metric-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
}

.metric-card.card-up {
  background: linear-gradient(180deg, #fff7f0 0%, #fffbf8 100%);
  border-color: rgba(232, 66, 45, 0.1);
}

.metric-card.card-down {
  background: linear-gradient(180deg, #f6ffed 0%, #fafff6 100%);
  border-color: rgba(46, 158, 68, 0.1);
}

.metric-value {
  font-size: 22px;
  font-weight: 700;
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
  color: #1a1a2e;
  margin-bottom: 2px;
}

.card-up .metric-value { color: #e8422d; }
.card-down .metric-value { color: #2E9E44; }

.board-card .board-num {
  color: #e6a23c;
  font-size: 24px;
  font-style: normal;
}

.board-unit {
  font-size: 16px;
  color: #e6a23c;
}

.limit-split {
  font-size: 22px;
}

.up-num { color: #e8422d; }
.split { color: #c0c4cc; margin: 0 2px; }
.down-num { color: #2E9E44; }

.metric-label {
  font-size: 11px;
  color: #909399;
  margin-bottom: 2px;
}

.metric-sub {
  font-size: 10px;
  color: #c0c4cc;
}

/* ======== Chart ======== */
.chart-section {
  margin-top: 2px;
}

.chart-title {
  font-size: 11px;
  color: #909399;
  margin-bottom: 6px;
  display: flex;
  align-items: center;
  gap: 6px;
}

.chart-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  display: inline-block;
}

.up-dot { background: #e8422d; }
.down-dot { background: #2E9E44; }

.chart-hint {
  color: #c0c4cc;
}

.chart-container {
  height: 220px;
}

.sentiment-chart {
  width: 100%;
  height: 100%;
}

/* ======== Responsive ======== */
@media (min-width: 1600px) {
  .temp-value { font-size: 46px; }
  .metric-value { font-size: 24px; }
  .chart-container { height: 250px; }
}

@media (max-width: 1200px) {
  .metrics-row { flex-wrap: wrap; }
  .metric-card { flex: 1 1 30%; min-width: 90px; }
}
</style>
