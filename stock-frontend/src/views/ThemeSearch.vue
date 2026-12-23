<template>
  <div class="theme-search-page" :class="{ 'is-split': !hasSearchedTheme }">
    
    <!-- 上半部分：东方财富概念板 -->
    <div class="search-module kpl-module">
      <h2 class="module-title">东方财富概念板</h2>
      <div class="search-box">
        <el-autocomplete
          v-model="kplKeyword"
          :fetch-suggestions="queryConceptSuggest"
          :trigger-on-focus="false"
          :debounce="250"
          placeholder="输入题材名称进行搜索，支持自动完成功能"
          class="custom-search-input"
          @select="handleKplSelect"
          @keyup.enter="handleKplSearch"
        >
          <template #suffix>
            <el-icon class="search-icon" @click="handleKplSearch"><Search /></el-icon>
          </template>
        </el-autocomplete>
      </div>
    </div>

    <!-- 下半部分：题材搜索 -->
    <div class="search-module theme-module">
      <h2 class="module-title">题材搜索</h2>
      <div class="search-box with-button">
        <el-autocomplete
          v-model="themeKeyword"
          :fetch-suggestions="queryThemeSuggest"
          :trigger-on-focus="false"
          :debounce="250"
          placeholder="输入关键词如“机器人”搜索单个题材，输入“机器人,芯片”搜索多个题材"
          class="custom-search-input"
          @keyup.enter="handleThemeSearch"
        >
          <template #default="{ item }">{{ item.label }}</template>
        </el-autocomplete>
        <el-button type="primary" class="search-btn" @click="handleThemeSearch">
          <el-icon><Search /></el-icon> 搜索
        </el-button>
      </div>
      <div class="search-hint">
        <el-icon><Warning /></el-icon> 搜索说明：输入关键词如“机器人”搜索单个题材，输入“机器人,芯片”搜索多个题材
      </div>

      <!-- 搜索结果表格 -->
      <div v-if="hasSearchedTheme" class="search-result-area">
        <div class="result-header">
          <div class="result-count">
            <el-icon><Document /></el-icon> 搜索结果：共 {{ totalCount }} 条数据
          </div>
          <div class="result-tip">
            <el-icon><Warning /></el-icon> 前三列已固定，点击表头可对当前页排序；点击股票代码或名称可查看个股完整指标与 K 线详情。
          </div>
        </div>

        <p v-if="partialResults" class="result-tip">部分成分股或涨停记录暂未取得。</p>
        <div class="table-wrap">
          <table class="result-table">
            <thead>
              <tr>
                <th class="col-fixed col-time sortable-th" @click="toggleSort('lastLimitTime')">
                  最后涨停时间 <el-icon class="sort-icon" :class="{ active: sortField === 'lastLimitTime' }"><Sort /></el-icon>
                </th>
                <th class="col-fixed col-code sortable-th" @click="toggleSort('stockCode')">
                  股票代码 <el-icon class="sort-icon" :class="{ active: sortField === 'stockCode' }"><Sort /></el-icon>
                </th>
                <th class="col-fixed col-name sortable-th" @click="toggleSort('stockName')">
                  股票名称 <el-icon class="sort-icon" :class="{ active: sortField === 'stockName' }"><Sort /></el-icon>
                </th>
                <th class="col-scroll col-num sortable-th" @click="toggleSort('latestPrice')">
                  最新价 <el-icon class="sort-icon" :class="{ active: sortField === 'latestPrice' }"><Sort /></el-icon>
                </th>
                <th class="col-scroll col-num sortable-th" @click="toggleSort('changePct')">
                  涨跌幅 <el-icon class="sort-icon" :class="{ active: sortField === 'changePct' }"><Sort /></el-icon>
                </th>
                <th class="col-scroll col-num sortable-th" @click="toggleSort('turnoverRate')">
                  换手率 <el-icon class="sort-icon" :class="{ active: sortField === 'turnoverRate' }"><Sort /></el-icon>
                </th>
                <th class="col-scroll col-num sortable-th" @click="toggleSort('floatMarketCap')">
                  流通市值(亿) <el-icon class="sort-icon" :class="{ active: sortField === 'floatMarketCap' }"><Sort /></el-icon>
                </th>
                <th class="col-scroll col-num sortable-th" @click="toggleSort('totalMarketCap')">
                  总市值(亿) <el-icon class="sort-icon" :class="{ active: sortField === 'totalMarketCap' }"><Sort /></el-icon>
                </th>
                <th class="col-scroll col-ind sortable-th" @click="toggleSort('industry')">
                  所属行业 <el-icon class="sort-icon" :class="{ active: sortField === 'industry' }"><Sort /></el-icon>
                </th>
                <th class="col-scroll col-theme sortable-th" @click="toggleSort('theme')">
                  匹配概念板 <el-icon class="sort-icon" :class="{ active: sortField === 'theme' }"><Sort /></el-icon>
                </th>
                <th class="col-scroll col-limitinfo sortable-th" @click="toggleSort('limitInfo')">
                  涨停信息 <el-icon class="sort-icon" :class="{ active: sortField === 'limitInfo' }"><Sort /></el-icon>
                </th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="loadingTheme" class="empty-row">
                <td colspan="11">加载中...</td>
              </tr>
              <tr v-else-if="searchError" class="empty-row">
                <td colspan="11">{{ searchError }}</td>
              </tr>
              <tr v-else-if="sortedThemeList.length === 0" class="empty-row">
                <td colspan="11">暂无数据</td>
              </tr>
              <tr v-for="row in sortedThemeList" :key="row.stockCode" class="data-row">
                <td class="col-fixed col-time"><span class="time-text">{{ row.lastLimitTime || "—" }}</span></td>
                <td class="col-fixed col-code"><span class="stock-link code-text tabular" title="点击查看个股完整指标与K线" @click="openStockDiag(row)">{{ row.stockCode }}</span></td>
                <td class="col-fixed col-name">
                  <div class="wb-stock-cell">
                    <span class="stock-link" title="点击查看个股完整指标与K线" @click="openStockDiag(row)">{{ row.stockName }}</span>
                    <button
                      type="button"
                      class="wb-star-inline"
                      :class="{ starred: watchlistStore.has(row.stockCode) }"
                      :title="watchlistStore.has(row.stockCode) ? '移出自选' : '加入自选'"
                      @click.stop="toggleStockWatchlist(row)"
                    >
                      {{ watchlistStore.has(row.stockCode) ? '★' : '☆' }}
                    </button>
                  </div>
                </td>
                
                <td class="col-scroll col-num">{{ row.latestPrice ? Number(row.latestPrice).toFixed(2) : '—' }}</td>
                <td class="col-scroll col-num">
                  <span :class="Number(row.changePct) > 0 ? 'val-rise' : (Number(row.changePct) < 0 ? 'val-fall' : '')">
                    {{ row.changePct !== undefined && row.changePct !== null ? `${Number(row.changePct) > 0 ? '+' : ''}${Number(row.changePct).toFixed(2)}%` : '—' }}
                  </span>
                </td>
                <td class="col-scroll col-num">{{ row.turnoverRate ? `${Number(row.turnoverRate).toFixed(2)}%` : '—' }}</td>
                <td class="col-scroll col-num">{{ row.floatMarketCap ? Number(row.floatMarketCap).toFixed(2) : '—' }}</td>
                <td class="col-scroll col-num">{{ row.totalMarketCap ? Number(row.totalMarketCap).toFixed(2) : '—' }}</td>
                <td class="col-scroll col-ind">{{ row.industry || '—' }}</td>
                
                <td class="col-scroll col-theme">
                  <el-tooltip effect="dark" :content="row.theme" placement="top" :max-width="400">
                    <div class="text-truncate theme-text">{{ row.theme }}</div>
                  </el-tooltip>
                </td>
                
                <td class="col-scroll col-limitinfo">
                  <el-tooltip effect="dark" :content="row.limitInfo" placement="top" :max-width="400">
                    <div class="text-truncate limit-info-badge" v-if="row.limitInfo !== '-'">{{ row.limitInfo }}</div>
                    <div v-else>-</div>
                  </el-tooltip>
                </td>
                
                
                
                
              </tr>
            </tbody>
          </table>
        </div>

        <div class="table-pagination">
          <span class="total-text">第 {{totalCount ? (currentPage-1)*pageSize + 1 : 0}}-{{Math.min(currentPage*pageSize, totalCount)}} 条，共 {{ totalCount }} 条数据</span>
          <el-pagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :page-sizes="[10, 20, 50, 100]"
            :total="totalCount"
            layout="prev, pager, next, sizes, jumper"
            background
            @size-change="handleSizeChange"
            @current-change="handleCurrentChange"
          />
        </div>
      </div>
    </div>

    <!-- 东方财富概念板弹窗 -->
    <KplThemeDialog
      v-model:visible="kplDialogVisible"
      :keyword="currentKplKeyword"
    />
  </div>
</template>

<script setup>
import { ref, computed, watch, inject } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Search, Sort, Warning, Document } from '@element-plus/icons-vue'
import KplThemeDialog from '@/components/theme/KplThemeDialog.vue'
import { searchThemeStocks, getConceptSuggest } from '@/api/themeSearch'
import { useWatchlistStore } from '@/stores/watchlist'

// 东方财富概念板相关
const kplKeyword = ref('')
const kplDialogVisible = ref(false)
const currentKplKeyword = ref('')

const queryConceptSuggest = async (queryString, cb) => {
  const kw = (queryString || '').trim()
  if (!kw) {
    cb([])
    return
  }
  try {
    const res = await getConceptSuggest(kw, 10)
    if (res && res.success && Array.isArray(res.data)) {
      cb(res.data.map(name => ({ value: name })))
    } else {
      cb([])
    }
  } catch {
    cb([])
  }
}

const handleKplSelect = (item) => {
  if (item && item.value) {
    kplKeyword.value = item.value
    handleKplSearch()
  }
}

const handleKplSearch = () => {
  if (!kplKeyword.value.trim()) return
  currentKplKeyword.value = kplKeyword.value.trim()
  kplDialogVisible.value = true
}

const openStockDiagnosis = inject('openStockDiagnosis', null)
const watchlistStore = useWatchlistStore()
const openStockDiag = (row) => {
  if (!row?.stockCode || !openStockDiagnosis) return
  openStockDiagnosis(row.stockCode, row.stockName || '', sortedThemeList.value)
}
const toggleStockWatchlist = async (row) => {
  if (!row?.stockCode) return
  const res = await watchlistStore.toggle(row.stockCode, row.stockName || '')
  if (res.success) {
    ElMessage.success(res.inWatchlist ? '已加入自选' : '已移出自选')
  }
}

// 题材搜索相关
const themeKeyword = ref('')
const hasSearchedTheme = ref(false)
const loadingTheme = ref(false)
const themeList = ref([])
const currentPage = ref(1)
const pageSize = ref(10)
const totalCount = ref(0)
const partialResults = ref(false)
const searchError = ref('')

// 题材搜索模糊提示（支持逗号分隔多关键词，仅匹配最后一个逗号后的片段）
const queryThemeSuggest = async (queryString, cb) => {
  const raw = queryString || ''
  const parts = raw.split(/[,，]/)
  const prefix = parts.slice(0, -1).map(part => part.trim()).filter(Boolean)
  const lastPart = (parts[parts.length - 1] || '').trim()
  if (!lastPart) {
    cb([])
    return
  }
  try {
    const res = await getConceptSuggest(lastPart, 10)
    if (themeKeyword.value !== raw) {
      cb([])
      return
    }
    if (res && res.success && Array.isArray(res.data)) {
      cb(res.data.map(name => ({ label: name, value: [...prefix, name].join(',') })))
    } else {
      cb([])
    }
  } catch {
    cb([])
  }
}

// 表头排序
const sortField = ref('')
const sortOrder = ref('desc') // 'asc' | 'desc'

const toggleSort = (field) => {
  if (sortField.value === field) {
    sortOrder.value = sortOrder.value === 'desc' ? 'asc' : 'desc'
  } else {
    sortField.value = field
    sortOrder.value = 'desc'
  }
}

const numericFields = new Set(['latestPrice', 'changePct', 'turnoverRate', 'floatMarketCap', 'totalMarketCap'])
const sortedThemeList = computed(() => {
  const list = [...themeList.value]
  if (!sortField.value) return list
  const field = sortField.value
  const dir = sortOrder.value === 'asc' ? 1 : -1
  return list.sort((a, b) => {
    if (numericFields.has(field)) {
      return (Number(a[field] || 0) - Number(b[field] || 0)) * dir
    }
    const va = String(a[field] ?? '')
    const vb = String(b[field] ?? '')
    if (field === 'lastLimitTime') {
      const aEmpty = !a.lastLimitDate
      const bEmpty = !b.lastLimitDate
      if (aEmpty && !bEmpty) return 1
      if (!aEmpty && bEmpty) return -1
    }
    return va.localeCompare(vb, 'zh-CN') * dir
  })
})

let activeKeyword = ''
let requestId = 0
const fetchThemeData = async () => {
  const id = ++requestId
  partialResults.value = false
  searchError.value = ''
  themeList.value = []
  loadingTheme.value = true
  hasSearchedTheme.value = true
  try {
    const res = await searchThemeStocks({
      keyword: activeKeyword,
      page: currentPage.value,
      pageSize: pageSize.value
    })
    if (id !== requestId) return
    if (res?.success && res.data?.source === '东方财富') {
      themeList.value = res.data.items || []
      totalCount.value = res.data.total || 0
      partialResults.value = res.data.partial === true
    } else {
      totalCount.value = 0
      searchError.value = res?.success ? '搜索服务尚未返回可核实来源的数据' : '搜索失败，请稍后重试'
    }
  } catch (error) {
    if (id !== requestId) return
    console.error('搜索题材失败:', error)
    themeList.value = []
    totalCount.value = 0
    searchError.value = '搜索失败，请稍后重试'
  } finally {
    if (id === requestId) loadingTheme.value = false
  }
}

const route = useRoute()

const handleThemeSearch = () => {
  if (!themeKeyword.value.trim()) return
  activeKeyword = themeKeyword.value.trim()
  currentPage.value = 1
  fetchThemeData()
}

watch(
  () => route.query.keyword,
  (kw) => {
    const clean = typeof kw === 'string' ? kw.trim() : ''
    if (!clean) return
    if (clean !== activeKeyword || !hasSearchedTheme.value) {
      themeKeyword.value = clean
      handleThemeSearch()
    }
  },
  { immediate: true }
)

let lastPageSize = pageSize.value
const handleSizeChange = (val) => {
  if (val === lastPageSize) return
  lastPageSize = val
  pageSize.value = val
  currentPage.value = 1
  fetchThemeData()
}

const handleCurrentChange = (val) => {
  currentPage.value = val
  fetchThemeData()
}
</script>

<style scoped>
.theme-search-page {
  flex-shrink: 0;
  min-height: calc(100vh - 90px);
  padding: 16px;
  padding-bottom: 24px;
  background: var(--page-bg-color);
  display: flex;
  flex-direction: column;
  gap: 14px;
  font-family: var(--font-family-sans);
  box-sizing: border-box;
}

.theme-search-page.is-split {
  height: calc(100vh - 90px);
  min-height: 520px;
}

.search-module {
  flex-shrink: 0;
  border: 1px solid var(--dash-panel-border-color);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow: var(--dash-panel-shadow);
  padding: 22px 28px;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.theme-search-page.is-split .search-module {
  flex: 1;
  justify-content: center;
}

.module-title {
  color: var(--dash-link);
  font-size: var(--dash-card-title);
  font-weight: 700;
  margin-bottom: 28px;
  margin-top: 0;
}

.search-box {
  width: 680px;
  max-width: 100%;
}

.search-box :deep(.el-autocomplete) {
  width: 100%;
  flex: 1;
}

.search-box :deep(.el-input__wrapper) {
  border-radius: 22px;
  padding: 0 24px;
  height: 48px;
  box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
  font-size: var(--dash-content);
}

.search-box :deep(.el-input__inner) {
  font-size: var(--dash-content);
  font-weight: 600;
  color: var(--text-color-primary);
}

.search-box :deep(.el-input__wrapper.is-focus) {
  box-shadow: 0 0 0 1px var(--dash-link) inset;
}

.search-icon {
  font-size: 22px;
  color: var(--dash-link);
  cursor: pointer;
}

.with-button {
  display: flex;
  align-items: center;
}

.with-button :deep(.el-input__wrapper) {
  border-radius: 22px 0 0 22px;
}

.search-btn {
  border-radius: 0 22px 22px 0;
  height: 48px;
  padding: 0 28px;
  background-color: var(--dash-link);
  border-color: var(--dash-link);
  font-size: var(--dash-content);
  font-weight: 600;
}

.search-hint {
  margin-top: 16px;
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 6px;
}

.search-result-area {
  width: 100%;
  margin-top: 32px;
  border-top: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
  padding-top: 20px;
}

.result-header {
  display: flex;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 16px;
  font-size: var(--dash-content-sm);
}

.result-count {
  color: #67c23a;
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 700;
  font-size: var(--dash-content);
}

.result-tip {
  color: #e6a23c;
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 600;
  font-size: var(--dash-content-sm);
}

.table-wrap {
  width: 100%;
  overflow-x: auto;
  border: 1px solid var(--dash-grid-border);
  border-right: none;
}

.result-table {
  width: 100%;
  min-width: 1600px;
  border-collapse: collapse;
  table-layout: fixed;
}

.result-table th,
.result-table td {
  padding: 14px 12px;
  border-bottom: 1px solid var(--dash-grid-border);
  border-right: 1px solid var(--dash-grid-border);
  font-size: var(--dash-content);
  font-weight: 600;
  text-align: left;
  vertical-align: middle;
  color: var(--text-color-primary);
}

.result-table th {
  background-color: var(--dash-table-sticky-bg, var(--dash-box-bg));
  color: var(--text-color-primary);
  font-weight: 700;
  font-size: var(--dash-content);
  border-bottom: 1px solid var(--dash-grid-divider);
}

.result-table tbody tr:hover {
  background-color: var(--dash-box-hover);
}

.empty-row td {
  text-align: center;
  padding: 40px 0;
  color: var(--dash-text-label);
  font-size: var(--dash-content);
  font-weight: 600;
}

.col-fixed {
  position: sticky;
  background-color: var(--dash-table-sticky-cell-bg, var(--card-bg-color));
  z-index: 1;
}

.result-table thead th.col-fixed {
  background-color: var(--dash-table-sticky-bg, var(--dash-box-bg));
  z-index: 3;
}

.result-table tbody tr:hover td.col-fixed {
  background-color: var(--dash-table-sticky-hover-bg, var(--dash-box-hover));
}

.result-table th.col-fixed {
  background-color: var(--dash-box-bg);
  z-index: 2;
}

.col-time { left: 0; width: 136px; }
.col-code { left: 136px; width: 88px; }
.col-name { left: 224px; width: 96px; }

.col-name {
  border-right: 3px solid transparent !important;
  border-image: var(--dash-grid-v-line) 1 !important;
}

.col-num { width: 100px; }
.col-ind { width: 110px; }
.col-theme { width: 190px; }
.col-limitinfo { width: 108px; }
.val-rise { color: #f56c6c; font-weight: 700; }
.val-fall { color: #67c23a; font-weight: 700; }

.sortable-th {
  cursor: pointer;
  user-select: none;
}

.sortable-th:hover {
  color: var(--dash-link);
}

.sort-icon {
  color: var(--dash-text-label);
  cursor: pointer;
  vertical-align: middle;
  font-size: var(--dash-content-sm);
  transition: color 0.15s;
}

.sort-icon.active {
  color: var(--dash-link);
}

.time-text {
  color: var(--dash-link);
  font-weight: 700;
}

.code-text {
  color: var(--text-color-primary);
  font-weight: 700;
}

.stock-link {
  color: var(--dash-link);
  cursor: pointer;
  font-weight: 700;
}

.stock-link:hover {
  text-decoration: underline;
}

.text-truncate {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.theme-text {
  color: #67c23a;
  font-weight: 600;
}

.limit-info-badge {
  display: inline-block;
  padding: 4px 10px;
  border-radius: 4px;
  border: 1px solid #e6a23c;
  color: #e6a23c;
  font-size: var(--dash-content-sm);
  font-weight: 600;
  background-color: rgba(230, 162, 60, 0.12);
}

.reason-text {
  color: #f56c6c;
  font-size: var(--dash-content);
  font-weight: 600;
}

.sector-reason-text {
  color: var(--dash-link);
  font-size: var(--dash-content);
  font-weight: 600;
}

.table-pagination {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  margin-top: 20px;
  gap: 16px;
}

.total-text {
  color: var(--text-color-primary);
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

:deep(.el-pagination.is-background .el-pager li.is-active) {
  background: var(--dash-link);
}
</style>
