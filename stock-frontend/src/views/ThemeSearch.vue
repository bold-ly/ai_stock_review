<template>
  <div class="theme-search-page">
    <!-- 统一顶部题材搜索工作台 -->
    <section class="workbench-panel search-hero">
      <div class="hero-header">
        <div class="hero-title-group">
          <h1 class="hero-title">题材搜索</h1>
          <span class="hero-subtitle">支持模糊匹配、多关键词并集/交集叠加筛选与概念板成分股速览</span>
        </div>
        <div v-if="hasSearchedTheme && !loadingTheme && !searchError" class="source-pill tabular">
          <span class="source-dot" :class="{ cached: fromCache }"></span>
          <span>{{ sourceLabel }}</span>
          <span v-if="cachedAt" class="source-time">{{ cachedAt }}</span>
        </div>
      </div>

      <!-- 搜索输入 + 交并集切换 -->
      <div class="search-controls">
        <div class="search-input-group">
          <el-autocomplete
            v-model="themeKeyword"
            :fetch-suggestions="queryThemeSuggest"
            :trigger-on-focus="false"
            :debounce="250"
            clearable
            placeholder="输入“机器人”查单个题材，或“机器人,芯片”叠加多个题材"
            class="unified-search-input"
            @select="handleSuggestSelect"
            @keyup.enter="handleThemeSearch"
            @clear="handleClearInput"
          >
            <template #prefix>
              <el-icon class="input-prefix-icon"><Search /></el-icon>
            </template>
            <template #default="{ item }">
              <div class="suggest-row">
                <span class="suggest-name">{{ item.label }}</span>
                <span class="suggest-hint">概念板</span>
              </div>
            </template>
          </el-autocomplete>
          <el-button type="primary" class="search-submit-btn" :loading="loadingTheme" @click="handleThemeSearch">
            搜索
          </el-button>
        </div>

        <div class="match-mode-switch" role="group" aria-label="多词匹配模式">
          <button
            type="button"
            class="mode-btn"
            :class="{ active: matchMode === 'union' }"
            @click="switchMatchMode('union')"
          >
            并集（任一）
          </button>
          <button
            type="button"
            class="mode-btn"
            :class="{ active: matchMode === 'intersect' }"
            :title="parsedInputKeywords.length < 2 ? '输入 2 个及以上关键词后生效' : '仅保留同时命中所有关键词概念板的股票'"
            @click="switchMatchMode('intersect')"
          >
            交集（同时）
          </button>
        </div>
      </div>

      <!-- 已识别关键词标签 + 最近搜索历史 -->
      <div class="meta-bars">
        <div v-if="parsedInputKeywords.length > 0" class="chip-row">
          <span class="chip-row-label">当前词：</span>
          <span v-for="kw in parsedInputKeywords" :key="kw" class="kw-chip">
            <span>{{ kw }}</span>
            <button type="button" class="kw-remove" :aria-label="`移除 ${kw}`" @click="removeKeyword(kw)">×</button>
          </span>
          <button
            v-if="parsedInputKeywords.length === 1"
            type="button"
            class="quick-detail-btn"
            @click="openKplDetail(parsedInputKeywords[0])"
          >
            直接看「{{ parsedInputKeywords[0] }}」概念板明细 ↗
          </button>
        </div>

        <div v-if="searchHistory.length > 0" class="chip-row history-row">
          <span class="chip-row-label">最近搜索：</span>
          <button
            v-for="item in searchHistory"
            :key="item"
            type="button"
            class="history-chip"
            @click="applyHistory(item)"
          >
            {{ item }}
          </button>
          <button type="button" class="clear-history-btn" @click="clearHistory">清空</button>
        </div>
      </div>

      <!-- 匹配概念板速览胶囊（替代原独立上半区卡片） -->
      <div v-if="matchedBoards.length > 0" class="matched-boards-bar">
        <span class="chip-row-label">匹配概念板（点击查看板块明细）：</span>
        <div class="board-chip-list">
          <button
            v-for="board in matchedBoards"
            :key="board.sectorCode || board.sectorName"
            type="button"
            class="board-chip"
            @click="openKplDetail(board.sectorName)"
          >
            <span>{{ board.sectorName }}</span>
            <span class="board-chip-arrow">↗</span>
          </button>
        </div>
      </div>
    </section>

    <!-- 未搜索引导态（紧凑实用，消除巨型空白） -->
    <section v-if="!hasSearchedTheme" class="workbench-panel guide-panel">
      <div class="guide-grid">
        <div class="guide-card">
          <div class="guide-card-title">单题材与概念板直查</div>
          <p class="guide-card-desc">输入如 <strong>机器人</strong>、<strong>半导体</strong>，顶部会列出全部匹配的概念板胶囊，点击即可在弹窗中按行业筛选查看全部成分股行情。</p>
        </div>
        <div class="guide-card">
          <div class="guide-card-title">多关键词并集 / 交集叠加</div>
          <p class="guide-card-desc">用逗号分隔如 <strong>机器人,芯片</strong>，默认并集查看全量标的；切换 <strong>交集（同时）</strong> 可快速筛选多重题材共振股。</p>
        </div>
        <div class="guide-card">
          <div class="guide-card-title">全量排序与一键投研</div>
          <p class="guide-card-desc">点击表头执行全量三态排序（降序 → 升序 → 默认），支持 <strong>仅看近1年涨停</strong>、<strong>剔除 ST</strong>、导出 CSV 及直达个股 K 线诊断。</p>
        </div>
      </div>
    </section>

    <!-- 搜索结果区 -->
    <section v-else class="workbench-panel result-panel">
      <!-- KPI 统计与快捷工具栏 -->
      <div class="result-toolbar">
        <div class="kpi-strip tabular">
          <span class="kpi-total">共 <strong>{{ totalCount }}</strong> 只标的</span>
          <span class="kpi-stat is-rise">涨 <strong>{{ summary.upCount }}</strong></span>
          <span class="kpi-stat is-fall">跌 <strong>{{ summary.downCount }}</strong></span>
          <span class="kpi-stat is-muted">平/缺 <strong>{{ summary.flatOrMissingCount }}</strong></span>
          <span class="kpi-badge-warn">近1年涨停 <strong>{{ summary.limitUpCount }}</strong></span>
          <span v-if="matchMode === 'intersect' && keywordGroupCount >= 2" class="kpi-badge-info">
            交集筛选（原并集 {{ totalBeforeFilter }} 只）
          </span>
        </div>

        <div class="filter-actions">
          <label class="toggle-chip" :class="{ active: onlyLimitUp }">
            <input v-model="onlyLimitUp" type="checkbox" @change="handleFilterChange" />
            <span>仅看近1年涨停</span>
          </label>
          <label class="toggle-chip" :class="{ active: excludeSt }">
            <input v-model="excludeSt" type="checkbox" @change="handleFilterChange" />
            <span>剔除 ST</span>
          </label>
          <el-button
            size="small"
            class="toolbar-btn"
            :disabled="loadingTheme || themeList.length === 0"
            @click="exportCurrentPageCsv"
          >
            导出当前页 CSV
          </el-button>
          <el-button
            size="small"
            class="toolbar-btn"
            :icon="Refresh"
            :loading="loadingTheme"
            @click="fetchThemeData"
          >
            刷新
          </el-button>
        </div>
      </div>

      <!-- 部分数据缺失告警 -->
      <div v-if="partialResults && !loadingTheme" class="partial-banner">
        <div class="partial-banner-text">
          <el-icon><Warning /></el-icon>
          <span>部分概念板成分股或涨停记录暂未完整取得，当前仅展示已核实数据。</span>
        </div>
        <button type="button" class="retry-inline-btn" @click="fetchThemeData">重试</button>
      </div>

      <div class="sort-hint-bar">
        <span>前三列固定；点击表头执行<strong>全量三态排序</strong>（降序 → 升序 → 默认），缺失行情显示 <code>—</code>（不与真实零值混同）；点击股票查看 K 线与指标。</span>
      </div>

      <!-- 数据表格 -->
      <div class="table-wrap">
        <table class="result-table">
          <thead>
            <tr>
              <th class="col-fixed col-time sortable-th" @click="toggleSort('lastLimitTime')">
                <span>最近涨停时间</span>
                <span class="sort-arrows" :class="getSortArrowClass('lastLimitTime')">▲▼</span>
              </th>
              <th class="col-fixed col-code sortable-th" @click="toggleSort('stockCode')">
                <span>股票代码</span>
                <span class="sort-arrows" :class="getSortArrowClass('stockCode')">▲▼</span>
              </th>
              <th class="col-fixed col-name sortable-th" @click="toggleSort('stockName')">
                <span>股票名称</span>
                <span class="sort-arrows" :class="getSortArrowClass('stockName')">▲▼</span>
              </th>
              <th class="col-scroll col-num num-col sortable-th" @click="toggleSort('latestPrice')">
                <span>最新价</span>
                <span class="sort-arrows" :class="getSortArrowClass('latestPrice')">▲▼</span>
              </th>
              <th class="col-scroll col-num num-col sortable-th" @click="toggleSort('changePct')">
                <span>涨跌幅</span>
                <span class="sort-arrows" :class="getSortArrowClass('changePct')">▲▼</span>
              </th>
              <th class="col-scroll col-num num-col sortable-th" @click="toggleSort('turnoverRate')">
                <span>换手率</span>
                <span class="sort-arrows" :class="getSortArrowClass('turnoverRate')">▲▼</span>
              </th>
              <th class="col-scroll col-cap num-col sortable-th" @click="toggleSort('floatMarketCap')">
                <span>流通市值(亿)</span>
                <span class="sort-arrows" :class="getSortArrowClass('floatMarketCap')">▲▼</span>
              </th>
              <th class="col-scroll col-cap num-col sortable-th" @click="toggleSort('totalMarketCap')">
                <span>总市值(亿)</span>
                <span class="sort-arrows" :class="getSortArrowClass('totalMarketCap')">▲▼</span>
              </th>
              <th class="col-scroll col-ind sortable-th" @click="toggleSort('industry')">
                <span>所属行业</span>
                <span class="sort-arrows" :class="getSortArrowClass('industry')">▲▼</span>
              </th>
              <th class="col-scroll col-theme sortable-th" @click="toggleSort('matchedBoardCount')">
                <span>匹配概念板</span>
                <span class="sort-arrows" :class="getSortArrowClass('matchedBoardCount')">▲▼</span>
              </th>
              <th class="col-scroll col-limitinfo sortable-th" @click="toggleSort('limitInfo')">
                <span>涨停状态</span>
                <span class="sort-arrows" :class="getSortArrowClass('limitInfo')">▲▼</span>
              </th>
            </tr>
          </thead>
          <tbody>
            <!-- 骨架加载行 -->
            <template v-if="loadingTheme">
              <tr v-for="n in 8" :key="`sk-${n}`" class="skeleton-row">
                <td class="col-fixed col-time"><div class="sk-bar w-80"></div></td>
                <td class="col-fixed col-code"><div class="sk-bar w-70"></div></td>
                <td class="col-fixed col-name"><div class="sk-bar w-85"></div></td>
                <td v-for="c in 8" :key="`skc-${c}`" class="col-scroll"><div class="sk-bar w-65"></div></td>
              </tr>
            </template>

            <tr v-else-if="searchError" class="empty-row">
              <td colspan="11">
                <div class="empty-state-box">
                  <span>{{ searchError }}</span>
                  <button type="button" class="retry-inline-btn" @click="fetchThemeData">重试</button>
                </div>
              </td>
            </tr>

            <tr v-else-if="themeList.length === 0" class="empty-row">
              <td colspan="11">
                <div class="empty-state-box">
                  <span>{{ matchMode === 'intersect' && keywordGroupCount >= 2 ? '当前交集筛选下无重合标的，可切换为“并集（任一）”查看' : '暂无匹配数据，请尝试调整关键词或筛选条件' }}</span>
                </div>
              </td>
            </tr>

            <tr v-for="row in themeList" v-else :key="row.stockCode" class="data-row">
              <td class="col-fixed col-time tabular">
                <span :class="row.lastLimitDate ? 'time-text' : 'muted-text'">{{ row.lastLimitTime || '—' }}</span>
              </td>
              <td class="col-fixed col-code">
                <button type="button" class="stock-link code-text tabular" title="点击查看个股完整指标与K线" @click.stop="openStockDiag(row)">
                  {{ row.stockCode }}
                </button>
              </td>
              <td class="col-fixed col-name">
                <div class="stock-name-cell">
                  <button type="button" class="stock-link" title="点击查看个股完整指标与K线" @click.stop="openStockDiag(row)">
                    {{ row.stockName }}
                  </button>
                  <button
                    type="button"
                    class="star-btn"
                    :class="{ starred: watchlistStore.has(row.stockCode) }"
                    :title="watchlistStore.has(row.stockCode) ? '移出自选' : '加入自选'"
                    @click.stop="toggleStockWatchlist(row)"
                  >
                    {{ watchlistStore.has(row.stockCode) ? '★' : '☆' }}
                  </button>
                </div>
              </td>
              <td class="col-scroll col-num num-col tabular">{{ formatQuoteNumber(row.latestPrice, 2) }}</td>
              <td class="col-scroll col-num num-col tabular">
                <span :class="toneClass(row.changePct)">{{ formatChangePct(row.changePct) }}</span>
              </td>
              <td class="col-scroll col-num num-col tabular">{{ formatQuoteNumber(row.turnoverRate, 2, '%') }}</td>
              <td class="col-scroll col-cap num-col tabular">{{ formatQuoteNumber(row.floatMarketCap, 2) }}</td>
              <td class="col-scroll col-cap num-col tabular">{{ formatQuoteNumber(row.totalMarketCap, 2) }}</td>
              <td class="col-scroll col-ind">
                <span class="text-truncate block-span" :title="row.industry || '—'">{{ row.industry || '—' }}</span>
              </td>
              <td class="col-scroll col-theme">
                <el-tooltip
                  effect="dark"
                  :content="extractBoardNames(row).join('、') || '—'"
                  placement="top"
                  :disabled="extractBoardNames(row).length <= 2"
                >
                  <div class="board-tags-cell">
                    <span
                      v-for="bName in extractBoardNames(row).slice(0, 2)"
                      :key="bName"
                      class="cell-board-pill"
                      @click.stop="openKplDetail(bName)"
                    >
                      {{ bName }}
                    </span>
                    <span v-if="extractBoardNames(row).length > 2" class="more-boards-pill tabular">
                      +{{ extractBoardNames(row).length - 2 }}
                    </span>
                    <span v-if="extractBoardNames(row).length === 0" class="muted-text">—</span>
                  </div>
                </el-tooltip>
              </td>
              <td class="col-scroll col-limitinfo">
                <span v-if="row.limitInfo && row.limitInfo !== '-'" class="limit-info-badge">
                  {{ row.limitInfo }}
                </span>
                <span v-else class="muted-text">—</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 分页 -->
      <div class="table-pagination">
        <span class="total-text tabular">
          第 {{ totalCount ? (currentPage - 1) * pageSize + 1 : 0 }}–{{ Math.min(currentPage * pageSize, totalCount) }} 条，共 {{ totalCount }} 条
        </span>
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[20, 50, 100, 200]"
          :total="totalCount"
          layout="prev, pager, next, sizes, jumper"
          background
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
        />
      </div>
    </section>

    <!-- 概念板成分股详情弹窗 -->
    <KplThemeDialog
      v-model:visible="kplDialogVisible"
      :keyword="currentKplKeyword"
    />
  </div>
</template>

<script setup>
import { ref, computed, watch, inject, onBeforeUnmount } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Search, Warning, Refresh } from '@element-plus/icons-vue'
import KplThemeDialog from '@/components/theme/KplThemeDialog.vue'
import { searchThemeStocks, getConceptSuggest } from '@/api/themeSearch'
import { useWatchlistStore } from '@/stores/watchlist'
import { normalizeStockCode } from '@/utils/stockUtils'
import {
  formatQuoteNumber,
  formatChangePct,
  getChangeTone,
  parseThemeKeywords,
  mergeSearchHistory,
  buildThemeStocksCsv,
  nextSortState,
  extractBoardNames
} from '@/utils/themeSearchUtils'

const HISTORY_KEY = 'theme_search_history_v1'
const loadHistory = () => {
  try {
    const raw = localStorage.getItem(HISTORY_KEY)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed.filter((s) => typeof s === 'string' && s.trim()).slice(0, 8) : []
  } catch {
    return []
  }
}
const saveHistory = (list) => {
  try {
    localStorage.setItem(HISTORY_KEY, JSON.stringify(list))
  } catch {
    // 忽略隐私模式配额限制
  }
}

const route = useRoute()
const router = useRouter()
const openStockDiagnosis = inject('openStockDiagnosis', null)
const watchlistStore = useWatchlistStore()

// 搜索状态
const themeKeyword = ref('')
const hasSearchedTheme = ref(false)
const loadingTheme = ref(false)
const themeList = ref([])
const currentPage = ref(1)
const pageSize = ref(50)
const totalCount = ref(0)
const totalBeforeFilter = ref(0)
const partialResults = ref(false)
const searchError = ref('')
const matchMode = ref('union')
const onlyLimitUp = ref(false)
const excludeSt = ref(false)
const sortField = ref('')
const sortOrder = ref('desc')
const fromCache = ref(false)
const cachedAt = ref('')
const matchedBoards = ref([])
const keywordGroupCount = ref(0)
const summary = ref({ total: 0, upCount: 0, downCount: 0, flatOrMissingCount: 0, limitUpCount: 0 })
const searchHistory = ref(loadHistory())

// 概念板弹窗
const kplDialogVisible = ref(false)
const currentKplKeyword = ref('')

const parsedInputKeywords = computed(() => parseThemeKeywords(themeKeyword.value))
const sourceLabel = computed(() => (fromCache.value ? '东方财富 · 缓存' : '东方财富 · 实时'))

const toneClass = (val) => {
  const tone = getChangeTone(val)
  if (tone === 'rise') return 'val-rise'
  if (tone === 'fall') return 'val-fall'
  return 'muted-text'
}

const getSortArrowClass = (field) => {
  if (sortField.value !== field) return ''
  return sortOrder.value === 'asc' ? 'is-asc' : 'is-desc'
}

const openKplDetail = (name) => {
  const clean = String(name || '').trim()
  if (!clean) return
  currentKplKeyword.value = clean
  kplDialogVisible.value = true
}

const openStockDiag = (row) => {
  const code = normalizeStockCode(row?.stockCode)
  if (!code || !openStockDiagnosis) return
  openStockDiagnosis(code, row.stockName || '', themeList.value)
}

const toggleStockWatchlist = async (row) => {
  const code = normalizeStockCode(row?.stockCode)
  if (!code) return
  const res = await watchlistStore.toggle(code, row.stockName || '')
  if (res?.success) {
    ElMessage.success(res.inWatchlist ? '已加入自选' : '已移出自选')
  } else {
    ElMessage.warning(res?.message || '自选操作失败，请稍后重试')
  }
}

// 自动补全（支持逗号多关键词）
let suggestController = null
const queryThemeSuggest = async (queryString, cb) => {
  const raw = queryString || ''
  const parts = raw.split(/[,，]/)
  const prefix = parts.slice(0, -1).map((part) => part.trim()).filter(Boolean)
  const lastPart = (parts[parts.length - 1] || '').trim()
  if (!lastPart) {
    cb([])
    return
  }
  suggestController?.abort()
  suggestController = new AbortController()
  try {
    const res = await getConceptSuggest(lastPart, 10, { signal: suggestController.signal })
    if (themeKeyword.value !== raw) {
      cb([])
      return
    }
    if (res && res.success && Array.isArray(res.data)) {
      cb(res.data.map((name) => ({ label: name, value: [...prefix, name].join(',') })))
    } else {
      cb([])
    }
  } catch (err) {
    if (err?.name !== 'CanceledError' && err?.code !== 'ERR_CANCELED') {
      cb([])
    }
  }
}

const handleSuggestSelect = (item) => {
  if (item?.value) {
    themeKeyword.value = item.value
    handleThemeSearch()
  }
}

const removeKeyword = (target) => {
  const next = parsedInputKeywords.value.filter((kw) => kw !== target)
  themeKeyword.value = next.join(',')
  if (next.length > 0 && hasSearchedTheme.value) {
    handleThemeSearch()
  }
}

const handleClearInput = () => {
  themeKeyword.value = ''
}

const applyHistory = (item) => {
  themeKeyword.value = item
  handleThemeSearch()
}

const clearHistory = () => {
  searchHistory.value = []
  saveHistory([])
}

const switchMatchMode = (mode) => {
  if (matchMode.value === mode) return
  matchMode.value = mode
  if (hasSearchedTheme.value && activeKeyword) {
    currentPage.value = 1
    fetchThemeData()
  }
}

const handleFilterChange = () => {
  if (hasSearchedTheme.value && activeKeyword) {
    currentPage.value = 1
    fetchThemeData()
  }
}

const toggleSort = (field) => {
  const next = nextSortState(sortField.value, sortOrder.value, field)
  sortField.value = next.field
  sortOrder.value = next.order
  if (hasSearchedTheme.value && activeKeyword) {
    currentPage.value = 1
    fetchThemeData()
  }
}

const exportCurrentPageCsv = () => {
  if (!themeList.value.length) return
  const csv = buildThemeStocksCsv(themeList.value)
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  const safeKw = (activeKeyword || 'theme').replace(/[\\/:*?"<>|]/g, '_')
  link.href = url
  link.download = `题材搜索_${safeKw}_p${currentPage.value}.csv`
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  URL.revokeObjectURL(url)
  ElMessage.success(`已导出当前页 ${themeList.value.length} 条记录`)
}

let activeKeyword = ''
let requestId = 0
let searchController = null

const fetchThemeData = async () => {
  if (!activeKeyword) return
  searchController?.abort()
  searchController = new AbortController()
  const id = ++requestId

  partialResults.value = false
  searchError.value = ''
  loadingTheme.value = true
  hasSearchedTheme.value = true
  try {
    const res = await searchThemeStocks({
      keyword: activeKeyword,
      page: currentPage.value,
      pageSize: pageSize.value,
      matchMode: matchMode.value,
      sortBy: sortField.value || '',
      sortOrder: sortOrder.value,
      onlyLimitUp: onlyLimitUp.value,
      excludeSt: excludeSt.value
    }, { signal: searchController.signal })
    if (id !== requestId) return
    if (res?.success && res.data?.source === '东方财富') {
      const data = res.data
      themeList.value = data.items || []
      totalCount.value = data.total || 0
      totalBeforeFilter.value = data.totalBeforeFilter ?? totalCount.value
      partialResults.value = data.partial === true
      fromCache.value = data.fromCache === true
      cachedAt.value = data.cachedAt || ''
      matchedBoards.value = Array.isArray(data.matchedBoards) ? data.matchedBoards : []
      keywordGroupCount.value = data.keywordGroupCount ?? parsedInputKeywords.value.length
      summary.value = data.summary || {
        total: totalCount.value,
        upCount: 0,
        downCount: 0,
        flatOrMissingCount: 0,
        limitUpCount: 0
      }
    } else {
      themeList.value = []
      totalCount.value = 0
      matchedBoards.value = []
      summary.value = { total: 0, upCount: 0, downCount: 0, flatOrMissingCount: 0, limitUpCount: 0 }
      searchError.value = res?.success ? '搜索服务尚未返回可核实来源的数据' : (res?.message || '搜索失败，请稍后重试')
    }
  } catch (error) {
    if (id !== requestId) return
    if (error?.name === 'CanceledError' || error?.code === 'ERR_CANCELED') return
    console.error('搜索题材失败:', error)
    themeList.value = []
    totalCount.value = 0
    matchedBoards.value = []
    searchError.value = '搜索失败，请稍后重试'
  } finally {
    if (id === requestId) loadingTheme.value = false
  }
}

const syncUrlKeyword = (kw) => {
  if (route.query.keyword === kw) return
  router.replace({ path: route.path, query: { ...route.query, keyword: kw } }).catch(() => {})
}

const handleThemeSearch = () => {
  const cleanList = parseThemeKeywords(themeKeyword.value)
  if (!cleanList.length) {
    ElMessage.warning('请输入至少一个题材关键词')
    return
  }
  const normalized = cleanList.join(',')
  themeKeyword.value = normalized
  activeKeyword = normalized
  currentPage.value = 1
  searchHistory.value = mergeSearchHistory(searchHistory.value, normalized, 8)
  saveHistory(searchHistory.value)
  syncUrlKeyword(normalized)
  fetchThemeData()
}

watch(
  [() => route.path, () => route.query.keyword],
  ([path, kw]) => {
    if (path !== '/theme-search') return
    const clean = typeof kw === 'string' ? kw.trim() : ''
    if (!clean) return
    if (clean !== activeKeyword || !hasSearchedTheme.value) {
      themeKeyword.value = clean
      activeKeyword = clean
      currentPage.value = 1
      searchHistory.value = mergeSearchHistory(searchHistory.value, clean, 8)
      saveHistory(searchHistory.value)
      fetchThemeData()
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

onBeforeUnmount(() => {
  searchController?.abort()
  suggestController?.abort()
})
</script>

<style scoped>
.theme-search-page {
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

.tabular {
  font-variant-numeric: tabular-nums;
}

.workbench-panel {
  border: 1px solid var(--dash-panel-border-color);
  border-radius: 10px;
  background: var(--card-bg-color);
  box-shadow: var(--dash-panel-shadow);
  padding: 18px 20px;
}

/* 顶部统一搜索栏 */
.search-hero {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.hero-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
}

.hero-title-group {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 10px;
}

.hero-title {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--text-color-primary);
}

.hero-subtitle {
  font-size: 12px;
  color: var(--dash-text-sub);
}

.source-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 12px;
  color: var(--dash-text-sub);
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
}

.source-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--dash-link);
}

.source-dot.cached {
  background: var(--color-fall);
}

.source-time {
  color: var(--dash-text-code);
}

.search-controls {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}

.search-input-group {
  flex: 1;
  min-width: 280px;
  display: flex;
  align-items: center;
}

.search-input-group :deep(.el-autocomplete) {
  flex: 1;
}

.search-input-group :deep(.el-input__wrapper) {
  height: 42px;
  border-radius: 8px 0 0 8px;
  box-shadow: 0 0 0 1px var(--dash-grid-border-accent, var(--dash-grid-border)) inset;
  background: var(--card-bg-color);
  font-size: 13px;
}

.search-input-group :deep(.el-input__wrapper.is-focus) {
  box-shadow: 0 0 0 1px var(--dash-link) inset;
}

.input-prefix-icon {
  color: var(--dash-text-code);
  font-size: 16px;
}

.suggest-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.suggest-name {
  font-weight: 600;
  color: var(--text-color-primary);
}

.suggest-hint {
  font-size: 12px;
  color: var(--dash-text-code);
}

.search-submit-btn {
  height: 42px;
  padding: 0 22px;
  border-radius: 0 8px 8px 0;
  font-weight: 600;
  background: var(--dash-link);
  border-color: var(--dash-link);
}

.match-mode-switch {
  display: inline-flex;
  align-items: center;
  padding: 3px;
  border-radius: 8px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  flex-shrink: 0;
}

.mode-btn {
  border: 1px solid transparent;
  background: transparent;
  color: var(--dash-text-sub);
  font-family: var(--font-family-sans);
  font-size: 12px;
  font-weight: 600;
  padding: 6px 12px;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.mode-btn.active {
  background: var(--card-bg-color);
  color: var(--dash-link);
  border-color: var(--dash-grid-border);
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.06);
}

.meta-bars {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.chip-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 12px;
}

.chip-row-label {
  color: var(--dash-text-sub);
  font-weight: 600;
  white-space: nowrap;
}

.kw-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 8px;
  border-radius: 6px;
  background: color-mix(in srgb, var(--dash-link) 12%, transparent);
  color: var(--dash-link);
  border: 1px solid color-mix(in srgb, var(--dash-link) 28%, transparent);
  font-weight: 600;
}

.kw-remove {
  border: none;
  background: transparent;
  color: inherit;
  cursor: pointer;
  font-size: 13px;
  line-height: 1;
  padding: 0 2px;
}

.quick-detail-btn {
  border: 1px solid color-mix(in srgb, var(--dash-link) 30%, transparent);
  background: transparent;
  color: var(--dash-link);
  border-radius: 6px;
  padding: 2px 10px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  font-family: var(--font-family-sans);
}

.quick-detail-btn:hover {
  background: color-mix(in srgb, var(--dash-link) 10%, transparent);
}

.history-chip {
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  color: var(--dash-text-sub);
  border-radius: 999px;
  padding: 2px 10px;
  font-size: 12px;
  cursor: pointer;
  font-family: var(--font-family-sans);
}

.history-chip:hover {
  color: var(--dash-link);
  border-color: var(--dash-link);
}

.clear-history-btn {
  border: none;
  background: transparent;
  color: var(--dash-text-code);
  font-size: 12px;
  cursor: pointer;
  padding: 2px 4px;
  font-family: var(--font-family-sans);
}

.clear-history-btn:hover {
  color: var(--text-color-primary);
}

.matched-boards-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  padding-top: 10px;
  border-top: 1px solid var(--dash-grid-divider);
  font-size: 12px;
}

.board-chip-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.board-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 10px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 600;
  font-family: var(--font-family-sans);
  cursor: pointer;
  background: color-mix(in srgb, var(--dash-link) 10%, transparent);
  color: var(--dash-link);
  border: 1px solid color-mix(in srgb, var(--dash-link) 25%, transparent);
  transition: all 0.15s ease;
}

.board-chip:hover {
  background: color-mix(in srgb, var(--dash-link) 18%, transparent);
}

.board-chip-arrow {
  font-size: 11px;
  opacity: 0.8;
}

/* 引导卡片 */
.guide-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.guide-card {
  padding: 14px 16px;
  border-radius: 8px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
}

.guide-card-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-color-primary);
  margin-bottom: 6px;
}

.guide-card-desc {
  margin: 0;
  font-size: 12px;
  line-height: 1.6;
  color: var(--dash-text-sub);
}

/* 结果区 */
.result-panel {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.result-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
}

.kpi-strip {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 12px;
}

.kpi-total {
  font-size: 13px;
  color: var(--text-color-primary);
}

.kpi-stat {
  font-weight: 600;
}

.kpi-stat.is-rise {
  color: var(--color-rise);
}

.kpi-stat.is-fall {
  color: var(--color-fall);
}

.kpi-stat.is-muted {
  color: var(--dash-text-code);
}

.kpi-badge-warn {
  padding: 2px 8px;
  border-radius: 5px;
  background: color-mix(in srgb, var(--el-color-warning, #d97706) 14%, transparent);
  color: var(--el-color-warning, #d97706);
  border: 1px solid color-mix(in srgb, var(--el-color-warning, #d97706) 30%, transparent);
  font-weight: 600;
}

.kpi-badge-info {
  padding: 2px 8px;
  border-radius: 5px;
  background: color-mix(in srgb, var(--dash-link) 12%, transparent);
  color: var(--dash-link);
  border: 1px solid color-mix(in srgb, var(--dash-link) 28%, transparent);
  font-weight: 600;
}

.filter-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.toggle-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 600;
  color: var(--dash-text-sub);
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  cursor: pointer;
  user-select: none;
}

.toggle-chip input {
  margin: 0;
  accent-color: var(--dash-link);
}

.toggle-chip.active {
  color: var(--dash-link);
  border-color: color-mix(in srgb, var(--dash-link) 45%, transparent);
  background: color-mix(in srgb, var(--dash-link) 10%, transparent);
}

.partial-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 12px;
  border-radius: 8px;
  font-size: 12px;
  background: color-mix(in srgb, var(--el-color-warning, #d97706) 12%, transparent);
  border: 1px solid color-mix(in srgb, var(--el-color-warning, #d97706) 35%, transparent);
  color: var(--el-color-warning, #d97706);
}

.partial-banner-text {
  display: flex;
  align-items: center;
  gap: 6px;
  font-weight: 600;
}

.retry-inline-btn {
  border: 1px solid var(--dash-link);
  background: transparent;
  color: var(--dash-link);
  border-radius: 5px;
  padding: 2px 10px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  font-family: var(--font-family-sans);
}

.retry-inline-btn:hover {
  background: color-mix(in srgb, var(--dash-link) 12%, transparent);
}

.sort-hint-bar {
  font-size: 12px;
  color: var(--dash-text-code);
}

/* 表格 */
.table-wrap {
  width: 100%;
  overflow-x: auto;
  border: 1px solid var(--dash-grid-border);
  border-radius: 8px;
}

.result-table {
  width: 100%;
  min-width: 1220px;
  border-collapse: collapse;
  table-layout: fixed;
}

.result-table th,
.result-table td {
  padding: 10px 10px;
  border-bottom: 1px solid var(--dash-grid-divider);
  border-right: 1px solid var(--dash-grid-divider);
  font-size: 13px;
  vertical-align: middle;
  color: var(--text-color-primary);
  text-align: left;
  box-sizing: border-box;
}

.result-table th:last-child,
.result-table td:last-child {
  border-right: none;
}

.result-table th {
  background-color: var(--dash-table-sticky-bg);
  color: var(--dash-text-sub);
  font-weight: 700;
  font-size: 12px;
  white-space: nowrap;
  border-bottom: 1px solid var(--dash-grid-border);
}

.result-table tbody tr.data-row:hover td {
  background-color: var(--dash-box-hover);
}

.num-col {
  text-align: right !important;
}

.col-fixed {
  position: sticky;
  background-color: var(--dash-table-sticky-cell-bg);
  z-index: 1;
}

.result-table thead th.col-fixed {
  background-color: var(--dash-table-sticky-bg);
  z-index: 3;
}

.result-table tbody tr.data-row:hover td.col-fixed {
  background-color: var(--dash-table-sticky-hover-bg);
}

.col-time { left: 0; width: 152px; }
.col-code { left: 152px; width: 88px; }
.col-name {
  left: 240px;
  width: 124px;
  border-right: 2px solid var(--dash-grid-border) !important;
}
.col-num { width: 86px; }
.col-cap { width: 104px; }
.col-ind { width: 104px; }
.col-theme { width: 210px; }
.col-limitinfo { width: 96px; }

.sortable-th {
  cursor: pointer;
  user-select: none;
}

.sortable-th:hover {
  color: var(--dash-link);
}

.sort-arrows {
  display: inline-block;
  margin-left: 4px;
  font-size: 10px;
  letter-spacing: -1px;
  opacity: 0.35;
  color: var(--dash-text-code);
}

.sort-arrows.is-asc,
.sort-arrows.is-desc {
  opacity: 1;
  color: var(--dash-link);
}

.stock-name-cell {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 4px;
}

.stock-link {
  border: none;
  background: transparent;
  padding: 0;
  color: var(--dash-link);
  cursor: pointer;
  font-weight: 700;
  font-size: 13px;
  font-family: var(--font-family-sans);
  text-align: left;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.stock-link:hover {
  text-decoration: underline;
}

.code-text {
  color: var(--text-color-primary);
}

.star-btn {
  border: none;
  background: transparent;
  padding: 0 2px;
  font-size: 14px;
  cursor: pointer;
  color: var(--dash-text-code);
  flex-shrink: 0;
}

.star-btn.starred {
  color: var(--el-color-warning, #d97706);
}

.time-text {
  color: var(--dash-link);
  font-size: 12px;
  font-weight: 600;
}

.muted-text {
  color: var(--dash-text-code);
}

.val-rise {
  color: var(--color-rise);
  font-weight: 700;
}

.val-fall {
  color: var(--color-fall);
  font-weight: 700;
}

.block-span {
  display: block;
}

.text-truncate {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.board-tags-cell {
  display: flex;
  align-items: center;
  gap: 4px;
  overflow: hidden;
}

.cell-board-pill {
  display: inline-block;
  max-width: 82px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  background: color-mix(in srgb, var(--dash-link) 10%, transparent);
  color: var(--dash-link);
  border: 1px solid color-mix(in srgb, var(--dash-link) 22%, transparent);
}

.cell-board-pill:hover {
  background: color-mix(in srgb, var(--dash-link) 20%, transparent);
}

.more-boards-pill {
  display: inline-block;
  padding: 2px 5px;
  border-radius: 4px;
  font-size: 12px;
  color: var(--dash-text-sub);
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  flex-shrink: 0;
}

.limit-info-badge {
  display: inline-block;
  padding: 2px 7px;
  border-radius: 4px;
  border: 1px solid color-mix(in srgb, var(--el-color-warning, #d97706) 40%, transparent);
  color: var(--el-color-warning, #d97706);
  font-size: 12px;
  font-weight: 600;
  background-color: color-mix(in srgb, var(--el-color-warning, #d97706) 12%, transparent);
  white-space: nowrap;
}

.empty-row td {
  text-align: center;
  padding: 36px 12px;
  color: var(--dash-text-sub);
}

.empty-state-box {
  display: inline-flex;
  align-items: center;
  gap: 10px;
}

/* 骨架屏 */
.sk-bar {
  height: 14px;
  border-radius: 4px;
  background: linear-gradient(90deg, var(--dash-box-bg) 25%, var(--dash-grid-divider) 50%, var(--dash-box-bg) 75%);
  background-size: 200% 100%;
  animation: sk-shimmer 1.2s ease-in-out infinite;
}
.w-85 { width: 85%; }
.w-80 { width: 80%; }
.w-70 { width: 70%; }
.w-65 { width: 65%; }

@keyframes sk-shimmer {
  0% { background-position: 200% 0; }
  100% { background-position: -200% 0; }
}

.table-pagination {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  padding-top: 4px;
}

.total-text {
  color: var(--dash-text-sub);
  font-size: 12px;
  font-weight: 600;
}

:deep(.el-pagination.is-background .el-pager li.is-active) {
  background: var(--dash-link);
}

@media (max-width: 960px) {
  .guide-grid {
    grid-template-columns: 1fr;
  }
  .col-fixed {
    position: static;
  }
}
</style>
