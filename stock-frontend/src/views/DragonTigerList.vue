<template>
  <div class="dragon-tiger-page" :class="{ 'is-preview': isPreview }">
    <header class="page-header">
      <div class="page-header-inner">
        <div class="header-left">
          <h1 class="page-title">龙虎榜数据</h1>
          <span v-if="isPreview" class="preview-badge">示例龙虎榜预览</span>
          <span class="page-subtitle">席位追踪 · 净买额统计 · 个股明细</span>
        </div>
        <div v-if="!isPreview" class="header-right">
          <span class="ctrl-label">查询日期</span>
          <el-date-picker
            v-model="currentDate"
            type="date"
            placeholder="选择日期"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            :clearable="false"
            class="lhb-date-picker"
            @change="refreshData"
          />
          <button
            class="header-action-btn"
            :disabled="loading"
            @click="() => refreshData(false)"
          >
            <el-icon><Refresh /></el-icon>
            刷新
          </button>
        </div>
      </div>
    </header>

    <div class="overview-panel">
      <div class="summary-grid">
        <div
          v-for="(stat, index) in statsCards"
          :key="index"
          class="summary-cell"
        >
          <div class="card-decor" :class="stat.decor"></div>
          <div class="summary-content">
            <div class="summary-label">{{ stat.title }}</div>
            <div
              class="summary-value"
              :class="{ 'is-negative': stat.value.startsWith('-') }"
            >
              <span class="stat-num">{{ getStatNum(stat.value) }}</span>
              <span v-if="getStatUnit(stat.value)" class="stat-unit">{{ getStatUnit(stat.value) }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <section class="content-panel table-panel">
      <div class="panel-header">
        <span class="panel-title">龙虎榜明细</span>
        <span class="panel-hint">买入/卖出席位 · 净买额（亿元）</span>
      </div>
      <div class="table-body">
        <el-table
          :data="tableData"
          style="width: 100%"
          v-loading="loading"
          empty-text="暂无数据"
        >
          <el-table-column prop="id" label="序号" width="60" />
          <el-table-column label="股票信息" width="200">
            <template #default="scope">
              <a href="javascript:void(0)" class="stock-info stock-link" @click.prevent.stop="openStockDiagnosis?.(scope.row.stockCode, scope.row.stockName)" style="cursor: pointer;">
                <span class="stock-name">{{ scope.row.stockName }}</span>
                <span class="stock-code">{{ scope.row.stockCode }}</span>
              </a>
            </template>
          </el-table-column>
          <el-table-column label="买入席位" min-width="300">
            <template #default="scope">
              <div class="seat-tags">
                <el-tag
                  v-for="(seat, idx) in parseSeats(scope.row.buy_seats)"
                  :key="'buy-' + idx"
                  class="seat-tag"
                  type="info"
                  effect="plain"
                >
                  {{ seat }}
                </el-tag>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="卖出席位" min-width="300">
            <template #default="scope">
              <div class="seat-tags">
                <el-tag
                  v-for="(seat, idx) in parseSeats(scope.row.sell_seats)"
                  :key="'sell-' + idx"
                  class="seat-tag"
                  type="info"
                  effect="plain"
                >
                  {{ seat }}
                </el-tag>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="总净买入金额(亿)" width="150" align="center">
            <template #default="scope">
              <span class="amount-val" :class="getPriceColorClass(scope.row.buyAmount)">
                {{ formatAmountToYi(scope.row.buyAmount) }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="最大买入金额(亿)" width="150" align="center">
            <template #default="scope">
              <span class="amount-val max-buy-amount">{{ formatAmountToYiRaw(scope.row.max_buy_amount) }}</span>
            </template>
          </el-table-column>
        </el-table>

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
  </div>
</template>

<script setup>
import { ref, onMounted, inject } from 'vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})
import { Refresh, Download } from '@element-plus/icons-vue'
import { getDragonTigerStats, getDragonTigerList } from '@/api/dragonTiger'

import { getLhbLatestDate } from '@/utils/dateDefaults'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const currentDate = ref(getLhbLatestDate())
const loading = ref(false)

const statsCards = ref([
  { title: '总记录数', value: '0', decor: 'bg-blue' },
  { title: '总净买入金额', value: '0.00亿元', decor: 'bg-coral' },
  { title: '平均净买入金额', value: '0.00亿元', decor: 'bg-pink' },
  { title: '最大净买入金额', value: '0.00亿元', decor: 'bg-teal' },
  { title: '最小净买入金额', value: '0.00亿元', decor: 'bg-purple' },
])

const tableData = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(10)

const resetStats = () => {
  statsCards.value[0].value = '0'
  statsCards.value[1].value = '0.00亿元'
  statsCards.value[2].value = '0.00亿元'
  statsCards.value[3].value = '0.00亿元'
  statsCards.value[4].value = '0.00亿元'
}

const resetList = () => {
  tableData.value = []
  total.value = 0
  currentPage.value = 1
}

const fetchStats = async (silent = false) => {
  try {
    const res = await getDragonTigerStats(currentDate.value)
    const data = res?.data

    if (res.code === 200 && data) {
      statsCards.value[0].value = String(data.totalRecords ?? 0)
      statsCards.value[1].value = data.totalNetBuy ?? '0.00亿元'
      statsCards.value[2].value = data.avgNetBuy ?? '0.00亿元'
      statsCards.value[3].value = data.maxNetBuy ?? '0.00亿元'
      statsCards.value[4].value = data.minNetBuy ?? '0.00亿元'
    } else if (!silent) {
      resetStats()
    }
  } catch (e) {
    if (!silent) resetStats()
    console.error(e)
  }
}

const fetchList = async (isForceRefresh = false, silent = false) => {
  if (!silent) loading.value = true
  try {
    const res = await getDragonTigerList({
      date: currentDate.value,
      page: currentPage.value,
      pageSize: pageSize.value,
      force_refresh: isForceRefresh
    })
    const data = res?.data

    if (res.code === 200 && data) {
      // isTrial.value = !!res.is_trial
      tableData.value = data.items ?? []
      total.value = data.total ?? 0
    } else {
      resetList()
    }
  } catch (e) {
    if (!silent) resetList()
    console.error(e)
  } finally {
    if (!silent) loading.value = false
  }
}

const refreshData = (silent = false) => {
  fetchStats(silent)
  fetchList(false, silent)
}

// 接入全局自动刷新心跳调度器 (受顶栏纳管，离开页面自动解绑)
useAutoRefresh('DragonTigerList', (silent = true) => refreshData(silent))

const forceSync = () => {
  fetchStats()
  fetchList(true)
}

let lastPageSize = pageSize.value
const handleSizeChange = (val) => {
  if (val === lastPageSize) return
  lastPageSize = val
  pageSize.value = val
  fetchList()
}

const handleCurrentChange = (val) => {
  currentPage.value = val
  fetchList()
}

const getPriceColorClass = (change) => {
  if (typeof change === 'number') {
    return change < 0 ? 'text-green' : 'text-red'
  }
  if (typeof change !== 'string' || !change) return ''
  return change.startsWith('-') ? 'text-green' : 'text-red'
}

const parseSeats = (seatsJson) => {
  if (!seatsJson || seatsJson === '[]') return []
  try {
    return JSON.parse(seatsJson)
  } catch (e) {
    return []
  }
}

const formatAmountToYi = (amountStr) => {
  if (!amountStr) return '0.00'
  let amount = parseFloat(String(amountStr).replace(/[^0-9.-]/g, ''))
  if (isNaN(amount)) return '0.00'
  if (String(amountStr).includes('亿')) {
    return amount > 0 ? `+${amount.toFixed(2)}` : amount.toFixed(2)
  } else if (String(amountStr).includes('万')) {
    amount = amount / 10000
    return amount > 0 ? `+${amount.toFixed(2)}` : amount.toFixed(2)
  } else {
    return amount > 0 ? `+${amount.toFixed(2)}` : amount.toFixed(2)
  }
}

const formatAmountToYiRaw = (amount) => {
  if (!amount) return '0.00'
  const val = parseFloat(amount)
  if (isNaN(val)) return '0.00'
  const yi = val / 100000000
  return yi.toFixed(2)
}

const getStatNum = (val) => {
  if (!val) return '0'
  const match = String(val).match(/^([+-]?[0-9,.]+)/)
  return match ? match[1] : String(val)
}

const getStatUnit = (val) => {
  if (!val) return ''
  const match = String(val).match(/[^\d.,+-]+$/)
  return match ? match[0] : ''
}

onMounted(() => {
  refreshData(false)
})
</script>

<style scoped lang="scss">
.dragon-tiger-page {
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

.page-header,
.overview-panel,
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

.page-header-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 72px;
  padding: 18px 24px;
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

.lhb-date-picker {
  width: 168px;
}

.lhb-date-picker :deep(.el-input__wrapper) {
  background-color: var(--dash-box-bg);
  box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
}

.lhb-date-picker :deep(.el-input__inner),
.lhb-date-picker :deep(input) {
  color: var(--dash-text-label) !important;
  font-size: var(--dash-content);
  font-weight: 600;
}

.lhb-date-picker :deep(.el-input__prefix),
.lhb-date-picker :deep(.el-input__suffix) {
  color: var(--dash-link);
}

.header-action-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 14px;
  border-radius: 8px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  color: var(--dash-link);
  font-size: var(--dash-content-sm);
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}

.header-action-btn:hover:not(:disabled) {
  border-color: var(--dash-link);
  background: var(--dash-box-hover);
}

.header-action-btn.primary {
  border-color: var(--dash-link);
  background: var(--dash-link);
  color: #fff;
}

.header-action-btn.primary:hover:not(:disabled) {
  opacity: 0.9;
}

.header-action-btn:disabled {
  cursor: not-allowed;
  opacity: 0.65;
}

/* ====== 汇总看板 ====== */
.summary-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
}

.summary-cell {
  position: relative;
  min-height: 110px;
  padding: 16px 20px;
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
  width: 100px;
  height: 28px;
  clip-path: polygon(0 0, 100% 0, 100% 100%, 20px 100%);

  &.bg-blue { background: linear-gradient(90deg, #9ec3fb 0%, #6396e6 100%); }
  &.bg-coral { background: linear-gradient(90deg, #ffc286 0%, #fb837e 100%); }
  &.bg-pink { background: linear-gradient(90deg, #ff86a2 0%, #ef6cc0 100%); }
  &.bg-teal { background: linear-gradient(90deg, #7ee8d6 0%, #3db9a5 100%); }
  &.bg-purple { background: linear-gradient(90deg, #a78bfa 0%, #806af5 100%); }
}

.summary-content {
  display: flex;
  flex-direction: column;
  justify-content: center;
  height: 100%;
  position: relative;
  z-index: 1;
}

.summary-label {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  margin-bottom: 8px;
  font-weight: 500;
}

.summary-value {
  display: flex;
  align-items: baseline;
  gap: 4px;
  color: var(--dash-number);
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
  white-space: nowrap;
}

.stat-num {
  font-size: var(--dash-number-stat);
  font-weight: 800;
  line-height: 1.1;
}

.stat-unit {
  font-size: 13px;
  font-weight: 500;
  color: var(--dash-text-sub);
}

.summary-value.is-negative,
.summary-value.is-negative .stat-num {
  color: #f56c6c;
}

/* ====== 表格面板 ====== */
.panel-header {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  min-height: 56px;
  padding: 14px 20px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.panel-title {
  font-size: var(--dash-card-title);
  font-weight: 600;
  color: var(--text-color-primary);
}

.panel-hint {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-sub);
  padding-left: 10px;
  border-left: 2px solid var(--dash-grid-border);
}

.table-body {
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

.seat-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.seat-tag {
  background-color: var(--dash-box-bg);
  border: 1px solid var(--border-color-lighter);
  color: var(--text-color-primary);
  border-radius: 6px;
  font-size: var(--dash-content-sm);
  height: auto;
  min-height: 26px;
  line-height: 1.4;
  padding: 2px 10px;
}

.amount-val {
  font-size: var(--dash-content);
  font-weight: 700;
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
  color: var(--text-color-primary);
}

.max-buy-amount {
  color: var(--text-color-primary);
}

.text-red {
  color: #f56c6c;
}

.text-green {
  color: #67c23a;
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid var(--dash-grid-border);
}

.total-text {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  margin-right: 14px;
}

:deep(.el-table) {
  --el-table-bg-color: var(--card-bg-color);
  --el-table-tr-bg-color: var(--card-bg-color);
  --el-table-header-bg-color: var(--dash-box-bg);
  --el-table-row-hover-bg-color: var(--dash-box-hover);
  --el-table-border-color: var(--border-color-lighter);
  --el-table-text-color: var(--text-color-primary);
  --el-table-header-text-color: var(--text-color-primary);
  background-color: var(--card-bg-color) !important;
}

:deep(.el-table th.el-table__cell) {
  background-color: var(--dash-box-bg) !important;
  color: var(--text-color-primary) !important;
  font-weight: 700;
  font-size: var(--dash-content-sm);
  border-bottom: 1px solid var(--border-color-lighter) !important;
}

:deep(.el-table tr) {
  background-color: var(--card-bg-color) !important;
}

:deep(.el-table td.el-table__cell) {
  background-color: var(--card-bg-color) !important;
  color: var(--text-color-primary) !important;
  font-size: var(--dash-content-sm);
  border-bottom: 1px solid var(--border-color-lighter) !important;
}

:deep(.el-table--enable-row-hover .el-table__body tr:hover > td.el-table__cell) {
  background-color: var(--dash-box-hover) !important;
}

:deep(.el-pagination.is-background .el-pager li.is-active) {
  background: var(--dash-link);
}

@media (max-width: 1400px) {
  .summary-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .summary-cell:nth-child(3n)::after {
    display: none;
  }
}

@media (max-width: 900px) {
  .summary-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .summary-cell::after {
    display: none;
  }

  .summary-cell:nth-child(odd):not(:last-child) {
    border-right: 1px solid var(--dash-grid-border);
  }
}

@media (max-width: 768px) {
  .dragon-tiger-page {
    padding: 12px;
    padding-bottom: 24px;
  }

  .page-header-inner {
    flex-direction: column;
    align-items: flex-start;
    min-height: auto;
    padding: 16px;
  }

  .header-right {
    margin-left: 0;
    width: 100%;
  }

  .summary-grid {
    grid-template-columns: 1fr;
  }

  .summary-cell {
    border-bottom: 1px solid var(--dash-grid-border);
  }

  .summary-cell:last-child {
    border-bottom: none;
  }

  .panel-header {
    flex-direction: column;
    align-items: flex-start;
  }

  .panel-hint {
    padding-left: 0;
    border-left: none;
  }
}

.preview-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: var(--dash-link);
  background: rgba(59, 113, 255, 0.1);
  border: 1px solid rgba(59, 113, 255, 0.25);
}

.dragon-tiger-page.is-preview {
  padding: 8px 12px;
  gap: 14px;
}

.dragon-tiger-page.is-preview .page-header-inner {
  min-height: 54px;
  padding: 12px 16px;
}

.dragon-tiger-page.is-preview .table-body {
  padding: 10px 12px 14px;
}

.dragon-tiger-page.is-preview :deep(.el-table) {
  font-size: 12px;
}

.dragon-tiger-page.is-preview .seat-tag {
  font-size: 11px;
  padding: 1px 6px;
  min-height: 22px;
}
</style>
