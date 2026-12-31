<template>
  <el-drawer
    v-model="drawerVisible"
    :with-header="false"
    :size="drawerSize"
    destroy-on-close
    class="stock-diagnosis-drawer"
    :class="{ 'is-resizing-drawer': isDiagResizing }"
  >
    <DrawerResizeHandle
      v-if="!isMobile"
      side="right"
      :active="isDiagResizing"
      :value="diagDrawerWidth"
      :min="diagMinWidth"
      :max="diagMaxWidth"
      label="拖拽调整个股详情侧栏宽度"
      @resize-start="startDiagResize"
      @reset="resetDiagWidth"
      @keydown="handleDiagResizeKeydown"
    />
    <div v-loading="loading" class="diag-container">
      <!-- ① 顶部行情头（吸顶） -->
      <div class="diag-header">
        <div class="diag-title-block">
          <div class="diag-name-row">
            <span class="diag-name">{{ detail.name || stockName || '--' }}</span>
            <span class="diag-code tabular">{{ detail.code || stockCode }}</span>
            <el-tag v-if="detail.boardTag" type="danger" size="small" effect="light">
              {{ detail.boardTag }}
            </el-tag>
          </div>
          <div class="diag-price-row">
            <span class="diag-price tabular" :class="changeClass">{{ detail.price ? detail.price.toFixed(2) : '--' }}</span>
            <span class="diag-change tabular" :class="changeClass">{{ formatPct(detail.changePct) }}</span>
            <span class="diag-meta tabular">成交额 {{ detail.turnover || '--' }} · 换手 {{ detail.turnoverRate || '--' }}</span>
          </div>
        </div>
        <div class="diag-actions">
          <div v-if="hasContextNav" class="diag-stepper" title="支持键盘 ↑ / ↓ 快速切换列表标的">
            <button
              type="button"
              class="step-btn"
              :disabled="currentContextIndex <= 0"
              title="上一只 (↑)"
              @click="stepContext(-1)"
            >
              ↑
            </button>
            <span class="step-pos tabular">{{ currentContextIndex + 1 }}/{{ contextList.length }}</span>
            <button
              type="button"
              class="step-btn"
              :disabled="currentContextIndex >= contextList.length - 1"
              title="下一只 (↓)"
              @click="stepContext(1)"
            >
              ↓
            </button>
          </div>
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

      <!-- 最近查看快速切换 -->
      <div v-if="otherRecentStocks.length" class="diag-recent-bar">
        <span class="recent-label">最近查看</span>
        <button
          v-for="item in otherRecentStocks"
          :key="`drawer-recent-${item.code}`"
          type="button"
          class="recent-chip"
          @click="emit('select-stock', item)"
        >
          <span>{{ item.name || item.code }}</span>
          <span class="recent-code tabular">{{ item.code }}</span>
        </button>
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

      <!-- ①-c 个股分时与 K 线走势图 -->
      <div class="diag-section">
        <div class="section-head">
          <span class="section-title">{{ klinePeriod === 'intraday' ? '个股分时走势' : '个股 K 线走势' }}</span>
          <div class="kline-controls">
            <span v-if="klinePeriod === 'intraday' && lastChartData?.tradeDate" class="kline-meta">
              {{ lastChartData.tradeDate }}<template v-if="lastChartData?.preClose"> · 昨收 {{ Number(lastChartData.preClose).toFixed(2) }}</template>
            </span>
            <el-radio-group v-model="klinePeriod" size="small" @change="fetchKline">
              <el-radio-button value="intraday">分时</el-radio-button>
              <el-radio-button value="day">日K</el-radio-button>
              <el-radio-button value="week">周K</el-radio-button>
              <el-radio-button value="month">月K</el-radio-button>
            </el-radio-group>
          </div>
        </div>
        <div v-loading="klineLoading" class="kline-chart-box">
          <div ref="klineChartRef" class="kline-canvas"></div>
          <div v-if="!klineLoading && !klineBarsCount" class="empty-hint kline-empty">
            暂无{{ klinePeriod === 'intraday' ? '分时' : ' K 线' }}数据
          </div>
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
          <button
            v-for="c in (detail.concepts || [])"
            :key="c"
            type="button"
            class="concept-tag-btn"
            :title="`点击跳转到题材搜索：${c}`"
            @click="navigateToConcept(c)"
          >
            <span>{{ c }}</span>
            <span class="concept-arrow">↗</span>
          </button>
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

      <!-- ③ 涨停历史 -->
      <div class="diag-section limit-hist-section" aria-label="涨停历史">
        <div class="section-head">
          <span class="section-title">③ 涨停历史</span>
          <span class="section-sub limit-hist-summary-badge" v-if="!limitUpHistoryLoading && !limitUpHistoryError && limitUpHistoryData.archivedDays > 0">
            已收录 {{ limitUpHistoryData.totalCount }} 次涨停
          </span>
        </div>

        <div class="limit-hist-coverage" v-if="limitUpCoverage.rangeText || limitUpCoverage.noteText">
          <div v-if="limitUpCoverage.rangeText" class="limit-hist-range">{{ limitUpCoverage.rangeText }}</div>
          <div class="limit-hist-note">{{ limitUpCoverage.noteText }}</div>
        </div>

        <div v-if="limitUpHistoryLoading" class="empty-hint limit-hist-state">
          正在加载本地涨停记录...
        </div>
        <div v-else-if="limitUpHistoryError" class="limit-hist-error">
          <span>{{ limitUpHistoryError }}</span>
          <el-button link type="primary" size="small" @click="retryLimitUpHistory">重试</el-button>
        </div>
        <template v-else-if="limitUpHistoryData.items.length">
          <div class="limit-hist-list">
            <div
              v-for="row in visibleLimitUpState.rows"
              :key="row.tradeDate"
              class="limit-hist-item"
              :class="{ 'is-expanded': limitUpExpandedDate === row.tradeDate }"
            >
              <button
                type="button"
                class="limit-hist-row"
                :aria-expanded="limitUpExpandedDate === row.tradeDate"
                @click="toggleLimitUpRow(row.tradeDate)"
              >
                <span class="limit-hist-chevron" aria-hidden="true">›</span>
                <span class="limit-hist-date">{{ row.tradeDate }}</span>
                <span
                  class="limit-hist-board"
                  :class="{ 'is-multi': isMultiBoardItem(row) }"
                >
                  {{ formatBoardLabel(row) }}
                </span>
                <span
                  class="limit-hist-reason"
                  :title="row.reason || '未收录涨停原因'"
                >
                  {{ row.reason || '未收录涨停原因' }}
                </span>
              </button>

              <div v-if="limitUpExpandedDate === row.tradeDate" class="limit-hist-detail">
                <div class="limit-hist-detail-grid">
                  <div class="limit-hist-kv">
                    <span class="kv-k">板型状态</span>
                    <span class="kv-v">{{ formatBoardLabel(row) }}</span>
                  </div>
                  <div class="limit-hist-kv">
                    <span class="kv-k">首封时间</span>
                    <span class="kv-v">{{ row.firstLimitTime || '—' }}</span>
                  </div>
                  <div class="limit-hist-kv">
                    <span class="kv-k">末封时间</span>
                    <span class="kv-v">{{ row.lastLimitTime || '—' }}</span>
                  </div>
                  <div class="limit-hist-kv">
                    <span class="kv-k">开板次数</span>
                    <span class="kv-v">{{ formatOpenTimes(row.openTimes) }}</span>
                  </div>
                  <div class="limit-hist-kv">
                    <span class="kv-k">封板资金</span>
                    <span class="kv-v">{{ formatSealAmount(row.sealAmount) }}</span>
                  </div>
                  <div class="limit-hist-kv">
                    <span class="kv-k">换手率</span>
                    <span class="kv-v">{{ formatTurnoverRate(row.turnoverRate) }}</span>
                  </div>
                  <div class="limit-hist-kv">
                    <span class="kv-k">收盘价</span>
                    <span class="kv-v">{{ formatLimitPrice(row.latestPrice) }}</span>
                  </div>
                  <div class="limit-hist-kv">
                    <span class="kv-k">涨跌幅</span>
                    <span class="kv-v val-rise">{{ formatLimitPct(row.changePct) }}</span>
                  </div>
                </div>
                <div v-if="row.reason" class="limit-hist-full-reason">
                  <span class="reason-k">
                    {{ row.reasonSource === 'industry' ? '所属行业' : '涨停归因' }}：
                  </span>
                  <span class="reason-v">{{ row.reason }}</span>
                </div>
              </div>
            </div>
          </div>

          <div v-if="visibleLimitUpState.hasMore" class="limit-hist-footer">
            <el-button link type="primary" size="small" @click="limitUpShowAll = !limitUpShowAll">
              {{ limitUpShowAll ? '收起部分记录' : `展开全部 ${limitUpHistoryData.items.length} 条` }}
            </el-button>
          </div>
        </template>
        <div v-else class="empty-hint">
          {{ limitUpHistoryData.archivedDays > 0 ? `近 ${limitUpHistoryData.archivedDays} 个已归档交易日内暂无涨停记录` : '暂无本地涨停归档记录' }}
        </div>
      </div>

      <!-- ④ 近 10 日龙虎榜游资明细 -->
      <div class="diag-section">
        <div class="section-head">
          <span class="section-title">④ 近 10 日龙虎榜明细</span>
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

      <!-- ⑤ AI 一键大白话解读 -->
      <div class="diag-section">
        <div class="section-head">
          <div>
            <div class="section-title">⑤ AI 一键大白话解读</div>
            <div class="section-sub">结合主线题材、龙虎榜资金与异动规则给出通俗解读</div>
          </div>
          <el-button
            type="primary"
            size="small"
            :loading="aiLoading"
            @click="handleAiDiagnosis"
          >
            {{ aiResult ? '↻ 重新解读' : '✨ 开始 AI 解读' }}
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
            点击右上角「开始 AI 解读」，即可获得通俗易懂的个股核心看点与风险提示。
          </div>
        </div>
      </div>
    </div>
  </el-drawer>
</template>

<script setup>
import { ref, computed, watch, nextTick, onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { renderAiMarkdown } from '@/utils/aiMarkdown'
import * as echarts from 'echarts'
import { getEastMoneyUrl, normalizeStockCode } from '@/utils/stockUtils'
import {
  formatBoardLabel,
  isMultiBoardItem,
  formatSealAmount,
  formatOpenTimes,
  formatLimitPrice,
  formatLimitPct,
  formatTurnoverRate,
  formatCoverageInfo,
  buildVisibleLimitUpRows,
  toggleExpandedRowKey,
} from '@/utils/limitUpHistoryUtils'
import { isRequestCanceled } from '@/utils/request'
import {
  getChartTheme,
  getTrendColors,
  onChartThemeChange,
  hasChartContainerSize,
  observeChartContainer,
} from '@/utils/chartTheme'
import { buildIntradayChartOption } from '@/utils/intradayChartOption'
import { useTheme } from '@/composables/useTheme'
import { useMobile } from '@/composables/useMobile'
import { useRecentStocks } from '@/composables/useRecentStocks'
import { useWatchlistStore } from '@/stores/watchlist'
import DrawerResizeHandle from '@/components/DrawerResizeHandle.vue'
import { useResizableDrawer } from '@/composables/useResizableDrawer'
import {
  getStockDiagnosis,
  getStockKlineFacts,
  getStockFundFlow,
  getStockLimitUpHistory,
  streamStockAiDiagnosis,
  addWatchlist,
  removeWatchlist,
} from '@/api/watchlist'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  stockCode: { type: String, default: '' },
  stockName: { type: String, default: '' },
  contextList: { type: Array, default: () => [] },
})

const emit = defineEmits(['update:modelValue', 'watchlist-changed', 'select-stock'])
const router = useRouter()
const { currentTheme } = useTheme()
const { isMobile } = useMobile()
const { recentStocks, recordStock } = useRecentStocks()
const watchlistStore = useWatchlistStore()

const {
  drawerWidth: diagDrawerWidth,
  drawerSize: diagDrawerSize,
  isResizing: isDiagResizing,
  minWidth: diagMinWidth,
  maxWidth: diagMaxWidth,
  startResize: startDiagResize,
  resetWidth: resetDiagWidth,
  handleResizeKeydown: handleDiagResizeKeydown,
} = useResizableDrawer({
  storageKey: 'kepple_drawer_width_stock_diagnosis',
  defaultWidth: 760,
  minWidth: 520,
  maxWidth: 1240,
  side: 'right',
})

const drawerSize = computed(() => (isMobile.value ? '100%' : diagDrawerSize.value))

watch(diagDrawerWidth, () => {
  if (drawerVisible.value && klineChart) {
    nextTick(() => klineChart?.resize())
  }
})

const drawerVisible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val),
})

const currentCleanCode = computed(() => normalizeStockCode(detail.value?.code || props.stockCode))

const currentContextIndex = computed(() => {
  if (!Array.isArray(props.contextList) || !props.contextList.length) return -1
  return props.contextList.findIndex((item) => normalizeStockCode(item?.code) === currentCleanCode.value)
})

const hasContextNav = computed(() => props.contextList.length > 1 && currentContextIndex.value >= 0)

const otherRecentStocks = computed(() => {
  const cur = currentCleanCode.value
  return recentStocks.value.filter((item) => item.code !== cur).slice(0, 5)
})

function stepContext(delta) {
  if (!hasContextNav.value) return
  const nextIdx = currentContextIndex.value + delta
  if (nextIdx < 0 || nextIdx >= props.contextList.length) return
  const target = props.contextList[nextIdx]
  if (target?.code) emit('select-stock', target)
}

function navigateToConcept(concept) {
  const kw = String(concept || '').trim()
  if (!kw) return
  drawerVisible.value = false
  // 勿在此处前置 addTab：会触发 useTabs 的 watch(activeTab) 并发 push 无 query 路径，覆盖 keyword 参数
  router.push({ path: '/theme-search', query: { keyword: kw } })
}

const loading = ref(false)
const fundFlowLoading = ref(false)
const fundFlowData = ref({ mainNet: 0, mainNetPct: 0, source: '' })
const limitUpHistoryLoading = ref(false)
const limitUpHistoryError = ref('')
const limitUpHistoryData = ref({
  rangeStart: null,
  rangeEnd: null,
  archivedDays: 0,
  totalCount: 0,
  items: [],
})
const limitUpExpandedDate = ref('')
const limitUpShowAll = ref(false)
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
const limitUpCoverage = computed(() => formatCoverageInfo(limitUpHistoryData.value))
const visibleLimitUpState = computed(() =>
  buildVisibleLimitUpRows(limitUpHistoryData.value?.items, limitUpShowAll.value, 6),
)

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
  // 修正模型偶发输出的带空格粗体标记（如 ** 【核心看点】 ** -> **【核心看点】**）
  return raw.replace(/\*\*\s*([^*\n]+?)\s*\*\*/g, (_, inner) => `**${inner.trim()}**`)
}

const renderedAiHtml = computed(() => {
  const text = aiResult.value?.summary || ''
  if (!text) return ''
  return renderAiMarkdown(normalizeAiMarkdown(text), { breaks: true })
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

let lastKlineBars = []
let lastKlineIndicators = {}
const lastChartData = ref(null)
let removeThemeListener = null

async function fetchDetail(code, signal) {
  loading.value = true
  try {
    const res = await getStockDiagnosis(code, signal)
    if (!signal.aborted && res?.success && res.data) {
      const responseCode = res.data.code
      if (!responseCode || normalizeStockCode(responseCode) === normalizeStockCode(code)) {
        detail.value = res.data
        watchlistStore.mark(responseCode || code, Boolean(res.data.inWatchlist))
        if (res.data.name) {
          recordStock(responseCode || code, res.data.name)
        }
      }
    }
  } catch (e) {
    if (!signal.aborted && !isRequestCanceled(e)) ElMessage.warning('加载个股详情失败')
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
      ElMessage.warning(e?.message || 'AI 解读服务暂时繁忙，请稍后再试')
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

function toggleLimitUpRow(tradeDate) {
  limitUpExpandedDate.value = toggleExpandedRowKey(limitUpExpandedDate.value, tradeDate)
}

async function fetchLimitUpHistory(code, signal) {
  limitUpHistoryLoading.value = true
  limitUpHistoryError.value = ''
  try {
    const res = await getStockLimitUpHistory(code, { days: 120 }, signal)
    if (signal.aborted) return
    if (res?.success && res.data) {
      const responseCode = res.data.code
      if (!responseCode || normalizeStockCode(responseCode) === normalizeStockCode(code)) {
        limitUpHistoryData.value = {
          rangeStart: res.data.rangeStart || null,
          rangeEnd: res.data.rangeEnd || null,
          archivedDays: Number(res.data.archivedDays || 0),
          totalCount: Number(res.data.totalCount ?? res.data.items?.length ?? 0),
          items: Array.isArray(res.data.items) ? res.data.items : [],
        }
      }
      return
    }
    limitUpHistoryError.value = res?.message || '加载本地涨停历史失败'
  } catch (e) {
    if (!signal.aborted && !isRequestCanceled(e)) {
      limitUpHistoryError.value = '加载本地涨停历史失败'
    }
  } finally {
    if (!signal.aborted) limitUpHistoryLoading.value = false
  }
}

function retryLimitUpHistory() {
  const code = detail.value?.code || props.stockCode
  const signal = stockRequest?.signal
  if (!code || !signal || signal.aborted) return
  fetchLimitUpHistory(code, signal)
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
    const payload = res?.success ? (res.data || null) : null
    const bars = payload?.bars || []
    const indicators = payload?.indicators || {}
    lastChartData.value = payload
    klineBarsCount.value = bars.length
    await nextTick()
    if (isCurrent()) renderKlineChart(bars, indicators, payload)
  } catch {
    if (isCurrent()) {
      lastChartData.value = null
      klineBarsCount.value = 0
      klineChart?.clear()
    }
  } finally {
    if (isCurrent()) klineLoading.value = false
  }
}

function renderKlineChart(bars, indicators, payload = lastChartData.value) {
  lastKlineBars = bars || []
  lastKlineIndicators = indicators || {}
  if (!hasChartContainerSize(klineChartRef.value)) return
  if (klineChart && klineChart.getDom() !== klineChartRef.value) {
    klineChart.dispose()
    klineChart = null
  }
  if (!klineChart) {
    klineChart = echarts.init(klineChartRef.value)
  }
  if (!bars.length) {
    klineChart.clear()
    return
  }
  const t = getChartTheme()
  const trend = getTrendColors()
  if (payload?.period === 'intraday' || klinePeriod.value === 'intraday') {
    const intradayOpt = buildIntradayChartOption(payload, {
      tech: currentTheme.value === 'tech',
      axisLineColor: t.axisLineColor,
      splitLineColor: t.splitLineColor,
      labelColor: t.textColor,
      riseColor: trend.rise,
      fallColor: trend.fall,
      tooltipBg: t.backgroundColor,
      tooltipBorder: t.axisLineColor,
      tooltipText: t.textColor,
    })
    if (intradayOpt) {
      klineChart.setOption(intradayOpt, true)
      klineChart.resize()
    } else {
      klineChart.clear()
    }
    return
  }
  const dates = bars.map(b => b.date)
  const ohlc = bars.map(b => [b.open, b.close, b.low, b.high])
  const vols = bars.map(b => ({
    value: b.volume,
    itemStyle: { color: b.close >= b.open ? trend.rise : trend.fall },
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
      backgroundColor: t.backgroundColor,
      borderColor: t.axisLineColor,
      textStyle: { color: t.textColor, fontSize: 12 },
    },
    legend: {
      top: 0,
      left: 8,
      itemWidth: 12,
      itemHeight: 8,
      textStyle: { fontSize: 12, color: t.textColor },
      data: ['K线', 'MA5', 'MA10', 'MA20'],
    },
    axisPointer: { link: [{ xAxisIndex: 'all' }] },
    grid: [
      { left: 54, right: 16, top: 28, height: '55%' },
      { left: 54, right: 16, top: '74%', bottom: 26 },
    ],
    xAxis: [
      { type: 'category', data: dates, boundaryGap: true, axisLine: { lineStyle: { color: t.axisLineColor } }, axisLabel: { show: false } },
      { type: 'category', gridIndex: 1, data: dates, boundaryGap: true, axisLine: { lineStyle: { color: t.axisLineColor } }, axisLabel: { fontSize: 12, color: t.textColor } },
    ],
    yAxis: [
      { scale: true, splitArea: { show: false }, splitLine: { lineStyle: { color: t.splitLineColor, type: 'dashed' } }, axisLabel: { fontSize: 12, color: t.textColor } },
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
          color: trend.rise,
          color0: trend.fall,
          borderColor: trend.rise,
          borderColor0: trend.fall,
        },
      },
      { name: 'MA5', type: 'line', data: ma5, smooth: true, showSymbol: false, lineStyle: { width: 1.2, color: '#f59e0b' } },
      { name: 'MA10', type: 'line', data: ma10, smooth: true, showSymbol: false, lineStyle: { width: 1.2, color: t.colors[0] } },
      { name: 'MA20', type: 'line', data: ma20, smooth: true, showSymbol: false, lineStyle: { width: 1.2, color: t.colors[4] } },
      { name: '成交量', type: 'bar', xAxisIndex: 1, yAxisIndex: 1, data: vols },
    ],
  }, true)
  klineChart.resize()
}

function handleDrawerKeydown(e) {
  if (!drawerVisible.value || !hasContextNav.value) return
  const tag = e.target?.tagName?.toLowerCase()
  if (tag === 'input' || tag === 'textarea' || e.target?.isContentEditable) return
  if (e.key === 'ArrowUp') {
    e.preventDefault()
    stepContext(-1)
  } else if (e.key === 'ArrowDown') {
    e.preventDefault()
    stepContext(1)
  }
}

watch(
  klineChartRef,
  (el, _, onCleanup) => {
    if (!el) {
      if (klineChart) {
        klineChart.dispose()
        klineChart = null
      }
      return
    }
    const stopObserver = observeChartContainer(klineChartRef, {
      onEnsure: () => {
        if (klineChart || !lastKlineBars.length) return false
        renderKlineChart(lastKlineBars, lastKlineIndicators, lastChartData.value)
        return Boolean(klineChart)
      },
      onResize: () => {
        klineChart?.resize()
      },
    })
    onCleanup(stopObserver)
  },
  { flush: 'post' },
)

onMounted(() => {
  window.addEventListener('keydown', handleDrawerKeydown)
  removeThemeListener = onChartThemeChange(() => {
    if (drawerVisible.value && lastKlineBars.length) {
      renderKlineChart(lastKlineBars, lastKlineIndicators, lastChartData.value)
    }
  })
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleDrawerKeydown)
  removeThemeListener?.()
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
    watchlistStore.mark(code, true)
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
    watchlistStore.mark(code, false)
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
    limitUpHistoryData.value = {
      rangeStart: null,
      rangeEnd: null,
      archivedDays: 0,
      totalCount: 0,
      items: [],
    }
    limitUpHistoryError.value = ''
    limitUpExpandedDate.value = ''
    limitUpShowAll.value = false
    aiResult.value = null
    lastChartData.value = null
    klineBarsCount.value = 0
    klinePeriod.value = 'day'

    const controller = new AbortController()
    stockRequest = controller
    onCleanup(() => controller.abort())
    fetchDetail(code, controller.signal)
    fetchKline()
    fetchFundFlow(code, controller.signal)
    fetchLimitUpHistory(code, controller.signal)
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
  position: sticky;
  top: -20px;
  z-index: 6;
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  flex-wrap: wrap;
  gap: 12px;
  margin: -20px -20px 0;
  padding: 16px 20px 12px;
  background: var(--surface-bg-color, var(--el-bg-color));
  border-bottom: 1px solid var(--border-color-light, var(--el-border-color-lighter));
}
.diag-stepper {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 4px;
  border-radius: 6px;
  background: var(--surface-muted-bg, var(--el-fill-color-light));
  border: 1px solid var(--border-color-light, var(--el-border-color-lighter));
}
.step-btn {
  width: 22px;
  height: 22px;
  border: none;
  border-radius: 4px;
  background: transparent;
  color: var(--text-color-primary);
  font-size: 12px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}
.step-btn:hover:not(:disabled) {
  background: var(--surface-hover-bg);
  color: var(--el-color-primary);
}
.step-btn:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}
.step-pos {
  font-size: 12px;
  color: var(--text-color-secondary);
  padding: 0 3px;
}
.diag-recent-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  padding: 6px 10px;
  border-radius: 8px;
  background: var(--surface-muted-bg, var(--el-fill-color-lighter));
  border: 1px solid var(--border-color-lighter, var(--el-border-color-lighter));
}
.recent-label {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-color-secondary);
  margin-right: 2px;
}
.recent-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border-radius: 999px;
  border: 1px solid var(--border-color-light);
  background: var(--surface-bg-color);
  color: var(--text-color-regular);
  font-size: 12px;
  cursor: pointer;
  transition: border-color 0.15s, color 0.15s;
}
.recent-chip:hover {
  border-color: var(--el-color-primary);
  color: var(--el-color-primary);
}
.recent-code {
  color: var(--text-color-secondary);
  font-size: 12px;
}
.concept-tag-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 9px;
  border-radius: 999px;
  border: 1px solid var(--border-color-light, var(--el-border-color));
  background: var(--surface-muted-bg, var(--el-fill-color-light));
  color: var(--text-color-regular);
  font-size: 12px;
  cursor: pointer;
  transition: border-color 0.15s, color 0.15s, background-color 0.15s;
}
.concept-tag-btn:hover {
  border-color: var(--el-color-primary);
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
}
.concept-arrow {
  font-size: 12px;
  opacity: 0.7;
}
.tabular {
  font-variant-numeric: tabular-nums;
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
  font-size: 12px;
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
.kline-controls {
  display: flex;
  align-items: center;
  gap: 10px;
}
.kline-meta {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  font-variant-numeric: tabular-nums;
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
  font-size: 12px;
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
  font-size: 12px;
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
  font-size: 12px;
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
  font-size: 12px;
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
  font-size: 12px;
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
  color: var(--color-rise, #e11d48);
  font-weight: 600;
}
.val-fall {
  color: var(--color-fall, #059669);
  font-weight: 600;
}
.limit-hist-summary-badge {
  font-weight: 600;
  color: var(--el-text-color-primary);
  font-variant-numeric: tabular-nums;
}
.limit-hist-coverage {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--el-text-color-secondary);
}
.limit-hist-range {
  font-variant-numeric: tabular-nums;
  font-weight: 500;
  color: var(--el-text-color-regular);
}
.limit-hist-note {
  color: var(--el-text-color-secondary);
}
.limit-hist-error {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 12px;
  color: #ef4444;
  padding: 6px 10px;
  border-radius: 6px;
  background: rgba(239, 68, 68, 0.08);
}
.limit-hist-list {
  display: flex;
  flex-direction: column;
  border-top: 1px solid var(--el-border-color-lighter);
}
.limit-hist-item {
  border-bottom: 1px solid var(--el-border-color-lighter);
}
.limit-hist-row {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 6px;
  background: transparent;
  border: none;
  cursor: pointer;
  text-align: left;
  color: var(--el-text-color-primary);
  font-family: inherit;
  font-size: 13px;
  transition: background-color 0.15s ease;
}
.limit-hist-row:hover {
  background: var(--el-fill-color-light);
}
.limit-hist-chevron {
  flex-shrink: 0;
  width: 14px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  color: var(--el-text-color-secondary);
  transition: transform 0.16s ease;
}
.limit-hist-item.is-expanded .limit-hist-chevron {
  transform: rotate(90deg);
  color: var(--el-color-primary);
}
.limit-hist-date {
  flex-shrink: 0;
  font-variant-numeric: tabular-nums;
  font-weight: 500;
  color: var(--el-text-color-primary);
}
.limit-hist-board {
  flex-shrink: 0;
  min-width: 44px;
  font-size: 12px;
  font-weight: 600;
  color: #d97706;
  font-variant-numeric: tabular-nums;
}
.limit-hist-board.is-multi {
  color: #ea580c;
  font-weight: 700;
}
.limit-hist-reason {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 13px;
  color: var(--el-text-color-regular);
}
.limit-hist-detail {
  padding: 10px 12px 12px 30px;
  background: var(--el-fill-color-light);
  border-top: 1px dashed var(--el-border-color-lighter);
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.limit-hist-detail-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px 12px;
}
@media (max-width: 640px) {
  .limit-hist-detail-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
.limit-hist-kv {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 12px;
}
.kv-k {
  color: var(--el-text-color-secondary);
}
.kv-v {
  color: var(--el-text-color-primary);
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}
.limit-hist-full-reason {
  font-size: 12px;
  line-height: 1.5;
  color: var(--el-text-color-regular);
  padding-top: 6px;
  border-top: 1px solid var(--el-border-color-lighter);
}
.reason-k {
  color: var(--el-text-color-secondary);
  font-weight: 600;
}
.limit-hist-footer {
  display: flex;
  justify-content: center;
  padding-top: 2px;
}
</style>
