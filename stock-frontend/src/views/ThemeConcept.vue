<template>
  <div class="theme-concept-page" :class="{ 'is-preview': isPreview }">
    <!-- 顶部控制栏 -->
    <header class="page-header control-bar">
      <div class="control-left">
        <div v-if="!isPreview" class="control-pill date-pill">
          <span class="field-label">数据日期</span>
          <el-date-picker
            v-model="query.date"
            type="date"
            value-format="YYYY-MM-DD"
            format="YYYY-MM-DD"
            :clearable="false"
            :editable="false"
            class="base-date-picker"
            placeholder="选择日期"
          />
        </div>

        <div class="control-pill window-pill">
          <span class="field-label">板块多日涨幅</span>
          <el-segmented v-model="query.window" :options="windowOptions" class="window-switch" />
        </div>

        <el-button v-if="!isPreview" type="primary" round :loading="loading" class="action-btn" @click="handleRefresh">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>

        <el-button v-if="!isPreview" round class="action-btn soft-btn" @click="goLatest">
          返回实时数据
        </el-button>
      </div>

      <div v-if="!isPreview" class="control-right">
        <span class="info-text">
          追踪市场热门概念板块 · 数据日期:{{ query.date || '--' }} 最后更新:{{ lastUpdateTime }}
        </span>
      </div>
      <div v-else class="control-right">
        <span class="info-text">支持多日涨幅切换、搜索排序及点击板块查看成分股</span>
      </div>
    </header>

    <!-- 统计卡片区 -->
    <section class="stats-panel">
      <div class="stats-grid">
      <article class="stats-card blue">
        <div class="stats-icon-wrap">
          <el-icon :size="28"><Document /></el-icon>
        </div>
        <div class="stats-content">
          <div class="stats-label">概念总数</div>
          <div class="stats-value">{{ summary.totalCount }}<span class="stats-unit">个</span></div>
        </div>
      </article>

      <article class="stats-card red">
        <div class="stats-icon-wrap">
          <svg class="stats-trend-svg" viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <polyline points="3 17 9 11 13 15 21 7" />
            <polyline points="15 7 21 7 21 13" />
          </svg>
        </div>
        <div class="stats-content">
          <div class="stats-label">上涨概念</div>
          <div class="stats-value rise">{{ summary.upCount }}<span class="stats-unit">个</span></div>
        </div>
      </article>

      <article class="stats-card green">
        <div class="stats-icon-wrap">
          <svg class="stats-trend-svg" viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <polyline points="3 7 9 13 13 9 21 17" />
            <polyline points="15 17 21 17 21 11" />
          </svg>
        </div>
        <div class="stats-content">
          <div class="stats-label">下跌概念</div>
          <div class="stats-value fall">{{ summary.downCount }}<span class="stats-unit">个</span></div>
        </div>
      </article>

      <article class="stats-card orange">
        <div class="stats-icon-wrap">
          <el-icon :size="28"><TrendCharts /></el-icon>
        </div>
        <div class="stats-content">
          <div class="stats-label">平均涨幅</div>
          <div class="stats-value" :class="valueClass(summary.avgChange)">
            {{ fmtSigned(summary.avgChange, 2) }}<span class="stats-unit">%</span>
          </div>
        </div>
      </article>
      </div>
    </section>

    <!-- 数据表格 -->
    <section class="table-panel">
      <div class="panel-header">
        <div class="search-box">
          <el-input
            v-model="searchKeyword"
            placeholder="输入板块名称或代码..."
            clearable
            class="search-input"
            @keyup.enter="handleSearch"
          />
          <el-button type="primary" class="search-btn" @click="handleSearch">搜索</el-button>
        </div>
        <span class="search-hint">领涨股和领跌股仅显示前2只，详细请点击板块名称</span>
      </div>
      <div class="table-wrap">
        <table class="concept-table">
          <thead>
            <tr>
              <th class="col-name">板块名称</th>
              <th class="col-change sortable-th" @click="handleSort('change')">
                {{ windowChangeLabel }}
                <el-icon class="sort-icon" :class="sortIconClass('change')"><Sort /></el-icon>
              </th>
              <th class="col-updown">涨跌家数</th>
              <th class="col-limit sortable-th" @click="handleSort('limitUpCount')">
                涨停家数
                <el-icon class="sort-icon" :class="sortIconClass('limitUpCount')"><Sort /></el-icon>
              </th>
              <th class="col-leader">领涨股</th>
              <th class="col-laggard">领跌股</th>
              <th class="col-fund sortable-th" @click="handleSort('fundFlow')">
                资金流向
                <el-icon class="sort-icon" :class="sortIconClass('fundFlow')"><Sort /></el-icon>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in pagedList" :key="row.code" class="data-row">
              <td class="cell-name">
                <span class="sector-link" @click="openSectorDialog(row)">{{ row.name }}</span>
              </td>
              <td class="cell-change" :class="valueClass(getWindowChange(row))">
                <span class="change-cell-inner">
                  <svg
                    v-if="getWindowChange(row) > 0"
                    class="trend-arrow-svg"
                    viewBox="0 0 24 24"
                    width="15"
                    height="15"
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
                    width="15"
                    height="15"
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
                  <el-icon v-else class="arrow-icon"><Minus /></el-icon>
                  <span>{{ fmtSigned(getWindowChange(row), 2) }}%</span>
                </span>
              </td>
              <td class="cell-updown">
                <span class="updown-num rise">{{ row.upCount }}</span>
                <span class="updown-sep">/</span>
                <span class="updown-num fall">{{ row.downCount }}</span>
              </td>
              <td class="cell-limit" :class="Number(row.limitUpCount) > 0 ? 'rise' : 'neutral'">{{ row.limitUpCount }}</td>
              <td class="cell-leader">
                <div class="stock-tags">
                  <a
                    href="javascript:void(0)"
                    @click.prevent.stop="openStockDiagnosis?.(stock.code, stock.name)"
                    v-for="stock in row.leaderStocks"
                    :key="`${row.code}-leader-${stock.name}`"
                    class="stock-tag rise-tag stock-link"
                    style="text-decoration: none; cursor: pointer;"
                  >
                    {{ stock.name }}{{ fmtSigned(stock.changePct, 2) }}%
                  </a>
                  <span v-if="row.leaderStocks.length === 0" class="stock-empty">--</span>
                </div>
              </td>
              <td class="cell-laggard">
                <div class="stock-tags">
                  <a
                    href="javascript:void(0)"
                    @click.prevent.stop="openStockDiagnosis?.(stock.code, stock.name)"
                    v-for="stock in row.laggardStocks"
                    :key="`${row.code}-laggard-${stock.name}`"
                    class="stock-tag fall-tag stock-link"
                    style="text-decoration: none; cursor: pointer;"
                  >
                    {{ stock.name }}{{ fmtSigned(stock.changePct, 2) }}%
                  </a>
                  <span v-if="row.laggardStocks.length === 0" class="stock-empty">--</span>
                </div>
              </td>
              <td class="cell-fund" :class="valueClass(row.fundFlow)">
                {{ fmtFundFlow(row.fundFlow) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="table-pagination">
        <span class="total-text">共{{ filteredList.length }}条</span>
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[20, 50, 100]"
          :total="filteredList.length"
          layout="sizes, prev, pager, next, jumper"
          background
        />
      </div>
    </section>

    <!-- 成分股弹窗 -->
    <SectorStockDialog
      v-model:visible="dialogVisible"
      :sector-name="selectedSector.name"
      :sector-code="selectedSector.code"
    />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, inject } from 'vue'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})
import { ElMessage } from 'element-plus'
import {
  Refresh, Minus, TrendCharts,
  Document, Sort,
} from '@element-plus/icons-vue'
import SectorStockDialog from '@/components/SectorStockDialog.vue'
import { getSectorsRealtime, getSectorDates } from '@/api/hotSectors'
import { isRequestCanceled } from '@/utils/request'
import { getLatestDate, getDefaultDateRange, DEFAULT_QUERY_DAYS } from '@/utils/dateDefaults'

const PAGE_SIZE = 50

const query = ref({
  date: getLatestDate(),
  window: '今日',
})

const loading = ref(false)
const searchKeyword = ref('')
const currentPage = ref(1)
const pageSize = ref(PAGE_SIZE)
const lastUpdateTime = ref('--')

const LEADER_LAGGARD_DISPLAY_COUNT = 2

const windowChangeLabel = computed(() => {
  const map = { '今日': '今日涨幅', '5日': '5日涨幅', '10日': '10日涨幅' }
  return map[query.value.window] || '今日涨幅'
})

const getWindowChange = (row) => {
  if (query.value.window === '5日') return row.fiveDayChange
  if (query.value.window === '10日') return row.tenDayChange
  return row.changePct
}

const windowOptions = ['今日', '5日', '10日']

const dialogVisible = ref(false)
const selectedSector = ref({ name: '', code: '' })

const apiItems = ref([])
const sortKey = ref('')
const sortOrder = ref('desc')

// 切换日期 → 重新拉取
watch(() => query.value.date, (newVal, oldVal) => {
  if (newVal && newVal !== oldVal) {
    currentPage.value = 1
    sortKey.value = ''
    handleRefresh()
  }
})

// 切换窗口仅切换展示字段与默认排序，不重复请求（避免涨幅秒变、其余列长时间等待）
watch(() => query.value.window, () => {
  currentPage.value = 1
  sortKey.value = ''
})

const windowSortField = computed(() => {
  const map = { '今日': 'changePct', '5日': 'fiveDayChange', '10日': 'tenDayChange' }
  return map[query.value.window] || 'changePct'
})

const windowFlowField = computed(() => {
  const map = { '今日': 'netMoneyFlow', '5日': 'fiveDayFlow', '10日': 'tenDayFlow' }
  return map[query.value.window] || 'netMoneyFlow'
})

function extractStockList(item, listKey, singleName, singleChange, singleCode) {
  let stocks = (item[listKey] || []).map(s => ({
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
  const ups = sorted.filter(s => s.changePct > 0)
  if (ups.length) {
    const limit = sorted.length > 1
      ? Math.min(LEADER_LAGGARD_DISPLAY_COUNT, ups.length, sorted.length - 1)
      : 1
    return sorted.filter(s => s.changePct > 0).slice(0, Math.max(limit, 1))
  }
  return sorted.slice(0, sorted.length ? 1 : 0)
}

function pickLaggardStocks(stocks, leaderNames) {
  return [...stocks]
    .filter(s => s.name && !leaderNames.has(s.name))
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
    const existing = laggardList.find(s => s.name === single.name)
    if (!existing) {
      laggardList = [...laggardList, single]
    } else if (!existing.changePct && single.changePct) {
      existing.changePct = single.changePct
    }
  }
  const allStocks = [...leaderList, ...laggardList]
  const stockMap = new Map()
  allStocks.forEach(s => {
    if (s.name && !stockMap.has(s.name)) stockMap.set(s.name, s)
  })
  const mergedStocks = [...stockMap.values()]
  const leaderStocks = pickLeaderStocks(mergedStocks)
  const leaderNames = new Set(leaderStocks.map(s => s.name))
  const laggardStocks = pickLaggardStocks(mergedStocks, leaderNames)

  return {
    name: item.sectorName || '',
    code: item.sectorCode || '',
    changePct: item.changePct || 0,
    fiveDayChange: item.fiveDayChange || 0,
    tenDayChange: item.tenDayChange || 0,
    upCount: item.upCount || 0,
    downCount: item.downCount || 0,
    limitUpCount: item.limitUpCount || 0,
    leaderStocks,
    laggardStocks,
    fundFlow: item[flowField] || 0,
  }
}

function getSortValue(row, key) {
  if (key === 'change') return getWindowChange(row)
  if (key === 'limitUpCount') return Number(row.limitUpCount) || 0
  if (key === 'fundFlow') return Number(row.fundFlow) || 0
  return 0
}

const displayList = computed(() => {
  const rows = (apiItems.value || []).map(mapApiItem)
  const activeKey = sortKey.value || 'change'
  const list = [...rows].sort((a, b) => {
    const cmp = getSortValue(a, activeKey) - getSortValue(b, activeKey)
    return sortOrder.value === 'asc' ? cmp : -cmp
  })
  return list
})

const filteredList = computed(() => {
  let list = displayList.value
  const kw = searchKeyword.value.trim()
  if (kw) {
    list = list.filter(item =>
      item.name.includes(kw) || item.code.includes(kw),
    )
  }
  return list
})

const pagedList = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return filteredList.value.slice(start, start + pageSize.value)
})

const summary = computed(() => {
  const list = displayList.value
  const totalCount = list.length
  const upCount = list.filter(item => item.changePct > 0).length
  const downCount = list.filter(item => item.changePct < 0).length
  const avgChange = totalCount > 0
    ? list.reduce((sum, item) => sum + item.changePct, 0) / totalCount
    : 0
  return {
    totalCount,
    upCount,
    downCount,
    avgChange: +avgChange.toFixed(2),
  }
})

// ===================== 方法 =====================
function handleSort(key) {
  if (sortKey.value === key) {
    sortOrder.value = sortOrder.value === 'asc' ? 'desc' : 'asc'
  } else {
    sortKey.value = key
    sortOrder.value = 'desc'
  }
  currentPage.value = 1
}

const sortIconClass = (key) => ({
  'is-active': (sortKey.value || 'change') === key,
  'is-asc': (sortKey.value || 'change') === key && sortOrder.value === 'asc',
  'is-desc': (sortKey.value || 'change') === key && sortOrder.value === 'desc',
})

function handleRefresh() {
  const isPreview = Boolean(window.__PREVIEW_MODE__)
  if (!isPreview && (window.__LOGGING_OUT__ || !localStorage.getItem('auth_token'))) {
    return
  }
  loading.value = true
  const today = getLatestDate()
  const useDb = query.value.date && query.value.date !== today

  if (!useDb && !isPreview) {
    ElMessage.info('正在获取实时成分股数据，预计需要 30-60 秒...')
  }

  getSectorsRealtime({
    window: query.value.window,
    trade_date: useDb ? query.value.date : undefined,
    page_size: 500,
    from_db: useDb,
  })
    .then(res => {
      if (res && res.success && res.data) {
        const items = res.data.items || []
        apiItems.value = items
        lastUpdateTime.value = new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })

        if (!isPreview) {
          if (useDb) {
            if (items.length > 0) {
              ElMessage.success(`已加载 ${query.value.date} 历史数据，共 ${items.length} 个板块`)
            } else {
              ElMessage.warning(`${query.value.date} 暂无历史数据，系统将在每日首次加载时自动保存`)
            }
          } else {
            ElMessage.success(`数据已刷新，共 ${items.length} 个概念板块 (${query.value.window})`)
          }
        }
      } else {
        ElMessage.warning(res?.message || '暂无数据')
        apiItems.value = []
      }
    })
    .catch(err => {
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
  query.value.date = getLatestDate()
  handleRefresh()
}

function handleSearch() {
  currentPage.value = 1
}

function openSectorDialog(row) {
  selectedSector.value = { name: row.name, code: row.code }
  dialogVisible.value = true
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

function fmtFundFlow(value) {
  if (value == null || value === '') return '--'
  const num = Number(value)
  if (!Number.isFinite(num)) return '--'
  return `${(num / 1e8).toFixed(2)}亿`
}

function valueClass(value) {
  if (Number(value) > 0) return 'rise'
  if (Number(value) < 0) return 'fall'
  return 'neutral'
}

// ===================== 生命周期 =====================
onMounted(() => {
  query.value.date = getLatestDate()
  handleRefresh()
})
</script>

<style scoped>
.theme-concept-page {
  flex-shrink: 0;
  min-height: auto;
  padding: 24px;
  padding-bottom: 32px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  font-family: var(--font-family-sans);
  display: flex;
  flex-direction: column;
  gap: 20px;
  box-sizing: border-box;
}

.page-header,
.stats-panel,
.table-panel {
  flex-shrink: 0;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

/* ===== 控制栏 ===== */
.control-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  padding: 18px 22px;
}

.control-left {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.control-pill {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 42px;
  padding: 0 16px;
  border-radius: 20px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
}

.field-label {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 600;
  white-space: nowrap;
}

.base-date-picker {
  width: 140px;
}

.base-date-picker :deep(.el-input__wrapper) {
  padding: 0;
  background: transparent;
  box-shadow: none;
}

.base-date-picker :deep(.el-input__inner) {
  color: var(--text-color-primary);
  font-weight: 700;
  font-size: var(--dash-content);
}

.window-switch {
  height: 34px;
  padding: 4px 6px;
  border-radius: 16px;
  background: var(--dash-tab-bg);
}

.window-switch :deep(.el-segmented__item) {
  min-width: 52px;
  height: 26px;
  border-radius: 12px;
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

.window-switch :deep(.el-segmented__item-selected) {
  background: var(--dash-link);
}

.window-switch :deep(.el-segmented__item-selected .el-segmented__item-label) {
  color: #ffffff;
  font-weight: 700;
}

.action-btn {
  height: 42px;
  border-radius: 20px;
  font-weight: 600;
  font-size: var(--dash-content-sm);
}

.soft-btn {
  background: var(--dash-box-bg);
  border-color: var(--dash-grid-border);
  color: var(--text-color-primary);
}

.control-right {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

.info-text {
  white-space: nowrap;
}

/* ===== 统计卡片 ===== */
.stats-panel {
  padding: 0;
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0;
}

.stats-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 22px 26px;
  background: transparent;
  border: none;
  border-radius: 0;
  box-shadow: none;
  transition: background 0.2s;
  position: relative;
}

.stats-card:not(:last-child)::after {
  content: '';
  position: absolute;
  top: 16px;
  right: 0;
  bottom: 16px;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
}

.stats-card.blue .stats-icon-wrap {
  color: var(--dash-link);
  background: rgba(59, 113, 255, 0.14);
}

.stats-card.red .stats-icon-wrap {
  color: #f56c6c;
  background: rgba(245, 108, 108, 0.14);
}

.stats-card.green .stats-icon-wrap {
  color: #67c23a;
  background: rgba(103, 194, 58, 0.14);
}

.stats-card.orange .stats-icon-wrap {
  color: #e6a23c;
  background: rgba(230, 162, 60, 0.14);
}

.stats-icon-wrap {
  width: 58px;
  height: 58px;
  border-radius: 12px;
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.stats-content {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.stats-label {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

.stats-value {
  font-size: var(--dash-number-stat);
  font-weight: 800;
  line-height: 1;
  color: var(--text-color-primary);
}

.stats-unit {
  font-size: var(--dash-content-sm);
  font-weight: 600;
  margin-left: 2px;
}

/* ===== 表格面板 ===== */
.table-panel {
  padding: 0;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  min-height: 60px;
  padding: 16px 22px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.search-box {
  display: flex;
  align-items: center;
  gap: 10px;
}

.search-input {
  width: 300px;
}

.search-input :deep(.el-input__wrapper) {
  border-radius: 8px;
  box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
}

.search-input :deep(.el-input__inner) {
  font-size: var(--dash-content);
  color: var(--text-color-primary);
  font-weight: 600;
}

.search-btn {
  border-radius: 8px;
  font-weight: 600;
  font-size: var(--dash-content-sm);
}

.search-hint {
  color: var(--dash-link);
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

.table-wrap {
  overflow-x: auto;
  padding: 0 22px;
}

.concept-table {
  width: 100%;
  min-width: 1180px;
  border-collapse: collapse;
  table-layout: fixed;
}

.concept-table thead {
  background: var(--dash-box-bg);
}

.concept-table th {
  height: 56px;
  padding: 0 14px;
  color: var(--text-color-primary);
  font-size: var(--dash-content);
  font-weight: 700;
  text-align: center;
  white-space: nowrap;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.concept-table td {
  height: auto;
  min-height: 58px;
  padding: 12px 14px;
  border-bottom: 1px solid var(--dash-grid-border);
  font-size: var(--dash-content);
  font-weight: 600;
  vertical-align: middle;
  color: var(--text-color-primary);
  text-align: center;
}

.data-row:hover {
  background: var(--dash-box-hover);
}

.sortable-th {
  cursor: pointer;
  user-select: none;
}

.sort-icon {
  margin-left: 2px;
  font-size: var(--dash-content-sm);
  color: var(--dash-link);
  vertical-align: middle;
  opacity: 0.55;
}

.sort-icon.is-active {
  opacity: 1;
  color: #ff6b81;
}

.col-name {
  width: 140px;
}

.col-change {
  width: 120px;
}

.col-updown {
  width: 100px;
}

.col-limit {
  width: 90px;
}

.col-leader,
.col-laggard {
  width: 220px;
}

.col-fund {
  width: 120px;
}

.cell-name {
  text-align: center;
}

.sector-link {
  color: var(--dash-link);
  font-weight: 700;
  cursor: pointer;
  transition: opacity 0.2s;
}

.sector-link:hover {
  opacity: 0.85;
  text-decoration: underline;
}

.cell-change {
  white-space: nowrap;
  font-variant-numeric: tabular-nums;
}

.change-cell-inner {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  line-height: 1.2;
}

.trend-arrow-svg {
  display: inline-block;
  flex-shrink: 0;
}

.stats-trend-svg {
  display: block;
}

.arrow-icon {
  margin-right: 0;
  font-size: var(--dash-content-sm);
}

.cell-updown {
  text-align: center;
  white-space: nowrap;
  line-height: 1.5;
}

.updown-num {
  font-weight: 700;
  display: inline;
}

.updown-sep {
  color: var(--dash-text-label);
  display: inline;
  margin: 0 2px;
}

.stock-tags {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 6px;
}

.stock-empty {
  color: var(--dash-text-label);
}

.stock-tag {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  max-width: 100%;
  min-height: 28px;
  padding: 4px 10px;
  border-radius: 4px;
  font-size: var(--dash-content-sm);
  font-weight: 600;
  line-height: 1.35;
  white-space: normal;
  word-break: break-all;
  text-align: center;
}

.rise-tag {
  background: var(--news-negative-bg);
  color: #d91b3c;
  border: 1px solid rgba(245, 108, 108, 0.25);
}

.fall-tag {
  background: rgba(103, 194, 58, 0.12);
  color: #008760;
  border: 1px solid rgba(103, 194, 58, 0.25);
}

/* ===== 分页 ===== */
.table-pagination {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 16px;
  margin-top: 0;
  padding: 14px 22px 18px;
  border-top: 1px solid var(--dash-grid-border);
}

.total-text {
  color: var(--text-color-primary);
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

:deep(.el-pagination.is-background .el-pager li.is-active) {
  background: var(--dash-link);
}

/* ===== 颜色 ===== */
.concept-table td.rise,
.rise {
  color: var(--color-rise, #d91b3c);
  font-weight: 700;
}

.concept-table td.fall,
.fall {
  color: var(--color-fall, #008760);
  font-weight: 700;
}

.concept-table td.neutral,
.neutral {
  color: var(--text-color-primary);
  opacity: 0.85;
}

/* ===== 响应式 ===== */
@media (max-width: 1280px) {
  .stats-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .stats-card:nth-child(2)::after {
    display: none;
  }
}

@media (max-width: 768px) {
  .control-bar {
    flex-direction: column;
    align-items: flex-start;
  }

  .stats-grid {
    grid-template-columns: 1fr;
  }

  .stats-card::after {
    display: none;
  }

  .panel-header {
    flex-direction: column;
    align-items: flex-start;
  }

  .concept-table {
    min-width: 900px;
  }
}

/* ===== 预览模式紧凑排版 ===== */
.theme-concept-page.is-preview {
  padding: 8px 12px 14px;
  gap: 12px;
}

.theme-concept-page.is-preview .control-bar {
  padding: 10px 16px;
}

.theme-concept-page.is-preview .control-pill {
  height: 36px;
  padding: 0 12px;
}

.theme-concept-page.is-preview .stats-card {
  padding: 14px 16px;
  gap: 12px;
}

.theme-concept-page.is-preview .stats-icon-wrap {
  width: 44px;
  height: 44px;
}

.theme-concept-page.is-preview .stats-value {
  font-size: 22px;
}

.theme-concept-page.is-preview .panel-header {
  min-height: 48px;
  padding: 10px 16px;
}

.theme-concept-page.is-preview .search-input {
  width: 220px;
}

.theme-concept-page.is-preview .table-wrap {
  padding: 0 12px;
}

.theme-concept-page.is-preview .concept-table {
  min-width: 0;
  width: 100%;
}

.theme-concept-page.is-preview .concept-table th {
  height: 44px;
  padding: 0 8px;
  font-size: 13px;
}

.theme-concept-page.is-preview .concept-table td {
  min-height: 44px;
  padding: 8px 8px;
  font-size: 13px;
}

.theme-concept-page.is-preview .col-name {
  width: 120px;
}

.theme-concept-page.is-preview .col-change {
  width: 92px;
}

.theme-concept-page.is-preview .col-updown {
  width: 82px;
}

.theme-concept-page.is-preview .col-limit {
  width: 76px;
}

.theme-concept-page.is-preview .col-leader,
.theme-concept-page.is-preview .col-laggard {
  width: auto;
}

.theme-concept-page.is-preview .col-fund {
  width: 92px;
}

.theme-concept-page.is-preview .stock-tag {
  min-height: 24px;
  padding: 2px 7px;
  font-size: 12px;
}

.theme-concept-page.is-preview .table-pagination {
  padding: 10px 16px 12px;
}
</style>
