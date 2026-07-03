<template>
  <el-card class="macro-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon"><TrendCharts /></el-icon>
          <span class="header-title">货币政策工具利率</span>
        </div>
        <span class="hover-show-detail" @click="handleViewDetail">查看详细</span>
      </div>
    </template>

    <div class="policy-table">
      <el-table :data="policyRates" style="width: 100%" @row-click="handleRowClick">
        <el-table-column prop="toolName" label="工具名称" min-width="120" />
        <el-table-column prop="latestRate" label="最新利率" width="120">
          <template #default="scope">
            <span class="rate-val">{{ scope.row.latestRate }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="lastAdjust" label="最近调整" width="120" />
        <el-table-column prop="adjustAmount" label="调整幅度" width="120">
          <template #default="scope">
            <span class="adjust-val" :class="getAdjustClass(scope.row.adjustAmount)">
              {{ scope.row.adjustAmount }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="marketImpact" label="市场影响" min-width="180" />
      </el-table>
    </div>
  </el-card>
</template>

<script setup>
import { ref } from 'vue'
import { TrendCharts, ArrowRight } from '@element-plus/icons-vue'

const policyRates = ref([
  { toolName: '1年期LPR', latestRate: '3.45%', lastAdjust: '2024-02', adjustAmount: '-25bp', marketImpact: '货币市场基准利率' },
  { toolName: '5年期LPR', latestRate: '3.95%', lastAdjust: '2024-02', adjustAmount: '-25bp', marketImpact: '货币市场基准利率' },
  { toolName: 'MLF(1年期)', latestRate: '2.50%', lastAdjust: '2024-04', adjustAmount: '不变', marketImpact: '货币市场基准利率' },
  { toolName: '7天逆回购', latestRate: '1.80%', lastAdjust: '2024-03', adjustAmount: '-10bp', marketImpact: '货币市场基准利率' },
  { toolName: 'SLF(隔夜)', latestRate: '2.80%', lastAdjust: '2024-03', adjustAmount: '-10bp', marketImpact: '货币市场基准利率' },
  { toolName: 'SLF(7天)', latestRate: '3.00%', lastAdjust: '2024-03', adjustAmount: '-10bp', marketImpact: '货币市场基准利率' }
])

const emit = defineEmits(['show-detail'])

const handleViewDetail = () => {
  emit('show-detail', {
    type: 'monetary-policy',
    title: '货币政策工具利率',
    rates: policyRates.value,
    desc: '货币市场基准利率'
  })
}

const handleRowClick = (row) => {
  emit('show-detail', {
    type: 'monetary-policy',
    title: row.toolName,
    rates: policyRates.value,
    desc: row.marketImpact || '货币市场基准利率'
  })
}

const getAdjustClass = (amount) => {
  if (amount.startsWith('-')) return 'down'
  if (amount.startsWith('+')) return 'up'
  return ''
}
</script>

<style scoped>
.macro-card {
  margin-bottom: 20px;
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: bold;
}

.header-left {
  display: flex;
  align-items: center;
}

.header-icon {
  margin-right: 8px;
  color: #67c23a;
  font-size: 20px;
}

.hover-show-detail {
  opacity: 0;
  transition: opacity 0.3s ease;
  font-size: 15px;
  color: #409eff;
  cursor: pointer;
}

.macro-card:hover .hover-show-detail {
  opacity: 1;
}

.policy-table :deep(.el-table th.el-table__cell) {
  background-color: var(--dash-box-bg);
  color: var(--text-color-secondary);
  font-weight: normal;
  font-size: 14px;
}

.policy-table :deep(.el-table .el-table__cell) {
  padding: 12px 0;
  font-size: 15px;
  color: var(--text-color-regular);
}

.rate-val {
  color: var(--dash-link);
  font-weight: bold;
}

.adjust-val {
  font-weight: bold;
}

.down {
  color: #f56c6c; /* -xxbp is red in screenshot */
}

.up {
  color: #67c23a;
}
</style>
