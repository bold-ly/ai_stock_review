<template>
  <div class="theme-concept-page">
    <!-- 顶部控制栏 -->
    <header class="page-header control-bar">
      <div class="control-left">
        <div class="control-pill date-pill">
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

        <el-button type="primary" round :loading="loading" class="action-btn" @click="handleRefresh">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>

        <el-button round class="action-btn soft-btn" @click="goLatest">
          返回实时数据
        </el-button>
      </div>

      <div class="control-right">
        <span class="info-text">
          追踪市场热门概念板块 · 数据日期:{{ query.date || '--' }} 最后更新:{{ lastUpdateTime }}
        </span>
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
          <el-icon :size="28"><Top /></el-icon>
        </div>
        <div class="stats-content">
          <div class="stats-label">上涨概念</div>
          <div class="stats-value rise">{{ summary.upCount }}<span class="stats-unit">个</span></div>
        </div>
      </article>

      <article class="stats-card green">
        <div class="stats-icon-wrap">
          <el-icon :size="28"><Bottom /></el-icon>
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
        <span class="search-hint">点击板块名称查看详情</span>
      </div>
      <div class="table-wrap">
        <table class="concept-table">
          <thead>
            <tr>
              <th class="col-rank">排序</th>
              <th class="col-name">板块名称</th>
              <th class="col-change">
                涨跌幅
                <el-icon class="sort-icon"><Sort /></el-icon>
              </th>
              <th class="col-5change">
                5日涨幅
                <el-icon class="sort-icon"><Sort /></el-icon>
              </th>
              <th class="col-updown">涨跌家数</th>
              <th class="col-limit">涨停家数</th>
              <th class="col-leader">领涨股</th>
              <th class="col-laggard">领跌股</th>
              <th class="col-fund">
                资金流向
                <el-icon class="sort-icon"><Sort /></el-icon>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, index) in pagedList" :key="row.code" class="data-row">
              <td class="cell-rank">{{ rankStart + index + 1 }}</td>
              <td class="cell-name">
                <span class="sector-link" @click="openSectorDialog(row)">{{ row.name }}</span>
              </td>
              <td class="cell-change" :class="valueClass(row.changePct)">
                <el-icon class="arrow-icon">
                  <Top v-if="row.changePct > 0" />
                  <Bottom v-else-if="row.changePct < 0" />
                  <Minus v-else />
                </el-icon>
                {{ fmtSigned(row.changePct, 2) }}%
              </td>
              <td class="cell-5change" :class="valueClass(row.fiveDayChange)">
                <el-icon class="arrow-icon">
                  <Top v-if="row.fiveDayChange > 0" />
                  <Bottom v-else-if="row.fiveDayChange < 0" />
                  <Minus v-else />
                </el-icon>
                {{ fmtSigned(row.fiveDayChange, 2) }}%
              </td>
              <td class="cell-updown">
                <span class="updown-num">{{ row.upCount }}</span>
                <span class="updown-sep">/</span>
                <span class="updown-num">{{ row.downCount }}</span>
                <span class="updown-sep">/</span>
                <span class="updown-num">{{ row.flatCount }}</span>
              </td>
              <td class="cell-limit rise">{{ row.limitUpCount }}</td>
              <td class="cell-leader">
                <div class="stock-tags">
                  <span
                    v-for="stock in row.leaderStocks"
                    :key="stock.name"
                    class="stock-tag rise-tag"
                  >
                    {{ stock.name }}{{ fmtSigned(stock.changePct, 2) }}%
                  </span>
                </div>
              </td>
              <td class="cell-laggard">
                <div class="stock-tags">
                  <span
                    v-for="stock in row.laggardStocks"
                    :key="stock.name"
                    class="stock-tag fall-tag"
                  >
                    {{ stock.name }}{{ fmtSigned(stock.changePct, 2) }}%
                  </span>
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
          :page-sizes="[10, 20, 50]"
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
import { ref, computed, watch, onMounted } from 'vue'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})
import { ElMessage } from 'element-plus'
import {
  Refresh, Top, Bottom, Minus, TrendCharts,
  Document, Sort,
} from '@element-plus/icons-vue'
import SectorStockDialog from '@/components/SectorStockDialog.vue'
import { getSectorsRealtime, getSectorDates } from '@/api/hotSectors'
import { getLatestDate, getDefaultDateRange, DEFAULT_QUERY_DAYS } from '@/utils/dateDefaults'

const PAGE_SIZE = 10

const query = ref({
  date: getLatestDate(),
  window: '今日',
})

const loading = ref(false)
const searchKeyword = ref('')
const currentPage = ref(1)
const pageSize = ref(PAGE_SIZE)
const lastUpdateTime = ref('--')

const windowOptions = ['今日', '5日', '10日']

const dialogVisible = ref(false)
const selectedSector = ref({ name: '', code: '' })

// ===================== Mock 数据（已删除，改为实时 API 获取） =====================

const rawList = ref([])

// ===================== 自动刷新监听 =====================
// 切换日期 → 自动重新加载
watch(() => query.value.date, (newVal, oldVal) => {
  if (newVal && newVal !== oldVal) {
    currentPage.value = 1
    handleRefresh()
  }
})

// 切换窗口(今日/5日/10日) → 自动重新加载
watch(() => query.value.window, (newVal, oldVal) => {
  if (newVal && newVal !== oldVal) {
    currentPage.value = 1
    handleRefresh()
  }
})

// ===================== 数据规范化 =====================
/**
 * 将 API 返回的概念板块数据映射为前端表格需要的格式
 * @param {Array} items - API 返回的 items 数组
 * @returns {Array} 前端格式的板块列表
 */
function normalizeBoardList(items) {
  if (!items || !Array.isArray(items)) return []

  // 根据当前窗口选择排序字段
  const windowSortMap = { '今日': 'changePct', '5日': 'fiveDayChange', '10日': 'tenDayChange' }
  const sortField = windowSortMap[query.value.window] || 'changePct'
  const sorted = [...items].sort((a, b) => (b[sortField] || 0) - (a[sortField] || 0))

  // 根据当前窗口选择对应资金流字段
  const windowFlowMap = {
    '今日': 'netMoneyFlow',
    '5日': 'fiveDayFlow',
    '10日': 'tenDayFlow',
  }
  const flowField = windowFlowMap[query.value.window] || 'netMoneyFlow'

  return sorted.map((item, idx) => {
    const upCount = item.upCount || 0
    const downCount = item.downCount || 0
    const flatCount = Math.max(0, (item.stockCount || 0) - upCount - downCount)

    // 领涨股构建：优先从新数组字段读取，fallback 到旧单字段
    const leaderStocks = (item.leaderStocks || []).map(s => ({
      name: s.name,
      changePct: s.changePct || 0,
    }))
    if (leaderStocks.length === 0 && item.leaderStock) {
      leaderStocks.push({
        name: item.leaderStock,
        changePct: item.leaderChange || 0,
      })
    }

    // 领跌股构建：优先从新数组字段读取，fallback 到旧单字段
    const laggardStocks = (item.laggardStocks || []).map(s => ({
      name: s.name,
      changePct: s.changePct || 0,
    }))
    if (laggardStocks.length === 0 && item.laggardStock) {
      laggardStocks.push({
        name: item.laggardStock,
        changePct: item.laggardChange || 0,
      })
    }

    return {
      rank: idx + 1,
      name: item.sectorName || '',
      code: item.sectorCode || '',
      changePct: item.changePct || 0,
      fiveDayChange: item.fiveDayChange || 0,
      upCount,
      downCount,
      flatCount,
      limitUpCount: item.limitUpCount || 0,
      leaderStocks,
      laggardStocks,
      fundFlow: item[flowField] || 0,
    }
  })
}

// ===================== 计算属性 =====================
const filteredList = computed(() => {
  let list = rawList.value
  const kw = searchKeyword.value.trim()
  if (kw) {
    list = list.filter(item =>
      item.name.includes(kw) || item.code.includes(kw),
    )
  }
  return list
})

const rankStart = computed(() => (currentPage.value - 1) * pageSize.value)

const pagedList = computed(() => {
  const start = rankStart.value
  return filteredList.value.slice(start, start + pageSize.value)
})

const summary = computed(() => {
  const list = rawList.value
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
function handleRefresh() {
  loading.value = true
  const today = getLatestDate()
  const useDb = query.value.date && query.value.date !== today

  if (!useDb) {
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
        rawList.value = normalizeBoardList(items)
        lastUpdateTime.value = new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })

        if (useDb) {
          if (items.length > 0) {
            ElMessage.success(`已加载 ${query.value.date} 历史数据，共 ${items.length} 个板块`)
          } else {
            ElMessage.warning(`${query.value.date} 暂无历史数据，系统将在每日首次加载时自动保存`)
          }
        } else {
          ElMessage.success(`数据已刷新，共 ${items.length} 个概念板块 (${query.value.window})`)
        }
      } else {
        ElMessage.warning(res?.message || '暂无数据')
        rawList.value = []
      }
    })
    .catch(err => {
      console.error('获取概念板块数据失败:', err)
      ElMessage.error('获取数据失败，请检查后端服务')
      rawList.value = []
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
  const abs = Math.abs(num)
  let text
  if (abs >= 10000) {
    text = `${(num / 10000).toFixed(2)}亿`
  } else {
    text = `${num.toFixed(2)}亿`
  }
  return text
}

function valueClass(value) {
  if (Number(value) > 0) return 'rise'
  if (Number(value) < 0) return 'fall'
  return 'neutral'
}

// ===================== 生命周期 =====================
onMounted(() => {
  if (props.isPreview) return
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
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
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
  min-width: 1680px;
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
  text-align: left;
  white-space: nowrap;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.concept-table td {
  height: 58px;
  padding: 10px 14px;
  border-bottom: 1px solid var(--dash-grid-border);
  font-size: var(--dash-content);
  font-weight: 600;
  vertical-align: middle;
  color: var(--text-color-primary);
}

.data-row:hover {
  background: var(--dash-box-hover);
}

.sort-icon {
  margin-left: 2px;
  font-size: var(--dash-content-sm);
  color: var(--dash-link);
  cursor: pointer;
}

.col-rank {
  width: 64px;
}

.col-name {
  width: 140px;
}

.col-change {
  width: 110px;
}

.col-5change {
  width: 110px;
}

.col-updown {
  width: 110px;
}

.col-limit {
  width: 90px;
}

.col-leader {
  width: 400px;
}

.col-laggard {
  width: 400px;
}

.col-fund {
  width: 110px;
}

.cell-rank {
  color: var(--text-color-primary);
  font-weight: 700;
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

.arrow-icon {
  margin-right: 2px;
  font-size: var(--dash-content-sm);
}

.cell-updown {
  display: flex;
  align-items: center;
  gap: 2px;
  font-size: var(--dash-content-sm);
}

.updown-num {
  color: var(--text-color-primary);
  font-weight: 600;
}

.updown-sep {
  color: var(--dash-text-label);
}

.stock-tags {
  display: flex;
  flex-wrap: nowrap;
  gap: 4px;
  overflow: hidden;
}

.stock-tag {
  display: inline-flex;
  align-items: center;
  height: 28px;
  padding: 0 10px;
  border-radius: 4px;
  font-size: var(--dash-content-sm);
  font-weight: 600;
  white-space: nowrap;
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
.rise {
  color: #d91b3c;
  font-weight: 700;
}

.fall {
  color: #008760;
  font-weight: 700;
}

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
</style>
