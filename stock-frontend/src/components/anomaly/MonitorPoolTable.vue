<template>
  <div class="monitor-pool-panel">
    <div class="panel-title">
      <span class="title-bar"></span>
      监控期货 · 重点监控池
    </div>

    <el-table
      :data="list"
      stripe
      class="pool-table"
      style="width: 100%"
    >
      <el-table-column prop="code" label="股票代码" width="100" align="center">
        <template #default="{ row }">
          <span class="col-code">{{ row.code }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="name" label="股票名称" width="100" align="center">
        <template #default="{ row }">
          <span class="col-name">{{ row.name }}</span>
        </template>
      </el-table-column>
      <el-table-column label="监控区间" align="center">
        <template #default="{ row }">
          <span class="col-date">{{ row.startDate }} ~ {{ row.endDate }}</span>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="100" align="center">
        <template #default="{ row }">
          <span class="col-status">{{ row.status }}</span>
        </template>
      </el-table-column>
    </el-table>

    <div class="table-footer">共 {{ total }} 只证券处于监控期</div>
  </div>
</template>

<script setup>
defineProps({
  list: {
    type: Array,
    default: () => [],
  },
  total: {
    type: Number,
    default: 0,
  },
})
</script>

<style scoped>
.monitor-pool-panel {
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  padding: 16px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.04);
}

.panel-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 14px;
}

.title-bar {
  display: inline-block;
  width: 3px;
  height: 14px;
  background: #409eff;
  border-radius: 2px;
}

.pool-table {
  --el-table-bg-color: var(--capital-surface-bg);
  --el-table-tr-bg-color: var(--capital-surface-bg);
  --el-table-header-bg-color: var(--dash-box-bg);
  --el-table-row-hover-bg-color: var(--dash-box-hover);
  --el-table-border-color: var(--border-color-lighter);
  --el-table-text-color: var(--text-color-regular);
  --el-table-header-text-color: var(--text-color-primary);
}

.pool-table :deep(.el-table__header th) {
  background-color: var(--dash-box-bg) !important;
  color: var(--text-color-primary) !important;
  font-size: 13px;
  font-weight: 600;
}

.pool-table :deep(.el-table__body td) {
  font-size: 14px;
  background-color: var(--capital-surface-bg);
  color: var(--text-color-regular);
}

.pool-table :deep(.el-table__body tr:hover > td) {
  background-color: var(--dash-box-hover) !important;
}

.col-code {
  font-size: 13px;
  color: var(--text-color-primary);
  font-weight: 500;
}

.col-name {
  font-size: 14px;
  color: var(--text-color-primary);
  font-weight: 500;
}

.col-date {
  font-size: 13px;
  color: var(--text-color-secondary);
}

.col-status {
  font-size: 13px;
  color: #f56c6c;
}

.table-footer {
  font-size: 12px;
  color: var(--text-color-secondary);
  margin-top: 12px;
}
</style>
