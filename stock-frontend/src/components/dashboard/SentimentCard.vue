<template>
  <el-card class="sentiment-card" shadow="hover" :body-style="{ padding: '20px' }">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <!-- 替换为原型图左上角的心跳/折线图标风格 -->
          <el-icon color="#3B71FF" :size="18"><HelpFilled /></el-icon>
          <span class="card-title">市场周期</span>
        </div>
        <div class="header-right">
          <el-button
            :icon="Refresh"
            circle
            size="small"
            :loading="isRefreshing || loading"
            @click="handleRefresh"
            class="refresh-btn"
          />
          <el-button type="primary" link size="small" @click="viewDetails" class="cycle-btn">
            情绪周期
          </el-button>
        </div>
      </div>
    </template>

    <div v-loading="loading" class="card-content">
      <!-- 情绪温度区 -->
      <div class="temperature-section">
        <div class="temp-label">短线情绪</div>
        <div class="temp-phase-tag" :style="{ backgroundColor: phaseTagStyle.bg, color: phaseTagStyle.color }">
          {{ marketPhaseLabel }}
        </div>
        
        <!-- 使用裁切方式完美复现原型图的渐变进度条 -->
        <div class="temp-bar-container">
          <div class="temp-bar-bg"></div>
          <div class="temp-bar-fill" :style="{ clipPath: `inset(0 calc(100% - ${sentimentData.sentimentScore}%) 0 0)` }"></div>
        </div>

        <div class="temp-number" :style="{ color: phaseTagStyle.color }">
          <span class="temp-value">{{ animatedTemp }}</span>
          <span class="temp-unit">℃</span>
        </div>
      </div>

      <!-- 核心指标卡片 -->
      <div class="metrics-row">
        <!-- 昨日涨停表现 -->
        <div class="metric-card">
          <div class="metric-label">昨日涨停表现</div>
          <div class="metric-bottom">
            <span class="metric-value" :class="yesterdayColorClass">{{ formatChange(sentimentData.yesterdayAvgChange) }}</span>
            <span class="metric-sub">{{ yesterdaySubLabel }}</span>
          </div>
        </div>
        
        <!-- 连板高度 -->
        <div class="metric-card">
          <div class="metric-label">连板高度</div>
          <div class="metric-bottom">
            <div class="metric-value positive">
              <span>{{ sentimentData.maxContinuousBoard }}</span><span class="metric-unit">板</span>
            </div>
            <span class="metric-sub">{{ boardSubLabel }}</span>
          </div>
        </div>
        
        <!-- 涨停/跌停 -->
        <div class="metric-card">
          <div class="metric-label">涨停/跌停</div>
          <div class="metric-bottom">
            <div class="metric-value limit-split">
              <span class="up-num">{{ sentimentData.limitUpCount }}</span>
              <span class="split">/</span>
              <span class="down-num">{{ sentimentData.limitDownCount }}</span>
            </div>
            <span class="metric-sub">{{ limitSubLabel }}</span>
          </div>
        </div>
      </div>

      <!-- 分时趋势图 -->
      <div class="chart-container" v-loading="chartLoading">
        <div ref="chartRef" class="sentiment-chart"></div>
      </div>

      <!-- AI 分析 -->
      <div class="ai-analysis-box">
        <el-icon class="ai-icon"><Opportunity /></el-icon>
        <span class="ai-text">{{ aiAnalysisText }}</span>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { Refresh, HelpFilled, Opportunity } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getChartTheme, getChartFontSize, chartGrid, onChartThemeChange } from '@/utils/chartTheme'
import { getSentimentData, getSentimentDataFromDB, getSentimentCycleData } from '@/api/sentiment'
import { getIndexKline } from '@/api/cycleIndex'
import { useDataSource } from '@/components/common/DataSourceMixin.js'

// 使用数据源混入
const { loading, fetchWithFallback } = useDataSource()
const isRefreshing = ref(false)
const chartLoading = ref(false)

const chartRef = ref(null)
let chartInstance = null

const sentimentData = ref({
  sentimentScore: 0,
  yesterdayAvgChange: 0,
  maxContinuousBoard: 0,
  limitUpCount: 0,
  limitDownCount: 0,
  continuousBoardRate: 0,
  bombRate: 0,
  yesterdayUpCount: 0,
  yesterdayDownCount: 0
})

const dailyIndexData = ref([])
const dailySentData = ref([])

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

// 市场阶段判断与动态样式
const marketPhaseLabel = computed(() => {
  const s = sentimentData.value.sentimentScore
  if (s >= 80) return '高热区 · 警惕分歧'
  if (s >= 60) return '强势区 · 赚钱效应好'
  if (s >= 40) return '中温区 · 结构性机会为主'
  if (s >= 20) return '弱势区 · 亏钱效应显现'
  return '冰点区 · 关注情绪拐点'
})

const phaseTagStyle = computed(() => {
  const s = sentimentData.value.sentimentScore
  if (s >= 80) return { bg: '#FEF0F0', color: '#E11B1B' }
  if (s >= 60) return { bg: '#FEF0F0', color: '#F56C6C' }
  if (s >= 40) return { bg: '#FDF6EC', color: '#E6A23C' }
  if (s >= 20) return { bg: '#F4F4F5', color: '#909399' }
  return { bg: '#F0F9EB', color: '#00805A' }
})

const yesterdayColorClass = computed(() => {
  const v = sentimentData.value.yesterdayAvgChange
  if (v > 0) return 'positive'
  if (v < 0) return 'negative'
  return 'neutral'
})

const yesterdaySubLabel = computed(() => {
  return sentimentData.value.yesterdayAvgChange > 0 ? '正反馈' : '负反馈'
})

const boardSubLabel = computed(() => {
  const h = sentimentData.value.maxContinuousBoard
  if (h >= 5) return '空间打开'
  if (h >= 3) return '维持温度'
  return '高度压制'
})

const limitSubLabel = computed(() => {
  const up = sentimentData.value.limitUpCount || 0
  const down = sentimentData.value.limitDownCount || 0
  if (up > down * 2) return '多头占优'
  if (down > up * 2) return '空头占优'
  return '多空博弈'
})

const aiAnalysisText = computed(() => {
  const data = sentimentData.value
  const yestChange = data.yesterdayAvgChange || 0
  const maxBoard = data.maxContinuousBoard || 0
  
  let part1 = yestChange > 0 ? '昨日涨停正反馈' : '昨日涨停负反馈'
  let part2 = maxBoard >= 5 ? '连板空间打开' : (maxBoard >= 3 ? '连板维持温度' : '连板高度压制')
  let part3 = data.sentimentScore >= 60 ? '短线赚钱效应良好，可积极参与。' : '等待情绪回暖信号。'
  
  return `💡 ${part1}，${part2}，${part3}`
})

// 格式化
function formatChange(v) {
  if (v == null) return '0.00%'
  const sign = v > 0 ? '+' : ''
  return sign + Number(v).toFixed(2) + '%'
}

// 图表初始化
function initChart() {
  if (!chartRef.value) return
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = null
  }
  chartInstance = echarts.init(chartRef.value)

  const t = getChartTheme()
  chartInstance.setOption({
    tooltip: {
      trigger: 'axis',
      backgroundColor: t.backgroundColor,
      borderColor: t.axisLineColor,
      borderWidth: 1,
      padding: [12, 16],
      textStyle: { color: t.textColor, fontSize: getChartFontSize('tooltip') },
      axisPointer: { type: 'line', lineStyle: { color: t.axisLineColor, type: 'dashed' } },
      formatter: (params) => {
        if (!params || !params.length) return ''
        
        const validParams = params.filter(p => p.value != null && !Number.isNaN(p.value) && p.value !== '-')
        if (validParams.length === 0) return ''

        let timeLabel = params[0].axisValue
        if (timeLabel === '11:30') timeLabel = '11:30/13:00'
        
        let html = `<div style="font-size:${getChartFontSize('tooltip') + 1}px;color:${t.textColor};opacity:0.7;margin-bottom:10px;">${timeLabel}</div>`
        validParams.forEach(p => {
          const color = p.seriesIndex === 0 ? '#3B71FF' : '#F56C6C'
          html += `<div style="display:flex;align-items:center;justify-content:space-between;min-width:120px;margin-bottom:6px;">
            <div style="display:flex;align-items:center;">
              <span style="display:inline-block;width:10px;height:10px;border-radius:50%;background:${color};margin-right:8px;"></span>
              <span style="color:${t.textColor};font-size:${getChartFontSize('tooltip')}px;">${p.seriesName}</span>
            </div>
            <span style="font-weight:bold;font-size:${getChartFontSize('tooltip') + 2}px;color:${t.textColor};">${p.value}</span>
          </div>`
        })
        return html
      }
    },
    grid: chartGrid('compact'),
    xAxis: {
      type: 'category',
      data: [],
      boundaryGap: false,
      axisLine: { lineStyle: { color: t.axisLineColor } },
      axisTick: { show: false },
      axisLabel: { 
        color: t.textColor, 
        fontSize: getChartFontSize('axis'),
        showMinLabel: true,
        showMaxLabel: true,
        alignMinLabel: 'left',
        alignMaxLabel: 'right',
        hideOverlap: true,
        formatter: (value) => {
          return value
        }
      }
    },
    yAxis: [
      {
        type: 'value',
        min: (value) => value.min === value.max ? value.min - 1 : 'dataMin',
        max: (value) => value.min === value.max ? value.max + 1 : 'dataMax',
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { show: false },
        splitLine: { show: true, lineStyle: { color: t.splitLineColor, type: 'dashed', opacity: 0.5 } }
      },
      {
        type: 'value',
        min: (value) => value.min === value.max ? value.min - 1 : 'dataMin',
        max: (value) => value.min === value.max ? value.max + 1 : 'dataMax',
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { show: false },
        splitLine: { show: false }
      }
    ],
    series: [
      {
        name: 'A股平均股价(指数周期)',
        type: 'line',
        yAxisIndex: 0,
        data: [],
        symbol: 'none',
        smooth: true,
        connectNulls: true,
        lineStyle: { color: '#3B71FF', width: 2 },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(59, 113, 255, 0.25)' },
            { offset: 1, color: 'rgba(59, 113, 255, 0.0)' }
          ])
        }
      },
      {
        name: '情绪分数(情绪周期)',
        type: 'line',
        yAxisIndex: 1,
        data: [],
        symbol: 'none',
        smooth: true,
        connectNulls: true,
        lineStyle: { color: '#F56C6C', width: 2 },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(245, 108, 108, 0.25)' },
            { offset: 1, color: 'rgba(245, 108, 108, 0.0)' }
          ])
        }
      }
    ]
  })
}

function updateChartDaily(indexData, sentCycleData) {
  if (!chartInstance) return
  if (!indexData.length && !sentCycleData.length) {
    chartInstance.clear()
    initChart()
    return
  }

  // 统一日期格式：将情绪分数的 MM-DD 格式补全为 YYYY-MM-DD
  const currentYear = new Date().getFullYear()
  const standardizedSent = sentCycleData.map(d => {
    let dDate = d.date || ''
    if (dDate.length === 5) { // 类似 '07-21'
      dDate = `${currentYear}-${dDate}`
    }
    return { ...d, date: dDate }
  })

  const dateSet = new Set()
  indexData.forEach(d => dateSet.add(d.date))
  standardizedSent.forEach(d => dateSet.add(d.date))
  const allDates = Array.from(dateSet).sort()

  const indexMap = {}
  indexData.forEach(d => indexMap[d.date] = d.close)
  
  const sentMap = {}
  standardizedSent.forEach(d => sentMap[d.date] = d.sentimentScore)

  const indices = allDates.map(d => indexMap[d] !== undefined ? indexMap[d] : null)
  const sentiments = allDates.map(d => sentMap[d] !== undefined ? sentMap[d] : null)

  // Calculate more points to show on the x-axis, e.g. every 8-10 points
  const L = allDates.length - 1
  const step = Math.max(1, Math.floor(L / 7))
  const showIndices = []
  if (L > 0) {
    for (let i = step; i < L; i += step) {
      showIndices.push(i)
    }
  }

  chartInstance.setOption({
    xAxis: { 
      data: allDates,
      axisLabel: {
        interval: (index) => showIndices.includes(index),
        showMinLabel: true,
        showMaxLabel: true,
        hideOverlap: true
      }
    },
    series: [{ data: indices }, { data: sentiments }]
  })
  requestAnimationFrame(() => chartInstance?.resize())
}

// 数据获取
async function fetchData() {
  const processSentimentData = async (data) => {
    sentimentData.value = {
      sentimentScore: data.sentimentScore || 0,
      yesterdayAvgChange: data.yesterdayAvgChange || 0,
      maxContinuousBoard: data.maxContinuousBoard || 0,
      limitUpCount: data.limitUpCount || 0,
      limitDownCount: data.limitDownCount || 0,
      continuousBoardRate: data.continuousBoardRate || 0,
      bombRate: data.bombRate || 0,
      yesterdayUpCount: data.yesterdayUpCount || 0,
      yesterdayDownCount: data.yesterdayDownCount || 0
    }
    animateTemp(data.sentimentScore || 0)
    
    // Fetch daily data for chart
    chartLoading.value = true
    try {
      const end = new Date()
      const start = new Date()
      start.setDate(start.getDate() - 90) // Last 90 days matching 3 months
      
      const [indexRes, sentRes] = await Promise.all([
        getIndexKline('800005', 3),
        getSentimentCycleData({
          startDate: start.toISOString().split('T')[0],
          endDate: end.toISOString().split('T')[0]
        })
      ])
      
      if (indexRes?.success) dailyIndexData.value = indexRes.data || []
      if (sentRes?.success) dailySentData.value = sentRes.data || []
      
      updateChartDaily(dailyIndexData.value, dailySentData.value)
    } catch (e) {
      console.warn('获取日线数据失败', e)
    } finally {
      chartLoading.value = false
    }
    
    return sentimentData.value
  }

  // 附加时间戳绕过 GET 请求磁盘缓存
  return await fetchWithFallback(
    () => getSentimentData({ t: Date.now() }),
    () => getSentimentDataFromDB({ t: Date.now() }),
    processSentimentData
  )
}

async function handleRefresh() {
  if (isRefreshing.value || loading.value) return
  
  isRefreshing.value = true
  const startTime = Date.now()
  
  try {
    await fetchData()
  } finally {
    const elapsed = Date.now() - startTime
    if (elapsed < 500) {
      setTimeout(() => { isRefreshing.value = false }, 500 - elapsed)
    } else {
      isRefreshing.value = false
    }
  }
}

import { useRouter } from 'vue-router'
const router = useRouter()

function viewDetails() {
  router.push('/sentiment-cycle')
}

// 响应式
function handleResize() {
  chartInstance?.resize()
}

function handleThemeChange() {
  initChart()
  if (dailyIndexData.value.length || dailySentData.value.length) {
    updateChartDaily(dailyIndexData.value, dailySentData.value)
  }
}

let removeThemeListener = null

onMounted(async () => {
  await nextTick()
  initChart()
  window.addEventListener('resize', handleResize)
  removeThemeListener = onChartThemeChange(handleThemeChange)
})

onUnmounted(() => {
  removeThemeListener?.()
  chartInstance?.dispose()
  window.removeEventListener('resize', handleResize)
  if (tempAnimFrame) cancelAnimationFrame(tempAnimFrame)
})

defineExpose({ refreshData: fetchData })
</script>

<style scoped>
.sentiment-card {
  height: 100%;
  min-height: 0;
  border-radius: 8px;
  border: none;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
  transition: all 0.3s ease;
}

.sentiment-card:hover {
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
  font-size: var(--dash-card-title);
  font-weight: 600;
  color: var(--text-color-primary);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.refresh-btn {
  border: none;
  color: var(--text-color-secondary);
}
.refresh-btn:hover {
  background-color: transparent;
  color: var(--dash-link);
}

.cycle-btn {
  font-size: var(--dash-content);
  color: var(--dash-link);
}

.card-content {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

/* 温度条区域 */
.temperature-section {
  display: flex;
  align-items: center;
  margin-bottom: 20px;
  flex-shrink: 0;
}

.temp-label {
  font-size: var(--dash-label);
  font-weight: 600;
  color: var(--text-color-primary);
  margin-right: 12px;
}

.temp-phase-tag {
  font-size: var(--dash-content);
  padding: 4px 12px;
  border-radius: 14px;
  margin-right: 20px;
}

.temp-bar-container {
  flex: 1;
  height: 8px;
  border-radius: 4px;
  position: relative;
  overflow: hidden;
  margin-right: 20px;
}

.temp-bar-bg {
  width: 100%;
  height: 100%;
  background-color: var(--dash-box-hover);
  position: absolute;
  top: 0;
  left: 0;
}

/* 渐变色背景条，利用clip-path控制显示长度，完美保证渐变色的整体分布 */
.temp-bar-fill {
  width: 100%;
  height: 100%;
  background: linear-gradient(90deg, #00805A 0%, #E6A23C 50%, #E11B1B 100%);
  position: absolute;
  top: 0;
  left: 0;
  border-radius: 4px;
  transition: clip-path 0.8s cubic-bezier(0.4, 0, 0.2, 1);
}

.temp-number {
  display: flex;
  align-items: baseline;
  min-width: 60px;
}

.temp-value {
  font-size: var(--dash-number-hero);
  font-weight: bold;
}

.temp-unit {
  font-size: var(--dash-number-unit);
  margin-left: 2px;
}

/* 指标卡片区域 */
.metrics-row {
  display: flex;
  gap: 12px;
  margin-bottom: 20px;
  flex-shrink: 0;
}

.metric-card {
  flex: 1;
  background: var(--dash-metric-bg);
  border: 1px solid var(--dash-metric-border);
  border-radius: 8px;
  padding: 14px 16px;
  transition: all 0.25s ease;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-height: 96px;
}

.metric-card:hover {
  border-color: var(--border-color-base);
}

.metric-label {
  font-size: var(--dash-label);
  color: var(--text-color-regular);
  margin-bottom: 16px;
}

.metric-bottom {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.metric-value {
  font-size: var(--dash-number-metric);
  font-weight: bold;
  line-height: 1;
}

.metric-unit {
  font-size: var(--dash-number-unit);
  margin-left: 4px;
}

.metric-sub {
  font-size: var(--dash-content);
  color: var(--text-color-secondary);
}

.positive { color: #E11B1B; }
.negative { color: #00805A; }
.neutral { color: #606266; }

.limit-split {
  font-size: var(--dash-number-metric);
}

.up-num { color: #E11B1B; }
.split { color: var(--text-color-placeholder); margin: 0 4px; }
.down-num { color: #00805A; }

/* 图表区域 */
.chart-container {
  flex: 1;
  min-height: 240px;
  width: 100%;
  margin-bottom: 16px;
  overflow: visible;
}

.sentiment-chart {
  width: 100%;
  height: 100%;
}

/* AI 分析框 */
.ai-analysis-box {
  background-color: var(--dash-ai-bg);
  border-radius: 8px;
  padding: 12px 16px;
  display: flex;
  align-items: flex-start;
  gap: 8px;
  border: 1px solid var(--border-color-lighter);
  margin-top: auto;
  flex-shrink: 0;
}

.ai-icon {
  margin-top: 2px;
  font-size: var(--dash-number-unit);
  color: var(--text-color-primary);
}

.ai-text {
  font-size: var(--dash-content);
  color: var(--dash-ai-text);
  line-height: 1.5;
}

/* 响应式适配 */
@media (max-width: 768px) {
  .metrics-row {
    flex-wrap: wrap;
  }
  
  .metric-card {
    flex: 100%;
  }
  
  .temperature-section {
    flex-wrap: wrap;
    gap: 12px;
  }
  
  .temp-bar-container {
    min-width: 100%;
    margin-right: 0;
    order: 3;
  }
}
</style>
