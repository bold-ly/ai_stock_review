<template>
  <div class="table-container-panel">
    <div class="panel-header">
      <span class="panel-title">{{ periodText }}统计</span>
      <div class="panel-toolbar">
        <span class="ctrl-label">基准日</span>
        <el-date-picker
          :model-value="currentDate"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          :clearable="false"
          class="listed-date-picker"
          @update:model-value="handleDateChange"
        />
        <el-select
          :model-value="periodMode"
          class="period-select"
          @update:model-value="handlePeriodChange"
        >
          <el-option label="近5日" value="5" />
          <el-option label="近10日" value="10" />
          <el-option label="近一月" value="30" />
        </el-select>
        <button
          class="header-action-btn danger"
          :disabled="loading"
          @click="emitRefresh"
        >
          <el-icon v-if="!loading"><Refresh /></el-icon>
          刷新数据
        </button>
      </div>
    </div>

    <div class="table-content" v-loading="loading">
      <el-table
        :data="paginatedData"
        class="listed-stat-table"
        style="width: 100%"
      >
        <el-table-column prop="stockCode" label="股票代码" width="92" align="center">
          <template #default="scope">
            <a href="javascript:void(0)" class="stock-code stock-link" @click.prevent.stop="openStockDiagnosis?.(scope.row.stockCode, scope.row.stockName)" style="cursor: pointer;">{{ scope.row.stockCode }}</a>
          </template>
        </el-table-column>

        <el-table-column prop="stockName" label="股票名称" width="100" show-overflow-tooltip>
          <template #default="scope">
            <a href="javascript:void(0)" class="stock-name ellipsis-text stock-link" @click.prevent.stop="openStockDiagnosis?.(scope.row.stockCode, scope.row.stockName)" style="cursor: pointer;">{{ scope.row.stockName }}</a>
          </template>
        </el-table-column>

        <el-table-column prop="sector" label="板块" min-width="130" show-overflow-tooltip>
          <template #default="scope">
            <span class="sector-text ellipsis-text">{{ scope.row.sector }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="listCount" label="上榜次数" width="96" align="center" />

        <el-table-column label="机构买/卖次数" width="118" align="center">
          <template #default="scope">
            <div class="count-pair">
              <span class="text-red">{{ scope.row.instBuyCount }}</span>
              <span class="pair-sep">/</span>
              <span class="text-green">{{ scope.row.instSellCount }}</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column label="游资买/卖次数" width="118" align="center">
          <template #default="scope">
            <div class="count-pair">
              <span class="text-red">{{ scope.row.hotBuyCount }}</span>
              <span class="pair-sep">/</span>
              <span class="text-green">{{ scope.row.hotSellCount }}</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column prop="lhbNetAmount" label="龙虎榜净买额" min-width="132" align="right">
          <template #default="scope">
            <span
              class="amount-val"
              :class="scope.row.lhbNetAmount > 0 ? 'text-red' : (scope.row.lhbNetAmount < 0 ? 'text-green' : '')"
            >
              {{ formatAmount(scope.row.lhbNetAmount) }}
            </span>
          </template>
        </el-table-column>

        <el-table-column prop="instNetAmount" label="机构净买入" min-width="120" align="right">
          <template #default="scope">
            <span
              class="amount-val"
              :class="scope.row.instNetAmount > 0 ? 'text-red' : (scope.row.instNetAmount < 0 ? 'text-green' : '')"
            >
              {{ formatAmount(scope.row.instNetAmount) }}
            </span>
          </template>
        </el-table-column>

        <el-table-column prop="hotNetAmount" label="游资净买入" min-width="120" align="right">
          <template #default="scope">
            <span
              class="amount-val"
              :class="scope.row.hotNetAmount > 0 ? 'text-red' : (scope.row.hotNetAmount < 0 ? 'text-green' : '')"
            >
              {{ formatAmount(scope.row.hotNetAmount) }}
            </span>
          </template>
        </el-table-column>
      </el-table>
      <div class="table-unit-hint">金额单位：万元</div>
    </div>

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
</template>

<script setup>
import { ref, computed, watch, inject } from 'vue'
import { Refresh } from '@element-plus/icons-vue'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const props = defineProps({
  data: {
    type: Array,
    default: () => []
  },
  loading: {
    type: Boolean,
    default: false
  },
  periodText: {
    type: String,
    default: '近5日'
  },
  currentDate: {
    type: String,
    default: ''
  },
  periodMode: {
    type: String,
    default: '5'
  }
})

const emit = defineEmits(['update:currentDate', 'update:periodMode', 'refresh'])

const currentPage = ref(1)
const pageSize = ref(15)

watch(
  () => props.data,
  () => {
    currentPage.value = 1
  }
)

const total = computed(() => props.data.length || 0)

const paginatedData = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  const end = start + pageSize.value
  return props.data.slice(start, end)
})

const handleDateChange = (val) => {
  emit('update:currentDate', val)
  emit('refresh')
}

const handlePeriodChange = (val) => {
  emit('update:periodMode', val)
  emit('refresh')
}

const emitRefresh = () => {
  emit('refresh')
}

let lastPageSize = pageSize.value
const handleSizeChange = (val) => {
  if (val === lastPageSize) return
  lastPageSize = val
  pageSize.value = val
  currentPage.value = 1
}

const handleCurrentChange = (val) => {
  currentPage.value = val
}

const formatAmount = (val) => {
  if (val === 0 || val === '0') return '0'
  if (val == null || val === '') return '-'
  const num = Number(val)
  if (Number.isNaN(num)) return String(val)
  if (Math.abs(num) >= 1000) return num.toFixed(0)
  if (Math.abs(num) >= 100) return num.toFixed(1)
  return num.toFixed(2)
}
</script>

<style scoped lang="scss">
.table-container-panel {
  display: flex;
  flex-direction: column;
  background: transparent;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  flex-shrink: 0;
  min-height: 56px;
  padding: 14px 20px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.panel-title {
  font-size: var(--dash-card-title);
  font-weight: 600;
  color: var(--text-color-primary);
  white-space: nowrap;
}

.panel-toolbar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-left: auto;
}

.ctrl-label {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  white-space: nowrap;
}

.listed-date-picker {
  width: 148px;
}

.period-select {
  width: 108px;
}

.listed-date-picker :deep(.el-input__wrapper),
.period-select :deep(.el-input__wrapper) {
  background-color: var(--dash-box-bg);
  box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
}

.listed-date-picker :deep(.el-input__inner),
.listed-date-picker :deep(input),
.period-select :deep(.el-input__inner) {
  color: var(--dash-text-label) !important;
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

.header-action-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 12px;
  border-radius: 8px;
  border: 1px solid #f56c6c;
  background: #f56c6c;
  color: #fff;
  font-size: var(--dash-content-sm);
  font-weight: 600;
  cursor: pointer;
}

.header-action-btn:disabled {
  cursor: not-allowed;
  opacity: 0.65;
}

.table-content {
  flex-shrink: 0;
  width: 100%;
  padding: 12px 16px 0;
  overflow: visible;
  box-sizing: border-box;
}

.table-unit-hint {
  margin-top: 6px;
  font-size: var(--dash-content-sm);
  color: var(--dash-text-sub);
  text-align: right;
}

.listed-stat-table {
  width: 100%;
}

:deep(.listed-stat-table table) {
  width: 100% !important;
  table-layout: auto;
}

:deep(.listed-stat-table .el-table__body-wrapper),
:deep(.listed-stat-table .el-table__header-wrapper) {
  overflow-x: hidden !important;
  overflow-y: hidden !important;
}

:deep(.listed-stat-table .el-table__inner-wrapper::before) {
  display: none;
}

:deep(.listed-stat-table th.el-table__cell .cell) {
  padding: 0 6px;
  line-height: 1.35;
  font-size: var(--dash-content-sm);
  white-space: normal;
  word-break: keep-all;
}

:deep(.listed-stat-table td.el-table__cell .cell) {
  padding: 0 6px;
  line-height: 1.35;
  font-size: var(--dash-content-sm);
}

:deep(.listed-stat-table th.el-table__cell) {
  background-color: var(--dash-box-bg);
  color: var(--dash-text-label);
  font-weight: 700;
  font-size: var(--dash-content-sm);
}

:deep(.listed-stat-table td.el-table__cell) {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
}

:deep(.listed-stat-table .el-table--enable-row-hover .el-table__body tr:hover > td.el-table__cell) {
  background-color: var(--dash-box-hover);
}

.stock-code {
  color: var(--dash-text-code);
  font-weight: 600;
}

.stock-name {
  color: var(--dash-link);
  font-weight: 600;
}

.sector-text {
  color: var(--dash-text-label);
}

.ellipsis-text {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.count-pair {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 1px;
  white-space: nowrap;
}

.pair-sep {
  color: var(--dash-text-sub);
}

.amount-val {
  font-weight: 700;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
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
  padding: 12px 16px 16px;
  border-top: 1px solid var(--dash-grid-border);
  flex-shrink: 0;
}

.total-text {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  margin-right: 14px;
}

:deep(.el-pagination.is-background .el-pager li.is-active) {
  background: var(--dash-link);
}

@media (max-width: 768px) {
  .panel-header {
    flex-direction: column;
    align-items: flex-start;
  }

  .panel-toolbar {
    margin-left: 0;
    width: 100%;
  }
}
</style>
