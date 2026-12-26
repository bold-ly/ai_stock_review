<template>
  <div class="capital-daily-page">
    <header class="page-header">
      <div class="page-header-inner">
        <div class="header-left">
          <h1 class="page-title">涨跌停资金</h1>
          <span class="page-subtitle">涨停 · 炸板 · 跌停板块追踪</span>
          <span v-if="resolvedTradeDate" class="caliber-pill num">
            交易日 {{ resolvedTradeDate }}<template v-if="isDateFallback">（已自动回落）</template><template v-if="dataSource"> · {{ dataSource }}</template>
          </span>
        </div>
        <div class="header-right">
          <div class="date-ctrl">
            <span class="ctrl-label">查询日期</span>
            <el-date-picker
              v-model="currentDate"
              type="date"
              value-format="YYYY-MM-DD"
              format="YYYY-MM-DD"
              size="small"
              :clearable="false"
              :disabled-date="disableFutureDate"
              class="daily-date-picker"
              placeholder="选择日期"
            />
          </div>
          <el-radio-group v-model="activeTab" class="board-tabs">
            <el-radio-button value="limit-up">涨停板块</el-radio-button>
            <el-radio-button value="crack">炸板板块</el-radio-button>
            <el-radio-button value="limit-down">跌停板块</el-radio-button>
          </el-radio-group>
        </div>
      </div>
    </header>

    <div v-if="isDateFallback && fallbackMessage" class="fallback-banner" role="status">
      <span class="fallback-badge">{{ fallbackBadgeText }}</span>
      <span class="fallback-text">{{ fallbackMessage }}</span>
    </div>

    <!-- 非交易时段 / 错误 空状态 -->
    <EmptyState
      v-if="pageStatus === 'non-trading'"
      type="non-trading"
      :sub-message="pageStatusMsg"
    />
    <EmptyState
      v-else-if="pageStatus === 'error'"
      type="error"
      :message="pageStatusMsg"
      :show-refresh="true"
      @refresh="() => { fetchSectors(); fetchTableData(); }"
    />

    <template v-else>
    <section class="main-panel">
      <div class="main-grid">
        <div class="grid-col sector-col">
          <div class="panel-header">
            <span class="panel-title">板块统计</span>
          </div>
          <div class="col-body">
            <div v-if="sectorTags.length" class="tags-grid">
              <button
                v-for="tag in sectorTags"
                :key="tag.id"
                type="button"
                :class="['sector-tag', { active: activeSectorId === tag.id }]"
                @click="handleSectorClick(tag)"
              >
                <span class="tag-name">{{ tag.name }}</span>
                <span class="tag-count">{{ tag.count }}</span>
              </button>
            </div>
            <div v-else class="empty-band">暂无板块数据</div>
          </div>
        </div>

        <div class="grid-col stocks-col">
          <div class="panel-header">
            <div class="panel-heading">
              <span class="panel-title">
                {{ activeSectorName }}
                <span v-if="activeSectorId && !stockLoading && !stockError" class="stocks-count">
                  ({{ stockCards.length }}只)
                </span>
              </span>
              <span class="panel-hint">成分股预览</span>
            </div>
          </div>
          <div class="col-body">
            <div v-if="stockLoading" class="empty-band" role="status">正在加载成分股…</div>
            <div v-else-if="stockError" class="empty-band" role="status">{{ stockError }}</div>
            <div v-else-if="stockCards.length" class="stocks-grid">
              <button
                v-for="stock in stockCards"
                :key="stock.id"
                type="button"
                class="stock-card stock-link-btn"
                @click.stop="openCardStock(stock)"
              >
                <div class="card-head">
                  <div class="stock-code-sm num-text">{{ stock.code }}</div>
                  <div class="stock-time num-text">{{ timeLabel }} {{ stock.time }}</div>
                </div>
                <div class="stock-name-lg">{{ stock.name }}</div>
                <div class="card-info-row">
                  <span class="info-label">最新价</span>
                  <span :class="['info-val', 'num-text', stock.price !== '—' ? 'price-red' : 'muted-val']">
                    {{ stock.price !== '—' ? `¥${stock.price}` : '—' }}
                  </span>
                </div>
                <div class="card-info-row">
                  <span class="info-label">流通市值</span>
                  <span class="info-val value-blue num-text">{{ stock.value }}</span>
                </div>
              </button>
            </div>
            <div v-else class="empty-band">{{ activeSectorId ? '暂无成分股' : '请选择左侧板块查看成分股' }}</div>
          </div>
        </div>
      </div>
    </section>

    <section class="content-panel table-panel">
      <div class="panel-header">
        <span class="panel-title">个股表现明细</span>
      </div>
      <div class="table-container">
        <el-table :data="tableData" style="width: 100%" v-loading="loading">
          <el-table-column prop="id" label="序号" width="60">
            <template #default="scope">
              <span class="num-text">{{ scope.row.id }}</span>
            </template>
          </el-table-column>
          <el-table-column label="股票信息" width="200">
            <template #default="scope">
              <button
                type="button"
                class="stock-info stock-link-inline"
                @click.stop="openTableStock(scope.row)"
              >
                <span class="stock-name">{{ scope.row.stockName }}</span>
                <span class="stock-code num-text">{{ scope.row.stockCode }}</span>
              </button>
            </template>
          </el-table-column>
          <el-table-column label="逻辑分析" min-width="500">
            <template #default="scope">
              <div class="logic-analysis">
                <el-tag size="small" class="logic-tag">{{ scope.row.logicTag }}</el-tag>
                <el-tooltip :content="scope.row.logicDesc" placement="bottom" :effect="tooltipEffect" :show-after="200">
                  <span class="logic-desc">{{ scope.row.logicDesc }}</span>
                </el-tooltip>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="价格表现" width="126">
            <template #default="scope">
              <div class="price-performance num-text">
                <span class="price" :class="getPriceColorClass(scope.row.changePercent)">{{ scope.row.price }}</span>
                <span class="change" :class="getPriceColorClass(scope.row.changePercent)">{{ scope.row.changePercent }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="buyAmount" label="封单额" width="94">
            <template #default="scope">
              <span class="num-text">{{ scope.row.buyAmount }}</span>
            </template>
          </el-table-column>
          <el-table-column label="连板" width="80" align="center">
            <template #default="scope">
              <div :class="['board-count', 'num-text', isMultiBoard(scope.row.continuousBoards) ? 'purple-bg' : 'gray-bg']">
                {{ scope.row.continuousBoards }}
              </div>
            </template>
          </el-table-column>
          <el-table-column label="开板" width="80" align="center">
            <template #default="scope">
              <span :class="['num-text', scope.row.openBoards !== '—' ? 'open-board-count' : 'muted-val']">
                {{ scope.row.openBoards }}
              </span>
            </template>
          </el-table-column>
          <el-table-column prop="boardTime" label="封板时间" width="168">
            <template #default="scope">
              <span class="num-text">{{ scope.row.boardTime }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="turnoverRate" label="换手率" width="100">
            <template #default="scope">
              <span class="num-text">{{ scope.row.turnoverRate }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="circulatingValue" label="流通值" width="100">
            <template #default="scope">
              <span class="num-text">{{ scope.row.circulatingValue }}</span>
            </template>
          </el-table-column>
        </el-table>
        
        <!-- Pagination -->
        <div class="pagination-wrapper">
          <span class="total-text">共{{ total }}条</span>
          <el-pagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :page-sizes="[10, 20, 50, 100]"
            layout="sizes, prev, pager, next, jumper"
            :total="total"
            @size-change="handleSizeChange"
            @current-change="handleCurrentChange"
          />
        </div>
      </div>
    </section>
    </template>
  </div>
</template>

<script setup>
import { ref, onMounted, onActivated, onDeactivated, onBeforeUnmount, computed, watch, inject } from 'vue'
import { getDailySectorTags, getDailySectorStocks, getDailyTableList } from '@/api/dailyData'
import EmptyState from '@/components/EmptyState.vue'
import { getLatestDate } from '@/utils/dateDefaults'
import { useTheme } from '@/composables/useTheme'

const openStockDiagnosis = inject('openStockDiagnosis', null)
const { currentTheme } = useTheme()
const tooltipEffect = computed(() => (currentTheme.value === 'tech' ? 'dark' : 'light'))

const activeTab = ref('limit-up')
const currentDate = ref(getLatestDate())
const resolvedTradeDate = ref('')
const dataSource = ref('')
const isDateFallback = ref(false)
const fallbackReason = ref('')
const fallbackMessage = ref('')

const fallbackBadgeText = computed(() => {
  if (fallbackReason.value === 'pre_market') return '盘前提示'
  if (fallbackReason.value === 'future') return '日期提示'
  return '非交易日提示'
})

const disableFutureDate = (time) => {
  const today = new Date()
  today.setHours(23, 59, 59, 999)
  return time.getTime() > today.getTime()
}

const timeLabel = computed(() => {
  if (activeTab.value === 'crack') return '首次封板'
  if (activeTab.value === 'limit-down') return '最后封板'
  return '封板时间'
})

// Page status tracking
const pageStatus = ref('normal')  // 'normal' | 'non-trading' | 'error'
const pageStatusMsg = ref('')

// Middle section data
const sectorTags = ref([])
const activeSectorId = ref('')
const stockCards = ref([])
const stockLoading = ref(false)
const stockError = ref('')

const activeSectorName = computed(() => {
  const t = sectorTags.value.find(x => x.id === activeSectorId.value)
  return t ? t.name : '--'
})

// Bottom table data
const loading = ref(false)
const tableData = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(10)

let sectorReqSeq = 0
let stockReqSeq = 0
let tableReqSeq = 0
let sectorCtrl = null
let stockCtrl = null
let tableCtrl = null
let needsReload = false
let syncingFallbackDate = ''

const isAborted = (err) => err?.name === 'CanceledError' || err?.name === 'AbortError' || err?.code === 'ERR_CANCELED'

const abortAll = (markForReload = false) => {
  const hadInFlight = Boolean(sectorCtrl || stockCtrl || tableCtrl)
  sectorCtrl?.abort()
  stockCtrl?.abort()
  tableCtrl?.abort()
  sectorCtrl = null
  stockCtrl = null
  tableCtrl = null
  stockLoading.value = false
  loading.value = false
  if (markForReload && (hadInFlight || pageStatus.value === 'error')) {
    needsReload = true
  }
}

const applyDateMeta = (res) => {
  if (!res) return
  if (res.tradeDate) resolvedTradeDate.value = res.tradeDate
  dataSource.value = res.source || ''
  if (res.isFallback) {
    isDateFallback.value = true
    fallbackReason.value = res.fallbackReason || ''
    fallbackMessage.value = res.message || ''
    if (res.tradeDate && currentDate.value !== res.tradeDate) {
      syncingFallbackDate = res.tradeDate
      currentDate.value = res.tradeDate
    }
    return
  }
  // 仅当本次请求本身不是针对已回落目标日的 tab 切换时，才清除回落提示
  if (!syncingFallbackDate || res.tradeDate !== syncingFallbackDate) {
    isDateFallback.value = false
    fallbackReason.value = ''
    fallbackMessage.value = ''
  }
}

const fetchSectors = async () => {
  const seq = ++sectorReqSeq
  // 立即取消旧成分股请求并清空上一板类的临时展示，避免慢网下板类与内容错位
  ++stockReqSeq
  stockCtrl?.abort()
  stockCtrl = null
  sectorCtrl?.abort()
  const call = new AbortController()
  sectorCtrl = call
  sectorTags.value = []
  stockCards.value = []
  stockLoading.value = false
  stockError.value = ''
  activeSectorId.value = ''
  pageStatus.value = 'normal'
  pageStatusMsg.value = ''
  try {
    const res = await getDailySectorTags(currentDate.value, activeTab.value, call.signal)
    if (seq !== sectorReqSeq || call.signal.aborted) return
    if (res?.code === 200 && res?.success !== false) {
      applyDateMeta(res)
      const list = Array.isArray(res.data) ? res.data : []
      sectorTags.value = list
      pageStatus.value = 'normal'
      if (list.length > 0) {
        handleSectorClick(list[0])
      } else if (res.errorCode === 'NON_TRADING_TIME') {
        pageStatus.value = 'non-trading'
        pageStatusMsg.value = res.message || ''
      }
    } else {
      dataSource.value = ''
      pageStatus.value = 'error'
      pageStatusMsg.value = res?.message || '涨跌停资金数据暂不可用，请稍后重试'
    }
  } catch (e) {
    if (seq !== sectorReqSeq || isAborted(e)) return
    console.error(e)
    dataSource.value = ''
    pageStatus.value = 'error'
    pageStatusMsg.value = e?.response?.data?.message || e?.response?.data?.detail || '数据加载失败，请稍后重试'
  } finally {
    if (sectorCtrl === call) sectorCtrl = null
  }
}

const handleSectorClick = async (tag) => {
  if (!tag) return
  const seq = ++stockReqSeq
  stockCtrl?.abort()
  const call = new AbortController()
  stockCtrl = call
  activeSectorId.value = tag.id
  stockCards.value = []
  stockError.value = ''
  stockLoading.value = true
  try {
    const res = await getDailySectorStocks(tag.id, currentDate.value, call.signal)
    if (seq !== stockReqSeq || call.signal.aborted) return
    if (res?.code === 200 && res?.success !== false) {
      applyDateMeta(res)
      stockCards.value = Array.isArray(res.data) ? res.data : []
    } else {
      stockError.value = res?.message || '成分股加载失败，请稍后重试'
    }
  } catch (e) {
    if (seq !== stockReqSeq || isAborted(e)) return
    console.error(e)
    stockError.value = e?.response?.data?.message || '成分股加载失败，请稍后重试'
  } finally {
    if (stockCtrl === call) {
      stockCtrl = null
      stockLoading.value = false
    }
  }
}

const fetchTableData = async () => {
  const seq = ++tableReqSeq
  tableCtrl?.abort()
  const call = new AbortController()
  tableCtrl = call
  loading.value = true
  try {
    const res = await getDailyTableList({
      date: currentDate.value,
      type: activeTab.value,
      page: currentPage.value,
      pageSize: pageSize.value,
    }, call.signal)
    if (seq !== tableReqSeq || call.signal.aborted) return
    if (res?.code === 200 && res?.success !== false && res?.data) {
      applyDateMeta(res)
      tableData.value = Array.isArray(res.data.items) ? res.data.items : []
      total.value = Number(res.data.total || 0)
    } else {
      dataSource.value = ''
      tableData.value = []
      total.value = 0
      pageStatus.value = 'error'
      pageStatusMsg.value = res?.message || '涨跌停资金数据暂不可用，请稍后重试'
    }
  } catch (e) {
    if (seq !== tableReqSeq || isAborted(e)) return
    console.error(e)
    dataSource.value = ''
    tableData.value = []
    total.value = 0
    pageStatus.value = 'error'
    pageStatusMsg.value = e?.response?.data?.message || e?.response?.data?.detail || '数据加载失败，请稍后重试'
  } finally {
    if (tableCtrl === call) tableCtrl = null
    if (seq === tableReqSeq) loading.value = false
  }
}

// 监听 Tab 或者 日期 切换，自动重新获取数据
watch([activeTab, currentDate], ([newTab, newDate], [oldTab, oldDate]) => {
  if (newTab === oldTab && syncingFallbackDate && newDate === syncingFallbackDate) {
    return
  }
  if (newDate !== oldDate) {
    syncingFallbackDate = ''
  }
  currentPage.value = 1
  tableData.value = []
  total.value = 0
  fetchSectors()
  fetchTableData()
})

let lastPageSize = pageSize.value
const handleSizeChange = (val) => {
  if (val === lastPageSize) return
  lastPageSize = val
  pageSize.value = val
  fetchTableData()
}

const handleCurrentChange = (val) => {
  currentPage.value = val
  fetchTableData()
}

const getPriceColorClass = (change) => {
  if (!change || change === '—') return ''
  const num = parseFloat(String(change).replace('%', ''))
  if (!Number.isFinite(num) || num === 0) return ''
  return num > 0 ? 'text-red' : 'text-green'
}

const isMultiBoard = (boards) => {
  if (!boards || boards === '—' || boards === '1板') return false
  const n = parseInt(String(boards), 10)
  return Number.isFinite(n) && n >= 2
}

const openCardStock = (stock) => {
  if (!stock?.code) return
  const ctx = stockCards.value.map(s => ({ code: s.code, name: s.name || s.code }))
  openStockDiagnosis?.(stock.code, stock.name || '', ctx)
}

const openTableStock = (row) => {
  if (!row?.stockCode) return
  const ctx = tableData.value.map(r => ({ code: r.stockCode, name: r.stockName || r.stockCode }))
  openStockDiagnosis?.(row.stockCode, row.stockName || '', ctx)
}

onMounted(() => {
  fetchSectors()
  fetchTableData()
})

onActivated(() => {
  if (needsReload) {
    needsReload = false
    fetchSectors()
    fetchTableData()
  }
})

onDeactivated(() => abortAll(true))
onBeforeUnmount(() => abortAll(false))
</script>

<style scoped lang="scss">
.capital-daily-page {
  --daily-header-min-height: 84px;
  --daily-panel-min-height: 620px;
  --daily-scroll-height: 520px;

  flex-shrink: 0;
  width: 100%;
  min-height: auto;
  padding: 24px;
  padding-bottom: 32px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  display: flex;
  flex-direction: column;
  gap: 20px;
  box-sizing: border-box;
}

/* ====== 页面头部 ====== */
.page-header,
.main-panel,
.content-panel {
  flex-shrink: 0;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

.page-header {
  flex-shrink: 0;
  min-height: var(--daily-header-min-height);
}

.page-header-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: var(--daily-header-min-height);
  padding: 22px 24px;
  flex-wrap: wrap;
  gap: 12px;
  box-sizing: border-box;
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
  flex-wrap: wrap;
  gap: 12px;
  margin-left: auto;
}

.date-ctrl {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.ctrl-label {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-sub);
  white-space: nowrap;
}

.daily-date-picker {
  width: 140px;
}

.caliber-pill {
  display: inline-flex;
  align-items: center;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
  color: var(--dash-text-sub);
  background: var(--dash-metric-bg, var(--el-fill-color-light));
  border: 1px solid var(--dash-grid-border, var(--el-border-color-lighter));
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.fallback-banner {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px 16px;
  border-radius: 8px;
  background: rgba(245, 158, 11, 0.12);
  border: 1px solid rgba(245, 158, 11, 0.35);
  color: var(--dash-text-label, var(--el-text-color-primary));
  font-size: 13px;
  line-height: 1.5;
}

.fallback-badge {
  flex-shrink: 0;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 600;
  color: var(--el-color-warning, #f59e0b);
  background: rgba(245, 158, 11, 0.16);
}

.fallback-text {
  font-variant-numeric: tabular-nums;
}

.board-tabs {
  :deep(.el-radio-button__inner) {
    border-radius: 16px !important;
    border: 1px solid var(--dash-grid-border) !important;
    background: var(--dash-box-bg) !important;
    color: var(--dash-text-label) !important;
    margin-left: 8px;
    padding: 6px 16px;
    font-size: var(--dash-content-sm);
    box-shadow: none !important;
  }

  :deep(.el-radio-button:first-child .el-radio-button__inner) {
    margin-left: 0;
  }

  :deep(.el-radio-button__original-radio:checked + .el-radio-button__inner) {
    background-color: var(--dash-link) !important;
    border-color: var(--dash-link) !important;
    color: var(--el-color-white) !important;
  }
}

/* ====== 中部主面板 ====== */
.main-panel {
  overflow: hidden;
  flex-shrink: 0;
  min-height: var(--daily-panel-min-height);
}

.main-grid {
  display: grid;
  grid-template-columns: 300px 1fr;
  gap: 0;
  min-height: var(--daily-panel-min-height);
  align-items: stretch;
}

.grid-col {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: var(--daily-panel-min-height);
  padding: 0;
}

.sector-col {
  position: relative;
}

.stocks-col {
  min-width: 0;
}

.sector-col::after {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
  z-index: 2;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-shrink: 0;
  min-height: 60px;
  padding: 16px 20px 14px;
  margin-bottom: 0;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.col-body {
  flex: 1;
  min-height: 0;
  padding: 16px 16px 20px 20px;
}

.stocks-col .col-body {
  padding: 16px 20px 20px 16px;
}

.panel-heading {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  min-width: 0;
}

.panel-title {
  font-size: var(--dash-card-title);
  font-weight: 600;
  color: var(--text-color-primary);
}

.stocks-count {
  font-weight: 600;
  color: var(--dash-text-sub);
  margin-left: 4px;
  font-size: var(--dash-content);
}

.panel-hint {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-sub);
  padding-left: 10px;
  border-left: 2px solid var(--dash-grid-border);
}

.empty-band {
  display: flex;
  align-items: center;
  justify-content: center;
  height: var(--daily-scroll-height);
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
}

/* 板块标签 */
.tags-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 10px;
  height: var(--daily-scroll-height);
  overflow-x: hidden;
  overflow-y: auto;
  padding-right: 4px;
  align-content: start;
}

.sector-tag {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  border-radius: 8px;
  padding: 10px 12px;
  min-height: 42px;
  cursor: pointer;
  transition: all 0.2s;
  color: var(--dash-text-label);
  font: inherit;
  text-align: left;
}

.sector-tag:hover {
  border-color: var(--el-color-danger, #f43f5e);
  color: var(--el-color-danger, #f43f5e);
}

.sector-tag:hover .tag-count {
  background: var(--el-color-danger, #f43f5e);
  color: var(--el-color-white);
}

.sector-tag.active {
  border-color: var(--el-color-danger, #f43f5e);
  color: var(--el-color-danger, #f43f5e);
  background-color: var(--news-negative-bg);
}

.sector-tag.active .tag-count {
  background: var(--el-color-danger, #f43f5e);
  color: var(--el-color-white);
}

.tag-name {
  font-size: var(--dash-content-sm);
  font-weight: 600;
  word-break: keep-all;
  overflow-wrap: anywhere;
}

.tag-count {
  flex-shrink: 0;
  background: var(--dash-box-hover);
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
  border-radius: 10px;
  padding: 1px 8px;
  font-weight: 700;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

/* 成分股卡片 */
.stocks-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  height: var(--daily-scroll-height);
  overflow-x: hidden;
  overflow-y: auto;
  padding: 2px 4px 2px 2px;
  align-content: start;
}

.stock-card {
  border: 2px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  padding: 0;
  min-height: 128px;
  transition: all 0.2s;
  background: var(--dash-box-bg);
  cursor: pointer;
  min-width: 0;
  overflow: hidden;
  box-shadow: inset 0 0 0 1px var(--dash-grid-border);
}

.stock-link-btn {
  display: block;
  width: 100%;
  text-align: left;
  color: inherit;
  font: inherit;
}

.stock-card:hover {
  border-color: var(--el-color-danger, #f43f5e);
  background-color: var(--news-negative-hover);
  box-shadow: 0 4px 12px rgba(244, 63, 94, 0.14);
}

.card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  min-width: 0;
  padding: 10px 12px 8px;
  border-bottom: 1px solid var(--dash-grid-border);
  background: var(--card-bg-color);
}

.stock-code-sm {
  color: var(--dash-text-code);
  font-size: var(--dash-content-sm);
  font-weight: 600;
  flex-shrink: 0;
}

.stock-time {
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
  padding: 2px 8px;
  border-radius: 4px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  white-space: nowrap;
  flex-shrink: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
}

.stock-name-lg {
  font-size: var(--dash-content);
  font-weight: 700;
  color: var(--dash-text-label);
  padding: 10px 12px 8px;
  border-bottom: 1px solid var(--dash-grid-border);
  word-break: break-all;
  line-height: 1.35;
}

.card-info-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  border-bottom: 1px solid var(--dash-grid-border);
}

.card-info-row:last-child {
  border-bottom: none;
  padding-bottom: 10px;
}

.info-label {
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
  flex-shrink: 0;
}

.info-val {
  font-size: var(--dash-content);
  font-weight: 700;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  text-align: right;
  min-width: 0;
}

.price-red { color: var(--el-color-danger, #f43f5e); }
.value-blue { color: var(--dash-link); }

.num-text {
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.stock-link-inline {
  padding: 0;
  border: 0;
  background: transparent;
  cursor: pointer;
  font: inherit;
}

.stock-link-inline:hover .stock-name {
  text-decoration: underline;
}

/* ====== 底部表格 ====== */
.table-panel .panel-header {
  padding: 14px 20px 0;
  margin-bottom: 0;
}

.table-container {
  padding: 12px 20px 20px;
}

.stock-info {
  display: flex;
  align-items: center;
  gap: 8px;
}

.stock-name {
  color: var(--dash-link);
  font-weight: 600;
  font-size: var(--dash-content-sm);
}

.stock-code {
  color: var(--dash-text-code);
  font-size: var(--dash-content-sm);
}

.logic-analysis {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.logic-tag {
  background: transparent;
  color: var(--dash-link);
  border-color: var(--dash-link);
  border-radius: 12px;
  flex-shrink: 0;
  font-size: var(--dash-content-sm);
}

.logic-desc {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.price-performance {
  display: flex;
  gap: 10px;
  align-items: center;
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

.text-red { color: var(--el-color-danger, #f43f5e); }
.text-green { color: var(--el-color-success, #10b981); }

.board-count {
  padding: 2px 8px;
  border-radius: 4px;
  font-size: var(--dash-content-sm);
  font-weight: 700;
  display: inline-block;
}

.purple-bg {
  background-color: var(--el-color-primary, #3b82f6);
  color: var(--el-color-white);
}

.gray-bg {
  background-color: var(--dash-box-bg);
  color: var(--dash-text-sub);
  border: 1px solid var(--dash-grid-border);
}

.open-board-count {
  color: var(--el-color-danger, #f43f5e);
  font-weight: 700;
  font-size: var(--dash-content-sm);
}

.muted-val {
  color: var(--dash-text-sub);
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  margin-top: 16px;
}

.total-text {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  margin-right: 14px;
}

:deep(.el-table th.el-table__cell) {
  background-color: var(--dash-box-bg);
  color: var(--dash-text-label);
  font-weight: 700;
  font-size: var(--dash-content-sm);
}

:deep(.el-table td.el-table__cell) {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
}

:deep(.el-table--enable-row-hover .el-table__body tr:hover > td.el-table__cell) {
  background-color: var(--dash-box-hover);
}

:deep(.el-pagination.is-background .el-pager li.is-active) {
  background: var(--dash-link);
}

@media (max-width: 1200px) {
  .capital-daily-page {
    --daily-panel-min-height: 520px;
    --daily-scroll-height: 400px;
  }

  .main-grid {
    grid-template-columns: 1fr;
    min-height: var(--daily-panel-min-height);
  }

  .grid-col {
    min-height: auto;
  }

  .sector-col .col-body,
  .stocks-col .col-body {
    padding: 12px 16px 16px;
  }

  .tags-grid,
  .stocks-grid,
  .empty-band {
    height: var(--daily-scroll-height);
  }

  .sector-col::after {
    display: none;
  }

  .sector-col {
    border-bottom: 3px solid transparent;
    border-image: var(--dash-grid-h-line) 1;
  }

  .stocks-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 768px) {
  .capital-daily-page {
    padding: 12px;
  }

  .page-header-inner {
    flex-direction: column;
    align-items: flex-start;
  }

  .header-right {
    margin-left: 0;
    width: 100%;
  }

  .stocks-grid {
    grid-template-columns: 1fr;
  }

  .panel-heading {
    flex-direction: column;
    align-items: flex-start;
  }

  .panel-hint {
    padding-left: 0;
    border-left: none;
  }
}
</style>
