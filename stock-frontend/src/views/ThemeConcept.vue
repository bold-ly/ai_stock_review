<template>
  <div class="theme-concept-page" :class="{ 'is-preview': isPreview }">
    <!-- 顶部页头 -->
    <header class="page-top">
      <div class="title-group">
        <h1 class="page-title">
          <span class="title-bar" aria-hidden="true"></span>
          概念题材
        </h1>
        <div class="meta-line">
          <span v-if="!isPreview" class="num">
            数据日期 {{ query.date || '--' }} · 更新 {{ lastUpdateTime }}
          </span>
          <span v-else>支持多日周期切换、快筛排序与点击板块查看详情</span>
          <span v-if="!isPreview && fallbackNotice" class="fallback-pill num">
            休市回退 · {{ fallbackNotice.requestedDate }} → {{ fallbackNotice.tradeDate }}
          </span>
        </div>
      </div>

      <div class="top-actions">
        <div v-if="!isPreview" class="date-control">
          <el-date-picker
            v-model="query.date"
            type="date"
            value-format="YYYY-MM-DD"
            format="YYYY-MM-DD"
            :clearable="false"
            :editable="false"
            class="concept-date-picker"
            placeholder="选择日期"
          />
        </div>

        <div class="segmented" role="group" aria-label="板块多日周期">
          <button
            v-for="opt in windowOptions"
            :key="opt"
            type="button"
            class="seg-btn"
            :class="{ active: query.window === opt }"
            @click="query.window = opt"
          >
            {{ opt }}
          </button>
        </div>

        <div class="segmented" role="group" aria-label="视图切换">
          <button
            type="button"
            class="seg-btn"
            :class="{ active: viewMode === 'table' }"
            @click="viewMode = 'table'"
          >
            榜单
          </button>
          <button
            type="button"
            class="seg-btn"
            :class="{ active: viewMode === 'heatmap' }"
            @click="viewMode = 'heatmap'"
          >
            热力
          </button>
        </div>

        <el-button
          v-if="!isPreview"
          class="action-btn"
          :loading="loading"
          @click="handleRefresh"
        >
          <el-icon v-if="!loading"><Refresh /></el-icon>
          刷新
        </el-button>

        <el-button
          v-if="!isPreview"
          class="action-btn"
          @click="goLatest"
        >
          返回最新
        </el-button>
      </div>
    </header>

    <!-- 市场宽度总览 -->
    <section class="overview-grid">
      <article class="overview-card overview-card--wide">
        <div class="ov-label">
          <span>概念涨跌分布（共 <strong class="ov-strong num">{{ summary.totalCount }}</strong> 个）</span>
          <span class="ov-muted num">上涨占比 {{ summary.upRatio }}%</span>
        </div>
        <div class="breadth-bar" role="img" :aria-label="`上涨${summary.upCount}个，下跌${summary.downCount}个`">
          <div class="breadth-up" :style="{ width: `${summary.upBarPct}%` }"></div>
          <div class="breadth-down" :style="{ width: `${summary.downBarPct}%` }"></div>
        </div>
        <div class="breadth-legend num">
          <span class="rise">上涨 {{ summary.upCount }} 个（{{ summary.upRatio }}%）</span>
          <span class="fall">下跌 {{ summary.downCount }} 个（{{ summary.downRatio }}%）</span>
        </div>
      </article>

      <article class="overview-card">
        <div class="ov-label">
          <span>{{ windowChangeLabel }}均值</span>
          <span class="ov-muted">等权统计</span>
        </div>
        <div class="ov-value num" :class="valueClass(summary.avgChange)">
          {{ fmtSigned(summary.avgChange, 2) }}<span class="ov-unit">%</span>
        </div>
        <div class="ov-sub">全部 {{ summary.totalCount }} 个概念等权均值</div>
      </article>

      <article class="overview-card">
        <div class="ov-label">
          <span>{{ windowFlowLabel }} &gt; 0</span>
          <span class="ov-muted">统计口径</span>
        </div>
        <div class="ov-value num accent-text">
          {{ summary.inflowCount }}<span class="ov-unit">/ {{ summary.totalCount }}</span>
        </div>
        <div class="ov-sub num">占概念总数 {{ summary.inflowRatio }}%</div>
      </article>

      <article class="overview-card">
        <div class="ov-label">
          <span>含涨停概念</span>
          <span class="ov-muted">当日口径</span>
        </div>
        <div class="ov-value num rise">
          {{ summary.ztBoardCount }}<span class="ov-unit">个</span>
        </div>
        <div class="ov-sub">{{ summary.topZtSummary }}</div>
      </article>
    </section>

    <!-- 三项极值速览 -->
    <section v-if="spotlights.length" class="spotlight-strip">
      <button
        v-for="spot in spotlights"
        :key="spot.key"
        type="button"
        class="spot-card"
        :class="`spot-card--${spot.tone}`"
        @click="openSectorDrawer(spot.item)"
      >
        <div class="spot-left">
          <span class="spot-tag">{{ spot.label }}</span>
          <span class="spot-name">{{ spot.item.name }}</span>
          <span class="spot-meta num">{{ spot.meta }}</span>
        </div>
        <div class="spot-right num">
          <div class="spot-num" :class="spot.primaryClass">{{ spot.primaryText }}</div>
          <div class="spot-sub" :class="spot.secondaryClass">{{ spot.secondaryText }}</div>
        </div>
      </button>
    </section>

    <!-- 主工作台面板 -->
    <section class="panel" v-loading="loading">
      <div class="toolbar">
        <div class="filter-chips" role="group" aria-label="快速筛选">
          <button
            v-for="chip in filterChips"
            :key="chip.key"
            type="button"
            class="chip"
            :class="{ active: activeFilter === chip.key }"
            @click="selectFilter(chip.key)"
          >
            <span>{{ chip.label }}</span>
            <span class="chip-count num">{{ chip.count }}</span>
          </button>
        </div>

        <div class="toolbar-right">
          <el-input
            v-model="searchKeyword"
            placeholder="搜索板块名称 / 代码 / 成分股…"
            clearable
            class="search-input"
            @input="currentPage = 1"
          >
            <template #prefix>
              <el-icon><Search /></el-icon>
            </template>
          </el-input>
        </div>
      </div>

      <!-- 精密榜单视图 -->
      <div v-show="viewMode === 'table'" class="table-wrap">
        <table class="concept-table">
          <thead>
            <tr>
              <th class="col-rank center">#</th>
              <th class="col-name">板块名称</th>
              <th class="col-chg right sortable" :class="{ sorted: activeSortKey === 'change' }" @click="handleSort('change')">
                <span>{{ windowChangeLabel }}</span>
                <span class="sort-arrow">{{ sortArrow('change') }}</span>
              </th>
              <th class="col-ref right">{{ refColumns.aLabel }}</th>
              <th class="col-ref right">{{ refColumns.bLabel }}</th>
              <th class="col-breadth">涨跌分布</th>
              <th class="col-limit center sortable" :class="{ sorted: activeSortKey === 'limitUpCount' }" @click="handleSort('limitUpCount')">
                <span>涨停</span>
                <span class="sort-arrow">{{ sortArrow('limitUpCount') }}</span>
              </th>
              <th class="col-stocks">领涨 / 领跌</th>
              <th class="col-flow right sortable" :class="{ sorted: activeSortKey === 'fundFlow' }" @click="handleSort('fundFlow')">
                <span>{{ windowFlowLabel }}</span>
                <span class="sort-arrow">{{ sortArrow('fundFlow') }}</span>
              </th>
              <th class="col-turnover right sortable" :class="{ sorted: activeSortKey === 'turnover' }" @click="handleSort('turnover')">
                <span>成交额</span>
                <span class="sort-arrow">{{ sortArrow('turnover') }}</span>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="!loading && pagedList.length === 0">
              <td colspan="10" class="empty-cell">无匹配概念板块</td>
            </tr>
            <tr
              v-for="(row, idx) in pagedList"
              :key="row.code"
              class="data-row"
              @click="openSectorDrawer(row)"
            >
              <td class="center">
                <span class="rank-num num" :class="{ top: getRowRank(idx) <= 3 }">
                  {{ getRowRank(idx) }}
                </span>
              </td>
              <td>
                <div class="board-cell">
                  <span class="board-name">{{ row.name }}</span>
                  <span class="board-code num">{{ row.code }}</span>
                </div>
              </td>
              <td class="right">
                <span class="chg-pill num" :class="valueClass(getWindowChange(row))">
                  <svg
                    v-if="getWindowChange(row) > 0"
                    class="trend-arrow-svg"
                    viewBox="0 0 24 24"
                    width="14"
                    height="14"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2.4"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    aria-hidden="true"
                  >
                    <polyline points="3 17 9 11 13 15 21 7" />
                    <polyline points="15 7 21 7 21 13" />
                  </svg>
                  <svg
                    v-else-if="getWindowChange(row) < 0"
                    class="trend-arrow-svg"
                    viewBox="0 0 24 24"
                    width="14"
                    height="14"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2.4"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    aria-hidden="true"
                  >
                    <polyline points="3 7 9 13 13 9 21 17" />
                    <polyline points="15 17 21 17 21 11" />
                  </svg>
                  <svg
                    v-else
                    class="trend-arrow-svg"
                    viewBox="0 0 24 24"
                    width="14"
                    height="14"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2.4"
                    stroke-linecap="round"
                    aria-hidden="true"
                  >
                    <line x1="5" y1="12" x2="19" y2="12" />
                  </svg>
                  <span>{{ fmtSigned(getWindowChange(row), 2) }}%</span>
                </span>
              </td>
              <td class="right num ref-cell" :class="valueClass(row[refColumns.aField])">
                {{ fmtSigned(row[refColumns.aField], 2) }}%
              </td>
              <td class="right num ref-cell" :class="valueClass(row[refColumns.bField])">
                {{ fmtSigned(row[refColumns.bField], 2) }}%
              </td>
              <td>
                <div class="mini-breadth">
                  <div class="mini-breadth-nums num">
                    <span class="rise">{{ row.upCount }}涨</span>
                    <span class="fall">{{ row.downCount }}跌</span>
                  </div>
                  <div class="mini-track">
                    <div class="mini-up" :style="{ width: `${getUpBarWidth(row)}%` }"></div>
                    <div class="mini-dn"></div>
                  </div>
                </div>
              </td>
              <td class="center">
                <span v-if="row.limitUpCount > 0" class="zt-badge num">{{ row.limitUpCount }}</span>
                <span v-else class="neutral">—</span>
              </td>
              <td>
                <div class="pair-stocks">
                  <button
                    v-if="row.leaderStocks[0]"
                    type="button"
                    class="stock-line"
                    title="点击查看个股详情"
                    @click.stop="openStockDetail(row.leaderStocks[0])"
                  >
                    <span class="dot-role lead">领</span>
                    <span class="stk-name">{{ row.leaderStocks[0].name }}</span>
                    <span class="stk-pct num" :class="valueClass(row.leaderStocks[0].changePct)">
                      {{ fmtSigned(row.leaderStocks[0].changePct, 2) }}%
                    </span>
                  </button>
                  <div v-else class="stock-line neutral">
                    <span class="dot-role lead">领</span><span>--</span>
                  </div>
                  <button
                    v-if="row.laggardStocks[0]"
                    type="button"
                    class="stock-line"
                    title="点击查看个股详情"
                    @click.stop="openStockDetail(row.laggardStocks[0])"
                  >
                    <span class="dot-role lag">跌</span>
                    <span class="stk-name">{{ row.laggardStocks[0].name }}</span>
                    <span class="stk-pct num" :class="valueClass(row.laggardStocks[0].changePct)">
                      {{ fmtSigned(row.laggardStocks[0].changePct, 2) }}%
                    </span>
                  </button>
                  <div v-else class="stock-line neutral">
                    <span class="dot-role lag">跌</span><span>--</span>
                  </div>
                </div>
              </td>
              <td class="right">
                <div class="flow-cell">
                  <span class="flow-val num" :class="valueClass(row.fundFlow)">
                    {{ fmtFlow(row.fundFlow) }}
                  </span>
                  <div class="flow-bar-track">
                    <div
                      class="flow-bar-fill"
                      :class="row.fundFlow >= 0 ? 'rise-fill' : 'fall-fill'"
                      :style="{ width: `${getFlowBarWidth(row.fundFlow)}%` }"
                    ></div>
                  </div>
                </div>
              </td>
              <td class="right num neutral">
                {{ fmtTurnover(row.turnover) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 热力瓷砖视图 -->
      <div v-show="viewMode === 'heatmap'" class="heatmap-wrap">
        <div v-if="!loading && pagedList.length === 0" class="empty-cell heatmap-empty">
          无匹配概念板块
        </div>
        <div
          v-for="row in pagedList"
          :key="`tile-${row.code}`"
          class="tile"
          :class="tileToneClass(getWindowChange(row))"
          :style="tileBgStyle(getWindowChange(row))"
          @click="openSectorDrawer(row)"
        >
          <div class="tile-top">
            <span class="tile-name">{{ row.name }}</span>
            <span v-if="row.limitUpCount > 0" class="zt-badge num">{{ row.limitUpCount }}涨停</span>
          </div>
          <div class="tile-pct num" :class="valueClass(getWindowChange(row))">
            <svg
              v-if="getWindowChange(row) > 0"
              class="trend-arrow-svg"
              viewBox="0 0 24 24"
              width="16"
              height="16"
              fill="none"
              stroke="currentColor"
              stroke-width="2.4"
              stroke-linecap="round"
              stroke-linejoin="round"
              aria-hidden="true"
            >
              <polyline points="3 17 9 11 13 15 21 7" />
              <polyline points="15 7 21 7 21 13" />
            </svg>
            <svg
              v-else-if="getWindowChange(row) < 0"
              class="trend-arrow-svg"
              viewBox="0 0 24 24"
              width="16"
              height="16"
              fill="none"
              stroke="currentColor"
              stroke-width="2.4"
              stroke-linecap="round"
              stroke-linejoin="round"
              aria-hidden="true"
            >
              <polyline points="3 7 9 13 13 9 21 17" />
              <polyline points="15 17 21 17 21 11" />
            </svg>
            <svg
              v-else
              class="trend-arrow-svg"
              viewBox="0 0 24 24"
              width="16"
              height="16"
              fill="none"
              stroke="currentColor"
              stroke-width="2.4"
              stroke-linecap="round"
              aria-hidden="true"
            >
              <line x1="5" y1="12" x2="19" y2="12" />
            </svg>
            <span>{{ fmtSigned(getWindowChange(row), 2) }}%</span>
          </div>
          <div class="tile-bottom num">
            <span class="tile-lead">
              {{ row.leaderStocks[0] ? `${row.leaderStocks[0].name} ${fmtSigned(row.leaderStocks[0].changePct, 2)}%` : `${row.upCount}涨/${row.downCount}跌` }}
            </span>
            <span :class="valueClass(row.fundFlow)">{{ fmtFlow(row.fundFlow) }}</span>
          </div>
        </div>
      </div>

      <!-- 底部脚注与分页 -->
      <div class="table-footer">
        <span class="footer-note">数据来源：概念板块归档 · 数据仅供客观统计展示，不构成投资建议</span>
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="filteredList.length"
          layout="total, sizes, prev, pager, next"
          background
          size="small"
        />
      </div>
    </section>

    <!-- 右侧详情抽屉 -->
    <ThemeConceptDrawer
      v-model:visible="drawerVisible"
      :sector="selectedSector"
      :trade-date="effectiveTradeDate"
    />
  </div>
</template>

<script setup>
import { ref, computed, watch, inject, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, Search } from '@element-plus/icons-vue'
import ThemeConceptDrawer from '@/components/theme/ThemeConceptDrawer.vue'
import { getSectorsRealtime } from '@/api/hotSectors'
import { isRequestCanceled } from '@/utils/request'
import { getLatestDate } from '@/utils/dateDefaults'
import { normalizeStockCode } from '@/utils/stockUtils'

defineProps({
  isPreview: {
    type: Boolean,
    default: false,
  },
})

const openStockDiagnosis = inject('openStockDiagnosis', null)

const DEFAULT_PAGE_SIZE = 20
const LEADER_LAGGARD_DISPLAY_COUNT = 2
const windowOptions = ['今日', '5日', '10日']

const query = ref({
  date: getLatestDate(),
  window: '今日',
})

const loading = ref(false)
const viewMode = ref('table')
const activeFilter = ref('all')
const searchKeyword = ref('')
const currentPage = ref(1)
const pageSize = ref(DEFAULT_PAGE_SIZE)
const lastUpdateTime = ref('--')
const effectiveTradeDate = ref('')

const drawerVisible = ref(false)
const selectedSector = ref(null)

const apiItems = ref([])
const sortKey = ref('')
const sortOrder = ref('desc')
const fallbackNotice = ref(null)
let skipNextDateWatch = false

watch(() => query.value.date, (newVal, oldVal) => {
  if (skipNextDateWatch) {
    skipNextDateWatch = false
    return
  }
  if (newVal && newVal !== oldVal) {
    currentPage.value = 1
    sortKey.value = ''
    handleRefresh()
  }
})

watch(() => query.value.window, () => {
  currentPage.value = 1
  sortKey.value = ''
})

watch(pageSize, () => {
  currentPage.value = 1
})

const windowChangeLabel = computed(() => {
  const map = { '今日': '今日涨幅', '5日': '5日涨幅', '10日': '10日涨幅' }
  return map[query.value.window] || '今日涨幅'
})

const windowFlowLabel = computed(() => {
  const map = { '今日': '主力净额', '5日': '5日净额', '10日': '10日净额' }
  return map[query.value.window] || '主力净额'
})

const windowFlowField = computed(() => {
  const map = { '今日': 'netMoneyFlow', '5日': 'fiveDayFlow', '10日': 'tenDayFlow' }
  return map[query.value.window] || 'netMoneyFlow'
})

const refColumns = computed(() => {
  if (query.value.window === '5日') {
    return { aLabel: '今日涨幅', aField: 'changePct', bLabel: '10日涨幅', bField: 'tenDayChange' }
  }
  if (query.value.window === '10日') {
    return { aLabel: '今日涨幅', aField: 'changePct', bLabel: '5日涨幅', bField: 'fiveDayChange' }
  }
  return { aLabel: '5日涨幅', aField: 'fiveDayChange', bLabel: '10日涨幅', bField: 'tenDayChange' }
})

const activeSortKey = computed(() => sortKey.value || 'change')

function getWindowChange(row) {
  if (query.value.window === '5日') return row.fiveDayChange
  if (query.value.window === '10日') return row.tenDayChange
  return row.changePct
}

function extractStockList(item, listKey, singleName, singleChange, singleCode) {
  let stocks = (item[listKey] || []).map((s) => ({
    name: s.name,
    changePct: Number(s.changePct) || 0,
    code: s.code || '',
  }))
  if (stocks.length === 0 && singleName) {
    stocks = [{
      name: singleName,
      changePct: Number(singleChange) || 0,
      code: singleCode || '',
    }]
  }
  return stocks
}

function pickLeaderStocks(stocks) {
  const sorted = [...stocks].sort((a, b) => b.changePct - a.changePct)
  const ups = sorted.filter((s) => s.changePct > 0)
  if (ups.length) {
    const limit = sorted.length > 1
      ? Math.min(LEADER_LAGGARD_DISPLAY_COUNT, ups.length, sorted.length - 1)
      : 1
    return ups.slice(0, Math.max(limit, 1))
  }
  return sorted.slice(0, sorted.length ? 1 : 0)
}

function pickLaggardStocks(stocks, leaderNames) {
  return [...stocks]
    .filter((s) => s.name && !leaderNames.has(s.name))
    .sort((a, b) => a.changePct - b.changePct)
    .slice(0, LEADER_LAGGARD_DISPLAY_COUNT)
}

function mapApiItem(item) {
  const flowField = windowFlowField.value
  const leaderList = extractStockList(item, 'leaderStocks', item.leaderStock, item.leaderChange, item.leaderCode)
  let laggardList = extractStockList(item, 'laggardStocks', item.laggardStock, item.laggardChange, item.laggardCode)
  if (item.laggardStock) {
    const single = {
      name: item.laggardStock,
      changePct: Number(item.laggardChange) || 0,
      code: item.laggardCode || '',
    }
    const existing = laggardList.find((s) => s.name === single.name)
    if (!existing) {
      laggardList = [...laggardList, single]
    } else if (!existing.changePct && single.changePct) {
      existing.changePct = single.changePct
    }
  }
  const stockMap = new Map()
  ;[...leaderList, ...laggardList].forEach((s) => {
    if (s.name && !stockMap.has(s.name)) stockMap.set(s.name, s)
  })
  const mergedStocks = [...stockMap.values()]
  const leaderStocks = pickLeaderStocks(mergedStocks)
  const leaderNames = new Set(leaderStocks.map((s) => s.name))
  const laggardStocks = pickLaggardStocks(mergedStocks, leaderNames)

  return {
    name: item.sectorName || '',
    code: item.sectorCode || '',
    changePct: Number(item.changePct) || 0,
    fiveDayChange: Number(item.fiveDayChange) || 0,
    tenDayChange: Number(item.tenDayChange) || 0,
    upCount: Number(item.upCount) || 0,
    downCount: Number(item.downCount) || 0,
    limitUpCount: Number(item.limitUpCount) || 0,
    netMoneyFlow: Number(item.netMoneyFlow) || 0,
    fiveDayFlow: Number(item.fiveDayFlow) || 0,
    tenDayFlow: Number(item.tenDayFlow) || 0,
    turnover: Number(item.turnover) || 0,
    leaderStocks,
    laggardStocks,
    fundFlow: Number(item[flowField]) || 0,
  }
}

const mappedRows = computed(() => (apiItems.value || []).map(mapApiItem))

function getSortValue(row, key) {
  if (key === 'change') return getWindowChange(row)
  if (key === 'limitUpCount') return row.limitUpCount
  if (key === 'fundFlow') return row.fundFlow
  if (key === 'turnover') return row.turnover
  return 0
}

const filterChips = computed(() => {
  const rows = mappedRows.value
  return [
    { key: 'all', label: '全部', count: rows.length },
    { key: 'up', label: '上涨', count: rows.filter((r) => getWindowChange(r) > 0).length },
    { key: 'down', label: '下跌', count: rows.filter((r) => getWindowChange(r) < 0).length },
    { key: 'zt', label: '含涨停', count: rows.filter((r) => r.limitUpCount > 0).length },
    { key: 'inflow', label: '净额 > 0', count: rows.filter((r) => r.fundFlow > 0).length },
  ]
})

const filteredList = computed(() => {
  const kw = searchKeyword.value.trim().toLowerCase()
  const key = activeSortKey.value
  const dir = sortOrder.value === 'asc' ? 1 : -1

  const filtered = mappedRows.value.filter((row) => {
    const chg = getWindowChange(row)
    if (activeFilter.value === 'up' && chg <= 0) return false
    if (activeFilter.value === 'down' && chg >= 0) return false
    if (activeFilter.value === 'zt' && row.limitUpCount <= 0) return false
    if (activeFilter.value === 'inflow' && row.fundFlow <= 0) return false
    if (kw) {
      const stkText = [...row.leaderStocks, ...row.laggardStocks].map((s) => `${s.name} ${s.code}`).join(' ')
      const haystack = `${row.name} ${row.code} ${stkText}`.toLowerCase()
      if (!haystack.includes(kw)) return false
    }
    return true
  })

  return [...filtered].sort((a, b) => (getSortValue(a, key) - getSortValue(b, key)) * dir)
})

const pagedList = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return filteredList.value.slice(start, start + pageSize.value)
})

const maxAbsFlow = computed(() => {
  if (!filteredList.value.length) return 1
  return Math.max(1, ...filteredList.value.map((r) => Math.abs(r.fundFlow)))
})

const maxAbsChange = computed(() => {
  if (!filteredList.value.length) return 1
  return Math.max(1, ...filteredList.value.map((r) => Math.abs(getWindowChange(r))))
})

const summary = computed(() => {
  const list = mappedRows.value
  const totalCount = list.length
  const upCount = list.filter((item) => getWindowChange(item) > 0).length
  const downCount = list.filter((item) => getWindowChange(item) < 0).length
  const inflowCount = list.filter((item) => item.fundFlow > 0).length
  const avgChange = totalCount > 0
    ? list.reduce((sum, item) => sum + getWindowChange(item), 0) / totalCount
    : 0

  const ztBoards = list.filter((item) => item.limitUpCount > 0).sort((a, b) => b.limitUpCount - a.limitUpCount)
  const topZtSummary = ztBoards.length
    ? ztBoards.slice(0, 2).map((b) => `${b.name}(${b.limitUpCount})`).join(' · ')
    : '暂无涨停记录'

  const upRatio = totalCount > 0 ? ((upCount / totalCount) * 100).toFixed(1) : '0.0'
  const downRatio = totalCount > 0 ? ((downCount / totalCount) * 100).toFixed(1) : '0.0'
  const inflowRatio = totalCount > 0 ? ((inflowCount / totalCount) * 100).toFixed(1) : '0.0'

  return {
    totalCount,
    upCount,
    downCount,
    inflowCount,
    avgChange: +avgChange.toFixed(2),
    upRatio,
    downRatio,
    inflowRatio,
    upBarPct: totalCount > 0 ? Math.max(upCount > 0 ? 2 : 0, (upCount / totalCount) * 100) : 0,
    downBarPct: totalCount > 0 ? (downCount / totalCount) * 100 : 0,
    ztBoardCount: ztBoards.length,
    topZtSummary,
  }
})

const spotlights = computed(() => {
  const list = mappedRows.value
  if (!list.length) return []

  const topRise = [...list].sort((a, b) => getWindowChange(b) - getWindowChange(a))[0]
  const topFlow = [...list].sort((a, b) => b.fundFlow - a.fundFlow)[0]
  const topFall = [...list].sort((a, b) => getWindowChange(a) - getWindowChange(b))[0]

  return [
    {
      key: 'rise',
      label: '涨幅居首',
      tone: 'rise',
      item: topRise,
      meta: topRise.leaderStocks[0]
        ? `领涨 ${topRise.leaderStocks[0].name} ${fmtSigned(topRise.leaderStocks[0].changePct, 2)}% · 涨停 ${topRise.limitUpCount}`
        : `${topRise.upCount}涨 / ${topRise.downCount}跌`,
      primaryText: `${fmtSigned(getWindowChange(topRise), 2)}%`,
      primaryClass: valueClass(getWindowChange(topRise)),
      secondaryText: `净额 ${fmtFlow(topRise.fundFlow)}`,
      secondaryClass: 'neutral',
    },
    {
      key: 'flow',
      label: `${windowFlowLabel.value}居首`,
      tone: 'accent',
      item: topFlow,
      meta: topFlow.leaderStocks[0]
        ? `领涨 ${topFlow.leaderStocks[0].name} ${fmtSigned(topFlow.leaderStocks[0].changePct, 2)}% · 涨停 ${topFlow.limitUpCount}`
        : `${topFlow.upCount}涨 / ${topFlow.downCount}跌`,
      primaryText: fmtFlow(topFlow.fundFlow),
      primaryClass: valueClass(topFlow.fundFlow),
      secondaryText: `涨幅 ${fmtSigned(getWindowChange(topFlow), 2)}%`,
      secondaryClass: valueClass(getWindowChange(topFlow)),
    },
    {
      key: 'fall',
      label: '跌幅居首',
      tone: 'fall',
      item: topFall,
      meta: topFall.laggardStocks[0]
        ? `领跌 ${topFall.laggardStocks[0].name} ${fmtSigned(topFall.laggardStocks[0].changePct, 2)}% · ${topFall.upCount}涨/${topFall.downCount}跌`
        : `${topFall.upCount}涨 / ${topFall.downCount}跌`,
      primaryText: `${fmtSigned(getWindowChange(topFall), 2)}%`,
      primaryClass: valueClass(getWindowChange(topFall)),
      secondaryText: `净额 ${fmtFlow(topFall.fundFlow)}`,
      secondaryClass: valueClass(topFall.fundFlow),
    },
  ]
})

function selectFilter(key) {
  activeFilter.value = key
  currentPage.value = 1
}

function handleSort(key) {
  if (sortKey.value === key) {
    sortOrder.value = sortOrder.value === 'asc' ? 'desc' : 'asc'
  } else {
    sortKey.value = key
    sortOrder.value = 'desc'
  }
  currentPage.value = 1
}

function sortArrow(key) {
  if (activeSortKey.value !== key) return '↕'
  return sortOrder.value === 'desc' ? '↓' : '↑'
}

function getRowRank(idx) {
  return (currentPage.value - 1) * pageSize.value + idx + 1
}

function getUpBarWidth(row) {
  const total = row.upCount + row.downCount
  if (total <= 0) return 0
  return Math.round((row.upCount / total) * 100)
}

function getFlowBarWidth(val) {
  const abs = Math.abs(Number(val) || 0)
  if (abs <= 0) return 0
  return Math.max(6, Math.round((abs / maxAbsFlow.value) * 100))
}

function tileToneClass(chg) {
  if (chg > 0) return 'tile--rise'
  if (chg < 0) return 'tile--fall'
  return 'tile--flat'
}

function tileBgStyle(chg) {
  const ratio = Math.min(1, Math.abs(chg) / maxAbsChange.value)
  const pct = Math.round(7 + ratio * 16)
  if (chg > 0) {
    return { background: `color-mix(in srgb, var(--color-rise) ${pct}%, var(--card-bg-color))` }
  }
  if (chg < 0) {
    return { background: `color-mix(in srgb, var(--color-fall) ${pct}%, var(--card-bg-color))` }
  }
  return { background: 'var(--surface-muted-bg)' }
}

function openSectorDrawer(row) {
  selectedSector.value = row
  drawerVisible.value = true
}

function openStockDetail(stock) {
  const code = normalizeStockCode(stock?.code)
  if (!code || typeof openStockDiagnosis !== 'function') return
  openStockDiagnosis(code, stock?.name || '')
}

function handleRefresh() {
  const isPreview = Boolean(window.__PREVIEW_MODE__)
  if (!isPreview && (window.__LOGGING_OUT__ || !localStorage.getItem('auth_token'))) {
    return
  }
  loading.value = true
  const today = getLatestDate()
  const useDb = query.value.date && query.value.date !== today

  getSectorsRealtime({
    window: query.value.window,
    trade_date: useDb ? query.value.date : undefined,
    page_size: 1000,
    from_db: useDb,
  })
    .then((res) => {
      if (res && res.success && res.data) {
        const items = res.data.items || []
        apiItems.value = items
        effectiveTradeDate.value = res.data.tradeDate || query.value.date
        lastUpdateTime.value = new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })

        if (res.data.isFallback && res.data.tradeDate) {
          fallbackNotice.value = {
            requestedDate: res.data.requestedDate || today,
            tradeDate: res.data.tradeDate,
          }
          if (query.value.date !== res.data.tradeDate) {
            skipNextDateWatch = true
            query.value.date = res.data.tradeDate
          }
        } else {
          fallbackNotice.value = null
        }

        if (!isPreview && items.length === 0 && useDb) {
          ElMessage.warning(`${query.value.date} 暂无概念板块归档数据`)
        }
      } else {
        fallbackNotice.value = null
        ElMessage.warning(res?.message || '暂无数据')
        apiItems.value = []
      }
    })
    .catch((err) => {
      if (isRequestCanceled(err)) return
      console.error('获取概念板块数据失败:', err)
      ElMessage.warning('获取数据失败，请检查后端服务')
      apiItems.value = []
    })
    .finally(() => {
      loading.value = false
    })
}

function goLatest() {
  fallbackNotice.value = null
  const today = getLatestDate()
  if (query.value.date !== today) {
    skipNextDateWatch = true
    query.value.date = today
  }
  handleRefresh()
}

function fmtSigned(value, digits = 2) {
  if (value == null || value === '') return '--'
  const number = Number(value)
  if (!Number.isFinite(number)) return '--'
  const formatted = number.toLocaleString('zh-CN', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })
  return `${number > 0 ? '+' : ''}${formatted}`
}

function fmtFlow(value) {
  if (value == null || value === '') return '--'
  const num = Number(value)
  if (!Number.isFinite(num)) return '--'
  const yi = num / 1e8
  return `${yi > 0 ? '+' : ''}${yi.toFixed(2)}亿`
}

function fmtTurnover(value) {
  if (value == null || value === '') return '--'
  const num = Number(value)
  if (!Number.isFinite(num) || num < 0) return '--'
  return `${(num / 1e8).toFixed(1)}亿`
}

function valueClass(value) {
  const n = Number(value)
  if (!Number.isFinite(n) || n === 0) return 'neutral'
  return n > 0 ? 'rise' : 'fall'
}

onMounted(() => {
  query.value.date = getLatestDate()
  handleRefresh()
})
</script>

<style scoped>
.theme-concept-page {
  flex-shrink: 0;
  min-height: auto;
  padding: 20px 24px 36px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  font-family: var(--font-family-sans);
  display: flex;
  flex-direction: column;
  gap: 16px;
  box-sizing: border-box;
}

.num { font-variant-numeric: tabular-nums; }
.rise { color: var(--color-rise); }
.fall { color: var(--color-fall); }
.neutral { color: var(--text-color-secondary); }
.accent-text { color: var(--el-color-primary); }
.center { text-align: center; }
.right { text-align: right; }

/* ── 页头 ── */
.page-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.title-group {
  display: flex;
  align-items: baseline;
  gap: 12px;
  flex-wrap: wrap;
}

.page-title {
  margin: 0;
  font-size: 22px;
  font-weight: 700;
  letter-spacing: -0.02em;
  display: inline-flex;
  align-items: center;
  gap: 10px;
}

.title-bar {
  width: 6px;
  height: 20px;
  border-radius: 3px;
  background: var(--el-color-primary);
  display: inline-block;
}

.meta-line {
  font-size: 12px;
  color: var(--text-color-secondary);
  display: inline-flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.fallback-pill {
  display: inline-flex;
  align-items: center;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: var(--el-color-warning);
  background: color-mix(in srgb, var(--el-color-warning) 12%, transparent);
  border: 1px solid color-mix(in srgb, var(--el-color-warning) 32%, transparent);
}

.top-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.concept-date-picker {
  width: 142px;
}

.concept-date-picker :deep(.el-input__wrapper) {
  height: 36px;
  background: var(--card-bg-color);
  border: 1px solid var(--el-border-color-light);
  box-shadow: none;
  border-radius: 8px;
}

.concept-date-picker :deep(.el-input__inner) {
  color: var(--text-color-primary);
  font-size: 13px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.segmented {
  display: inline-flex;
  align-items: center;
  height: 36px;
  padding: 3px;
  border-radius: 8px;
  background: var(--card-bg-color);
  border: 1px solid var(--el-border-color-light);
  gap: 2px;
}

.seg-btn {
  height: 28px;
  padding: 0 12px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--text-color-secondary);
  font-family: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.16s ease;
}

.seg-btn:hover { color: var(--text-color-primary); }

.seg-btn.active {
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  box-shadow: 0 0 0 1px var(--el-color-primary-light-7) inset;
}

.action-btn {
  height: 36px;
  padding: 0 14px;
  border-radius: 8px;
  border: 1px solid var(--el-border-color-light);
  background: var(--card-bg-color);
  color: var(--text-color-regular);
  font-size: 13px;
  font-weight: 600;
}

.action-btn:hover {
  border-color: var(--el-color-primary-light-5);
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
}

/* ── 市场宽度总览 ── */
.overview-grid {
  display: grid;
  grid-template-columns: 1.5fr 1fr 1fr 1fr;
  gap: 12px;
}

.overview-card {
  background: var(--card-bg-color);
  border: 1px solid var(--el-border-color-light);
  border-radius: 10px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 8px;
  min-width: 0;
}

.ov-label {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-color-secondary);
}

.ov-strong { color: var(--text-color-primary); }
.ov-muted { font-size: 12px; color: var(--text-color-secondary); font-weight: 500; }

.ov-value {
  font-size: 24px;
  font-weight: 700;
  line-height: 1.15;
  letter-spacing: -0.02em;
}

.ov-unit {
  font-size: 12px;
  font-weight: 500;
  color: var(--text-color-secondary);
  margin-left: 3px;
}

.ov-sub {
  font-size: 12px;
  color: var(--text-color-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.breadth-bar {
  height: 8px;
  width: 100%;
  border-radius: 999px;
  background: var(--surface-muted-bg);
  border: 1px solid var(--el-border-color-lighter);
  overflow: hidden;
  display: flex;
}

.breadth-up {
  height: 100%;
  background: var(--color-rise);
  transition: width 0.3s ease;
}

.breadth-down {
  height: 100%;
  background: var(--color-fall);
  opacity: 0.78;
  transition: width 0.3s ease;
}

.breadth-legend {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  font-weight: 600;
}

/* ── 三项极值速览 ── */
.spotlight-strip {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.spot-card {
  width: 100%;
  text-align: left;
  font-family: inherit;
  background: var(--card-bg-color);
  border: 1px solid var(--el-border-color-light);
  border-radius: 10px;
  padding: 12px 16px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  cursor: pointer;
  position: relative;
  overflow: hidden;
  transition: border-color 0.16s ease, background 0.16s ease, transform 0.16s ease;
}

.spot-card::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 3px;
}

.spot-card--rise::before { background: var(--color-rise); }
.spot-card--accent::before { background: var(--el-color-primary); }
.spot-card--fall::before { background: var(--color-fall); }

.spot-card:hover {
  border-color: var(--el-color-primary-light-5);
  background: var(--surface-muted-bg);
  transform: translateY(-1px);
}

.spot-left {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.spot-tag { font-size: 12px; color: var(--text-color-secondary); font-weight: 600; }

.spot-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-color-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.spot-meta {
  font-size: 12px;
  color: var(--text-color-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.spot-right { text-align: right; flex-shrink: 0; }
.spot-num { font-size: 18px; font-weight: 700; line-height: 1.2; }
.spot-sub { font-size: 12px; margin-top: 2px; }

/* ── 主工作台面板 ── */
.panel {
  background: var(--card-bg-color);
  border: 1px solid var(--el-border-color-light);
  border-radius: 12px;
  overflow: hidden;
}

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 12px 16px;
  background: var(--surface-muted-bg);
  border-bottom: 1px solid var(--el-border-color-light);
}

.filter-chips {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.chip {
  height: 30px;
  padding: 0 12px;
  border-radius: 999px;
  border: 1px solid var(--el-border-color-light);
  background: var(--card-bg-color);
  color: var(--text-color-regular);
  font-family: inherit;
  font-size: 12px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  cursor: pointer;
  transition: all 0.16s ease;
}

.chip:hover {
  border-color: var(--el-color-primary-light-5);
  color: var(--text-color-primary);
}

.chip.active {
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border-color: var(--el-color-primary-light-7);
}

.chip-count {
  font-size: 12px;
  opacity: 0.72;
}

.search-input {
  width: 240px;
}

.search-input :deep(.el-input__wrapper) {
  height: 32px;
  background: var(--card-bg-color);
  border: 1px solid var(--el-border-color-light);
  box-shadow: none;
  border-radius: 8px;
}

/* ── 精密表格 ── */
.table-wrap {
  width: 100%;
  overflow-x: auto;
}

.concept-table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
  min-width: 980px;
}

.concept-table thead th {
  padding: 11px 10px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-color-secondary);
  border-bottom: 1px solid var(--el-border-color-light);
  background: var(--card-bg-color);
  text-align: left;
  white-space: nowrap;
  user-select: none;
}

.concept-table thead th.right { text-align: right; }
.concept-table thead th.center { text-align: center; }
.concept-table thead th.sortable { cursor: pointer; }
.concept-table thead th.sortable:hover { color: var(--text-color-primary); }
.concept-table thead th.sorted { color: var(--el-color-primary); }

.sort-arrow {
  display: inline-block;
  margin-left: 3px;
  font-size: 12px;
  opacity: 0.5;
}
th.sorted .sort-arrow { opacity: 1; }

.data-row {
  border-bottom: 1px solid var(--el-border-color-lighter);
  cursor: pointer;
  transition: background 0.14s ease;
}

.data-row:hover { background: var(--surface-hover-bg); }
.data-row:last-child { border-bottom: none; }

.concept-table td {
  padding: 10px 10px;
  font-size: 13px;
  vertical-align: middle;
}

.col-rank { width: 44px; }
.col-name { width: 158px; }
.col-chg { width: 108px; }
.col-ref { width: 78px; }
.col-breadth { width: 104px; }
.col-limit { width: 54px; }
.col-stocks { width: 196px; }
.col-flow { width: 116px; }
.col-turnover { width: 78px; }

.rank-num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 700;
  color: var(--text-color-secondary);
}

.rank-num.top {
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
}

.board-cell {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.board-name {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-color-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.data-row:hover .board-name { color: var(--el-color-primary); }
.board-code { font-size: 12px; color: var(--text-color-secondary); }

.chg-pill {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  gap: 4px;
  padding: 3px 7px;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 700;
  white-space: nowrap;
}

.chg-pill.rise { background: color-mix(in srgb, var(--color-rise) 13%, transparent); }
.chg-pill.fall { background: color-mix(in srgb, var(--color-fall) 13%, transparent); }
.trend-arrow-svg { flex-shrink: 0; }
.ref-cell { font-size: 12px; font-weight: 600; }

.mini-breadth {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.mini-breadth-nums {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  font-weight: 600;
  line-height: 1;
}

.mini-track {
  height: 4px;
  border-radius: 999px;
  background: var(--el-border-color-lighter);
  overflow: hidden;
  display: flex;
}

.mini-up { height: 100%; background: var(--color-rise); }
.mini-dn { height: 100%; flex: 1; background: var(--color-fall); opacity: 0.72; }

.zt-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 24px;
  height: 22px;
  padding: 0 7px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 700;
  color: var(--color-rise);
  background: color-mix(in srgb, var(--color-rise) 13%, transparent);
}

.pair-stocks {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.stock-line {
  width: 100%;
  border: none;
  background: transparent;
  padding: 0;
  display: flex;
  align-items: center;
  gap: 6px;
  font-family: inherit;
  font-size: 12px;
  color: var(--text-color-regular);
  text-align: left;
  cursor: pointer;
  white-space: nowrap;
  overflow: hidden;
}

.stock-line:hover .stk-name {
  color: var(--el-color-primary);
  text-decoration: underline;
  text-underline-offset: 2px;
}

.dot-role {
  width: 16px;
  height: 16px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 700;
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.dot-role.lead {
  color: var(--color-rise);
  background: color-mix(in srgb, var(--color-rise) 14%, transparent);
}

.dot-role.lag {
  color: var(--color-fall);
  background: color-mix(in srgb, var(--color-fall) 14%, transparent);
}

.stk-name {
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
}

.stk-pct {
  font-weight: 700;
  margin-left: auto;
  flex-shrink: 0;
}

.flow-cell {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
}

.flow-val { font-size: 13px; font-weight: 700; }

.flow-bar-track {
  width: 78px;
  height: 4px;
  border-radius: 999px;
  background: var(--el-border-color-lighter);
  overflow: hidden;
  display: flex;
  justify-content: flex-end;
}

.flow-bar-fill { height: 100%; border-radius: 999px; }
.flow-bar-fill.rise-fill { background: var(--color-rise); }
.flow-bar-fill.fall-fill { background: var(--color-fall); }

/* ── 热力瓷砖视图 ── */
.heatmap-wrap {
  padding: 16px;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(195px, 1fr));
  gap: 10px;
}

.heatmap-empty {
  grid-column: 1 / -1;
}

.tile {
  border-radius: 10px;
  padding: 14px;
  border: 1px solid var(--el-border-color-light);
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 10px;
  min-height: 112px;
  cursor: pointer;
  transition: transform 0.16s ease, border-color 0.16s ease;
}

.tile:hover {
  transform: translateY(-2px);
  border-color: var(--el-color-primary-light-5);
}

.tile-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 6px;
}

.tile-name {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-color-primary);
  line-height: 1.3;
}

.tile-pct {
  font-size: 18px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.tile-bottom {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--text-color-regular);
}

.tile-lead {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* ── 底部脚注与分页 ── */
.table-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 12px 16px;
  border-top: 1px solid var(--el-border-color-light);
  background: var(--surface-muted-bg);
}

.footer-note {
  font-size: 12px;
  color: var(--text-color-secondary);
}

.empty-cell {
  text-align: center;
  padding: 36px 16px;
  font-size: 13px;
  color: var(--text-color-secondary);
}

/* ── 预览模式微调 ── */
.theme-concept-page.is-preview {
  padding: 10px 12px;
  gap: 12px;
}

@media (max-width: 1120px) {
  .overview-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .spotlight-strip { grid-template-columns: 1fr; }
}
</style>
