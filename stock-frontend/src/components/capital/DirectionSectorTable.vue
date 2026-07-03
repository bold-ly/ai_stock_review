<template>
  <div class="sector-table-panel">
    <div class="panel-header">
      <div class="panel-title">板块游资统计</div>
    </div>
    <div class="table-container">
      <el-table 
        :data="data" 
        style="width: 100%; flex: 1; height: 100%;" 
        height="100%"
        v-loading="loading" 
        @row-click="handleRowClick"
        highlight-current-row
      >
        <el-table-column prop="sectorName" label="板块名称" min-width="120" />
        <el-table-column prop="buyCount" label="买入营业部" width="100">
          <template #default="scope">
            {{ scope.row.buyCount }}家
          </template>
        </el-table-column>
        <el-table-column prop="sellCount" label="卖出营业部" width="100">
          <template #default="scope">
            {{ scope.row.sellCount }}家
          </template>
        </el-table-column>
        <el-table-column prop="totalCount" label="总营业部" width="90">
          <template #default="scope">
            {{ scope.row.totalCount }}家
          </template>
        </el-table-column>
        <el-table-column prop="netBuyCount" label="净买入游资" width="100">
          <template #default="scope">
            <span class="text-red" v-if="scope.row.netBuyCount > 0">+{{ scope.row.netBuyCount }}家</span>
            <span class="text-green" v-else-if="scope.row.netBuyCount < 0">{{ scope.row.netBuyCount }}家</span>
            <span v-else>0家</span>
          </template>
        </el-table-column>
        <el-table-column prop="netFlowRatio" label="净流入占比" width="100" />
        <el-table-column prop="netAmount" label="净额 (万)" width="120">
          <template #default="scope">
            <span class="text-red" v-if="scope.row.netAmount > 0">+{{ formatMoney(scope.row.netAmount) }}</span>
            <span class="text-green" v-else-if="scope.row.netAmount < 0">{{ formatMoney(scope.row.netAmount) }}</span>
            <span v-else>0</span>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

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

const handleRowClick = (row) => {
  emit('select-sector', row)
}

const formatMoney = (val) => {
  return Number(val).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}
</script>

<style scoped>
.sector-table-panel {
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 12px;
  box-shadow: 0 2px 12px 0 rgba(0,0,0,0.05);
  display: flex;
  flex-direction: column;
  height: 100%;
}

.panel-header {
  padding: 16px 20px;
  border-bottom: 1px solid var(--border-color-lighter);
}

.panel-title {
  font-size: 18px;
  font-weight: bold;
  color: var(--text-color-primary);
}

.table-container {
  padding: 12px 20px 20px;
  flex: 1;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

:deep(.el-table__row) {
  cursor: pointer;
}

:deep(.el-table th.el-table__cell) {
  background-color: var(--dash-box-bg);
  color: var(--text-color-regular);
  font-weight: 500;
}
:deep(.el-table--enable-row-hover .el-table__body tr:hover > td.el-table__cell) {
  background-color: var(--dash-box-hover);
}

.text-red {
  color: #f56c6c;
}

.text-green {
  color: #67c23a;
}
</style>
