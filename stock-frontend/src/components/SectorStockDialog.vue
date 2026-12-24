<template>
  <el-dialog
    v-model="dialogVisible"
    width="min(90vw, 920px)"
    align-center
    destroy-on-close
    append-to-body
    :show-close="false"
    class="sector-stock-dialog"
    @close="handleClose"
  >
    <template #header>
      <div class="dialog-header">
        <div class="dialog-title">
          <span class="sector-name">{{ sectorName }}</span>
          <span class="sector-code">板块代码:{{ sectorCode || '--' }}</span>
          <span class="sector-count">
            共 {{ totalCount }} 只个股
            <template v-if="totalCount > 0">
              （领涨 {{ leaderCount }} / 领跌 {{ laggardCount }}）
            </template>
            ，{{ sortHint }}
          </span>
        </div>
        <button class="dialog-close" @click="dialogVisible = false">
          <el-icon><Close /></el-icon>
        </button>
      </div>
    </template>

    <div class="dialog-body" v-loading="loading">
      <div class="stock-table-wrap">
        <table class="stock-table">
          <colgroup>
            <col class="wg-name" />
            <col class="wg-price" />
            <col class="wg-change" />
            <col class="wg-turnover" />
            <col class="wg-circulate" />
            <col class="wg-total" />
          </colgroup>
          <thead>
            <tr>
              <th class="th-name">股票名称</th>
              <th class="th-sortable" @click="handleSort('latestPrice')">
                最新价
                <el-icon class="sort-icon" :class="sortIconClass('latestPrice')"><Sort /></el-icon>
              </th>
              <th class="th-sortable" @click="handleSort('changePct')">
                涨跌幅
                <el-icon class="sort-icon" :class="sortIconClass('changePct')"><Sort /></el-icon>
              </th>
              <th class="th-sortable" @click="handleSort('turnoverRate')">
                换手率
                <el-icon class="sort-icon" :class="sortIconClass('turnoverRate')"><Sort /></el-icon>
              </th>
              <th class="th-sortable" @click="handleSort('circulatingMarketCap')">
                流通市值
                <el-icon class="sort-icon" :class="sortIconClass('circulatingMarketCap')"><Sort /></el-icon>
              </th>
              <th class="th-sortable" @click="handleSort('totalMarketCap')">
                总市值
                <el-icon class="sort-icon" :class="sortIconClass('totalMarketCap')"><Sort /></el-icon>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="!loading && stockList.length === 0">
              <td colspan="6" class="empty-cell">暂无成分股数据</td>
            </tr>
            <tr v-for="row in pagedStockList" :key="row.code" class="stock-row">
              <td class="td-name">
                <a
                  href="javascript:void(0)"
                  class="name-cell-inner stock-link"
                  @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)"
                  style="text-decoration: none; color: inherit; display: block; cursor: pointer;"
                >
                  <div class="name-line">
                    <span class="stock-name-text">{{ row.name }}</span>
                    <span class="stock-code-text">{{ row.code }}</span>
                    <span v-if="row.role === 'leader'" class="role-tag leader-tag">领涨</span>
                    <span v-else-if="row.role === 'laggard'" class="role-tag laggard-tag">领跌</span>
                    <span v-else class="role-tag flat-tag">成分股</span>
                  </div>
                  <div v-if="row.desc && row.desc !== '--'" class="desc-line">{{ row.desc }}</div>
                </a>
              </td>
              <td class="td-num">
                <span class="price-prefix">¥</span>{{ formatPrice(row.latestPrice) }}
              </td>
              <td class="td-num" :class="valueClass(row.changePct)">
                {{ fmtSigned(row.changePct, 2) }}%
              </td>
              <td class="td-num">
                {{ formatPercent(row.turnoverRate) }}%
              </td>
              <td class="td-num">
                {{ row.circulatingMarketCapText }}亿
              </td>
              <td class="td-num">
                {{ row.totalMarketCapText }}亿
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="dialog-pagination">
        <span class="total-text">共{{ totalCount }}条</span>
        <el-select v-model="pageSize" class="page-size-select" size="default">
          <el-option label="20条/页" :value="20" />
          <el-option label="50条/页" :value="50" />
          <el-option label="100条/页" :value="100" />
        </el-select>
        <el-pagination
          v-model:current-page="currentPage"
          :page-size="pageSize"
          :total="totalCount"
          layout="prev, pager, next, jumper"
          background
          small
          @current-change="handlePageChange"
        />
      </div>
    </div>
  </el-dialog>
</template>

<script setup>
import { ref, computed, watch, inject } from 'vue'
import { ElMessage } from 'element-plus'
import { Close, Sort } from '@element-plus/icons-vue'
import { getBoardStocks, getSectorsRealtime } from '@/api/hotSectors'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const SORT_LABELS = {
  latestPrice: '最新价',
  changePct: '涨跌幅',
  turnoverRate: '换手率',
  circulatingMarketCap: '流通市值',
  totalMarketCap: '总市值',
}

const props = defineProps({
  visible: { type: Boolean, default: false },
  sectorName: { type: String, default: '' },
  sectorCode: { type: String, default: '' },
})

const emit = defineEmits(['update:visible'])

const dialogVisible = computed({
  get: () => props.visible,
  set: (val) => emit('update:visible', val),
})

const currentPage = ref(1)
const pageSize = ref(20)
const loading = ref(false)
const stockList = ref([])
const sortKey = ref('changePct')
const sortOrder = ref('desc')

function normalizeStockList(items) {
  if (!items || !Array.isArray(items)) return []

  return items.map((item) => {
    const changePct = Number(item.changePct) || 0

    const circulatingMarketCap = item.circulatingMarketCap
      ? Number(item.circulatingMarketCap) / 1e8
      : 0
    const totalMarketCap = item.totalMarketCap
      ? Number(item.totalMarketCap) / 1e8
      : 0

    return {
      name: item.name || '',
      code: item.code || '',
      desc: [item.industry, item.region].filter(Boolean).join(' | ') || '--',
      latestPrice: Number(item.latestPrice) || 0,
      changePct,
      turnoverRate: Number(item.turnoverRate) || 0,
      circulatingMarketCap,
      totalMarketCap,
      circulatingMarketCapText: circulatingMarketCap.toFixed(2),
      totalMarketCapText: totalMarketCap.toFixed(2),
    }
  })
}

watch(
  () => props.visible,
  async (val) => {
    if (val) {
      currentPage.value = 1
      sortKey.value = 'changePct'
      sortOrder.value = 'desc'
      loading.value = true
      stockList.value = []

      let code = String(props.sectorCode || '').trim()
      // 兜底：外部仅传板块名称时，从实时板块行情按名称解析代码
      if (!code && props.sectorName) {
        try {
          const sRes = await getSectorsRealtime({ page_size: 500 })
          const items = sRes?.success && Array.isArray(sRes.data?.items) ? sRes.data.items : []
          const match = items.find(
            (item) => item.sectorName === props.sectorName || item.name === props.sectorName
          )
          code = String(match?.sectorCode || match?.conceptCode || match?.code || '').trim()
        } catch (e) {
          console.warn('根据板块名称解析板块代码失败', e)
        }
      }

      if (code) {
        try {
          const res = await getBoardStocks(code)
          if (res && res.success && res.data) {
            stockList.value = normalizeStockList(res.data.items || [])
            if (!stockList.value.length) {
              ElMessage.warning('该板块暂无成分股数据')
            }
          } else {
            ElMessage.warning('暂无成分股数据')
            stockList.value = []
          }
        } catch (err) {
          console.error('获取成分股失败:', err)
          ElMessage.error('获取成分股数据失败')
          stockList.value = []
        } finally {
          loading.value = false
        }
      } else {
        loading.value = false
        ElMessage.warning('未找到该板块代码，无法获取成分股')
      }
    }
  },
)

watch(pageSize, () => {
  currentPage.value = 1
})

const sortHint = computed(() => {
  const label = SORT_LABELS[sortKey.value] || '涨跌幅'
  const dir = sortOrder.value === 'asc' ? '升序' : '降序'
  return `按${label}${dir}`
})

const totalCount = computed(() => stockList.value.length)

const sortedStockList = computed(() => {
  const key = sortKey.value
  const list = stockList.value.map(item => ({ ...item, role: 'flat' }))
  list.sort((a, b) => {
    const va = Number(a[key]) || 0
    const vb = Number(b[key]) || 0
    return sortOrder.value === 'asc' ? va - vb : vb - va
  })
  if (list.length > 1) {
    list[0].role = 'leader'
    list[list.length - 1].role = 'laggard'
  }
  return list
})

const leaderCount = computed(() => sortedStockList.value.filter(s => s.role === 'leader').length)
const laggardCount = computed(() => sortedStockList.value.filter(s => s.role === 'laggard').length)

const pagedStockList = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return sortedStockList.value.slice(start, start + pageSize.value)
})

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
  'is-active': sortKey.value === key,
  'is-asc': sortKey.value === key && sortOrder.value === 'asc',
  'is-desc': sortKey.value === key && sortOrder.value === 'desc',
})

function handlePageChange(page) {
  currentPage.value = page
}

function handleClose() {
  currentPage.value = 1
  stockList.value = []
}

function formatPrice(value) {
  if (value == null) return '--'
  return Number(value).toFixed(2)
}

function formatPercent(value) {
  if (value == null) return '--'
  return Number(value).toFixed(2)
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

function valueClass(value) {
  if (Number(value) > 0) return 'rise'
  if (Number(value) < 0) return 'fall'
  return 'neutral'
}
</script>

<style scoped>
.dialog-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  padding: 14px 18px 0;
}

.dialog-title {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  min-width: 0;
}

.sector-name {
  font-size: calc(var(--dash-content) + 4px);
  font-weight: 700;
  color: var(--text-color-primary);
}

.sector-code {
  display: inline-flex;
  align-items: center;
  height: 26px;
  padding: 0 8px;
  border-radius: 6px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  color: var(--dash-link);
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

.sector-count {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

.dialog-close {
  width: 32px;
  height: 32px;
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--dash-grid-border);
  border-radius: 8px;
  background: var(--dash-box-bg);
  color: var(--dash-text-label);
  cursor: pointer;
}

.dialog-close:hover {
  background: var(--dash-box-hover);
  color: var(--text-color-primary);
}

.dialog-body {
  padding: 10px 18px 14px;
  display: flex;
  flex-direction: column;
  max-height: calc(100vh - 120px);
  overflow: hidden;
}

.stock-table-wrap {
  flex: 1;
  min-height: 0;
  overflow: auto;
  max-height: calc(100vh - 210px);
}

.stock-table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
}

.wg-name { width: 30%; }
.wg-price { width: 12%; }
.wg-change { width: 12%; }
.wg-turnover { width: 12%; }
.wg-circulate { width: 17%; }
.wg-total { width: 17%; }

.stock-table thead {
  position: sticky;
  top: 0;
  z-index: 2;
  background: var(--dash-box-bg);
}

.stock-table th {
  height: 50px;
  padding: 0 10px;
  color: var(--text-color-primary);
  font-size: calc(var(--dash-content) + 1px);
  font-weight: 700;
  text-align: center;
  white-space: nowrap;
  border-bottom: 2px solid var(--dash-grid-border);
}

.th-name {
  text-align: left;
  padding-left: 10px;
}

.th-sortable {
  cursor: pointer;
  user-select: none;
}

.sort-icon {
  margin-left: 2px;
  font-size: 12px;
  color: var(--dash-link);
  vertical-align: middle;
  opacity: 0.5;
}

.sort-icon.is-active {
  opacity: 1;
  color: #ff6b81;
}

.stock-table td {
  padding: 16px 10px;
  min-height: 72px;
  border-bottom: 1px solid var(--dash-grid-border);
  font-size: var(--dash-content);
  font-weight: 600;
  vertical-align: middle;
  text-align: center;
  color: var(--text-color-primary);
}

.td-name {
  text-align: left;
  padding: 16px 12px;
  vertical-align: middle;
}

.name-cell-inner {
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: flex-start;
  min-height: 56px;
  gap: 8px;
}

.td-num {
  white-space: nowrap;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  font-size: calc(var(--dash-content) + 1px);
}

.stock-row:hover {
  background: var(--dash-box-hover);
}

.name-line {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  line-height: 1.5;
  width: 100%;
}

.stock-name-text {
  color: var(--dash-link);
  font-weight: 700;
  font-size: calc(var(--dash-content) + 2px);
}

.stock-code-text {
  color: var(--dash-text-label);
  font-size: var(--dash-content);
  font-weight: 600;
}

.role-tag {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 8px;
  border-radius: 4px;
  font-size: var(--dash-content-sm);
  font-weight: 700;
}

.leader-tag {
  background: rgba(245, 108, 108, 0.15);
  color: #f56c6c;
  border: 1px solid rgba(245, 108, 108, 0.35);
}

.laggard-tag {
  background: rgba(103, 194, 58, 0.12);
  color: #67c23a;
  border: 1px solid rgba(103, 194, 58, 0.35);
}

.flat-tag {
  background: var(--dash-box-bg);
  color: var(--dash-text-label);
  border: 1px solid var(--dash-grid-border);
}

.desc-line {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 600;
  line-height: 1.45;
  width: 100%;
}

.price-prefix {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
}

.rise { color: #f56c6c; font-weight: 700; font-size: calc(var(--dash-content) + 1px); }
.fall { color: #67c23a; font-weight: 700; font-size: calc(var(--dash-content) + 1px); }
.neutral { color: var(--dash-text-label); }

.empty-cell {
  text-align: center !important;
  padding: 32px 0 !important;
  color: var(--dash-text-label);
}

.dialog-pagination {
  flex-shrink: 0;
  display: flex;
  justify-content: flex-end;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--dash-grid-border);
}

.total-text {
  color: var(--text-color-primary);
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

.page-size-select {
  width: 100px;
}

:deep(.el-pagination.is-background .el-pager li.is-active) {
  background: var(--dash-link);
}
</style>

<style>
.sector-stock-dialog .el-dialog__header {
  margin-right: 0;
  padding: 0;
  border-bottom: none;
}

.sector-stock-dialog .el-dialog__body {
  padding: 0;
  overflow: hidden;
}

.sector-stock-dialog .el-dialog {
  margin: 24px auto !important;
  max-height: calc(100vh - 48px);
  display: flex;
  flex-direction: column;
  border-radius: 10px;
  overflow: hidden;
  background: var(--card-bg-color);
  border: 3px solid var(--dash-grid-border-accent);
}

.sector-stock-dialog .el-dialog__body {
  flex: 1;
  min-height: 0;
  overflow: hidden;
}
</style>
