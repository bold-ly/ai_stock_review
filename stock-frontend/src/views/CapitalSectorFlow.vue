<template>
  <div class="sector-flow-page" v-loading="loading.bootstrap || loading.page" element-loading-text="拼命拉取板块数据中..." element-loading-background="var(--page-bg-color)">
    <header class="page-header">
      <div class="page-header-inner">
        <div class="header-left">
          <h1 class="page-title">板块资金流向</h1>
          <span class="page-subtitle">板块净额 · 资金翻转 · 排行分析</span>
        </div>
        <div v-if="!isPreview" class="header-right">
          <span class="ctrl-label">基准日</span>
          <el-date-picker
            v-model="query.baseDate"
            type="date"
            value-format="YYYY-MM-DD"
            format="YYYY-MM-DD"
            :clearable="false"
            :editable="false"
            :disabled="loading.bootstrap"
            :disabled-date="disableUnavailableDate"
            size="small"
            class="flow-date-picker"
            placeholder="选择日期"
          />
          <button
            class="header-refresh"
            :class="{ loading: isPageRefreshing }"
            :disabled="isPageRefreshing"
            aria-label="刷新页面"
            @click="handleManualRefresh"
          >
            <el-icon><Refresh /></el-icon>
          </button>
        </div>
        <div v-else class="header-right">
          <el-tag type="info" effect="plain" size="small">示例资金预览 · 多周期资金流向与翻转</el-tag>
        </div>
      </div>
    </header>

    <div class="overview-panel">
      <div class="summary-grid">
        <div class="summary-cell">
          <div class="card-decor bg-blue"></div>
          <div class="summary-content">
            <div class="summary-label">净流入 / 净流出</div>
            <div class="summary-value">{{ summary.inCount }} / {{ summary.outCount }}</div>
            <div class="summary-note">持平 {{ summary.flatCount }} 家</div>
          </div>
        </div>
        <div class="summary-cell">
          <div class="card-decor bg-cyan"></div>
          <div class="summary-content">
            <div class="summary-label">板块净额合计（万）</div>
            <div class="summary-value" :class="valueClass(summary.netTotal)" :title="fmtNumber(summary.netTotal)">{{ fmtNumber(summary.netTotal) }}</div>
            <div class="summary-note" :class="valueClass(summary.netDelta)" :title="'较上一交易日 ' + fmtSigned(summary.netDelta) + ' 万'">
              较上一交易日 {{ fmtSigned(summary.netDelta) }} 万
            </div>
          </div>
        </div>
        <div class="summary-cell">
          <div class="card-decor bg-amber"></div>
          <div class="summary-content">
            <div class="summary-label">TOP3 资金集中度</div>
            <div class="summary-value">{{ summary.concentration }}%</div>
            <div class="summary-note">头部板块吸金效应</div>
          </div>
        </div>
        <div class="summary-cell">
          <div class="card-decor bg-rose"></div>
          <div class="summary-content">
            <div class="summary-label">偏强主线(粗筛)</div>
            <div class="summary-value">{{ summary.strongLines }}条</div>
            <div class="summary-note">涨幅、净额、窗口合力</div>
          </div>
        </div>
      </div>
    </div>

    <SectorIntradayFlow ref="intradayFlowRef" :baseDate="query.baseDate" />

    <section class="analysis-panel">
      <div class="analysis-toolbar">
        <div class="toolbar-pill draw-pill">
          <span class="ctrl-label">周期</span>
          <strong class="pull-count">{{ query.pullCount }}</strong>
          <span class="ctrl-subtext">交易日</span>
        </div>
        <el-segmented v-model="query.window" :options="windowOptions" class="window-switch" />
        <div class="metric-switch">
          <button :class="{ active: query.metric === 'window' }" @click="query.metric = 'window'">{{ query.window }}净额</button>
          <button :class="{ active: query.metric === 'daily' }" @click="query.metric = 'daily'">基准单日净额</button>
          <span class="badge" title="已缓存交易日数">{{ loadedDateCount }}</span>
        </div>
        <el-button class="soft-btn" round @click="goLatest">回到最新</el-button>
      </div>

      <div class="main-grid">
      <article class="grid-cell rank-panel">
        <div class="rank-head">
          <div class="rank-title red"><span></span>净流入 TOP（万）</div>
          <span class="rank-base">（{{ rankCycleLabel }}）</span>
          <div class="rank-title green"><span></span>净流出TOP（万）</div>
        </div>

        <div class="dual-rank">
          <div class="rank-list">
            <div v-for="item in mockData.inflowTop" :key="item.name" class="rank-row">
              <span class="rank-name">{{ item.name }}</span>
              <div class="bar-track left">
                <div class="bar red-bar" :style="{ width: barWidth(item.value) }"></div>
              </div>
              <span class="rank-num" :title="fmtNumber(item.value, 0)">{{ fmtNumber(item.value, 0) }}</span>
            </div>
          </div>

          <div class="rank-list">
            <div v-for="item in mockData.outflowTop" :key="item.name" class="rank-row out">
              <span class="rank-num" :title="fmtNumber(item.value, 0)">{{ fmtNumber(item.value, 0) }}</span>
              <div class="bar-track right">
                <div class="bar green-bar" :style="{ width: barWidth(item.value) }"></div>
              </div>
              <span class="rank-name">{{ item.name }}</span>
            </div>
          </div>
        </div>
      </article>

      <article class="grid-cell flip-panel">
        <div class="panel-header">
          <div>
            <strong>资金翻转</strong>
            <span> · {{ flipCycleLabel }}</span>
          </div>
          <span class="date-range">{{ mockData.flipRange }}</span>
        </div>

        <div class="flip-section">
          <div class="flip-title red"><span></span>空转多</div>
          <div v-if="mockData.turnPositive.length" class="tag-grid">
            <div v-for="item in mockData.turnPositive" :key="item.name" class="flow-tag">
              <span class="flow-tag-name">{{ item.name }}</span>
              <b class="rise" :title="fmtSigned(item.value, 0)">{{ fmtSigned(item.value, 0) }}</b>
            </div>
          </div>
          <div v-else class="empty-mini">暂无翻正板块</div>
        </div>

        <div class="flip-section">
          <div class="flip-title green"><span></span>多转空</div>
          <div v-if="mockData.turnNegative.length" class="tag-grid">
            <div v-for="item in mockData.turnNegative" :key="item.name" class="flow-tag">
              <span class="flow-tag-name">{{ item.name }}</span>
              <b class="fall" :title="fmtSigned(item.value, 0)">{{ fmtSigned(item.value, 0) }}</b>
            </div>
          </div>
          <div v-else class="empty-mini">暂无翻负板块</div>
        </div>
      </article>
      </div>

      <div class="bottom-grid">
      <article class="grid-cell acceleration-panel">
        <h3>资金环比加速变动（{{ accelerationCycleLabel }}）</h3>
        <div class="acceleration-columns">
          <div>
            <div class="mini-heading red"><span></span>净流入（万）</div>
            <div v-if="mockData.acceleratingIn.length">
              <div v-for="item in mockData.acceleratingIn" :key="item.name" class="mini-row">
                <span>{{ item.name }}</span>
                <b class="rise" :title="fmtSigned(item.value, 0)">{{ fmtSigned(item.value, 0) }}</b>
              </div>
            </div>
            <div v-else class="empty-mini">暂无数据</div>
          </div>
          <div>
            <div class="mini-heading green"><span></span>净流出（万）</div>
            <div v-if="mockData.acceleratingOut.length">
              <div v-for="item in mockData.acceleratingOut" :key="item.name" class="mini-row">
                <span>{{ item.name }}</span>
                <b class="fall" :title="fmtSigned(item.value, 0)">{{ fmtSigned(item.value, 0) }}</b>
              </div>
            </div>
            <div v-else class="empty-mini">暂无数据</div>
          </div>
        </div>
      </article>

      <article class="grid-cell line-panel">
        <div class="panel-header compact">
          <h3>核心板块净额（{{ chartWindowLabel }}）</h3>
          <div class="legend-list">
            <span v-for="item in lineLegend" :key="item.name">
              <i :style="{ background: item.color }"></i>{{ item.name }}
            </span>
          </div>
        </div>
        <div ref="lineChartRef" class="line-chart"></div>
      </article>

      <article class="grid-cell window-panel">
        <h3>窗口累计净额 TOP（{{ query.window }}求和）</h3>
        <div v-if="mockData.windowTop.length" class="window-card-grid">
          <div
            v-for="(item, index) in mockData.windowTop"
            :key="item.name"
            class="window-card"
            :title="`${item.name} · 近${query.window}累计净额：${formatAmountWanDetailed(item.value)}${item.leader ? ` | 领涨股：${item.leader} (${fmtSigned(item.leaderPct, 2)}%)` : ''}`"
          >
            <span class="window-rank">{{ index + 1 }}</span>
            <div class="window-content">
              <div class="window-header-row">
                <span class="window-name" :title="item.name">{{ item.name }}</span>
                <strong :class="valueClass(item.value)" class="window-amount">
                  {{ formatAmountWanAuto(item.value) }}
                </strong>
              </div>
              <div class="window-leader-row">
                <span class="leader-prefix">领涨：</span>
                <template v-if="item.leader">
                  <span class="leader-stock-name" :title="item.leader">{{ item.leader }}</span>
                  <span v-if="item.leaderPct != null" :class="valueClass(item.leaderPct)" class="leader-stock-pct">
                    {{ fmtSigned(item.leaderPct, 2) }}%
                  </span>
                </template>
                <span v-else class="leader-empty">--</span>
              </div>
            </div>
          </div>
        </div>
        <div v-else class="empty-mini">暂无窗口累计数据</div>
      </article>
      </div>
    </section>

    <section class="detail-panel">
      <div class="detail-tabs">
        <button
          v-for="tab in detailTabs"
          :key="tab.value"
          :class="{ active: activeDetailTab === tab.value }"
          @click="activeDetailTab = tab.value"
        >
          {{ tab.label }}
        </button>
      </div>

      <div v-if="activeDetailTab === 'limitUp'" class="limit-flow-view">
        <div class="limit-flow-toolbar">
          <div class="limit-mode-switch">
            <button :class="{ active: limitFlowMetric === 'daily' }" @click="limitFlowMetric = 'daily'">基准日</button>
            <button :class="{ active: limitFlowMetric === 'window' }" @click="limitFlowMetric = 'window'">窗口累计</button>
          </div>

          <el-date-picker
            v-model="limitQuery.baseDate"
            type="date"
            value-format="YYYY-MM-DD"
            format="YYYY-MM-DD"
            :clearable="false"
            :editable="false"
            :disabled="loading.bootstrap"
            :disabled-date="disableLimitDate"
            size="small"
            class="flow-date-picker"
            placeholder="选择日期"
          />

          <button class="limit-soft-btn" @click="syncLimitToBase">跟随基准日</button>
          <el-segmented v-model="limitQuery.window" :options="windowOptions" class="limit-window-switch" />
          <div class="limit-toolbar-spacer"></div>
          <el-button class="limit-refresh-btn" round :icon="Refresh" :loading="loading.limitFlow" @click="refreshLimitFlow">刷新</el-button>

        </div>

        <div v-if="pagedLimitFlowCards.length" class="limit-sector-grid">
          <article v-for="card in pagedLimitFlowCards" :key="card.id" class="limit-sector-card">
            <div class="limit-card-head">
              <h3>{{ card.name }}</h3>
              <span>{{ card.limitCount }}只涨停</span>
            </div>

            <div class="limit-net" :class="valueClass(card.metricNet)" :title="formatWan(card.metricNet)">
              {{ formatWan(card.metricNet) }}
            </div>

            <div class="limit-bar">
              <span class="limit-bar-in" :style="{ width: card.inBarWidth }"></span>
              <span class="limit-bar-out" :style="{ width: card.outBarWidth }"></span>
            </div>

            <div class="limit-flow-row">
              <span :class="valueClass(card.netIn)">净流入{{ formatWan(card.netIn) }}</span>
              <span :class="valueClass(card.netOut)">净流出{{ formatWan(card.netOut) }}</span>
            </div>

            <div class="limit-stock-section">
              <div class="limit-stock-title hot">Top个股封单</div>
              <div v-if="card.topSealStocks.length" class="limit-stock-tags">
                <a href="javascript:void(0)" @click.prevent.stop="openStockDiagnosis?.(stock.code, stock.name)" v-for="stock in card.topSealStocks" :key="`${card.id}-seal-${stock.code}`" class="limit-stock-tag rise-bg stock-link" style="text-decoration: none; cursor: pointer;">
                  {{ stock.name }} {{ formatRawMoneyWan(stock.sealAmount) }}
                </a>
              </div>
              <div v-else class="limit-empty">暂无封单资金</div>
            </div>

            <div class="limit-stock-section">
              <div class="limit-stock-title cool">Top个股成交额</div>
              <div v-if="card.topAmountStocks.length" class="limit-stock-tags">
                <a href="javascript:void(0)" @click.prevent.stop="openStockDiagnosis?.(stock.code, stock.name)" v-for="stock in card.topAmountStocks" :key="`${card.id}-amount-${stock.code}`" class="limit-stock-tag fall-bg stock-link" style="text-decoration: none; cursor: pointer;">
                  {{ stock.name }} {{ formatRawMoneyWan(stock.amount) }}
                </a>
              </div>
              <div v-else class="limit-empty">暂无成交额数据</div>
            </div>
          </article>
        </div>
        <div v-else class="limit-card-empty">当前日期暂无涨停板块资金流向数据</div>

        <div class="limit-pagination">
          <span>共{{ limitFlowCards.length }}条</span>
          <el-pagination
            v-model:current-page="limitFlowPage"
            v-model:page-size="limitFlowPageSize"
            :page-sizes="[8, 12, 16]"
            :total="limitFlowCards.length"
            layout="sizes, prev, pager, next, jumper"
            background
          />
        </div>
      </div>

      <template v-else>
      <div class="detail-toolbar">
        <div class="detail-filter">
          <button
            v-for="filter in detailFilters"
            :key="filter.value"
            :class="{ active: activeDetailFilter === filter.value }"
            @click="activeDetailFilter = filter.value"
          >
            {{ filter.label }}
          </button>
        </div>
        <div class="detail-date">基准日 {{ query.baseDate || '--' }}</div>
        <div class="threshold-note">缺口字段：个股主力净额待接入</div>

      </div>

      <div class="detail-table-wrap">
        <table class="detail-table">
          <thead>
            <tr>
              <th class="col-rank">排名</th>
              <th>板块名称</th>
              <th>领涨股票</th>
              <th>净额（万）</th>
              <th>日环比（万）</th>
              <th>领涨股%</th>
              <th>{{ query.window }}累计（万）</th>
              <th>连红/绿</th>
              <th>流入/流出（万）</th>
            </tr>
          </thead>
          <tbody>
            <template v-for="(row, index) in pagedSectorRows" :key="`${row.name}-${detailPage}-${index}`">
              <tr class="detail-main-row" :class="{ expanded: expandedSectorName === row.name }" @click="toggleSectorDetail(row)">
                <td class="col-rank">
                  <div class="rank-cell">
                    <span class="rank-num">{{ detailRankStart + index + 1 }}</span>
                    <span class="rank-delta" :class="rankDeltaClass(row.rankDelta)">
                      {{ formatRankDelta(row.rankDelta) }}
                    </span>
                  </div>
                </td>
                <td class="sector-cell">
                  <strong>{{ row.name }}</strong>
                  <small>{{ row.code || '--' }}</small>
                  <em v-if="row.isLimitUp">{{ row.stocks.length }}只涨停</em>
                </td>
                <td>{{ row.leader || '--' }}</td>
                <td :class="valueClass(row.net)">{{ fmtSigned(row.net) }}</td>
                <td :class="valueClass(row.dayDelta)">{{ fmtSigned(row.dayDelta) }}</td>
                <td :class="valueClass(row.leaderPct)">{{ fmtSigned(row.leaderPct, 2) }}</td>
                <td :class="valueClass(row.fiveDaySum)">{{ fmtSigned(row.fiveDaySum) }}</td>
                <td>
                  <span class="streak-pill" :class="row.streakType">{{ row.streak }}</span>
                </td>
                <td>
                  <span class="rise">{{ fmtSigned(row.mainInflow) }}</span>
                  <span class="slash"> / </span>
                  <span class="fall">{{ fmtSigned(row.mainOutflow) }}</span>
                </td>
              </tr>
              <tr v-if="expandedSectorName === row.name" class="stock-detail-row">
                <td colspan="10">
                  <div v-if="row.stocks.length" class="stock-detail-box">
                    <table class="stock-detail-table">
                      <thead>
                        <tr>
                          <th>股票</th>
                          <th>最新价</th>
                          <th>涨跌幅</th>
                          <th>连板</th>
                          <th>首封时间</th>
                          <th>封单资金</th>
                          <th>成交额</th>
                          <th>换手率</th>
                          <th>行业/标签</th>
                          <th>涨停原因</th>
                        </tr>
                      </thead>
                      <tbody>
                        <tr v-for="stock in row.stocks" :key="`${row.name}-${stock.code}`">
                          <td class="stock-name">
                            <a href="javascript:void(0)" class="stock-link" @click.prevent.stop="openStockDiagnosis?.(stock.code, stock.name)" style="text-decoration: none; color: inherit; display: flex; flex-direction: column; gap: 3px; cursor: pointer;">
                              <strong>{{ stock.name }}</strong>
                              <span>{{ stock.code }}</span>
                            </a>
                          </td>
                          <td>{{ formatPrice(stock.latestPrice) }}</td>
                          <td :class="valueClass(stock.changePct)">{{ fmtSigned(stock.changePct, 2) }}%</td>
                          <td>{{ formatBoardCount(stock.boardCount) }}</td>
                          <td><span class="time-badge">{{ formatStandardTime(stock.firstTime || stock.sealTime) }}</span></td>
                          <td class="rise">{{ formatRawMoney(stock.sealAmount) }}</td>
                          <td>{{ formatStockTurnover(stock.turnover, stock.amount) }}</td>
                          <td>{{ formatPercentValue(stock.turnoverRate) }}</td>
                          <td>{{ stock.industry || stock.label || stock.theme || '--' }}</td>
                          <td class="reason-cell">{{ stock.reason || stock.titleStats || stock.logic || '--' }}</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                  <div v-else class="empty-mini stock-empty">该板块暂无可复用的涨停个股明细</div>
                </td>
              </tr>
            </template>
          </tbody>
        </table>
      </div>
      <div class="detail-pagination">
        <span>共{{ filteredSectorRows.length }}条</span>
        <el-pagination
          v-model:current-page="detailPage"
          :page-size="DETAIL_PAGE_SIZE"
          :total="filteredSectorRows.length"
          layout="prev, pager, next, jumper"
          background
        />
      </div>
      </template>
    </section>
  </div>
</template>

<script setup>
import { computed, nextTick, onActivated, onBeforeUnmount, onMounted, reactive, ref, watch, inject } from 'vue'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})
import { ElMessage } from 'element-plus'
import { Refresh, Setting } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getChartTheme, chartXAxis, chartYAxis, chartTooltip, onChartThemeChange } from '@/utils/chartTheme'

const openStockDiagnosis = inject('openStockDiagnosis', null)

import SectorIntradayFlow from '@/components/SectorIntradayFlow.vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'

import { getHotSectors, getSectorDates } from '@/api/hotSectors'
import { getNewsLimitStocks } from '@/api/newsIntel'
import { getCoreLeaderAnalysis } from '@/api/coreLeader'

const HISTORY_DEPTH = 15
const DATES_FETCH_LIMIT = 120
const FETCH_LIMIT = 600
const TOP_LIMIT = 20
const CHART_LIMIT = 4
const DETAIL_PAGE_SIZE = 10
const CHART_COLORS = ['#d91b3c', '#61a60e', '#086788', '#f59e1b']

const query = reactive({
  baseDate: '',
  pullCount: 5,
  window: '近5日',
  metric: 'window',
})

const limitQuery = reactive({
  baseDate: '',
  window: '近5日',
})

const loading = reactive({
  bootstrap: false,
  page: false,
  limitFlow: false,
})
const isPageRefreshing = ref(false)

const windowOptions = ['今日', '近5日', '近10日']
const activeDetailTab = ref('all')
const activeDetailFilter = ref('all')
const detailPage = ref(1)
const limitFlowMetric = ref('daily')
const limitFlowPage = ref(1)
const limitFlowPageSize = ref(8)
const expandedSectorName = ref('')
const availableDates = ref([])
const sectorCache = reactive({})
const limitGroups = ref([])
const limitFlowGroups = ref([])
const coreLeaders = ref([])

const detailTabs = [
  { label: '全板块明细', value: 'all' },
  { label: '涨停板块资金流向', value: 'limitUp' },
]

const detailFilters = [
  { label: '全部', value: 'all' },
  { label: '净流入', value: 'in' },
  { label: '净流出', value: 'out' },
  { label: '异动', value: 'abnormal' },
]

const lineChartRef = ref(null)
const intradayFlowRef = ref(null)
let lineChart = null

const latestDate = computed(() => availableDates.value[0] || '')
const availableDateSet = computed(() => new Set(availableDates.value))
const selectedDateIndex = computed(() => {
  const index = availableDates.value.indexOf(query.baseDate)
  return index >= 0 ? index : 0
})
const historyDatesDesc = computed(() => availableDates.value.slice(
  selectedDateIndex.value,
  selectedDateIndex.value + HISTORY_DEPTH,
))
const windowDays = computed(() => {
  if (query.window === '今日') return 1
  const matched = String(query.window || '').match(/\d+/)
  return matched ? Number(matched[0]) : 5
})
const limitWindowDays = computed(() => {
  const matched = String(limitQuery.window || '').match(/\d+/)
  return matched ? Number(matched[0]) : 5
})
const windowDatesDesc = computed(() => historyDatesDesc.value.slice(0, Math.min(windowDays.value, historyDatesDesc.value.length)))
const prevWindowDatesDesc = computed(() => {
  const w = windowDays.value
  return historyDatesDesc.value.slice(w, Math.min(w * 2, historyDatesDesc.value.length))
})
const windowDatesAsc = computed(() => windowDatesDesc.value.slice().reverse())
const loadedDateCount = computed(() => windowDatesDesc.value.filter(date => Array.isArray(sectorCache[date])).length)
const previousTradeDate = computed(() => historyDatesDesc.value[1] || '')
const rankCycleLabel = computed(() => {
  if (query.metric === 'daily') return `基准单日 ${query.baseDate || '--'}`
  return `${query.window}累计`
})
const flipCycleLabel = computed(() => {
  if (query.window === '今日') return '今日 vs 昨日'
  return `${query.window} vs 上一${query.window}`
})
const accelerationCycleLabel = computed(() => {
  if (query.window === '今日') return '今日较昨日'
  return `${query.window}较前一${query.window}`
})
const flipRangeLabel = computed(() => {
  if (query.window === '今日') {
    return previousTradeDate.value ? `（${previousTradeDate.value} → ${query.baseDate}）` : '（暂无上一交易日）'
  }
  const currStart = windowDatesDesc.value[windowDatesDesc.value.length - 1]
  const currEnd = windowDatesDesc.value[0]
  const prevStart = prevWindowDatesDesc.value[prevWindowDatesDesc.value.length - 1]
  const prevEnd = prevWindowDatesDesc.value[0]
  if (currStart && prevStart) {
    return `（${prevStart}~${prevEnd} → ${currStart}~${currEnd}）`
  }
  return `（近${windowDays.value}日对比）`
})
const chartWindowLabel = computed(() => `${windowDatesAsc.value.length}个交易日`)
const selectedLimitDateIndex = computed(() => {
  const index = availableDates.value.indexOf(limitQuery.baseDate)
  return index >= 0 ? index : 0
})
const limitHistoryDatesDesc = computed(() => availableDates.value.slice(
  selectedLimitDateIndex.value,
  selectedLimitDateIndex.value + HISTORY_DEPTH,
))
const limitWindowDatesDesc = computed(() => limitHistoryDatesDesc.value.slice(
  0,
  Math.min(limitWindowDays.value, limitHistoryDatesDesc.value.length),
))

const historyIndexByDate = computed(() => {
  const result = {}
  for (const date of historyDatesDesc.value) {
    result[date] = new Map((sectorCache[date] || []).map(item => [normalizeName(item.sectorName), item]))
  }
  return result
})

const currentRawRows = computed(() => sectorCache[query.baseDate] || [])
const limitCurrentRawRows = computed(() => sectorCache[limitQuery.baseDate] || [])
const limitGroupMap = computed(() => {
  const map = new Map()
  for (const group of limitGroups.value) {
    map.set(normalizeName(group.name), group.stocks)
  }
  return map
})
const coreLeaderMap = computed(() => {
  const map = new Map()
  for (const leader of coreLeaders.value) {
    map.set(normalizeName(leader.name), leader)
  }
  return map
})

const sectorRows = computed(() => {
  return currentRawRows.value.map(item => {
    const sectorName = normalizeName(item.sectorName)
    const previousRow = previousTradeDate.value
      ? historyIndexByDate.value[previousTradeDate.value]?.get(sectorName)
      : null
    const windowSumYi = windowDatesDesc.value.reduce((sum, date) => {
      const row = historyIndexByDate.value[date]?.get(sectorName)
      return sum + (row?.netMoneyFlow || 0)
    }, 0)
    const prevWindowSumYi = prevWindowDatesDesc.value.reduce((sum, date) => {
      const row = historyIndexByDate.value[date]?.get(sectorName)
      return sum + (row?.netMoneyFlow || 0)
    }, 0)
    const stocks = resolveSectorStocks(item)
    const netWan = yuanToWan(item.netMoneyFlow)
    const previousNetWan = previousRow ? yuanToWan(previousRow.netMoneyFlow) : null
    const dayDelta = previousNetWan == null ? null : netWan - previousNetWan
    const rankDelta = previousRow ? (previousRow.rank || 0) - (item.rank || 0) : null
    const streak = buildStreak(sectorName)

    // 优先采用东方财富原生入库的 5日/10日 净流入；若未落库或为0则回退到本地窗口累加
    let windowNetWan = yuanToWan(windowSumYi)
    if (query.window === '近5日' && item.fiveDayFlow) {
      windowNetWan = yuanToWan(item.fiveDayFlow)
    } else if (query.window === '近10日' && item.tenDayFlow) {
      windowNetWan = yuanToWan(item.tenDayFlow)
    }

    const prevWindowNetWan = prevWindowDatesDesc.value.length ? yuanToWan(prevWindowSumYi) : null
    const cycleDelta = query.window === '今日' ? dayDelta : (prevWindowNetWan != null ? windowNetWan - prevWindowNetWan : dayDelta)
    const activeNet = query.window === '今日' ? netWan : windowNetWan
    const prevActiveNet = query.window === '今日' ? (previousNetWan ?? 0) : (prevWindowNetWan ?? 0)

    // 指标值：如果用户主动切换了 metric 则按 metric，否则默认与 window 保持全局联动
    let metricValue = netWan
    if (query.metric === 'window') {
      metricValue = query.window === '今日' ? netWan : windowNetWan
    } else if (query.metric === 'daily') {
      metricValue = netWan
    } else {
      metricValue = query.window === '今日' ? netWan : windowNetWan
    }

    return {
      name: sectorName,
      code: item.conceptCode,
      leader: item.leaderStock,
      leaderCode: item.leaderCode,
      leaderPct: item.leaderChange,
      industryPct: null,
      net: netWan,
      dayDelta,
      cycleDelta,
      activeNet,
      prevActiveNet,
      windowNetWan,
      fiveDaySum: windowNetWan,
      streak: streak.text,
      streakType: streak.type,
      rankDelta,
      type: netWan > 0 ? 'in' : netWan < 0 ? 'out' : 'flat',
      isLimitUp: stocks.length > 0,
      abnormal: dayDelta != null && Math.abs(dayDelta) >= 200,
      mainInflow: yuanToWan(item.mainInflow),
      mainOutflow: -Math.abs(yuanToWan(item.mainOutflow)),
      stocks,
      raw: item,
      metricValue,
    }
  })
})

const sortedSectorRows = computed(() => {
  return [...sectorRows.value].sort((a, b) => b.metricValue - a.metricValue)
})

const filteredSectorRows = computed(() => {
  let rows = sortedSectorRows.value
  if (activeDetailTab.value === 'limitUp') {
    rows = rows.filter(row => row.isLimitUp)
  }
  if (activeDetailFilter.value === 'in') {
    rows = rows.filter(row => row.metricValue > 0)
  } else if (activeDetailFilter.value === 'out') {
    rows = rows.filter(row => row.metricValue < 0)
  } else if (activeDetailFilter.value === 'abnormal') {
    rows = rows.filter(row => row.abnormal)
  }
  return rows
})

const detailRankStart = computed(() => (detailPage.value - 1) * DETAIL_PAGE_SIZE)
const pagedSectorRows = computed(() => {
  return filteredSectorRows.value.slice(detailRankStart.value, detailRankStart.value + DETAIL_PAGE_SIZE)
})

const limitSectorRows = computed(() => {
  return limitCurrentRawRows.value.map(item => {
    const sectorName = normalizeName(item.sectorName)
    const windowSumYi = limitWindowDatesDesc.value.reduce((sum, date) => {
      const row = (sectorCache[date] || []).find(candidate => normalizeName(candidate.sectorName) === sectorName)
      return sum + (row?.netMoneyFlow || 0)
    }, 0)

    return {
      name: sectorName,
      dailyNet: yuanToWan(item.netMoneyFlow),
      windowNet: yuanToWan(windowSumYi),
    }
  })
})

const summary = computed(() => {
  const metricValues = sectorRows.value.map(row => row.metricValue)
  const inCount = metricValues.filter(value => value > 0).length
  const outCount = metricValues.filter(value => value < 0).length
  const flatCount = metricValues.length - inCount - outCount
  const netTotal = sectorRows.value.reduce((sum, row) => sum + row.net, 0)
  const previousTotal = previousTradeDate.value
    ? (sectorCache[previousTradeDate.value] || []).reduce((sum, item) => sum + yuanToWan(item.netMoneyFlow), 0)
    : 0
  const positiveValues = metricValues.filter(value => value > 0).sort((a, b) => b - a)
  const positiveTotal = positiveValues.reduce((sum, value) => sum + value, 0)
  const top3Total = positiveValues.slice(0, 3).reduce((sum, value) => sum + value, 0)
  const concentration = positiveTotal > 0 ? (top3Total / positiveTotal) * 100 : 0
  const strongLines = sectorRows.value.filter(row => {
    return row.net > 0 && row.fiveDaySum > 0 && row.raw.avgChange > 0
  }).length

  return {
    inCount,
    outCount,
    flatCount,
    netTotal,
    netDelta: previousTradeDate.value ? netTotal - previousTotal : null,
    concentration: concentration.toFixed(1),
    strongLines,
  }
})

const mockData = computed(() => {
  const inflowTop = sortedSectorRows.value
    .filter(row => row.metricValue > 0)
    .slice(0, TOP_LIMIT)
    .map(row => ({ name: row.name, value: row.metricValue }))
  const outflowTop = [...sectorRows.value]
    .filter(row => row.metricValue < 0)
    .sort((a, b) => a.metricValue - b.metricValue)
    .slice(0, TOP_LIMIT)
    .map(row => ({ name: row.name, value: row.metricValue }))
  const turnPositive = sectorRows.value
    .filter(row => row.activeNet > 0 && row.prevActiveNet < 0)
    .sort((a, b) => b.activeNet - a.activeNet)
    .slice(0, 15)
    .map(row => ({ name: row.name, value: row.activeNet }))
  const turnNegative = sectorRows.value
    .filter(row => row.activeNet < 0 && row.prevActiveNet > 0)
    .sort((a, b) => a.activeNet - b.activeNet)
    .slice(0, 15)
    .map(row => ({ name: row.name, value: row.activeNet }))
  const acceleratingIn = sectorRows.value
    .filter(row => row.cycleDelta != null && row.cycleDelta > 0)
    .sort((a, b) => b.cycleDelta - a.cycleDelta)
    .slice(0, 14)
    .map(row => ({ name: row.name, value: row.cycleDelta }))
  const acceleratingOut = sectorRows.value
    .filter(row => row.cycleDelta != null && row.cycleDelta < 0)
    .sort((a, b) => a.cycleDelta - b.cycleDelta)
    .slice(0, 14)
    .map(row => ({ name: row.name, value: row.cycleDelta }))
  const windowTop = [...sectorRows.value]
    .sort((a, b) => b.fiveDaySum - a.fiveDaySum)
    .slice(0, 10)
    .map(row => ({
      name: row.name,
      leader: row.leader,
      leaderPct: row.leaderPct,
      value: row.fiveDaySum
    }))
  const lineSource = [...sectorRows.value]
    .sort((a, b) => Math.abs(b.metricValue) - Math.abs(a.metricValue))
    .slice(0, CHART_LIMIT)
  const lineDates = windowDatesAsc.value.map(date => date.slice(5))
  const lineSeries = lineSource.map((row, index) => ({
    name: row.name,
    color: CHART_COLORS[index % CHART_COLORS.length],
    data: windowDatesAsc.value.map(date => {
      const daily = historyIndexByDate.value[date]?.get(row.name)
      return daily ? yuanToWan(daily.netMoneyFlow) : 0
    }),
  }))

  return {
    flipRange: flipRangeLabel.value,
    rankBaseDate: query.baseDate,
    turnPositive,
    turnNegative,
    inflowTop,
    outflowTop,
    acceleratingIn,
    acceleratingOut,
    windowTop,
    lineDates,
    lineSeries,
    sectorRows: sortedSectorRows.value,
  }
})

const lineLegend = computed(() => mockData.value.lineSeries.map(({ name, color }) => ({ name, color })))

const limitFlowCards = computed(() => {
  const baseCards = limitFlowGroups.value.map((group, index) => {
    const matchedSector = findLimitSectorRowByName(group.name)
    const dailyNet = matchedSector ? matchedSector.dailyNet : (group.netMoneyFlow * 10000)
    const windowNet = matchedSector ? matchedSector.windowNet : dailyNet
    const metricNet = limitFlowMetric.value === 'window' ? windowNet : dailyNet
    const stocks = Array.isArray(group.stocks) ? group.stocks : []
    const topSealStocks = [...stocks]
      .filter(stock => stock.sealAmount != null)
      .sort((a, b) => Number(b.sealAmount || 0) - Number(a.sealAmount || 0))
      .slice(0, 6)
    const topAmountStocks = [...stocks]
      .filter(stock => stock.amount != null)
      .sort((a, b) => Number(b.amount || 0) - Number(a.amount || 0))
      .slice(0, 6)

    return {
      id: group.id || `limit-flow-${index}`,
      name: group.name,
      limitCount: stocks.length,
      dailyNet,
      windowNet,
      metricNet,
      netIn: metricNet > 0 ? metricNet : null,
      netOut: metricNet < 0 ? metricNet : null,
      turnover: group.turnover,
      topSealStocks,
      topAmountStocks,
    }
  })

  const maxAbs = baseCards.reduce((max, card) => Math.max(max, Math.abs(card.metricNet || 0)), 0)
  return baseCards
    .map(card => {
      const width = maxAbs > 0 && card.metricNet
        ? `${Math.max(10, Math.round((Math.abs(card.metricNet) / maxAbs) * 100))}%`
        : '0%'
      return {
        ...card,
        inBarWidth: card.metricNet > 0 ? width : '0%',
        outBarWidth: card.metricNet < 0 ? width : '0%',
      }
    })
    .sort((a, b) => Math.abs(b.metricNet || 0) - Math.abs(a.metricNet || 0))
})

const pagedLimitFlowCards = computed(() => {
  const start = (limitFlowPage.value - 1) * limitFlowPageSize.value
  return limitFlowCards.value.slice(start, start + limitFlowPageSize.value)
})

function normalizeName(value) {
  return String(value || '').trim()
}

function findSectorRowByName(name) {
  const target = normalizeName(name)
  if (!target) return null
  return sectorRows.value.find(row => {
    const sectorName = normalizeName(row.name)
    return sectorName === target || sectorName.includes(target) || target.includes(sectorName)
  }) || null
}

function findLimitSectorRowByName(name) {
  const target = normalizeName(name)
  if (!target) return null
  return limitSectorRows.value.find(row => {
    const sectorName = normalizeName(row.name)
    return sectorName === target || sectorName.includes(target) || target.includes(sectorName)
  }) || null
}

function formatLocalDate(date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

function disableUnavailableDate(date) {
  if (!availableDates.value.length) return false
  return !availableDateSet.value.has(formatLocalDate(date))
}

function disableFutureDate(date) {
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  return date.getTime() > today.getTime()
}

function disableLimitDate(date) {
  if (disableFutureDate(date)) return true
  const day = date.getDay()
  return day === 0 || day === 6
}

function toNumber(value) {
  const number = Number(value)
  return Number.isFinite(number) ? number : 0
}

function toNullableNumber(value) {
  const number = Number(value)
  return Number.isFinite(number) ? number : null
}

function yuanToWan(value) {
  return toNumber(value) / 10000
}

function normalizeSectorList(list) {
  if (!Array.isArray(list)) return []
  return list
    .filter(item => item && item.sectorName)
    .map(item => ({
      sectorName: normalizeName(item.sectorName),
      conceptCode: String(item.conceptCode || item.sectorCode || '').trim(),
      avgChange: toNumber(item.avgChange ?? item.changePct),
      leaderStock: String(item.leaderStock || '').trim(),
      leaderCode: String(item.leaderCode || '').trim(),
      leaderChange: toNumber(item.leaderChange),
      strength: String(item.strength || '').trim(),
      stockCount: toNumber(item.stockCount),
      rank: toNumber(item.rank),
      upCount: toNumber(item.upCount),
      downCount: toNumber(item.downCount),
      netMoneyFlow: toNumber(item.netMoneyFlow),
      fiveDayFlow: toNumber(item.fiveDayFlow),
      tenDayFlow: toNumber(item.tenDayFlow),
      fiveDayChange: toNumber(item.fiveDayChange),
      tenDayChange: toNumber(item.tenDayChange),
      mainInflow: toNumber(item.mainInflow),
      mainOutflow: toNumber(item.mainOutflow),
      turnover: toNumber(item.turnover),
      tradeDate: String(item.tradeDate || '').trim(),
      updateTime: String(item.updateTime || '').trim(),
    }))
}

function normalizeLimitGroupsPayload(payload) {
  const groups = Array.isArray(payload?.groups) ? payload.groups : []
  return groups
    .filter(group => group && group.name)
    .map((group, groupIndex) => ({
      id: group.id || `limit-group-${groupIndex}`,
      name: normalizeName(group.name),
      netMoneyFlow: toNumber(group.netMoneyFlow),
      turnover: toNumber(group.turnover),
      stocks: Array.isArray(group.stocks)
        ? group.stocks
          .filter(stock => stock && stock.name && stock.code)
          .map(stock => ({
            code: String(stock.code || '').trim(),
            name: String(stock.name || '').trim(),
            latestPrice: toNullableNumber(stock.latestPrice),
            changePct: toNullableNumber(stock.changePct),
            boardCount: toNumber(stock.boardCount),
            firstTime: String(stock.firstTime || '--').trim(),
            sealTime: String(stock.firstTime || '--').trim(),
            sealAmount: toNullableNumber(stock.sealAmount),
            amount: toNullableNumber(stock.amount),
            turnover: toNullableNumber(stock.amount),
            turnoverRate: toNullableNumber(stock.turnoverRate ?? (typeof stock.turnover === 'string' ? parseFloat(stock.turnover) : stock.turnover)),
            industry: String(stock.industry || '').trim(),
            label: String(stock.leaderType || '').trim(),
            theme: String(stock.leaderType || '').trim(),
            titleStats: String(stock.limitStat || stock.record || '').trim(),
            reason: String(stock.reason || '').trim(),
            logic: String(stock.logic || '').trim(),
            source: 'limit_group',
          }))
        : [],
    }))
    .filter(group => group.stocks.length > 0)
}

function normalizeCoreLeaders(payload) {
  const list = Array.isArray(payload?.leaders) ? payload.leaders : []
  return list
    .filter(item => item && item.name && item.code)
    .map(item => ({
      code: String(item.code || '').trim(),
      name: String(item.name || '').trim(),
      latestPrice: toNullableNumber(item.latestPrice),
      changePct: toNullableNumber(item.changePct),
      boardCount: toNumber(item.boardCount),
      firstTime: String(item.sealTime || '--').trim(),
      sealTime: String(item.sealTime || '--').trim(),
      sealAmount: toNullableNumber(item.sealAmount),
      amount: null,
      turnover: toNullableNumber(item.turnover),
      turnoverRate: toNullableNumber(item.turnoverRate),
      industry: String(item.industry || '').trim(),
      label: String(item.label || '').trim(),
      theme: String(item.theme || '').trim(),
      titleStats: String(item.titleStats || '').trim(),
      reason: String(item.label || item.leaderType || '').trim(),
      logic: String(item.label || item.leaderType || '').trim(),
      source: 'core_leader',
    }))
}

function resolveSectorStocks(sector) {
  if (Array.isArray(sector.leaderStocks) && sector.leaderStocks.length > 0) {
    return sector.leaderStocks.map(item => ({
      code: String(item.code || '').trim(),
      name: String(item.name || '').trim(),
      latestPrice: toNullableNumber(item.latestPrice || item.price),
      changePct: toNullableNumber(item.changePct),
      boardCount: toNumber(item.boardCount || item.limitUpCount),
      firstTime: String(item.firstTime || '--').trim(),
      sealTime: String(item.firstTime || '--').trim(),
      sealAmount: toNullableNumber(item.sealAmount),
      amount: toNullableNumber(item.amount),
      turnover: toNullableNumber(item.turnoverYi || item.turnover),
      turnoverRate: toNullableNumber(item.turnoverRate),
      industry: String(item.industry || '').trim(),
      reason: String(item.reason || '').trim(),
    }))
  }

  const sectorName = normalizeName(sector.sectorName)
  const exact = limitGroupMap.value.get(sectorName)
  const fuzzy = exact || limitGroups.value.find(group => {
    const groupName = normalizeName(group.name)
    return groupName && (sectorName.includes(groupName) || groupName.includes(sectorName))
  })?.stocks || []
  const result = [...fuzzy]
  const leader = coreLeaderMap.value.get(normalizeName(sector.leaderStock))

  if (leader && !result.some(stock => stock.code === leader.code)) {
    result.unshift(leader)
  }

  return result
}

function buildStreak(sectorName) {
  let sign = null
  let count = 0

  for (const date of historyDatesDesc.value) {
    const row = historyIndexByDate.value[date]?.get(sectorName)
    const value = row?.netMoneyFlow || 0
    const currentSign = value > 0 ? 'red' : value < 0 ? 'green' : 'flat'

    if (sign == null) {
      sign = currentSign
      count = 1
      continue
    }

    if (currentSign !== sign) break
    count += 1
  }

  if (sign === 'red') return { text: `${count}红`, type: 'red' }
  if (sign === 'green') return { text: `${count}绿`, type: 'green' }
  return { text: '平', type: 'flat' }
}

function fmtNumber(value, digits = 1) {
  if (value == null || value === '') return '--'
  const number = Number(value)
  if (!Number.isFinite(number)) return '--'
  return number.toLocaleString('zh-CN', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })
}

function fmtSigned(value, digits = 1) {
  if (value == null || value === '') return '--'
  const number = Number(value)
  if (!Number.isFinite(number)) return '--'
  const formatted = number.toLocaleString('zh-CN', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })
  return `${number > 0 ? '+' : ''}${formatted}`
}

function formatWan(value, digits = 1) {
  if (value == null || value === '') return '--'
  const text = fmtSigned(value, digits)
  return text === '--' ? '--' : `${text}万`
}

function formatAmountWanAuto(val) {
  if (val == null || val === '') return '--'
  const num = Number(val)
  if (!Number.isFinite(num)) return '--'
  const sign = num > 0 ? '+' : num < 0 ? '-' : ''
  const abs = Math.abs(num)
  if (abs >= 10000) {
    return `${sign}${(abs / 10000).toFixed(2)}亿`
  }
  return `${sign}${abs.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}万`
}

function formatAmountWanDetailed(val) {
  if (val == null || val === '') return '--'
  const num = Number(val)
  if (!Number.isFinite(num)) return '--'
  const sign = num > 0 ? '+' : num < 0 ? '-' : ''
  const abs = Math.abs(num)
  const yiText = (abs / 10000).toFixed(2)
  const wanText = abs.toLocaleString('zh-CN', { maximumFractionDigits: 0 })
  return `${sign}${yiText} 亿元 (${sign}${wanText} 万元)`
}

function formatRawMoneyWan(value) {
  if (value == null || value === '') return '--'
  const number = Number(value)
  if (!Number.isFinite(number)) return '--'
  return formatWan(number / 10000, 0)
}

function formatPrice(value) {
  if (value == null || value === '') return '--'
  const number = Number(value)
  return Number.isFinite(number) ? number.toFixed(2) : '--'
}

function formatRawMoney(value) {
  if (value == null || value === '') return '--'
  const number = Number(value)
  if (!Number.isFinite(number)) return '--'
  const abs = Math.abs(number)
  if (abs >= 100000000) return `${(number / 100000000).toFixed(2)}亿`
  if (abs >= 10000) return `${(number / 10000).toFixed(1)}万`
  return `${number.toFixed(0)}`
}

function formatStockTurnover(turnoverYi, amountRaw) {
  if (amountRaw != null) return formatRawMoney(amountRaw)
  if (turnoverYi != null) return `${Number(turnoverYi).toFixed(1)}亿`
  return '--'
}

function formatPercentValue(value) {
  if (value == null || value === '') return '--'
  const number = Number(value)
  return Number.isFinite(number) ? `${number.toFixed(2)}%` : '--'
}

function formatBoardCount(value) {
  const count = Number(value || 0)
  return count > 0 ? `${count}板` : '--'
}

function formatStandardTime(timeStr) {
  if (!timeStr) return '--'
  if (timeStr.length === 6) {
    return `${timeStr.slice(0, 2)}:${timeStr.slice(2, 4)}`
  }
  if (timeStr.length >= 8) {
    return timeStr.slice(0, 5)
  }
  return timeStr
}

function valueClass(value) {
  if (Number(value) > 0) return 'rise'
  if (Number(value) < 0) return 'fall'
  return 'neutral'
}

function rankDeltaClass(value) {
  if (Number(value) > 0) return 'up'
  if (Number(value) < 0) return 'down'
  return 'flat'
}

function formatRankDelta(value) {
  if (value == null) return '--'
  const num = Number(value || 0)
  if (num > 0) return `↑${num}`
  if (num < 0) return `↓${Math.abs(num)}`
  return '—'
}

function barWidth(value) {
  const values = [
    ...mockData.value.inflowTop.map(item => Math.abs(item.value)),
    ...mockData.value.outflowTop.map(item => Math.abs(item.value)),
  ]
  const max = values.length ? Math.max(...values) : 0
  if (!max) return '8%'
  return `${Math.max(8, Math.round((Math.abs(value) / max) * 100))}%`
}

function toggleSectorDetail(row) {
  expandedSectorName.value = expandedSectorName.value === row.name ? '' : row.name
}

import { getHotSectorsTrend } from '@/api/hotSectors'

async function ensureSectorSnapshots(dates, force = false) {
  const targetDates = dates.filter(Boolean)
  if (!targetDates.length) return
  
  const baseDate = targetDates[0]

  // 1. Fetch full snapshot for baseDate (强制刷新时透传 force，清除后台与前端陈旧缓存)
  if (force || !Array.isArray(sectorCache[baseDate])) {
    const res = await getHotSectors({ trade_date: baseDate, limit: FETCH_LIMIT, refresh: force })
    if (res?.success) {
      sectorCache[baseDate] = normalizeSectorList(res.data)
    } else {
      sectorCache[baseDate] = []
    }
  }

  // 2. Fetch trend data for the rest
  const missingTrendDates = targetDates.slice(1).filter(date => !Array.isArray(sectorCache[date]))
  if (force || missingTrendDates.length > 0) {
    const trendRes = await getHotSectorsTrend({ trade_date: baseDate, days: targetDates.length })
    if (trendRes?.success && trendRes.data) {
      for (const [date, items] of Object.entries(trendRes.data)) {
        if (date !== baseDate || !sectorCache[date]) {
          sectorCache[date] = items.map(item => ({
            sectorName: item.sectorName,
            netMoneyFlow: item.netMoneyFlow,
            rank: item.rank
          }))
        }
      }
    }
  }

  // Ensure all targetDates have at least empty arrays
  for (const date of targetDates) {
    if (!sectorCache[date]) sectorCache[date] = []
  }
}

async function loadLimitGroups() {
  if (!query.baseDate) {
    limitGroups.value = []
    return
  }

  const payload = await getNewsLimitStocks({
    trade_date: query.baseDate,
    group_limit: 20,
    stock_limit: 100,
    refresh: false,
  })
  limitGroups.value = normalizeLimitGroupsPayload(payload)
}

async function loadLimitFlowGroups() {
  if (!limitQuery.baseDate) {
    limitFlowGroups.value = []
    return
  }

  const payload = await getNewsLimitStocks({
    trade_date: limitQuery.baseDate,
    group_limit: 20,
    stock_limit: 100,
    refresh: false,
  })
  limitFlowGroups.value = normalizeLimitGroupsPayload(payload)
}

async function loadLimitFlowData(force = false) {
  if (!limitQuery.baseDate) return false

  loading.limitFlow = true
  try {
    await ensureSectorSnapshots(limitHistoryDatesDesc.value, force)
    if (limitQuery.baseDate === query.baseDate && limitGroups.value.length > 0) {
      limitFlowGroups.value = limitGroups.value.map(group => ({ ...group, stocks: [...group.stocks] }))
    } else {
      await loadLimitFlowGroups()
    }
    limitFlowPage.value = 1
    return true
  } catch (error) {
    console.error('load limit sector flow failed:', error)
    return false
  } finally {
    loading.limitFlow = false
  }
}

async function loadCoreLeaders() {
  if (!query.baseDate) {
    coreLeaders.value = []
    return
  }

  try {
    const response = await getCoreLeaderAnalysis({ trade_date: query.baseDate })
    coreLeaders.value = normalizeCoreLeaders(response?.data)
  } catch (error) {
    console.debug('[capital sector flow] core leaders unavailable', error?.message || error)
    coreLeaders.value = []
  }
}

async function loadPageData(force = false, silent = false) {
  if (!query.baseDate) return false

  if (!silent) loading.page = true
  try {
    await ensureSectorSnapshots(historyDatesDesc.value, force)
    await Promise.all([
      loadLimitGroups(),
      loadCoreLeaders(),
    ])
    await nextTick()
    renderLineChart()
    return true
  } catch (error) {
    console.error('load capital sector flow failed:', error)
    return false
  } finally {
    if (!silent) loading.page = false
  }
}

async function bootstrapPage() {
  loading.bootstrap = true
  try {
    const response = await getSectorDates({ limit: DATES_FETCH_LIMIT })
    const dates = Array.isArray(response?.data) ? response.data : []
    availableDates.value = dates
    query.baseDate = dates[0] || ''
    limitQuery.baseDate = query.baseDate
    limitQuery.window = query.window
    if (query.baseDate) {
      // 先统一拉取板块快照（避免 loadPageData 和 loadLimitFlowData 重复调）
      await ensureSectorSnapshots(historyDatesDesc.value)
      // 然后并发加载其余数据
      await Promise.all([
        loadLimitGroups(),
        loadCoreLeaders(),
      ])
      if (limitQuery.baseDate === query.baseDate && limitGroups.value.length > 0) {
        limitFlowGroups.value = limitGroups.value.map(group => ({ ...group, stocks: [...group.stocks] }))
      } else {
        await loadLimitFlowGroups()
      }
      await nextTick()
      renderLineChart()
    }
  } catch (error) {
    console.error('bootstrap capital sector flow failed:', error)
    ElMessage.warning('可用交易日加载失败')
  } finally {
    loading.bootstrap = false
  }
}

async function confirmPull() {
  const loaded = await loadPageData(true)
  if (loaded) {
    ElMessage.success('已拉取当前可用交易日数据')
  } else {
    ElMessage.warning('暂无可拉取数据')
  }
}

function goLatest() {
  if (!latestDate.value) return
  query.baseDate = latestDate.value
  ElMessage.success('已回到最新基准日')
}

async function syncLimitToBase() {
  if (!query.baseDate) return
  const changed = limitQuery.baseDate !== query.baseDate || limitQuery.window !== query.window
  limitQuery.baseDate = query.baseDate
  limitQuery.window = query.window
  if (!changed) {
    await loadLimitFlowData()
  }
  ElMessage.success('涨停板块资金流向已跟随基准日')
}

async function refreshPage(silent = false) {
  if (isPageRefreshing.value) return
  isPageRefreshing.value = true
  try {
    const [pageRes] = await Promise.allSettled([
      loadPageData(true, silent),
      intradayFlowRef.value?.fetchData?.(silent)
    ])
    const loaded = pageRes.status === 'fulfilled' && pageRes.value
    if (!silent) {
      if (loaded) {
        ElMessage.success('数据已刷新')
      } else {
        ElMessage.warning('数据刷新失败')
      }
    }
  } finally {
    isPageRefreshing.value = false
  }
}

function handleManualRefresh() {
  refreshPage(false)
}

// 接入全局自动刷新心跳调度器 (离开页面自动注销)
useAutoRefresh('CapitalSectorFlow', (silent = true) => refreshPage(silent))

async function refreshLimitFlow() {
  const loaded = await loadLimitFlowData(true)
  if (loaded) {
    ElMessage.success('涨停板块资金流向已刷新')
  } else {
    ElMessage.warning('涨停板块资金流向刷新失败')
  }
}

function renderLineChart() {
  if (!lineChartRef.value) return
  lineChart = lineChart || echarts.init(lineChartRef.value)
  const t = getChartTheme()
  lineChart.setOption({
    grid: { left: 48, right: 22, top: 22, bottom: 28, containLabel: true },
    tooltip: chartTooltip({
      trigger: 'axis',
      valueFormatter: value => `${fmtNumber(value)} 万`,
    }),
    xAxis: chartXAxis({
      type: 'category',
      boundaryGap: false,
      data: mockData.value.lineDates,
      axisTick: { show: false },
    }),
    yAxis: chartYAxis({
      type: 'value',
    }),
    series: mockData.value.lineSeries.map(item => ({
      name: item.name,
      type: 'line',
      smooth: true,
      showSymbol: false,
      itemStyle: { color: item.color },
      lineStyle: { width: 3, color: item.color },
      areaStyle: {
        color: {
          type: 'linear',
          x: 0,
          y: 0,
          x2: 0,
          y2: 1,
          colorStops: [
            { offset: 0, color: `${item.color}26` },
            { offset: 1, color: `${item.color}00` },
          ],
        },
      },
      data: item.data,
    })),
  })
}

function resizeCharts() {
  lineChart?.resize()
}

watch(
  () => query.baseDate,
  async (value, oldValue) => {
    if (!value || value === oldValue || loading.bootstrap) return
    expandedSectorName.value = ''
    detailPage.value = 1
    await loadPageData()
  },
)

watch(
  () => query.window,
  async (newWindow) => {
    query.pullCount = windowDays.value
    // 切换周期时自动联动 metric 为窗口净额
    query.metric = 'window'
    detailPage.value = 1
    if (query.baseDate) {
      // 需要保证当前周期以及对比周期的所有历史交易日数据均已拉取
      const neededDates = [...windowDatesDesc.value, ...prevWindowDatesDesc.value]
      await ensureSectorSnapshots(neededDates)
    }
    await nextTick()
    renderLineChart()
  },
)

watch(
  () => [limitQuery.baseDate, limitQuery.window],
  async ([baseDate]) => {
    if (!baseDate || loading.bootstrap) return
    await loadLimitFlowData()
  },
)

watch(
  () => activeDetailTab.value,
  async value => {
    if (value === 'limitUp') {
      limitFlowPage.value = 1
      if (limitQuery.baseDate && !limitFlowGroups.value.length) {
        await loadLimitFlowData()
      }
      return
    }
    detailPage.value = 1
    await nextTick()
    renderLineChart()
  },
)

watch(
  () => activeDetailFilter.value,
  () => {
    detailPage.value = 1
    expandedSectorName.value = ''
  },
)

watch(
  () => [query.metric, filteredSectorRows.value.length],
  () => {
    const maxPage = Math.max(1, Math.ceil(filteredSectorRows.value.length / DETAIL_PAGE_SIZE))
    if (detailPage.value > maxPage) {
      detailPage.value = maxPage
    }
  },
)

watch(
  () => detailPage.value,
  () => {
    expandedSectorName.value = ''
  },
)

watch(
  () => [limitFlowCards.value.length, limitFlowPageSize.value],
  () => {
    const maxPage = Math.max(1, Math.ceil(limitFlowCards.value.length / limitFlowPageSize.value))
    if (limitFlowPage.value > maxPage) {
      limitFlowPage.value = maxPage
    }
  },
)

watch(
  () => [query.metric, sectorRows.value.length, loadedDateCount.value],
  async () => {
    await nextTick()
    renderLineChart()
  },
)

onMounted(async () => {
  await bootstrapPage()
  await nextTick()
  renderLineChart()
  window.addEventListener('resize', resizeCharts)
  onChartThemeChange(renderLineChart)
})

onActivated(() => {
  nextTick(() => resizeCharts())
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeCharts)
  lineChart?.dispose()
  lineChart = null
})
</script>

<style scoped lang="scss">
.sector-flow-page {
  position: relative;
  z-index: 1;
  min-height: 100%;
  padding: 24px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  font-family: var(--font-family-sans);
}

.page-header {
  margin-bottom: 20px;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  background: var(--card-bg-color);
  box-shadow: 0 2px 12px rgba(59, 113, 255, 0.08);
  overflow: hidden;
}

.page-header-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  flex-wrap: wrap;
  gap: 12px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.page-title {
  margin: 0;
  font-size: var(--dash-card-title);
  font-weight: 700;
  color: var(--text-color-primary);
  letter-spacing: 0.5px;
}

.page-subtitle {
  font-size: var(--dash-content);
  color: var(--dash-text-sub);
  padding-left: 12px;
  border-left: 2px solid var(--dash-grid-divider);
}

.header-right {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
  flex-wrap: wrap;
  margin-left: auto;
}

.ctrl-label {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  white-space: nowrap;
}

.flow-date-picker {
  width: 168px;
}

.flow-date-picker :deep(.el-input__wrapper) {
  background-color: var(--dash-box-bg);
  box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
}

.flow-date-picker :deep(.el-input__inner),
.flow-date-picker :deep(input) {
  color: var(--dash-text-label) !important;
  font-size: var(--dash-content);
  font-weight: 600;
}

.flow-date-picker :deep(.el-input__prefix),
.flow-date-picker :deep(.el-input__suffix) {
  color: var(--dash-link);
}

.header-refresh {
  display: inline-grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  color: var(--dash-link);
  cursor: pointer;
  transition: transform 0.3s;
}

.header-refresh:disabled {
  cursor: not-allowed;
  opacity: 0.7;
}

.header-refresh.loading .el-icon {
  animation: spin-refresh 0.8s linear infinite;
}

@keyframes spin-refresh {
  to { transform: rotate(360deg); }
}

.overview-panel {
  margin-bottom: 20px;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow: 0 2px 12px rgba(59, 113, 255, 0.08);
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.summary-cell {
  position: relative;
  min-height: 128px;
  padding: 18px 22px;
  overflow: hidden;
}

.summary-cell:not(:last-child)::after {
  content: '';
  position: absolute;
  top: 12px;
  right: 0;
  bottom: 12px;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
  z-index: 2;
}

.card-decor {
  position: absolute;
  top: 0;
  right: 0;
  width: 120px;
  height: 32px;
  clip-path: polygon(0 0, 100% 0, 100% 100%, 24px 100%);

  &.bg-blue { background: linear-gradient(90deg, #74C0FC 0%, #409EFF 100%); }
  &.bg-cyan { background: linear-gradient(90deg, #5eead4 0%, #12b9df 100%); }
  &.bg-amber { background: linear-gradient(90deg, #FFD07F 0%, #FFA940 100%); }
  &.bg-rose { background: linear-gradient(90deg, #f9a8d4 0%, #ef8b9a 100%); }
}

.summary-content {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  height: 100%;
  position: relative;
  z-index: 1;
}

.summary-label,
.summary-note {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
}

.summary-value {
  margin: 10px 0 6px;
  color: var(--dash-number);
  font-size: var(--dash-number-stat);
  font-weight: 800;
  line-height: 1;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.summary-value.fall,
.fall {
  color: #008760;
}

.rise {
  color: #d91b3c;
}

.neutral {
  color: var(--dash-text-sub);
}

.down {
  color: #008760;
}

.analysis-panel {
  margin-bottom: 20px;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow: 0 2px 12px rgba(59, 113, 255, 0.08);
}

.analysis-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  padding: 14px 20px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.toolbar-pill,
.metric-switch,
.soft-btn {
  height: 36px;
  border-radius: 18px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
}

.toolbar-pill {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 0 16px;
}

.draw-pill {
  justify-content: space-between;
}

.pull-count {
  font-size: var(--dash-content);
  color: var(--dash-text-label);
  font-weight: 700;
}

.window-switch {
  height: 36px;
  padding: 4px 10px;
  border-radius: 18px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
}

.window-switch :deep(.el-segmented__item) {
  min-width: 84px;
  height: 28px;
  border-radius: 8px;
}

.window-switch :deep(.el-segmented__item-label) {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
}

.window-switch :deep(.el-segmented__item-selected) {
  background: #e84d57;
}

.window-switch :deep(.el-segmented__item-selected .el-segmented__item-label) {
  color: #ffffff;
  font-weight: 700;
}

.metric-switch {
  position: relative;
  display: grid;
  grid-template-columns: 1fr 1fr;
  align-items: center;
  padding: 4px;
  min-width: 240px;
}

.metric-switch button {
  height: 28px;
  border: none;
  border-radius: 14px;
  background: transparent;
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 700;
  cursor: pointer;
}

.metric-switch button.active {
  color: #e2434d;
  background: var(--dash-box-hover);
  box-shadow: inset 0 0 0 1px var(--dash-grid-border);
}

.metric-switch .badge {
  position: absolute;
  right: 8px;
  top: -4px;
  min-width: 15px;
  height: 15px;
  padding: 0 4px;
  border-radius: 4px;
  background: #ff9f0a;
  color: #fff;
  font-size: 11px;
  line-height: 15px;
  text-align: center;
}

.soft-btn {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 700;
}

.main-grid {
  display: grid;
  grid-template-columns: minmax(420px, 1.08fr) minmax(480px, 1fr);
  gap: 0;
  align-items: start;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-grid-h-line) 1;
}

.grid-cell {
  padding: 16px 20px;
  min-width: 0;
}

.flip-panel {
  position: relative;
  min-height: 0;
  align-self: start;
}

.flip-panel::after {
  content: '';
  position: absolute;
  top: 12px;
  right: 0;
  bottom: 12px;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
}

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
  color: var(--text-color-primary);
}

.panel-header strong {
  font-size: var(--dash-card-title);
  font-weight: 600;
}

.panel-header span,
.date-range,
.rank-base {
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
}

.flip-section + .flip-section {
  margin-top: 18px;
}

.flip-title,
.mini-heading,
.rank-title {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: var(--dash-content);
  font-weight: 700;
  margin-bottom: 10px;
}

.flip-title span,
.mini-heading span,
.rank-title span {
  width: 5px;
  height: 16px;
  border-radius: 3px;
}

.red span {
  background: #d91b3c;
}

.green span {
  background: #16875f;
}

.red {
  color: #d91b3c;
}

.green {
  color: #16875f;
}

.tag-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(112px, 1fr));
  gap: 8px;
}

.flow-tag {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 3px;
  min-height: 44px;
  padding: 8px 6px;
  border-radius: 10px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  text-align: center;
  line-height: 1.3;
  overflow: visible;
}

.flow-tag-name {
  width: 100%;
  word-break: keep-all;
  overflow-wrap: anywhere;
  white-space: normal;
}

.flow-tag b {
  font-weight: 700;
  white-space: nowrap;
  font-size: var(--dash-content-sm);
  line-height: 1.2;
}

.rank-panel {
  min-height: 0;
  align-self: start;
}

.rank-head {
  display: grid;
  grid-template-columns: 1fr auto 1fr;
  align-items: center;
  gap: 10px;
  margin-bottom: 6px;
}

.rank-head .green {
  justify-self: end;
}

.dual-rank {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
}

.rank-list {
  display: grid;
  gap: 4px;
}

.rank-row {
  display: grid;
  grid-template-columns: 88px 1fr 56px;
  align-items: center;
  gap: 8px;
  min-height: 16px;
  font-size: var(--dash-content-sm);
}

.rank-row.out {
  grid-template-columns: 56px 1fr 96px;
}

.rank-name {
  color: var(--dash-text-label);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rank-num {
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
  text-align: right;
}

.rank-row.out .rank-num {
  text-align: left;
}

.bar-track {
  height: 4px;
  display: flex;
  align-items: center;
}

.bar-track.left {
  justify-content: flex-end;
}

.bar-track.right {
  justify-content: flex-start;
}

.bar {
  height: 4px;
  border-radius: 999px;
}

.red-bar {
  background: #c91837;
}

.green-bar {
  background: #3e9a73;
}

.bottom-grid {
  display: grid;
  grid-template-columns: minmax(260px, 0.85fr) minmax(380px, 1.35fr) minmax(260px, 0.75fr);
  gap: 0;
}

.bottom-grid .grid-cell {
  position: relative;
  min-height: 0;
}

.bottom-grid .acceleration-panel,
.bottom-grid .line-panel {
  min-height: 380px;
}

.bottom-grid .window-panel {
  min-height: 0;
  align-self: start;
}

.bottom-grid .grid-cell:not(:last-child)::after {
  content: '';
  position: absolute;
  top: 12px;
  right: 0;
  bottom: 12px;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
}

.acceleration-panel,
.line-panel,
.window-panel {
  display: flex;
  flex-direction: column;
}

.panel h3,
.acceleration-panel h3,
.line-panel h3,
.window-panel h3 {
  margin: 0 0 12px;
  color: var(--text-color-primary);
  font-size: var(--dash-card-title);
  font-weight: 600;
  line-height: 1.2;
}

.acceleration-columns {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
  flex: 1;
  align-content: start;
}

.mini-row {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  min-height: 24px;
  padding: 4px 0;
  border-bottom: 1px solid var(--dash-grid-border);
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
}

.compact {
  margin-bottom: 2px;
}

.legend-list {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  font-size: var(--dash-content-sm);
}

.legend-list span {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--dash-text-sub);
}

.legend-list i {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.line-chart {
  width: 100%;
  flex: 1;
  min-height: 300px;
  height: 300px;
}

.window-card-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  align-content: start;
}

.window-card {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: center;
  min-height: 60px;
  padding: 8px 10px 8px 34px;
  border-radius: 6px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  overflow: hidden;
  transition: border-color 0.2s, box-shadow 0.2s;
}

.window-card:hover {
  border-color: var(--el-color-primary, #409eff);
}

.window-content {
  display: flex;
  flex-direction: column;
  gap: 4px;
  width: 100%;
  min-width: 0;
}

.window-header-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  min-width: 0;
}

.window-rank {
  position: absolute;
  left: 0;
  top: 0;
  height: 20px;
  min-width: 24px;
  padding: 0 4px;
  border-radius: 5px;
  background: #ef4a61;
  color: #fff;
  font-size: 12px;
  font-weight: 800;
  line-height: 20px;
  text-align: center;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.window-card:nth-child(2) .window-rank {
  background: #ff9f36;
}

.window-card:nth-child(3) .window-rank {
  background: #2f6bff;
}

.window-card:nth-child(n + 4) .window-rank {
  background: var(--dash-text-sub);
}

.window-name {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 700;
  line-height: 1.3;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  flex: 1;
  min-width: 0;
}

.window-amount {
  flex-shrink: 0;
  font-size: var(--dash-content-sm);
  font-weight: 800;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  line-height: 1.2;
}

.window-leader-row {
  display: flex;
  align-items: center;
  gap: 4px;
  color: var(--dash-text-sub);
  font-size: 11px;
  line-height: 1.2;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  min-width: 0;
}

.leader-prefix {
  flex-shrink: 0;
  color: var(--dash-text-sub);
  opacity: 0.85;
}

.leader-stock-name {
  color: var(--text-color-primary, #e6edf3);
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 90px;
}

.leader-stock-pct {
  flex-shrink: 0;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  font-weight: 700;
  font-size: 11px;
}

.leader-empty {
  color: var(--dash-text-sub);
}

.detail-panel {
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow: 0 2px 12px rgba(59, 113, 255, 0.08);
  padding: 0 16px 20px;
}

.detail-tabs {
  display: flex;
  align-items: center;
  gap: 32px;
  height: 44px;
  padding-left: 8px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.detail-tabs button {
  position: relative;
  height: 44px;
  border: none;
  background: transparent;
  color: var(--dash-text-label);
  font-size: var(--dash-card-title);
  font-weight: 600;
  cursor: pointer;
}

.detail-tabs button.active {
  color: var(--dash-link);
}

.detail-tabs button.active::after {
  content: "";
  position: absolute;
  left: 0;
  right: 0;
  bottom: 0;
  height: 3px;
  border-radius: 3px;
  background: var(--dash-link);
}

.detail-toolbar {
  display: grid;
  grid-template-columns: 320px 150px 1fr 38px;
  gap: 12px;
  align-items: center;
  padding: 16px 0 12px;
}

.detail-filter {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  height: 34px;
  padding: 3px;
  border-radius: 17px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
}

.detail-filter button {
  border: none;
  border-radius: 15px;
  background: transparent;
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 700;
  cursor: pointer;
}

.detail-filter button.active {
  background: var(--dash-link);
  color: #ffffff;
}

.detail-date {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  height: 34px;
  border-radius: 17px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
}

.threshold-note {
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
}

.setting-btn {
  width: 34px;
  height: 34px;
  border: 1px solid var(--dash-grid-border);
  border-radius: 50%;
  background: var(--dash-box-bg);
  color: var(--dash-text-sub);
  font-size: 18px;
  cursor: pointer;
}

.limit-flow-view {
  padding-top: 14px;
}

.limit-flow-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
  margin-bottom: 14px;
}

.limit-mode-switch,
.limit-soft-btn,
.limit-refresh-btn {
  height: 34px;
  border-radius: 8px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
}

.limit-mode-switch {
  display: grid;
  grid-template-columns: 1fr 1fr;
  padding: 3px;
  min-width: 150px;
}

.limit-mode-switch button,
.limit-soft-btn {
  border: none;
  background: transparent;
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 700;
  cursor: pointer;
}

.limit-mode-switch button.active {
  border-radius: 6px;
  background: var(--dash-link);
  color: #ffffff;
}


.limit-window-switch {
  height: 34px;
  padding: 4px 8px;
  border-radius: 8px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
}

.limit-window-switch :deep(.el-segmented__item) {
  min-width: 76px;
  height: 26px;
  border-radius: 6px;
}

.limit-window-switch :deep(.el-segmented__item-selected) {
  background: var(--dash-link);
}

.limit-window-switch :deep(.el-segmented__item-selected .el-segmented__item-label) {
  color: #ffffff;
  font-weight: 700;
}

.limit-toolbar-spacer {
  flex: 1;
  min-width: 8px;
}

.limit-refresh-btn {
  border: none;
  color: var(--dash-text-label);
  font-weight: 700;
}

.limit-setting-btn {
  width: 34px;
  height: 34px;
  border: 1px solid var(--dash-grid-border);
  border-radius: 50%;
  background: var(--dash-box-bg);
  color: var(--dash-text-sub);
  font-size: 18px;
  cursor: pointer;
}

.limit-sector-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(240px, 1fr));
  gap: 14px;
}

.limit-sector-card {
  min-height: 220px;
  padding: 16px 14px 14px;
  border-radius: 6px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
}

.limit-card-head {
  display: flex;
  align-items: center;
  gap: 12px;
}

.limit-card-head h3 {
  margin: 0;
  color: var(--text-color-primary);
  font-size: var(--dash-content);
  font-weight: 700;
}

.limit-card-head span {
  min-width: 64px;
  height: 20px;
  padding: 0 8px;
  border: 1px solid var(--dash-link);
  border-radius: 4px;
  color: var(--dash-link);
  font-size: var(--dash-content-sm);
  line-height: 18px;
  text-align: center;
}

.limit-net {
  margin: 12px 0 6px 6px;
  font-size: var(--dash-number-stat);
  font-weight: 800;
}

.limit-bar {
  display: flex;
  align-items: center;
  height: 6px;
  margin: 0 8px 10px 4px;
  overflow: hidden;
  border-radius: 4px;
  background: var(--dash-grid-border);
}

.limit-bar-in {
  height: 100%;
  background: #d9001b;
}

.limit-bar-out {
  height: 100%;
  background: #4a9b83;
}

.limit-flow-row {
  display: flex;
  justify-content: space-between;
  margin: 0 0 12px;
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
}

.limit-stock-section + .limit-stock-section {
  margin-top: 10px;
}

.limit-stock-title {
  margin-bottom: 6px;
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

.limit-stock-title::before {
  display: inline-block;
  margin-right: 6px;
  font-size: var(--dash-content-sm);
  font-weight: 900;
}

.limit-stock-title.hot::before {
  content: "TOP";
  color: #f59e0b;
}

.limit-stock-title.cool::before {
  content: "TOP";
  color: #67c7e5;
}

.limit-stock-tags {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 5px;
}

.limit-stock-tag {
  height: 22px;
  padding: 0 6px;
  overflow: hidden;
  border-radius: 4px;
  font-size: var(--dash-content-sm);
  line-height: 22px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.limit-stock-tag.rise-bg {
  background: #fdebed;
  color: #d9001b;
}

.limit-stock-tag.fall-bg {
  background: #edf9e9;
  color: #279063;
}

.limit-empty,
.limit-card-empty {
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
}

.limit-card-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 280px;
}

.limit-pagination {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 14px;
  margin-top: 24px;
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
}

.limit-pagination :deep(.el-pagination.is-background .el-pager li.is-active) {
  background: var(--dash-link);
}

.detail-table-wrap {
  overflow-x: auto;
}

.detail-pagination {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 14px;
  margin-top: 14px;
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
}

.detail-pagination :deep(.el-pagination.is-background .el-pager li.is-active) {
  background: var(--dash-link);
}

.detail-table {
  width: 100%;
  min-width: 1280px;
  border-collapse: collapse;
  table-layout: fixed;
}

.detail-table thead {
  background: var(--dash-box-bg);
}

.detail-table th {
  height: 44px;
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 700;
  text-align: left;
}

.detail-table td {
  height: 44px;
  border-bottom: 1px solid var(--dash-grid-border);
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  vertical-align: middle;
}

.detail-table th,
.detail-table td {
  padding: 0 10px;
}

.detail-table .col-rank {
  width: 88px;
}

.detail-main-row {
  cursor: pointer;
}

.detail-main-row:hover,
.detail-main-row.expanded {
  background: var(--dash-box-hover);
}

.rank-cell {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  vertical-align: middle;
}

.rank-cell .rank-num {
  min-width: 18px;
  font-size: var(--dash-content);
  font-weight: 800;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  color: var(--dash-number);
  line-height: 1;
}

.rank-delta {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 36px;
  height: 18px;
  padding: 0 6px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 700;
}

.rank-delta.up {
  background: #fff0f2;
  color: #ef4a61;
}

.rank-delta.down {
  background: #ebfaf2;
  color: #1a9a67;
}

.rank-delta.flat {
  background: var(--dash-box-bg);
  color: var(--dash-text-sub);
}

.sector-cell {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.sector-cell strong {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  white-space: normal;
  word-break: keep-all;
  overflow-wrap: anywhere;
}

.sector-cell small {
  color: var(--dash-text-code);
  font-size: var(--dash-content-sm);
}

.sector-cell em {
  height: 18px;
  padding: 0 6px;
  border-radius: 8px;
  background: #fff0f2;
  color: #d91b3c;
  font-size: 11px;
  font-style: normal;
  line-height: 18px;
}

.streak-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 46px;
  height: 20px;
  padding: 0 10px;
  border-radius: 3px;
  color: #ffffff;
  font-size: var(--dash-content-sm);
  font-weight: 700;
}

.streak-pill.red {
  background: #d9001b;
}

.streak-pill.green {
  background: #169260;
}

.streak-pill.flat {
  background: var(--dash-text-sub);
}

.slash {
  color: var(--dash-text-sub);
}

.stock-detail-row td {
  padding: 0 10px 12px;
  background: var(--dash-box-bg);
}

.stock-detail-box {
  padding: 10px;
  border-radius: 6px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
}

.stock-detail-table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
}

.stock-detail-table th {
  height: 32px;
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  text-align: left;
  background: transparent;
}

.stock-detail-table td {
  height: auto;
  padding: 6px 6px;
  border-bottom: 1px solid var(--dash-grid-border);
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
}

.stock-name {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.stock-name span {
  color: var(--dash-text-code);
  font-size: var(--dash-content-sm);
}

.time-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 64px;
  height: 22px;
  border-radius: 11px;
  background: var(--dash-box-bg);
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
}

.reason-cell {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.empty-mini {
  min-height: 26px;
  display: flex;
  align-items: center;
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
}

.stock-empty {
  justify-content: center;
  min-height: 48px;
}

@media (max-width: 1440px) {
  .summary-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .summary-cell:nth-child(2)::after {
    display: none;
  }

  .main-grid,
  .bottom-grid {
    grid-template-columns: 1fr;
  }

  .flip-panel::after,
  .bottom-grid .grid-cell::after {
    display: none;
  }

  .dual-rank {
    grid-template-columns: 1fr;
    gap: 16px;
  }

  .detail-toolbar {
    grid-template-columns: 1fr;
  }

  .limit-sector-grid {
    grid-template-columns: repeat(2, minmax(220px, 1fr));
  }
}

@media (max-width: 900px) {
  .sector-flow-page {
    padding: 12px;
  }

  .summary-grid,
  .dual-rank,
  .acceleration-columns {
    grid-template-columns: 1fr;
  }

  .summary-cell::after {
    display: none;
  }

  .summary-cell {
    min-height: 110px;
    padding: 14px 16px;
  }

  .analysis-toolbar {
    flex-direction: column;
    align-items: stretch;
  }

  .metric-switch {
    min-width: 0;
  }

  .tag-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .window-card-grid {
    grid-template-columns: 1fr;
  }

  .limit-sector-grid,
  .limit-stock-tags {
    grid-template-columns: 1fr;
  }

  .detail-tabs {
    gap: 20px;
    padding-left: 0;
  }
}

.summary-value, .rank-num, .mini-row b, .limit-net, .limit-flow-row span, .limit-stock-tag {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
}

.flow-tag b, .mini-row b, .rank-list .rank-num, .limit-stock-tag {
  display: inline-block;
  vertical-align: bottom;
}

.limit-flow-row span {
  display: block;
}

.summary-value, .limit-net {
  display: block;
}

.limit-card-head h3 {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>

