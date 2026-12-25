<template>
  <el-dialog
    v-model="dialogVisible"
    width="78%"
    :title="detailData?.source === '东方财富' ? detailData.title : '东方财富概念板'"
    :show-close="true"
    destroy-on-close
    class="kpl-theme-dialog"
  >
    <div v-loading="loading" class="dialog-content">
      <template v-if="detailData?.source === '东方财富'">
        <div class="dialog-meta-bar">
          <div class="dialog-meta-left tabular">
            <span class="meta-badge">东方财富概念板</span>
            <span v-if="detailData.sectorCode" class="meta-code">{{ detailData.sectorCode }}</span>
            <span class="meta-count">共 {{ allStocks.length }} 只成分股</span>
            <span v-if="detailData.cachedAt" class="meta-time">{{ detailData.cachedAt }}</span>
          </div>
          <span class="click-hint">点击股票代码或名称打开个股完整指标与 K 线</span>
        </div>

        <div v-if="detailData.partial && allStocks.length > 0" class="partial-tip">
          部分成分股暂未取得，当前展示已核实结果。
        </div>

        <div v-if="!allStocks.length" class="empty-data">暂未取得成分股</div>

        <template v-else>
          <!-- 行业筛选标签条（替代 20+ 平铺行业小表格） -->
          <div class="industry-filter-bar">
            <button
              type="button"
              class="ind-pill"
              :class="{ active: selectedIndustry === 'ALL' }"
              @click="selectIndustry('ALL')"
            >
              全部 <span class="tabular">({{ allStocks.length }})</span>
            </button>
            <button
              v-for="group in detailData.stockGroups"
              :key="group.groupName"
              type="button"
              class="ind-pill"
              :class="{ active: selectedIndustry === group.groupName }"
              @click="selectIndustry(group.groupName)"
            >
              {{ group.groupName }} <span class="tabular">({{ group.count }})</span>
            </button>
          </div>

          <!-- 单一紧凑行情表 -->
          <div class="dialog-table-wrap">
            <table class="stock-table">
              <thead>
                <tr>
                  <th class="col-code sortable-th" @click="toggleSort('stockCode')">
                    代码 <span class="sort-arrows" :class="arrowCls('stockCode')">▲▼</span>
                  </th>
                  <th class="col-name sortable-th" @click="toggleSort('stockName')">
                    名称 <span class="sort-arrows" :class="arrowCls('stockName')">▲▼</span>
                  </th>
                  <th class="col-num num-col sortable-th" @click="toggleSort('latestPrice')">
                    最新价 <span class="sort-arrows" :class="arrowCls('latestPrice')">▲▼</span>
                  </th>
                  <th class="col-num num-col sortable-th" @click="toggleSort('changePct')">
                    涨跌幅 <span class="sort-arrows" :class="arrowCls('changePct')">▲▼</span>
                  </th>
                  <th class="col-num num-col sortable-th" @click="toggleSort('turnoverRate')">
                    换手率 <span class="sort-arrows" :class="arrowCls('turnoverRate')">▲▼</span>
                  </th>
                  <th class="col-cap num-col sortable-th" @click="toggleSort('floatMarketCap')">
                    流通市值(亿) <span class="sort-arrows" :class="arrowCls('floatMarketCap')">▲▼</span>
                  </th>
                  <th class="col-cap num-col sortable-th" @click="toggleSort('totalMarketCap')">
                    总市值(亿) <span class="sort-arrows" :class="arrowCls('totalMarketCap')">▲▼</span>
                  </th>
                  <th class="col-ind sortable-th" @click="toggleSort('industry')">
                    所属行业 <span class="sort-arrows" :class="arrowCls('industry')">▲▼</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="stock in pagedStocks" :key="stock.stockCode">
                  <td class="col-code">
                    <button type="button" class="stock-link tabular" @click.stop="openStockDiag(stock)">
                      {{ stock.stockCode }}
                    </button>
                  </td>
                  <td class="col-name">
                    <button type="button" class="stock-link" @click.stop="openStockDiag(stock)">
                      {{ stock.stockName }}
                    </button>
                  </td>
                  <td class="col-num num-col tabular">{{ formatQuoteNumber(stock.latestPrice, 2) }}</td>
                  <td class="col-num num-col tabular">
                    <span :class="toneClass(stock.changePct)">{{ formatChangePct(stock.changePct) }}</span>
                  </td>
                  <td class="col-num num-col tabular">{{ formatQuoteNumber(stock.turnoverRate, 2, '%') }}</td>
                  <td class="col-cap num-col tabular">{{ formatQuoteNumber(stock.floatMarketCap, 2) }}</td>
                  <td class="col-cap num-col tabular">{{ formatQuoteNumber(stock.totalMarketCap, 2) }}</td>
                  <td class="col-ind">{{ stock.industry || '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="group-pagination">
            <span class="total-text tabular">共 {{ filteredAndSorted.length }} 只股票</span>
            <el-pagination
              v-model:current-page="currentPage"
              v-model:page-size="pageSize"
              layout="prev, pager, next, sizes"
              :total="filteredAndSorted.length"
              :page-sizes="[20, 50, 100]"
              size="small"
            />
          </div>
        </template>
      </template>

      <div v-else-if="!loading" class="empty-data">
        未匹配到唯一概念板详情，请从自动补全或匹配概念板胶囊中选择
      </div>
    </div>
  </el-dialog>
</template>

<script setup>
import { ref, computed, watch, inject, onBeforeUnmount } from 'vue'
import { getKplThemeDetail } from '@/api/themeSearch'
import { normalizeStockCode } from '@/utils/stockUtils'
import {
  formatQuoteNumber,
  formatChangePct,
  getChangeTone,
  nextSortState
} from '@/utils/themeSearchUtils'

const props = defineProps({
  visible: {
    type: Boolean,
    default: false
  },
  keyword: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['update:visible'])
const openStockDiagnosis = inject('openStockDiagnosis', null)

const dialogVisible = computed({
  get: () => props.visible,
  set: (val) => emit('update:visible', val)
})

const loading = ref(false)
const detailData = ref(null)
const selectedIndustry = ref('ALL')
const currentPage = ref(1)
const pageSize = ref(20)
const sortField = ref('changePct')
const sortOrder = ref('desc')

const allStocks = computed(() => {
  const groups = detailData.value?.stockGroups || []
  const list = []
  for (const g of groups) {
    for (const s of g.stocks || []) {
      list.push({ ...s, industry: s.industry || g.groupName || '行业未提供' })
    }
  }
  return list
})

const numericFields = new Set(['latestPrice', 'changePct', 'turnoverRate', 'floatMarketCap', 'totalMarketCap'])

const filteredAndSorted = computed(() => {
  const base = selectedIndustry.value === 'ALL'
    ? [...allStocks.value]
    : allStocks.value.filter((s) => s.industry === selectedIndustry.value)
  if (!sortField.value) return base
  const field = sortField.value
  const dir = sortOrder.value === 'asc' ? 1 : -1
  return base.sort((a, b) => {
    if (numericFields.has(field)) {
      const av = typeof a[field] === 'number' && Number.isFinite(a[field]) ? a[field] : null
      const bv = typeof b[field] === 'number' && Number.isFinite(b[field]) ? b[field] : null
      if (av === null && bv === null) return 0
      if (av === null) return 1
      if (bv === null) return -1
      return (av - bv) * dir
    }
    return String(a[field] ?? '').localeCompare(String(b[field] ?? ''), 'zh-CN') * dir
  })
})

const pagedStocks = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return filteredAndSorted.value.slice(start, start + pageSize.value)
})

const selectIndustry = (name) => {
  selectedIndustry.value = name
  currentPage.value = 1
}

const toggleSort = (field) => {
  const next = nextSortState(sortField.value, sortOrder.value, field)
  sortField.value = next.field
  sortOrder.value = next.order
  currentPage.value = 1
}

const arrowCls = (field) => {
  if (sortField.value !== field) return ''
  return sortOrder.value === 'asc' ? 'is-asc' : 'is-desc'
}

const toneClass = (val) => {
  const tone = getChangeTone(val)
  if (tone === 'rise') return 'val-rise'
  if (tone === 'fall') return 'val-fall'
  return 'muted-text'
}

const openStockDiag = (stock) => {
  const code = normalizeStockCode(stock?.stockCode)
  if (!code || !openStockDiagnosis) return
  openStockDiagnosis(code, stock.stockName || '', filteredAndSorted.value)
}

let requestId = 0
let controller = null
const fetchData = async () => {
  if (!props.keyword) return
  controller?.abort()
  controller = new AbortController()
  const id = ++requestId
  detailData.value = null
  selectedIndustry.value = 'ALL'
  currentPage.value = 1
  loading.value = true
  try {
    const res = await getKplThemeDetail(props.keyword, { signal: controller.signal })
    if (id !== requestId) return
    detailData.value = res?.success ? res.data : null
  } catch (error) {
    if (id !== requestId) return
    if (error?.name === 'CanceledError' || error?.code === 'ERR_CANCELED') return
    console.error('获取概念板详情失败:', error)
    detailData.value = null
  } finally {
    if (id === requestId) loading.value = false
  }
}

watch([() => props.visible, () => props.keyword], ([visible]) => {
  if (visible) {
    fetchData()
  } else {
    controller?.abort()
    requestId++
    detailData.value = null
    loading.value = false
  }
})

onBeforeUnmount(() => {
  controller?.abort()
})
</script>

<style scoped>
.kpl-theme-dialog :deep(.el-dialog) {
  background: var(--card-bg-color);
  border: 1px solid var(--dash-grid-border);
  font-family: var(--font-family-sans);
}

.kpl-theme-dialog :deep(.el-dialog__body) {
  padding: 16px 22px 20px;
  max-height: 78vh;
  overflow-y: auto;
  background: var(--card-bg-color);
}

.dialog-content {
  color: var(--text-color-primary);
  font-family: var(--font-family-sans);
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.tabular {
  font-variant-numeric: tabular-nums;
}

.dialog-meta-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}

.dialog-meta-left {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 12px;
}

.meta-badge {
  padding: 2px 8px;
  border-radius: 5px;
  background: color-mix(in srgb, var(--dash-link) 12%, transparent);
  color: var(--dash-link);
  border: 1px solid color-mix(in srgb, var(--dash-link) 28%, transparent);
  font-weight: 600;
}

.meta-code,
.meta-time {
  color: var(--dash-text-code);
}

.meta-count {
  font-weight: 600;
  color: var(--text-color-primary);
}

.click-hint {
  font-size: 12px;
  color: var(--dash-text-sub);
}

.partial-tip {
  padding: 6px 10px;
  border-radius: 6px;
  font-size: 12px;
  background: color-mix(in srgb, var(--el-color-warning, #d97706) 12%, transparent);
  color: var(--el-color-warning, #d97706);
  border: 1px solid color-mix(in srgb, var(--el-color-warning, #d97706) 30%, transparent);
}

.industry-filter-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  max-height: 112px;
  overflow-y: auto;
  padding: 8px;
  border-radius: 8px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
}

.ind-pill {
  border: 1px solid var(--dash-grid-border);
  background: var(--card-bg-color);
  color: var(--dash-text-sub);
  border-radius: 6px;
  padding: 3px 9px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  font-family: var(--font-family-sans);
}

.ind-pill:hover {
  border-color: var(--dash-link);
  color: var(--dash-link);
}

.ind-pill.active {
  background: var(--dash-link);
  border-color: var(--dash-link);
  color: #ffffff;
}

.dialog-table-wrap {
  width: 100%;
  overflow-x: auto;
  border: 1px solid var(--dash-grid-border);
  border-radius: 8px;
}

.stock-table {
  width: 100%;
  min-width: 780px;
  border-collapse: collapse;
}

.stock-table th,
.stock-table td {
  padding: 9px 10px;
  font-size: 13px;
  border-bottom: 1px solid var(--dash-grid-divider);
  color: var(--text-color-primary);
  text-align: left;
  white-space: nowrap;
}

.stock-table th {
  background-color: var(--dash-table-sticky-bg);
  color: var(--dash-text-sub);
  font-weight: 700;
  font-size: 12px;
  border-bottom: 1px solid var(--dash-grid-border);
}

.stock-table tbody tr:hover td {
  background-color: var(--dash-box-hover);
}

.num-col {
  text-align: right !important;
}

.sortable-th {
  cursor: pointer;
  user-select: none;
}

.sortable-th:hover {
  color: var(--dash-link);
}

.sort-arrows {
  display: inline-block;
  margin-left: 3px;
  font-size: 10px;
  letter-spacing: -1px;
  opacity: 0.35;
}

.sort-arrows.is-asc,
.sort-arrows.is-desc {
  opacity: 1;
  color: var(--dash-link);
}

.stock-link {
  border: none;
  background: transparent;
  padding: 0;
  color: var(--dash-link);
  cursor: pointer;
  font-weight: 600;
  font-size: 13px;
  font-family: var(--font-family-sans);
}

.stock-link:hover {
  text-decoration: underline;
}

.val-rise {
  color: var(--color-rise);
  font-weight: 700;
}

.val-fall {
  color: var(--color-fall);
  font-weight: 700;
}

.muted-text {
  color: var(--dash-text-code);
}

.group-pagination {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.total-text {
  font-size: 12px;
  color: var(--dash-text-sub);
}

.empty-data {
  text-align: center;
  padding: 36px 0;
  color: var(--dash-text-sub);
  font-size: 13px;
}
</style>
