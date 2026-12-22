<template>
  <el-drawer
    v-model="drawerVisible"
    :with-header="false"
    size="700px"
    destroy-on-close
    class="stock-diagnosis-drawer"
  >
    <div v-loading="loading" class="diag-container">
      <!-- ① 顶部行情头 -->
      <div class="diag-header">
        <div class="diag-title-block">
          <div class="diag-name-row">
            <span class="diag-name">{{ detail.name || stockName || '--' }}</span>
            <span class="diag-code">{{ detail.code || stockCode }}</span>
            <el-tag v-if="detail.boardTag" type="danger" size="small" effect="light">
              {{ detail.boardTag }}
            </el-tag>
          </div>
          <div class="diag-price-row">
            <span class="diag-price" :class="changeClass">{{ detail.price ? detail.price.toFixed(2) : '--' }}</span>
            <span class="diag-change" :class="changeClass">{{ formatPct(detail.changePct) }}</span>
            <span class="diag-meta">成交额 {{ detail.turnover || '--' }} · 换手 {{ detail.turnoverRate || '--' }}</span>
          </div>
        </div>
        <div class="diag-actions">
          <el-button
            v-if="detail.inWatchlist"
            size="small"
            type="warning"
            plain
            @click="handleRemove"
          >
            ★ 移出自选
          </el-button>
          <el-button
            v-else
            size="small"
            type="primary"
            plain
            @click="handleAdd"
          >
            ☆ 加自选
          </el-button>
          <el-button size="small" @click="drawerVisible = false">关闭</el-button>
        </div>
      </div>

      <!-- ①-b 完整行情指标网格 -->
      <div v-if="detail.metrics" class="metrics-grid">
        <div class="metric-item"><span class="m-label">今开</span><span class="m-val">{{ fmtNum(detail.metrics.openPrice) }}</span></div>
        <div class="metric-item"><span class="m-label">昨收</span><span class="m-val">{{ fmtNum(detail.metrics.preClose) }}</span></div>
        <div class="metric-item"><span class="m-label">最高</span><span class="m-val val-rise">{{ fmtNum(detail.metrics.highPrice) }}</span></div>
        <div class="metric-item"><span class="m-label">最低</span><span class="m-val val-fall">{{ fmtNum(detail.metrics.lowPrice) }}</span></div>
        <div class="metric-item"><span class="m-label">涨停价</span><span class="m-val val-rise">{{ fmtNum(detail.metrics.limitUpPrice) }}</span></div>
        <div class="metric-item"><span class="m-label">跌停价</span><span class="m-val val-fall">{{ fmtNum(detail.metrics.limitDownPrice) }}</span></div>
        <div class="metric-item"><span class="m-label">振幅</span><span class="m-val">{{ fmtPctVal(detail.metrics.amplitude) }}</span></div>
        <div class="metric-item"><span class="m-label">量比</span><span class="m-val">{{ fmtNum(detail.metrics.volumeRatio) }}</span></div>
        <div class="metric-item"><span class="m-label">成交量</span><span class="m-val">{{ fmtVol(detail.metrics.volume) }}</span></div>
        <div class="metric-item"><span class="m-label">成交额</span><span class="m-val">{{ detail.turnover || '--' }}</span></div>
        <div class="metric-item"><span class="m-label">换手率</span><span class="m-val">{{ detail.turnoverRate || '--' }}</span></div>
        <div class="metric-item">
          <span class="m-label">
            主力净流入
            <el-tooltip
              v-if="fundFlowData.source === 'sina'"
              content="当前为备选实时资金口径（主通道暂不可用），与东财划档口径可能存在差异"
              placement="top"
            >
              <span class="m-fallback-badge">兜底</span>
            </el-tooltip>
          </span>
          <span class="m-val" :class="effectiveMainNet > 0 ? 'val-rise' : (effectiveMainNet < 0 ? 'val-fall' : '')">
            {{ fundFlowLoading && !effectiveMainNet ? '加载中...' : fmtFlow(effectiveMainNet, effectiveMainNetPct) }}
          </span>
        </div>
        <div class="metric-item"><span class="m-label">市盈率(动)</span><span class="m-val">{{ fmtNum(detail.metrics.pe) }}</span></div>
        <div class="metric-item"><span class="m-label">市净率</span><span class="m-val">{{ fmtNum(detail.metrics.pb) }}</span></div>
        <div class="metric-item"><span class="m-label">总市值</span><span class="m-val">{{ fmtYi(detail.metrics.totalMvYi) }}</span></div>
        <div class="metric-item"><span class="m-label">流通市值</span><span class="m-val">{{ fmtYi(detail.metrics.floatMvYi) }}</span></div>
      </div>

      <!-- ①-c 个股 K 线走势图 -->
      <div class="diag-section">
        <div class="section-head">
          <span class="section-title">个股 K 线走势</span>
          <div class="kline-controls">
            <el-radio-group v-model="klinePeriod" size="small" @change="fetchKline">
              <el-radio-button value="day">日K</el-radio-button>
              <el-radio-button value="week">周K</el-radio-button>
              <el-radio-button value="month">月K</el-radio-button>
            </el-radio-group>
          </div>
        </div>
        <div v-loading="klineLoading" class="kline-chart-box">
          <div ref="klineChartRef" class="kline-canvas"></div>
          <div v-if="!klineLoading && !klineBarsCount" class="empty-hint kline-empty">暂无 K 线数据</div>
        </div>
      </div>

      <!-- ② 题材梯队与异动红线 -->
      <div class="diag-section">
        <div class="section-head">
          <span class="section-title">② 所属题材与异动红线</span>
          <a :href="getEastMoneyUrl(detail.code || stockCode)" target="_blank" class="em-link">
            前往东方财富查看完整 K 线 ↗
          </a>
        </div>
        <div class="concept-list">
          <el-tag
            v-for="c in (detail.concepts || [])"
            :key="c"
            size="small"
            effect="plain"
            class="concept-tag"
          >
            {{ c }}
          </el-tag>
          <span v-if="!detail.concepts?.length" class="empty-hint">暂无关联概念标签</span>
        </div>
        <div v-if="detail.anomaly" class="anomaly-box" :class="`level-${detail.anomaly.level || 'safe'}`">
          <!-- 第 1 层：监管定级结论 + 跳转入口 -->
          <div class="anomaly-head">
            <div class="anomaly-title-wrap">
              <span class="anomaly-level-badge">{{ anomalyBadgeText }}</span>
              <span class="anomaly-title">{{ detail.anomaly.title }}</span>
            </div>
            <div class="anomaly-nav-links">
              <button type="button" class="anomaly-nav-btn" @click="navigateToAnomaly('monitor')">
                严重异动监控 ↗
              </button>
              <button type="button" class="anomaly-nav-btn" @click="navigateToAnomaly('workbench')">
                实时异动追踪 ↗
              </button>
            </div>
          </div>
          <div class="anomaly-desc">{{ detail.anomaly.desc }}</div>

          <!-- 第 2 层：量化指标胶囊条（仅展示命中的真实指标） -->
          <div v-if="anomalyPills.length" class="anomaly-metrics-row">
            <span v-for="pill in anomalyPills" :key="pill.label" class="anomaly-pill">
              <span class="pill-k">{{ pill.label }}</span>
              <span class="pill-v">{{ pill.value }}</span>
            </span>
          </div>

          <!-- 第 3 层：今日盘口异动摘要 -->
          <div class="anomaly-intraday-row">
            <span class="intraday-label">今日盘口异动</span>
            <template v-if="detail.anomaly.intraday?.status === 'available' && detail.anomaly.intraday.events?.length">
              <div class="intraday-events">
                <span
                  v-for="(evt, idx) in detail.anomaly.intraday.events"
                  :key="`${evt.time}-${evt.type}-${idx}`"
                  class="intraday-chip"
                  :class="evt.direction < 0 ? 'is-fall' : 'is-rise'"
                >
                  {{ evt.time }} {{ evt.type }}
                </span>
                <span class="intraday-count">共 {{ detail.anomaly.intraday.count }} 次</span>
              </div>
            </template>
            <span v-else-if="detail.anomaly.intraday?.status === 'outside_session'" class="intraday-muted">
              当前非盘中交易时段
            </span>
            <span v-else-if="detail.anomaly.intraday?.status === 'unavailable'" class="intraday-muted">
              实时异动通道暂不可用
            </span>
            <span v-else class="intraday-muted">
              暂未捕捉到盘口异动信号
            </span>
          </div>
        </div>
      </div>

      <!-- ③ 近 10 日龙虎榜游资明细 -->
      <div class="diag-section">
        <div class="section-head">
          <span class="section-title">③ 近 10 日龙虎榜明细</span>
          <span class="section-sub">
            {{ detail.lhb?.length ? `共上榜 ${detail.lhb.length} 次` : '近 10 日无上榜记录' }}
          </span>
        </div>
        <el-table
          v-if="detail.lhb?.length"
          :data="detail.lhb"
          size="small"
          border
          stripe
          max-height="220"
        >
          <el-table-column prop="tradeDate" label="日期" width="96" align="center" />
          <el-table-column prop="reason" label="上榜原因" min-width="160" show-overflow-tooltip />
          <el-table-column label="净买额" width="100" align="right">
            <template #default="{ row }">
              <span :class="row.netBuyAmount >= 0 ? 'val-rise' : 'val-fall'">
                {{ formatWan(row.netBuyAmount) }}
              </span>
            </template>
          </el-table-column>
        </el-table>
        <div v-else class="empty-hint">近 10 个交易日未登上龙虎榜</div>
      </div>

      <!-- ④ AI 一键大白话体检 -->
      <div class="diag-section">
        <div class="section-head">
          <div>
            <div class="section-title">④ AI 一键大白话体检</div>
            <div class="section-sub">结合主线题材、龙虎榜资金与异动规则给出通俗解读</div>
          </div>
          <el-button
            type="primary"
            size="small"
            :loading="aiLoading"
            @click="handleAiDiagnosis"
          >
            {{ aiResult ? '↻ 重新体检' : '✨ 开始 AI 体检' }}
          </el-button>
        </div>
        <div class="ai-box">
          <template v-if="aiResult">
            <div class="ai-markdown" v-html="renderedAiHtml"></div>
            <span v-if="aiStreaming" class="stream-cursor">|</span>
            <div class="ai-meta">
              <span v-if="aiResult.generatedAt">
                生成时间：{{ aiResult.generatedAt }}{{ aiResult.fromCache ? '（命中缓存，不扣配额）' : '' }} · 
              </span>
              <span>注：以上内容由 AI 自动生成，仅供投研参考，不构成任何投资建议。</span>
            </div>
          </template>
          <div v-else class="empty-hint">
            点击右上角「开始 AI 体检」，即可获得通俗易懂的个股核心看点与风险提示。
          </div>
        </div>
      </div>
    </div>
  </el-drawer>
</template>

<script setup>
import { ref, computed, watch, nextTick, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { marked } from 'marked'
import * as echarts from 'echarts'
import { getEastMoneyUrl, normalizeStockCode } from '@/utils/stockUtils'
import { isRequestCanceled } from '@/utils/request'
import {
  getStockDiagnosis,
  getStockKlineFacts,
  getStockFundFlow,
  streamStockAiDiagnosis,
  addWatchlist,
  removeWatchlist,
} from '@/api/watchlist'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  stockCode: { type: String, default: '' },
  stockName: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue', 'watchlist-changed'])
const router = useRouter()

const drawerVisible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val),
})

const loading = ref(false)
const fundFlowLoading = ref(false)
const fundFlowData = ref({ mainNet: 0, mainNetPct: 0, source: '' })
const klineLoading = ref(false)
const klinePeriod = ref('day')
const klineChartRef = ref(null)
const klineBarsCount = ref(0)
let klineChart = null
let klineRequestId = 0
let stockRequest = null
const aiLoading = ref(false)
const aiStreaming = ref(false)
const detail = ref({})
const aiResult = ref(null)
let streamAbortController = null

const effectiveMainNet = computed(() => fundFlowData.value.mainNet || detail.value?.metrics?.mainNet || 0)
const effectiveMainNetPct = computed(() => fundFlowData.value.mainNetPct || detail.value?.metrics?.mainNetPct || 0)

const fmtNum = (v) => (v !== undefined && v !== null && Number(v) !== 0 ? Number(v).toFixed(2) : '--')
const fmtPctVal = (v) => (v !== undefined && v !== null && Number(v) !== 0 ? `${Number(v).toFixed(2)}%` : '--')
const fmtYi = (v) => (v !== undefined && v !== null && Number(v) > 0 ? `${Number(v).toFixed(2)}亿` : '--')
const fmtVol = (v) => {
  const n = Number(v || 0)
  if (n <= 0) return '--'
  return n >= 10000 ? `${(n / 10000).toFixed(2)}万手` : `${n.toFixed(0)}手`
}
const fmtFlow = (net, pct) => {
  const n = Number(net || 0)
  if (!n) return '--'
  const sign = n > 0 ? '+' : ''
  const valStr = Math.abs(n) >= 1e8 ? `${sign}${(n / 1e8).toFixed(2)}亿` : `${sign}${(n / 1e4).toFixed(0)}万`
  const p = Number(pct || 0)
  return p ? `${valStr}(${p > 0 ? '+' : ''}${p.toFixed(2)}%)` : valStr
}

function normalizeAiMarkdown(raw) {
  if (!raw) return ''
  // 转义潜在原始 HTML，避免 XSS
  const escaped = raw.replace(/</g, '&lt;').replace(/>/g, '&gt;')
  // 修正模型偶发输出的带空格粗体标记（如 ** 【核心看点】 ** -> **【核心看点】**）
  return escaped.replace(/\*\*\s*([^*\n]+?)\s*\*\*/g, (_, inner) => `**${inner.trim()}**`)
}

const renderedAiHtml = computed(() => {
  const text = aiResult.value?.summary || ''
  if (!text) return ''
  return marked.parse(normalizeAiMarkdown(text), { breaks: true, gfm: true })
})

const changeClass = computed(() => {
  const v = Number(detail.value?.changePct || 0)
  if (v > 0) return 'val-rise'
  if (v < 0) return 'val-fall'
  return ''
})

const anomalyBadgeText = computed(() => {
  const lv = detail.value?.anomaly?.level
  if (lv === 'danger') return '高危'
  if (lv === 'warn') return '预警'
  return '正常'
})

const anomalyPills = computed(() => {
  const m = detail.value?.anomaly?.metrics || {}
  const pills = []
  if (m.deviation10d !== undefined && m.deviation10d !== null) {
    const n = Number(m.deviation10d)
    pills.push({ label: '10日偏离', value: `${n >= 0 ? '+' : ''}${n.toFixed(2)}%` })
  }
  if (m.distanceToRedline !== undefined && m.distanceToRedline !== null) {
    const n = Number(m.distanceToRedline)
    const bm = m.benchmarkName ? ` (${m.benchmarkName})` : ''
    pills.push({ label: '距红线', value: `${n >= 0 ? '+' : ''}${n.toFixed(2)}%${bm}` })
  }
  if (m.rangeDeviation !== undefined && m.rangeDeviation !== null) {
    const n = Number(m.rangeDeviation)
    const prefix = m.window ? `${m.window} ` : ''
    pills.push({ label: '区间偏离', value: `${prefix}${n >= 0 ? '+' : ''}${n.toFixed(2)}%` })
  }
  if (m.monitorPeriod) {
    pills.push({ label: '监控期', value: m.monitorPeriod })
  }
  if (m.abnormalCount10d !== undefined && m.abnormalCount10d !== null && Number(m.abnormalCount10d) > 0) {
    pills.push({ label: '10日异动', value: `${m.abnormalCount10d} 次` })
  }
  return pills
})

function navigateToAnomaly(target) {
  const code = detail.value?.code || props.stockCode
  drawerVisible.value = false
  if (target === 'workbench') {
    router.push({ path: '/anomaly-workbench', query: code ? { code } : undefined })
    return
  }
  router.push({ path: '/anomaly-monitor' })
}

function formatPct(val) {
  if (val === undefined || val === null) return '--'
  const n = Number(val)
  return `${n >= 0 ? '+' : ''}${n.toFixed(2)}%`
}

function formatWan(val) {
  const n = Number(val || 0) / 10000
  return `${n >= 0 ? '+' : ''}${n.toFixed(0)}万`
}

function abortAiStream() {
  if (streamAbortController) {
    streamAbortController.abort()
    streamAbortController = null
  }
  aiStreaming.value = false
  aiLoading.value = false
}

async function fetchDetail(code, signal) {
  loading.value = true
  try {
    const res = await getStockDiagnosis(code, signal)
    if (!signal.aborted && res?.success && res.data) {
      const responseCode = res.data.code
      if (!responseCode || normalizeStockCode(responseCode) === normalizeStockCode(code)) {
        detail.value = res.data
      }
    }
  } catch (e) {
    if (!signal.aborted && !isRequestCanceled(e)) ElMessage.warning('加载个股诊断失败')
  } finally {
    if (!signal.aborted) loading.value = false
  }
}

async function handleAiDiagnosis() {
  if (!props.stockCode) return
  abortAiStream()
  aiLoading.value = true
  aiStreaming.value = true
  aiResult.value = { summary: '', generatedAt: '', fromCache: false }
  const controller = new AbortController()
  streamAbortController = controller
  let streamError = ''

  try {
    await streamStockAiDiagnosis(props.stockCode, {
      signal: controller.signal,
      onDelta: (chunk) => {
        if (streamAbortController === controller && aiResult.value) {
          aiResult.value.summary += chunk
        }
      },
      onDone: (meta) => {
        if (streamAbortController === controller && aiResult.value) {
          aiResult.value.generatedAt = meta.generatedAt || ''
          aiResult.value.fromCache = !!meta.fromCache
        }
      },
      onError: (msg) => {
        streamError = msg
      },
    })
    if (streamAbortController === controller && streamError) {
      ElMessage.warning(streamError)
      if (!aiResult.value?.summary) aiResult.value = null
    }
  } catch (e) {
    if (streamAbortController === controller && e?.name !== 'AbortError') {
      ElMessage.warning(e?.message || 'AI 体检服务暂时繁忙，请稍后再试')
      if (!aiResult.value?.summary) aiResult.value = null
    }
  } finally {
    if (streamAbortController === controller) {
      streamAbortController = null
      aiStreaming.value = false
      aiLoading.value = false
    }
  }
}

async function fetchFundFlow(code, signal) {
  fundFlowLoading.value = true
  try {
    const res = await getStockFundFlow(code, signal)
    if (!signal.aborted && res?.success && res.data) {
      fundFlowData.value = {
        mainNet: res.data.mainNet || 0,
        mainNetPct: res.data.mainNetPct || 0,
        source: res.data.source || '',
      }
    }
  } catch {
    // 静默兜底显示 --
  } finally {
    if (!signal.aborted) fundFlowLoading.value = false
  }
}

async function fetchKline() {
  const signal = stockRequest?.signal
  if (!signal || signal.aborted) return
  const requestId = ++klineRequestId
  const isCurrent = () => !signal.aborted && requestId === klineRequestId
  klineLoading.value = true
  try {
    const res = await getStockKlineFacts(props.stockCode, klinePeriod.value, signal)
    if (!isCurrent()) return
    const bars = res?.success ? (res.data?.bars || []) : []
    const indicators = res?.success ? (res.data?.indicators || {}) : {}
    klineBarsCount.value = bars.length
    await nextTick()
    if (isCurrent()) renderKlineChart(bars, indicators)
  } catch {
    if (isCurrent()) {
      klineBarsCount.value = 0
      klineChart?.clear()
    }
  } finally {
    if (isCurrent()) klineLoading.value = false
  }
}

function renderKlineChart(bars, indicators) {
  if (!klineChartRef.value) return
  if (!klineChart) {
    klineChart = echarts.init(klineChartRef.value)
  }
  if (!bars.length) {
    klineChart.clear()
    return
  }
  const dates = bars.map(b => b.date)
  const ohlc = bars.map(b => [b.open, b.close, b.low, b.high])
  const vols = bars.map(b => ({
    value: b.volume,
    itemStyle: { color: b.close >= b.open ? '#f56c6c' : '#67c23a' },
  }))
  const ma5 = indicators.ma5 || []
  const ma10 = indicators.ma10 || []
  const ma20 = indicators.ma20 || []
  const startPct = bars.length > 80 ? Math.round(((bars.length - 80) / bars.length) * 100) : 0

  klineChart.setOption({
    animation: false,
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
    },
    legend: {
      top: 0,
      left: 8,
      itemWidth: 12,
      itemHeight: 8,
      textStyle: { fontSize: 11, color: '#909399' },
      data: ['K线', 'MA5', 'MA10', 'MA20'],
    },
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    grid: [
      { left: 48, right: 16, top: 28, height: '56%' },
      { left: 48, right: 16, top: '74%', height: '18%' },
    ],
    xAxis: [
      { type: 'category', data: dates, boundaryGap: true, axisLine: { lineStyle: { color: '#dcdfe6' } }, axisLabel: { show: false } },
      { type: 'category', gridIndex: 1, data: dates, boundaryGap: true, axisLine: { lineStyle: { color: '#dcdfe6' } }, axisLabel: { fontSize: 10, color: '#909399' } },
    ],
    yAxis: [
      { scale: true, splitArea: { show: false }, splitLine: { lineStyle: { color: 'rgba(144,147,153,0.15)' } }, axisLabel: { fontSize: 10, color: '#909399' } },
      { scale: true, gridIndex: 1, splitNumber: 2, axisLabel: { show: false }, axisLine: { show: false }, splitLine: { show: false } },
    ],
    dataZoom: [
      { type: 'inside', xAxisIndex: [0, 1], start: startPct, end: 100 },
    ],
    series: [
      {
        name: 'K线',
        type: 'candlestick',
        data: ohlc,
        itemStyle: {
          color: '#f56c6c',
          color0: '#67c23a',
          borderColor: '#f56c6c',
          borderColor0: '#67c23a',
        },
      },
      { name: 'MA5', type: 'line', data: ma5, smooth: true, showSymbol: false, lineStyle: { width: 1.2, color: '#e6a23c' } },
      { name: 'MA10', type: 'line', data: ma10, smooth: true, showSymbol: false, lineStyle: { width: 1.2, color: '#409eff' } },
      { name: 'MA20', type: 'line', data: ma20, smooth: true, showSymbol: false, lineStyle: { width: 1.2, color: '#9c27b0' } },
      { name: '成交量', type: 'bar', xAxisIndex: 1, yAxisIndex: 1, data: vols },
    ],
  }, true)
  klineChart.resize()
}

onBeforeUnmount(() => {
  abortAiStream()
  if (klineChart) {
    klineChart.dispose()
    klineChart = null
  }
})

async function handleAdd() {
  const signal = stockRequest?.signal
  const code = detail.value.code || props.stockCode
  const name = detail.value.name || props.stockName
  const res = await addWatchlist({ code, name, group_name: '主线核心' })
  if (res && res.success) {
    ElMessage.success('已加入自选')
    if (signal && !signal.aborted) detail.value.inWatchlist = true
    emit('watchlist-changed')
  }
}

async function handleRemove() {
  const signal = stockRequest?.signal
  const code = detail.value.code || props.stockCode
  const res = await removeWatchlist(code)
  if (res && res.success) {
    ElMessage.success('已移出自选')
    if (signal && !signal.aborted) detail.value.inWatchlist = false
    emit('watchlist-changed')
  }
}

watch(
  [() => props.modelValue, () => props.stockCode],
  ([visible, code], _, onCleanup) => {
    abortAiStream()
    if (klineChart) {
      klineChart.dispose()
      klineChart = null
    }
    if (!visible || !code) return

    detail.value = {}
    fundFlowData.value = { mainNet: 0, mainNetPct: 0, source: '' }
    aiResult.value = null
    klineBarsCount.value = 0
    klinePeriod.value = 'day'

    const controller = new AbortController()
    stockRequest = controller
    onCleanup(() => controller.abort())
    fetchDetail(code, controller.signal)
    fetchKline()
    fetchFundFlow(code, controller.signal)
  }
)
</script>

<style scoped>
.diag-container {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.diag-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}
.diag-name-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.diag-name {
  font-size: 18px;
  font-weight: 700;
}
.diag-code {
  font-size: 12px;
  padding: 2px 6px;
  border-radius: 4px;
  background: var(--el-fill-color-light);
  color: var(--el-text-color-secondary);
}
.diag-price-row {
  margin-top: 8px;
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
}
.diag-price {
  font-size: 22px;
  font-weight: 700;
}
.diag-change {
  font-size: 14px;
  font-weight: 600;
}
.diag-meta {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.diag-actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}
.metrics-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px 12px;
  padding: 10px 12px;
  border-radius: 6px;
  background: var(--el-fill-color-lighter);
  border: 1px solid var(--el-border-color-lighter);
}
.metric-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 12px;
  gap: 6px;
}
.m-label {
  color: var(--el-text-color-secondary);
  white-space: nowrap;
  display: inline-flex;
  align-items: center;
  gap: 4px;
}
.m-fallback-badge {
  font-size: 10px;
  padding: 0 4px;
  border-radius: 3px;
  background: var(--el-color-warning-light-9);
  color: var(--el-color-warning);
  border: 1px solid var(--el-color-warning-light-7);
  cursor: help;
}
.m-val {
  font-weight: 600;
  color: var(--el-text-color-primary);
  white-space: nowrap;
}
.kline-chart-box {
  position: relative;
  width: 100%;
  height: 260px;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 6px;
  padding: 6px;
  box-sizing: border-box;
}
.kline-canvas {
  width: 100%;
  height: 100%;
}
.kline-empty {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
}
.diag-section {
  background: var(--el-fill-color-blank);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 10px;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.section-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.section-title {
  font-size: 13px;
  font-weight: 600;
}
.section-sub {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.em-link {
  font-size: 12px;
  color: var(--el-color-primary);
  text-decoration: none;
}
.em-link:hover {
  text-decoration: underline;
}
.concept-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.anomaly-box {
  padding: 12px;
  border-radius: 8px;
  font-size: 12px;
  line-height: 1.5;
  display: flex;
  flex-direction: column;
  gap: 8px;
  border: 1px solid var(--el-border-color-lighter);
}
.anomaly-box.level-safe {
  background: rgba(16, 185, 129, 0.08);
  border-color: rgba(16, 185, 129, 0.25);
}
.anomaly-box.level-safe .anomaly-level-badge,
.anomaly-box.level-safe .anomaly-title {
  color: #10b981;
}
.anomaly-box.level-warn {
  background: rgba(245, 158, 11, 0.09);
  border-color: rgba(245, 158, 11, 0.3);
}
.anomaly-box.level-warn .anomaly-level-badge,
.anomaly-box.level-warn .anomaly-title {
  color: #f59e0b;
}
.anomaly-box.level-danger {
  background: rgba(239, 68, 68, 0.1);
  border-color: rgba(239, 68, 68, 0.32);
}
.anomaly-box.level-danger .anomaly-level-badge,
.anomaly-box.level-danger .anomaly-title {
  color: #ef4444;
}
.anomaly-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.anomaly-title-wrap {
  display: flex;
  align-items: center;
  gap: 6px;
}
.anomaly-level-badge {
  font-size: 11px;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 4px;
  border: 1px solid currentColor;
  line-height: 1.4;
}
.anomaly-title {
  font-size: 13px;
  font-weight: 600;
}
.anomaly-nav-links {
  display: flex;
  align-items: center;
  gap: 10px;
}
.anomaly-nav-btn {
  background: transparent;
  border: none;
  padding: 0;
  cursor: pointer;
  font-size: 12px;
  color: var(--el-color-primary);
}
.anomaly-nav-btn:hover {
  text-decoration: underline;
}
.anomaly-desc {
  color: var(--el-text-color-regular);
}
.anomaly-metrics-row {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.anomaly-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 8px;
  border-radius: 6px;
  background: var(--el-bg-color);
  border: 1px solid var(--el-border-color-lighter);
  font-size: 11px;
}
.pill-k {
  color: var(--el-text-color-secondary);
}
.pill-v {
  color: var(--el-text-color-primary);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}
.anomaly-intraday-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  padding-top: 6px;
  border-top: 1px dashed var(--el-border-color-lighter);
}
.intraday-label {
  font-size: 11px;
  font-weight: 600;
  color: var(--el-text-color-secondary);
}
.intraday-events {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}
.intraday-chip {
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 4px;
  font-variant-numeric: tabular-nums;
  border: 1px solid var(--el-border-color-lighter);
  background: var(--el-bg-color);
}
.intraday-chip.is-rise {
  color: #ef4444;
  border-color: rgba(239, 68, 68, 0.25);
}
.intraday-chip.is-fall {
  color: #10b981;
  border-color: rgba(16, 185, 129, 0.25);
}
.intraday-count,
.intraday-muted {
  font-size: 11px;
  color: var(--el-text-color-secondary);
}
.ai-box {
  background: var(--el-fill-color-light);
  border-radius: 8px;
  padding: 12px;
  font-size: 13px;
  line-height: 1.65;
}
.ai-markdown {
  font-size: 13px;
  line-height: 1.7;
  color: var(--el-text-color-primary);
}
.ai-markdown :deep(h1),
.ai-markdown :deep(h2),
.ai-markdown :deep(h3),
.ai-markdown :deep(h4) {
  margin: 0 0 8px 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}
.ai-markdown :deep(p) {
  margin: 0 0 8px 0;
}
.ai-markdown :deep(p:last-child) {
  margin-bottom: 0;
}
.ai-markdown :deep(ul),
.ai-markdown :deep(ol) {
  margin: 4px 0 8px 18px;
  padding: 0;
}
.ai-markdown :deep(strong) {
  color: var(--el-color-primary);
  font-weight: 600;
}
.stream-cursor {
  display: inline-block;
  margin-left: 2px;
  font-weight: 600;
  color: var(--el-color-primary);
  animation: blink-cursor 0.9s steps(2, start) infinite;
}
@keyframes blink-cursor {
  to {
    visibility: hidden;
  }
}
.ai-meta {
  margin-top: 8px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.empty-hint {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.val-rise {
  color: #ef4444;
  font-weight: 600;
}
.val-fall {
  color: #10b981;
  font-weight: 600;
}
</style>
