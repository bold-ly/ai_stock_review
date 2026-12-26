<template>
  <el-card class="sentiment-card" shadow="hover" :body-style="{ padding: '20px' }">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <div class="icon-halo">
            <el-icon style="color: var(--el-color-primary)" :size="18"><Odometer /></el-icon>
          </div>
          <span class="card-title">市场周期</span>
          <ChartTitleTip
            label="市场周期"
            text="综合涨停、连板、炸板等指标评估当日短线情绪冷暖与周期阶段。得分越高市场越活跃，处于低位时波动风险加大。"
          />
          <span class="cycle-resonance-tag">
            <span class="pulse-dot"></span>
            周期共振
          </span>
        </div>
        <div class="header-right">
          <CardRefreshControl
            :loading="buttonLoading"
            :status="refreshStatus"
            :updated-at="lastUpdatedAt"
            title="刷新市场周期"
            @refresh="handleRefresh"
          />
          <el-button type="primary" link size="small" @click="viewDetails" class="cycle-btn">
            情绪周期 >
          </el-button>
        </div>
      </div>
    </template>

    <div class="card-content">
      <CardRefreshOverlay :visible="overlayLoading" />
      <!-- 情绪温度区 -->
      <div class="temperature-section">
        <div class="temp-header-row">
          <div class="temp-label-group">
            <span class="temp-label">短线情绪温度</span>
            <div class="temp-phase-pill" :class="phaseClass">
              <span class="phase-dot"></span>
              {{ marketPhaseLabel }}
            </div>
          </div>
          <div class="temp-number" :class="phaseClass">
            <span class="temp-value">{{ animatedTemp }}</span>
            <span class="temp-unit">℃</span>
          </div>
        </div>
        
        <!-- 高科技霓虹激光能量槽 -->
        <div class="temp-bar-wrapper">
          <div class="temp-bar-bg"></div>
          <div class="temp-bar-ticks">
            <span class="tick tick-0">0</span>
            <span class="tick tick-20">20 冰点</span>
            <span class="tick tick-50">50 均衡</span>
            <span class="tick tick-80">80 高热</span>
            <span class="tick tick-100">100</span>
          </div>
          <div 
            class="temp-bar-fill" 
            :style="{ clipPath: `inset(0 calc(100% - ${sentimentData.sentimentScore}%) 0 0)` }"
          ></div>
          <div 
            class="temp-slider-glow"
            :style="{ left: `${Math.min(Math.max(sentimentData.sentimentScore, 2), 98)}%` }"
          ></div>
        </div>
      </div>

      <!-- 核心指标卡片矩阵 -->
      <div class="metrics-row">
        <!-- 昨日涨停表现 -->
        <div class="metric-card">
          <div class="metric-header">
            <span class="metric-label">昨日涨停表现</span>
            <span class="metric-status-tag" :class="yesterdayColorClass">
              {{ yesterdaySubLabel }}
            </span>
          </div>
          <div class="metric-bottom">
            <span class="metric-value" :class="yesterdayColorClass">
              {{ formatChange(sentimentData.yesterdayAvgChange) }}
            </span>
          </div>
        </div>
        
        <!-- 连板高度 -->
        <div class="metric-card">
          <div class="metric-header">
            <span class="metric-label">连板最高高度</span>
            <span class="metric-status-tag" :class="boardStatusClass">
              {{ boardSubLabel }}
            </span>
          </div>
          <div class="metric-bottom">
            <div class="metric-value highlight-gold">
              <span>{{ sentimentData.maxContinuousBoard }}</span>
              <span class="metric-unit">板</span>
            </div>
          </div>
        </div>
        
        <!-- 涨停 / 跌停 对比 -->
        <div class="metric-card">
          <div class="metric-header">
            <span class="metric-label">涨停 / 跌停家数</span>
            <span class="metric-status-tag" :class="limitRatioClass">
              {{ limitSubLabel }}
            </span>
          </div>
          <div class="metric-bottom">
            <div class="metric-value limit-split">
              <span class="up-num">{{ sentimentData.limitUpCount }}</span>
              <span class="split">/</span>
              <span class="down-num">{{ sentimentData.limitDownCount }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 双周期联动走势图 -->
      <div class="chart-container" v-loading="chartLoading">
        <div ref="chartRef" class="sentiment-chart"></div>
      </div>

      <!-- AI 智能研判舱 -->
      <div class="ai-analysis-box">
        <div class="ai-chip-badge">
          <el-icon class="ai-icon"><Opportunity /></el-icon>
          <span>AI 研判</span>
        </div>
        <span class="ai-text">{{ aiAnalysisText }}</span>
        <div class="ai-disclaimer">注：以上内容由 AI 自动生成，仅供投研参考，不构成任何投资建议。</div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick, inject } from 'vue'
import { Odometer, Opportunity } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import {
  getChartFontSize,
  onChartThemeChange,
  hasChartContainerSize,
  observeChartContainer,
} from '@/utils/chartTheme'
import { getSentimentData, getSentimentDataFromDB, getSentimentCycleData } from '@/api/sentiment'
import { getIndexKline } from '@/api/cycleIndex'
import { useDataSource } from '@/components/common/DataSourceMixin.js'
import ChartTitleTip from './ChartTitleTip.vue'
import CardRefreshControl from './CardRefreshControl.vue'
import CardRefreshOverlay from './CardRefreshOverlay.vue'
import { useCardRefresh } from '@/composables/useCardRefresh'
import { isRequestCanceled } from '@/utils/request'
import { AI_BRIEF_PENDING_TEXT, DASHBOARD_AI_BRIEF_KEY, pickCardAiBrief } from './dashboardAiBrief'

const dashboardAiBrief = inject(DASHBOARD_AI_BRIEF_KEY, null)

// 使用数据源混入
const { loading, fetchWithFallback } = useDataSource()
const {
  buttonLoading,
  overlayLoading,
  refreshStatus,
  lastUpdatedAt,
  triggerManualRefresh,
  runExposedRefresh,
} = useCardRefresh({ externalLoading: loading })
const chartLoading = ref(false)
let lastKlineFetchTime = 0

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
  if (s >= 60) return '强势区 · 赚钱效应良好'
  if (s >= 40) return '中温区 · 结构性博弈'
  if (s >= 20) return '弱势区 · 亏钱效应显现'
  return '冰点区 · 关注情绪拐点'
})

const phaseClass = computed(() => {
  const s = sentimentData.value.sentimentScore
  if (s >= 80) return 'phase-super-hot'
  if (s >= 60) return 'phase-hot'
  if (s >= 40) return 'phase-warm'
  if (s >= 20) return 'phase-cool'
  return 'phase-freeze'
})

const yesterdayColorClass = computed(() => {
  const v = sentimentData.value.yesterdayAvgChange
  if (v > 0) return 'positive'
  if (v < 0) return 'negative'
  return 'neutral'
})

const yesterdaySubLabel = computed(() => {
  const v = sentimentData.value.yesterdayAvgChange
  return v > 0 ? '正反馈' : (v < 0 ? '负反馈' : '平淡')
})

const boardStatusClass = computed(() => {
  const h = sentimentData.value.maxContinuousBoard
  if (h >= 5) return 'status-high'
  if (h >= 3) return 'status-mid'
  return 'status-low'
})

const boardSubLabel = computed(() => {
  const h = sentimentData.value.maxContinuousBoard
  if (h >= 5) return '空间打开'
  if (h >= 3) return '维持温度'
  return '高度压制'
})

const limitRatioClass = computed(() => {
  const up = sentimentData.value.limitUpCount || 0
  const down = sentimentData.value.limitDownCount || 0
  if (up > down * 2) return 'positive'
  if (down > up * 2) return 'negative'
  return 'neutral'
})

const limitSubLabel = computed(() => {
  const up = sentimentData.value.limitUpCount || 0
  const down = sentimentData.value.limitDownCount || 0
  if (up > down * 2) return '多头占优'
  if (down > up * 2) return '空头占优'
  return '多空博弈'
})

const aiAnalysisText = computed(() => pickCardAiBrief(dashboardAiBrief, 'sentiment') || AI_BRIEF_PENDING_TEXT)

// 格式化
function formatChange(v) {
  if (v == null || isNaN(v)) return '0.00%'
  const sign = v > 0 ? '+' : ''
  return sign + Number(v).toFixed(2) + '%'
}

// 图表初始化
function initChart() {
  if (!chartRef.value) return false
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = null
  }
  if (!hasChartContainerSize(chartRef.value)) return false
  chartInstance = echarts.init(chartRef.value)

  const isDark = document.documentElement.getAttribute('data-theme') !== 'minimal'

  chartInstance.setOption({
    animation: true,
    animationDuration: 700,
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'cross',
        crossStyle: {
          color: isDark ? 'rgba(0, 240, 255, 0.5)' : 'rgba(59, 113, 255, 0.5)',
          type: 'dashed'
        },
        label: {
          backgroundColor: isDark ? '#0F172A' : '#1E293B',
          borderColor: isDark ? 'rgba(0, 240, 255, 0.4)' : 'transparent',
          borderWidth: 1,
          color: '#E2E8F0',
          fontSize: 12,
        }
      },
      backgroundColor: isDark ? 'rgba(10, 20, 38, 0.92)' : 'rgba(255, 255, 255, 0.96)',
      borderColor: isDark ? 'rgba(0, 240, 255, 0.35)' : 'rgba(0, 0, 0, 0.08)',
      borderWidth: 1,
      padding: [12, 16],
      textStyle: { color: isDark ? '#E2E8F0' : '#1F2937', fontSize: 12 },
      extraCssText: isDark
        ? 'box-shadow: 0 8px 24px rgba(0, 240, 255, 0.18); backdrop-filter: blur(10px); border-radius: 8px;'
        : 'box-shadow: 0 4px 16px rgba(0, 0, 0, 0.1); border-radius: 8px;',
      formatter: (params) => {
        if (!params || !params.length) return ''
        
        const validParams = params.filter(p => p.value != null && !Number.isNaN(p.value) && p.value !== '-')
        if (validParams.length === 0) return ''

        let dateLabel = params[0].axisValue
        let html = `
          <div style="padding:2px 0;">
            <div style="font-weight:600;font-size:13px;margin-bottom:8px;color:${isDark ? '#00F0FF' : '#2563EB'};display:flex;align-items:center;gap:6px;">
              <span>📅 ${dateLabel}</span>
            </div>`

        validParams.forEach(p => {
          const isIndex = p.seriesName.includes('指数') || p.seriesName.includes('股价')
          const color = isIndex ? '#00F0FF' : '#FF4D4F'
          const valStr = isIndex ? `${Number(p.value).toFixed(2)}` : `${Number(p.value).toFixed(0)} ℃`
          
          html += `
            <div style="display:flex;align-items:center;justify-content:space-between;gap:20px;margin-bottom:5px;">
              <div style="display:flex;align-items:center;gap:6px;">
                <span style="display:inline-block;width:8px;height:8px;border-radius:50%;background:${color};box-shadow:0 0 6px ${color};"></span>
                <span style="color:${isDark ? '#94A3B8' : '#64748B'};font-size:12px;">${p.seriesName}</span>
              </div>
              <span style="font-weight:bold;font-family: var(--font-family-sans); font-variant-numeric: tabular-nums;color:${color};">${valStr}</span>
            </div>`
        })

        html += `</div>`
        return html
      }
    },
    legend: {
      show: true,
      top: 0,
      right: 10,
      itemWidth: 14,
      itemHeight: 6,
      textStyle: {
        color: isDark ? 'rgba(255, 255, 255, 0.65)' : '#6B7280',
        fontSize: 12
      },
      data: [
        { name: 'A股平均股价(指数周期)', icon: 'roundRect' },
        { name: '情绪分数(情绪周期)', icon: 'roundRect' }
      ]
    },
    grid: {
      left: 16,
      right: 16,
      top: 32,
      bottom: 24,
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: [],
      boundaryGap: false,
      axisLine: {
        show: true,
        lineStyle: {
          color: isDark ? 'rgba(0, 240, 255, 0.2)' : 'rgba(0, 0, 0, 0.12)'
        }
      },
      axisTick: { show: false },
      axisLabel: { 
        color: isDark ? 'rgba(255, 255, 255, 0.7)' : '#6B7280', 
        fontSize: getChartFontSize('axis'),
        showMinLabel: true,
        showMaxLabel: true,
        alignMinLabel: 'left',
        alignMaxLabel: 'right',
        hideOverlap: true,
        formatter: (value) => {
          if (!value) return ''
          const parts = value.split('-')
          if (parts.length === 3) return `${parts[1]}/${parts[2]}`
          return value
        }
      },
      splitLine: {
        show: true,
        lineStyle: {
          type: 'dashed',
          color: isDark ? 'rgba(255, 255, 255, 0.05)' : 'rgba(0, 0, 0, 0.04)'
        }
      }
    },
    yAxis: [
      {
        type: 'value',
        scale: true,
        position: 'left',
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: {
          color: isDark ? 'rgba(0, 240, 255, 0.75)' : '#2563EB',
          fontSize: getChartFontSize('axis'),
          formatter: (val) => val.toFixed(1)
        },
        splitLine: { 
          show: true, 
          lineStyle: { 
            color: isDark ? 'rgba(255, 255, 255, 0.06)' : 'rgba(0, 0, 0, 0.05)', 
            type: 'dashed' 
          } 
        }
      },
      {
        type: 'value',
        scale: true,
        position: 'right',
        min: 0,
        max: 100,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: {
          color: isDark ? 'rgba(255, 77, 79, 0.75)' : '#E11B1B',
          fontSize: getChartFontSize('axis'),
          formatter: (val) => `${val}°`
        },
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
        smooth: 0.25,
        connectNulls: true,
        lineStyle: { 
          color: '#00F0FF', 
          width: 2,
          shadowColor: 'rgba(0, 240, 255, 0.45)',
          shadowBlur: 8
        },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(0, 240, 255, 0.22)' },
            { offset: 0.6, color: 'rgba(0, 240, 255, 0.05)' },
            { offset: 1, color: 'rgba(0, 240, 255, 0.0)' }
          ])
        }
      },
      {
        name: '情绪分数(情绪周期)',
        type: 'line',
        yAxisIndex: 1,
        data: [],
        symbol: 'none',
        smooth: 0.25,
        connectNulls: true,
        lineStyle: { 
          color: '#FF4D4F', 
          width: 2,
          shadowColor: 'rgba(255, 77, 79, 0.45)',
          shadowBlur: 8
        },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(255, 77, 79, 0.25)' },
            { offset: 0.6, color: 'rgba(255, 77, 79, 0.05)' },
            { offset: 1, color: 'rgba(255, 77, 79, 0.0)' }
          ])
        }
      }
    ]
  })
  return true
}

function updateChartDaily(indexData, sentCycleData) {
  if (!chartInstance && !initChart()) return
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
async function fetchData(silent = false) {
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
    
    // Fetch daily data for chart (L3 级日K线与历史周期序列，5分钟内静默刷新跳过)
    const shouldFetchKline = !silent || dailyIndexData.value.length === 0 || (Date.now() - lastKlineFetchTime >= 300000)
    if (shouldFetchKline) {
      chartLoading.value = !silent
      try {
        const end = new Date()
        const start = new Date()
        start.setDate(start.getDate() - 90) // Last 90 days
        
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
        lastKlineFetchTime = Date.now()
      } catch (e) {
        if (isRequestCanceled(e)) return
        console.warn('获取日线数据失败', e)
      } finally {
        chartLoading.value = false
      }
    }
    
    return sentimentData.value
  }

  // 附加时间戳绕过 GET 请求磁盘缓存
  return await fetchWithFallback(
    () => getSentimentData({ t: Date.now() }),
    () => getSentimentDataFromDB({ t: Date.now() }),
    processSentimentData,
    { showLoading: !silent }
  )
}

async function handleRefresh() {
  await triggerManualRefresh(() => fetchData(false))
}

async function refreshData(silent = false) {
  await runExposedRefresh(silent, (isSilent) => fetchData(isSilent))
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

function ensureAndReplayChart() {
  if (chartInstance) return false
  if (!initChart()) return false
  if (dailyIndexData.value.length || dailySentData.value.length) {
    updateChartDaily(dailyIndexData.value, dailySentData.value)
  }
  return true
}

function handleThemeChange() {
  if (!initChart()) return
  if (dailyIndexData.value.length || dailySentData.value.length) {
    updateChartDaily(dailyIndexData.value, dailySentData.value)
  }
}

let removeThemeListener = null
let cleanupChartObserver = null

onMounted(async () => {
  await nextTick()
  cleanupChartObserver = observeChartContainer(chartRef, {
    onEnsure: ensureAndReplayChart,
    onResize: handleResize,
  })
  removeThemeListener = onChartThemeChange(handleThemeChange)
})

onUnmounted(() => {
  removeThemeListener?.()
  cleanupChartObserver?.()
  chartInstance?.dispose()
  if (tempAnimFrame) cancelAnimationFrame(tempAnimFrame)
})

defineExpose({ refreshData })
</script>

<style scoped>
.sentiment-card {
  height: 100%;
  min-height: 0;
  border-radius: 8px;
  border: 1px solid var(--border-color-light);
  background: var(--card-bg, #ffffff);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

html.dark .sentiment-card {
  border-color: rgba(0, 240, 255, 0.15);
  background: linear-gradient(180deg, rgba(15, 23, 42, 0.85) 0%, rgba(10, 15, 30, 0.95) 100%);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
}

.sentiment-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 25px rgba(0, 0, 0, 0.08);
}

html.dark .sentiment-card:hover {
  box-shadow: 0 8px 30px rgba(0, 240, 255, 0.12);
  border-color: rgba(0, 240, 255, 0.3);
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

.icon-halo {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 6px;
  background: rgba(0, 240, 255, 0.1);
  border: 1px solid rgba(0, 240, 255, 0.25);
}

.card-title {
  font-size: var(--dash-card-title, 15px);
  font-weight: 600;
  color: var(--text-color-primary);
  letter-spacing: 0.5px;
}

.cycle-resonance-tag {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  padding: 2px 7px;
  border-radius: 10px;
  background: rgba(0, 240, 255, 0.08);
  color: #00F0FF;
  border: 1px solid rgba(0, 240, 255, 0.2);
}

html[data-theme="minimal"] .cycle-resonance-tag {
  background: rgba(59, 113, 255, 0.08);
  color: #2563EB;
  border-color: rgba(59, 113, 255, 0.2);
}

.pulse-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #00F0FF;
  box-shadow: 0 0 6px #00F0FF;
  animation: pulse-glow 1.8s infinite;
}

html[data-theme="minimal"] .pulse-dot {
  background: #2563EB;
  box-shadow: 0 0 6px #2563EB;
}

@keyframes pulse-glow {
  0% { transform: scale(0.9); opacity: 0.6; }
  50% { transform: scale(1.3); opacity: 1; box-shadow: 0 0 10px #00F0FF; }
  100% { transform: scale(0.9); opacity: 0.6; }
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
  color: var(--dash-link, #00F0FF);
}

.cycle-btn {
  font-size: var(--dash-content, 13px);
  color: var(--dash-link, #3B71FF);
}

.card-content {
  position: relative;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

/* ================= 情绪温度 HUD 区域 ================= */
.temperature-section {
  display: flex;
  flex-direction: column;
  margin-bottom: 18px;
  flex-shrink: 0;
  background: var(--dash-box-bg, rgba(255, 255, 255, 0.03));
  border: 1px solid var(--border-color-lighter, rgba(255, 255, 255, 0.06));
  border-radius: 8px;
  padding: 12px 14px;
}

.temp-header-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

.temp-label-group {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
}

.temp-label {
  font-size: var(--dash-label, 13px);
  font-weight: 600;
  color: var(--text-color-primary);
}

.temp-phase-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
  padding: 2px 10px;
  border-radius: 12px;
}

.phase-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
}

/* 各温度阶段风格 */
.phase-super-hot {
  color: #FF4D4F;
  background: rgba(255, 77, 79, 0.12);
  border: 1px solid rgba(255, 77, 79, 0.3);
}
.phase-super-hot .phase-dot { background: #FF4D4F; box-shadow: 0 0 6px #FF4D4F; }

.phase-hot {
  color: #FF7A45;
  background: rgba(255, 122, 69, 0.12);
  border: 1px solid rgba(255, 122, 69, 0.3);
}
.phase-hot .phase-dot { background: #FF7A45; box-shadow: 0 0 6px #FF7A45; }

.phase-warm {
  color: #FADB14;
  background: rgba(250, 219, 20, 0.12);
  border: 1px solid rgba(250, 219, 20, 0.3);
}
.phase-warm .phase-dot { background: #FADB14; box-shadow: 0 0 6px #FADB14; }

.phase-cool {
  color: #94A3B8;
  background: rgba(148, 163, 184, 0.12);
  border: 1px solid rgba(148, 163, 184, 0.25);
}
.phase-cool .phase-dot { background: #94A3B8; }

.phase-freeze {
  color: #00E676;
  background: rgba(0, 230, 118, 0.12);
  border: 1px solid rgba(0, 230, 118, 0.3);
}
.phase-freeze .phase-dot { background: #00E676; box-shadow: 0 0 6px #00E676; }

.temp-number {
  display: flex;
  align-items: baseline;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.temp-value {
  font-size: 26px;
  font-weight: 800;
  line-height: 1;
}

.phase-super-hot.temp-number { color: #FF4D4F; text-shadow: 0 0 10px rgba(255, 77, 79, 0.4); }
.phase-hot.temp-number { color: #FF7A45; text-shadow: 0 0 10px rgba(255, 122, 69, 0.4); }
.phase-warm.temp-number { color: #FADB14; text-shadow: 0 0 10px rgba(250, 219, 20, 0.4); }
.phase-cool.temp-number { color: #94A3B8; }
.phase-freeze.temp-number { color: #00E676; text-shadow: 0 0 10px rgba(0, 230, 118, 0.4); }

.temp-unit {
  font-size: 14px;
  margin-left: 2px;
  font-weight: 600;
}

/* 激光能量槽 */
.temp-bar-wrapper {
  position: relative;
  width: 100%;
  height: 10px;
  border-radius: 5px;
  background: rgba(0, 0, 0, 0.18);
  overflow: visible;
  margin-top: 4px;
  margin-bottom: 14px;
}

html.dark .temp-bar-wrapper {
  background: rgba(0, 0, 0, 0.4);
  box-shadow: inset 0 1px 3px rgba(0, 0, 0, 0.5);
}

.temp-bar-fill {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  border-radius: 5px;
  background: linear-gradient(90deg, #00E676 0%, #00F0FF 30%, #FADB14 65%, #FF4D4F 100%);
  transition: clip-path 0.8s cubic-bezier(0.4, 0, 0.2, 1);
  box-shadow: 0 0 8px rgba(0, 240, 255, 0.3);
}

.temp-slider-glow {
  position: absolute;
  top: -2px;
  width: 4px;
  height: 14px;
  border-radius: 2px;
  background: #FFFFFF;
  box-shadow: 0 0 8px #00F0FF, 0 0 14px #00F0FF;
  transform: translateX(-50%);
  transition: left 0.8s cubic-bezier(0.4, 0, 0.2, 1);
  pointer-events: none;
}

.temp-bar-ticks {
  position: absolute;
  top: 14px;
  left: 0;
  width: 100%;
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  color: var(--text-color-secondary, #94A3B8);
}

/* ================= 指标卡片区域 ================= */
.metrics-row {
  display: flex;
  gap: 10px;
  margin-bottom: 16px;
  flex-shrink: 0;
}

.metric-card {
  flex: 1;
  background: var(--dash-metric-bg, rgba(255, 255, 255, 0.03));
  border: 1px solid var(--border-color-lighter, rgba(255, 255, 255, 0.06));
  border-radius: 8px;
  padding: 10px 14px;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-height: 78px;
}

html.dark .metric-card {
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.04) 0%, rgba(255, 255, 255, 0.01) 100%);
}

.metric-card:hover {
  transform: translateY(-1px);
  border-color: rgba(0, 240, 255, 0.3);
}

.metric-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.metric-label {
  font-size: 12px;
  color: var(--text-color-secondary, #94A3B8);
}

.metric-status-tag {
  font-size: 12px;
  padding: 1px 6px;
  border-radius: 8px;
  font-weight: 600;
}

.metric-status-tag.positive {
  color: #FF4D4F;
  background: rgba(255, 77, 79, 0.12);
}

.metric-status-tag.negative {
  color: #00E676;
  background: rgba(0, 230, 118, 0.12);
}

.metric-status-tag.neutral {
  color: #94A3B8;
  background: rgba(148, 163, 184, 0.12);
}

.metric-status-tag.status-high {
  color: #FFB800;
  background: rgba(255, 184, 0, 0.14);
}

.metric-status-tag.status-mid {
  color: #00F0FF;
  background: rgba(0, 240, 255, 0.12);
}

.metric-status-tag.status-low {
  color: #94A3B8;
  background: rgba(148, 163, 184, 0.12);
}

.metric-bottom {
  display: flex;
  align-items: baseline;
  margin-top: 4px;
}

.metric-value {
  font-size: 20px;
  font-weight: 800;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  line-height: 1;
}

.metric-unit {
  font-size: 12px;
  margin-left: 2px;
}

.metric-value.positive { color: #FF4D4F; }
.metric-value.negative { color: #00E676; }
.metric-value.neutral { color: #94A3B8; }
.metric-value.highlight-gold { color: #FFB800; }

.limit-split {
  font-size: 20px;
}

.up-num { color: #FF4D4F; }
.split { color: var(--text-color-placeholder, #64748B); margin: 0 4px; font-weight: 400; }
.down-num { color: #00E676; }

/* ================= 图表区域 ================= */
.chart-container {
  flex: none;
  height: 256px;
  width: 100%;
  margin-bottom: 12px;
  overflow: hidden;
  position: relative;
}

.sentiment-chart {
  width: 100%;
  height: 100%;
}

/* ================= AI 研判舱 ================= */
.ai-disclaimer {
  flex-basis: 100%;
  font-size: 12px;
  line-height: 1.4;
  color: var(--dash-text-muted, var(--el-text-color-secondary));
}
.ai-analysis-box {
  background: var(--dash-ai-bg, rgba(0, 240, 255, 0.03));
  border-radius: 8px;
  padding: 10px 14px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
  border: 1px solid var(--border-color-lighter, rgba(0, 240, 255, 0.15));
  margin-top: auto;
  flex-shrink: 0;
}

html.dark .ai-analysis-box {
  background: linear-gradient(90deg, rgba(0, 240, 255, 0.06) 0%, rgba(59, 130, 246, 0.02) 100%);
  border-color: rgba(0, 240, 255, 0.2);
}

.ai-chip-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 6px;
  background: rgba(0, 240, 255, 0.15);
  color: #00F0FF;
  border: 1px solid rgba(0, 240, 255, 0.3);
  white-space: nowrap;
}

html[data-theme="minimal"] .ai-chip-badge {
  background: rgba(59, 113, 255, 0.1);
  color: #2563EB;
  border-color: rgba(59, 113, 255, 0.25);
}

.ai-icon {
  font-size: 13px;
}

.ai-text {
  font-size: 12px;
  color: var(--text-color-primary, #E2E8F0);
  line-height: 1.4;
  letter-spacing: 0.2px;
}

/* 响应式适配 */
@media (max-width: 768px) {
  .metrics-row {
    flex-wrap: wrap;
  }
  
  .metric-card {
    flex: 1 1 100%;
  }
  
  .temp-header-row {
    flex-wrap: wrap;
    gap: 8px;
  }
}
</style>

