<template>
  <div class="theme-hot-sector-growth-page">
    <section class="table-panel">
      <div class="panel-header">
        <h3 class="table-title">热点板块涨幅数据 <span class="total-count">({{ totalCount }} 条)</span></h3>
        <div class="panel-header-actions">
          <div class="control-pill date-pill">
            <el-icon class="field-icon"><Filter /></el-icon>
            <span class="field-label">选择日期</span>
            <el-date-picker
              v-model="query.date"
              type="date"
              value-format="YYYY-MM-DD"
              format="YYYY-MM-DD"
              :clearable="false"
              :editable="false"
              :disabled-date="disabledDate"
              class="base-date-picker"
              placeholder="选择日期"
            />
          </div>

          <el-button type="primary" round :loading="loading" class="action-btn" @click="handleRefresh">
            <el-icon><Refresh /></el-icon> 刷新
          </el-button>
        </div>
      </div>

      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th class="col-name" @click="handleSort('stockName')">
                股票名称
                <el-icon class="sort-icon" :class="sortIconClass('stockName')"><Sort /></el-icon>
              </th>
              <th class="col-sector" @click="handleSort('sector')">
                板块
                <el-icon class="sort-icon" :class="sortIconClass('sector')"><Sort /></el-icon>
              </th>
              <th class="col-explanation">涨停解读</th>
              <th
                v-for="col in numericColumns"
                :key="col.key"
                :class="col.className"
                @click="handleSort(col.key)"
              >
                {{ col.label }}
                <el-icon class="sort-icon" :class="sortIconClass(col.key)"><Sort /></el-icon>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="loading && dataList.length === 0">
              <td colspan="10" class="empty-text">数据加载中...</td>
            </tr>
            <tr v-else-if="dataList.length === 0">
              <td colspan="10" class="empty-text">暂无数据</td>
            </tr>
            <tr v-for="row in dataList" :key="row.stockCode" class="data-row">
              <td class="cell-name">
                <a href="javascript:void(0)" class="stock-link" @click.prevent.stop="openStockDiagnosis?.(row.stockCode, row.stockName)" style="text-decoration: none; display: flex; flex-direction: column; cursor: pointer;">
                  <span>{{ row.stockName }}</span>
                  <span class="stock-code-sub">({{ row.stockCode }})</span>
                </a>
              </td>
              <td class="cell-sector">
                <div class="sector-tags">
                  <span
                    v-for="tag in getSectorTags(row)"
                    :key="`${row.stockCode}-${tag}`"
                    class="sector-tag"
                    :style="getSectorTagStyle(tag)"
                  >{{ tag }}</span>
                  <span v-if="getSectorTags(row).length === 0" class="sector-empty">--</span>
                </div>
              </td>
              <td class="cell-explanation">
                <div v-if="row.explanation && row.explanation !== '--'" class="explanation-text">
                  {{ row.explanation }}
                </div>
                <span v-else>--</span>
              </td>
              <td class="cell-price">¥{{ row.limitPrice.toFixed(2) }}</td>
              <td class="cell-change rise">{{ row.changePct.toFixed(2) }}</td>
              <td class="cell-days">{{ row.daysBoards }}</td>
              <td class="cell-consecutive">{{ row.consecutiveBoards }}</td>
              <td class="cell-marketcap">{{ row.circulatingMarketCap.toFixed(2) }}</td>
              <td class="cell-firstseal">{{ row.firstSealTime }}</td>
              <td class="cell-turnover">{{ row.turnoverRate.toFixed(2) }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="table-pagination">
        <span class="total-text">共{{ totalCount }}条</span>
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="totalCount"
          layout="sizes, prev, pager, next, jumper"
          background
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
        />
      </div>
    </section>
  </div>
</template>

<script setup>
const openStockDiagnosis = inject('openStockDiagnosis', null)
import { ref, computed, onMounted, watch, inject } from 'vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import { Filter, Refresh, Sort } from '@element-plus/icons-vue'
import { getHotSectorGrowth } from '@/api/themeHotSectorGrowth'
import { getLatestDate } from '@/utils/dateDefaults'

const FETCH_PAGE_SIZE = 500

const SECTOR_TAG_STYLES = [
  { background: 'rgba(59, 113, 255, 0.2)', borderColor: 'rgba(59, 113, 255, 0.45)', color: '#6ea8ff' },
  { background: 'rgba(255, 107, 129, 0.18)', borderColor: 'rgba(255, 107, 129, 0.45)', color: '#ff8fa3' },
  { background: 'rgba(255, 165, 2, 0.18)', borderColor: 'rgba(255, 165, 2, 0.45)', color: '#ffc048' },
  { background: 'rgba(46, 213, 115, 0.18)', borderColor: 'rgba(46, 213, 115, 0.45)', color: '#6ee7a0' },
  { background: 'rgba(165, 94, 234, 0.18)', borderColor: 'rgba(165, 94, 234, 0.45)', color: '#c39bff' },
  { background: 'rgba(72, 219, 251, 0.18)', borderColor: 'rgba(72, 219, 251, 0.45)', color: '#7ee9ff' },
  { background: 'rgba(255, 71, 87, 0.18)', borderColor: 'rgba(255, 71, 87, 0.45)', color: '#ff7b8a' },
  { background: 'rgba(30, 144, 255, 0.18)', borderColor: 'rgba(30, 144, 255, 0.45)', color: '#5eb3ff' },
]

const numericColumns = [
  { key: 'limitPrice', label: '涨停价', className: 'col-price' },
  { key: 'changePct', label: '涨幅', className: 'col-change' },
  { key: 'daysBoards', label: '几天几板', className: 'col-days' },
  { key: 'consecutiveBoards', label: '连板', className: 'col-consecutive' },
  { key: 'circulatingMarketCap', label: '流通市值(亿)', className: 'col-marketcap' },
  { key: 'firstSealTime', label: '首封', className: 'col-firstseal' },
  { key: 'turnoverRate', label: '换手率', className: 'col-turnover' },
]

const query = ref({
  date: getLatestDate()
})

const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(50)
const allData = ref([])
const sortKey = ref('')
const sortOrder = ref('desc')

const totalCount = computed(() => allData.value.length)

const sortedAllData = computed(() => {
  const list = [...allData.value]
  if (!sortKey.value) return list
  list.sort((a, b) => {
    const cmp = compareRows(a, b, sortKey.value)
    return sortOrder.value === 'asc' ? cmp : -cmp
  })
  return list
})

const dataList = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return sortedAllData.value.slice(start, start + pageSize.value)
})

const fetchData = async (silent = false) => {
  if (!silent) loading.value = true
  try {
    const res = await getHotSectorGrowth({
      date: query.value.date,
      page: 1,
      pageSize: FETCH_PAGE_SIZE
    })

    if (res && res.success) {
      allData.value = res.data.items || []
      if ((res.data.total || 0) > allData.value.length) {
        console.warn('涨停数据未完全加载，请增大 pageSize')
      }
    } else if (!silent) {
      allData.value = []
    }
  } catch (error) {
    console.error('获取热点板块涨幅数据失败:', error)
    if (!silent) allData.value = []
  } finally {
    if (!silent) loading.value = false
  }
}

// 接入全局自动刷新心跳调度器 (离开页面自动解绑)
useAutoRefresh('ThemeHotSectorGrowth', fetchData)

const handleRefresh = () => {
  currentPage.value = 1
  fetchData(false)
}

let lastPageSize = pageSize.value
const handleSizeChange = (val) => {
  if (val === lastPageSize) return
  lastPageSize = val
  currentPage.value = 1
}

const handleCurrentChange = () => {
  // 客户端分页，无需重新请求
}

const handleSort = (key) => {
  if (sortKey.value === key) {
    sortOrder.value = sortOrder.value === 'asc' ? 'desc' : 'asc'
  } else {
    sortKey.value = key
    sortOrder.value = 'desc'
  }
  currentPage.value = 1
}

const sortIconClass = (key) => ({
  'is-active': sortKey.value === key,
  'is-asc': sortKey.value === key && sortOrder.value === 'asc',
  'is-desc': sortKey.value === key && sortOrder.value === 'desc',
})

const getSectorTags = (row) => {
  if (Array.isArray(row.sectors) && row.sectors.length) {
    return row.sectors
  }
  if (row.sector && row.sector !== '--') {
    return row.sector.split(/[,，、+]/).map((s) => s.trim()).filter(Boolean)
  }
  return []
}

const getSectorColorIndex = (name) => {
  const str = String(name || '').trim()
  if (!str) return 0
  let hash = 0
  for (let i = 0; i < str.length; i += 1) {
    hash = (hash * 31 + str.charCodeAt(i)) >>> 0
  }
  return hash % SECTOR_TAG_STYLES.length
}

const getSectorTagStyle = (tagName) => {
  const style = SECTOR_TAG_STYLES[getSectorColorIndex(tagName)]
  return {
    background: style.background,
    borderColor: style.borderColor,
    color: style.color,
  }
}

const parseDaysBoards = (val) => {
  if (!val || val === '--') return 0
  const s = String(val)
  const slash = s.match(/(\d+)\/(\d+)/)
  if (slash) return Number(slash[1]) * 100 + Number(slash[2])
  const cn = s.match(/(\d+)天(\d+)板/)
  if (cn) return Number(cn[1]) * 100 + Number(cn[2])
  const md = s.match(/(\d+)月(\d+)日/)
  if (md) return Number(md[2]) * 100 + Number(md[1])
  return 0
}

const parseConsecutive = (val) => {
  const m = String(val || '').match(/(\d+)/)
  return m ? Number(m[1]) : 0
}

const parseSealTime = (val) => {
  if (!val || val === '--') return 0
  const parts = String(val).split(':').map(Number)
  if (parts.length !== 3 || parts.some((n) => Number.isNaN(n))) return 0
  return parts[0] * 3600 + parts[1] * 60 + parts[2]
}

const getSortValue = (row, key) => {
  switch (key) {
    case 'stockName':
      return row.stockName || ''
    case 'sector':
      return getSectorTags(row).join('、')
    case 'limitPrice':
      return Number(row.limitPrice) || 0
    case 'changePct':
      return Number(row.changePct) || 0
    case 'daysBoards':
      return parseDaysBoards(row.daysBoards)
    case 'consecutiveBoards':
      return parseConsecutive(row.consecutiveBoards)
    case 'circulatingMarketCap':
      return Number(row.circulatingMarketCap) || 0
    case 'firstSealTime':
      return parseSealTime(row.firstSealTime)
    case 'turnoverRate':
      return Number(row.turnoverRate) || 0
    default:
      return ''
  }
}

const compareRows = (a, b, key) => {
  const va = getSortValue(a, key)
  const vb = getSortValue(b, key)
  if (typeof va === 'number' && typeof vb === 'number') {
    return va - vb
  }
  return String(va).localeCompare(String(vb), 'zh-CN')
}

watch(() => query.value.date, (newVal, oldVal) => {
  if (newVal && newVal !== oldVal) {
    handleRefresh()
  }
})

const disabledDate = (time) => time.getTime() > Date.now()

onMounted(() => {
  fetchData()
})
</script>

<style scoped>
.theme-hot-sector-growth-page {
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

.table-panel {
  flex-shrink: 0;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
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

.panel-header-actions {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  margin-left: auto;
}

.control-pill,
.auto-refresh-pill {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 42px;
  padding: 0 16px;
  border-radius: 20px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
}

.field-icon {
  color: var(--dash-link);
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

.action-btn {
  height: 42px;
  border-radius: 20px;
  font-weight: 600;
  font-size: var(--dash-content-sm);
}

.table-title {
  margin: 0;
  font-size: var(--dash-card-title);
  font-weight: 700;
  color: var(--text-color-primary);
}

.total-count {
  font-weight: 600;
  color: var(--dash-text-label);
  font-size: var(--dash-content);
  margin-left: 4px;
}

.table-wrap {
  overflow-x: auto;
  padding: 0 22px;
}

.data-table {
  width: 100%;
  min-width: 1280px;
  border-collapse: collapse;
  table-layout: fixed;
}

.data-table thead {
  background: var(--dash-box-bg);
}

.data-table th {
  height: 60px;
  padding: 0 12px;
  color: var(--text-color-primary);
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
  text-align: center;
  white-space: nowrap;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
  cursor: pointer;
  user-select: none;
}

.col-explanation {
  cursor: default;
  font-size: calc(var(--dash-content) + 1px);
}

.data-table td {
  min-height: 64px;
  height: auto;
  padding: 14px 12px;
  border-bottom: 1px dashed var(--dash-link);
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 600;
  line-height: 1.55;
  vertical-align: middle;
  color: var(--text-color-primary);
  text-align: center;
}

.data-table tbody tr:last-child td {
  border-bottom: none;
}

.data-row:hover {
  background: var(--dash-box-hover);
}

.data-row:hover td {
  border-bottom-color: var(--dash-grid-border-accent);
}

.sort-icon {
  margin-left: 2px;
  font-size: calc(var(--dash-content-sm) + 1px);
  color: var(--dash-link);
  vertical-align: middle;
  opacity: 0.55;
  transition: opacity 0.2s, color 0.2s;
}

.sort-icon.is-active {
  opacity: 1;
  color: #ff6b81;
}

.col-name { width: 150px; }
.col-sector { width: 220px; }
.col-explanation { width: 280px; }
.col-price { width: 96px; }
.col-change { width: 88px; }
.col-days { width: 96px; }
.col-consecutive { width: 88px; }
.col-marketcap { width: 120px; }
.col-firstseal { width: 96px; }
.col-turnover { width: 88px; }

.cell-name {
  line-height: 1.45;
}

.stock-link {
  color: var(--dash-link);
  cursor: pointer;
  font-weight: 700;
  font-size: calc(var(--dash-content) + 2px);
}

.stock-link:hover {
  text-decoration: underline;
}

.stock-code-sub {
  display: block;
  color: var(--dash-text-label);
  font-size: var(--dash-content);
  font-weight: 600;
  margin-top: 2px;
}

.sector-tags {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 6px;
}

.sector-tag {
  display: inline-flex;
  align-items: center;
  max-width: 100%;
  padding: 3px 8px;
  border-radius: 6px;
  border: 1px solid;
  font-size: var(--dash-content-sm);
  font-weight: 700;
  line-height: 1.35;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sector-empty {
  color: var(--dash-text-label);
}

.cell-explanation {
  line-height: 1.6;
  text-align: center;
}

.explanation-text {
  white-space: normal;
  word-break: break-word;
  overflow-wrap: anywhere;
  text-align: center;
  line-height: 1.65;
  font-size: var(--dash-content);
  font-weight: 600;
}

.cell-price,
.cell-marketcap,
.cell-turnover,
.cell-change {
  font-family: monospace;
  font-size: calc(var(--dash-content) + 2px);
}

.cell-change {
  font-weight: 700;
  font-size: calc(var(--dash-content) + 3px);
}

.rise {
  color: #ef4444;
  font-weight: 800;
}

.empty-text {
  text-align: center !important;
  color: var(--dash-text-label);
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 600;
  padding: 40px 0 !important;
  border-bottom: none !important;
}

.table-pagination {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 16px;
  padding: 14px 22px 18px;
  border-top: 1px dashed var(--dash-link);
}

.total-text {
  color: var(--text-color-primary);
  font-size: var(--dash-content);
  font-weight: 600;
}

:deep(.el-pagination.is-background .el-pager li.is-active) {
  background: var(--dash-link);
}
</style>
