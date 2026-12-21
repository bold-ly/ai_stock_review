<template>
  <div class="sector-table-panel">
    <div class="panel-header">
      <span class="panel-title">板块游资统计</span>
      <span class="panel-hint">点击行查看右侧板块详情</span>
    </div>
    <div class="table-body">
      <el-table
        :data="pagedData"
        style="width: 100%"
        :height="tableHeight"
        v-loading="loading"
        highlight-current-row
        @row-click="handleRowClick"
      >
        <el-table-column prop="sectorName" label="板块名称" min-width="120" />
        <el-table-column prop="buyCount" label="买入营业部" width="110">
          <template #default="scope">
            {{ scope.row.buyCount }}家
          </template>
        </el-table-column>
        <el-table-column prop="sellCount" label="卖出营业部" width="110">
          <template #default="scope">
            {{ scope.row.sellCount }}家
          </template>
        </el-table-column>
        <el-table-column prop="totalCount" label="总营业部" width="100">
          <template #default="scope">
            {{ scope.row.totalCount }}家
          </template>
        </el-table-column>
        <el-table-column prop="netBuyCount" label="净买入游资" width="110">
          <template #default="scope">
            <span class="text-red" v-if="scope.row.netBuyCount > 0">+{{ scope.row.netBuyCount }}家</span>
            <span class="text-green" v-else-if="scope.row.netBuyCount < 0">{{ scope.row.netBuyCount }}家</span>
            <span v-else>0家</span>
          </template>
        </el-table-column>
        <el-table-column prop="netFlowRatio" label="净流入占比" width="110" />
        <el-table-column prop="netAmount" label="净额 (万)" width="130">
          <template #default="scope">
            <span class="amount-val text-red" v-if="scope.row.netAmount > 0">+{{ formatMoney(scope.row.netAmount) }}</span>
            <span class="amount-val text-green" v-else-if="scope.row.netAmount < 0">{{ formatMoney(scope.row.netAmount) }}</span>
            <span class="amount-val" v-else>0</span>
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
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'

const props = defineProps({
  data: {
    type: Array,
    default: () => []
  },
  loading: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['select-sector'])

const currentPage = ref(1)
const pageSize = ref(10)
const tableHeight = 440

watch(
  () => props.data,
  () => {
    currentPage.value = 1
  }
)

const total = computed(() => props.data.length)

const pagedData = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return props.data.slice(start, start + pageSize.value)
})

const handleRowClick = (row) => {
  emit('select-sector', row)
}

let lastPageSize = pageSize.value
const handleSizeChange = (val) => {
  if (val === lastPageSize) return
  lastPageSize = val
  currentPage.value = 1
}

const handleCurrentChange = () => {
  // page updated via v-model
}

const formatMoney = (val) => {
  return Number(val).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}
</script>

<style scoped lang="scss">
.sector-table-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 100%;
  background: transparent;
}

.panel-header {
  display: flex;
  align-items: center;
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
}

.panel-hint {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-sub);
  padding-left: 10px;
  border-left: 2px solid var(--dash-grid-border);
}

.table-body {
  flex: 1;
  min-height: 0;
  padding: 12px 20px 16px;
  display: flex;
  flex-direction: column;
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--dash-grid-border);
  flex-shrink: 0;
}

.total-text {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  margin-right: 14px;
}

.amount-val {
  font-weight: 700;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

:deep(.el-table__row) {
  cursor: pointer;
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

.text-red {
  color: #f56c6c;
}

.text-green {
  color: #67c23a;
}

@media (max-width: 768px) {
  .panel-header {
    flex-direction: column;
    align-items: flex-start;
  }

  .panel-hint {
    padding-left: 0;
    border-left: none;
  }
}
</style>
