<template>
  <div class="radar-panel">
    <div class="panel-title">
      <span class="title-bar"></span>
      密集异动雷达 · 10日频率榜
    </div>

    <el-table
      :data="list"
      stripe
      class="radar-table"
      style="width: 100%"
    >
      <el-table-column prop="rank" label="排名" width="60" align="center">
        <template #default="{ row }">
          <span class="rank-badge" :class="`rank-${row.rank}`">{{ row.rank }}</span>
        </template>
      </el-table-column>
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
      <el-table-column prop="gain" label="涨幅" width="80" align="center" sortable>
        <template #default="{ row }">
          <span class="col-gain" :class="row.gain > 0 ? 'value-rise' : 'value-fall'">
            {{ formatGain(row.gain) }}
          </span>
        </template>
      </el-table-column>
      <el-table-column prop="price" label="现价" width="80" align="center">
        <template #default="{ row }">
          <span class="col-price">&yen;{{ row.price.toFixed(2) }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="maxDeviation" label="10日内最大偏离值" width="150" align="center">
        <template #default="{ row }">
          <span class="col-deviation">{{ row.maxDeviation.toFixed(2) }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="abnormalCount" label="异动次数" width="100" align="center" sortable>
        <template #default="{ row }">
          <el-tag class="abnormal-tag">{{ row.abnormalCount }}次异动</el-tag>
        </template>
      </el-table-column>
    </el-table>
  </div>
</template>

<script setup>
defineProps({
  list: {
    type: Array,
    default: () => [],
  },
})

function formatGain(val) {
  if (val == null) return '--'
  const fixed = val.toFixed(2)
  return val > 0 ? `+${fixed}%` : `${fixed}%`
}
</script>

<style scoped>
.radar-panel {
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  padding: 16px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.04);
}

.panel-title {
  font-size: 16px;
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

.radar-table {
  --el-table-bg-color: var(--capital-surface-bg);
  --el-table-tr-bg-color: var(--capital-surface-bg);
  --el-table-header-bg-color: var(--dash-box-bg);
  --el-table-row-hover-bg-color: var(--dash-box-hover);
  --el-table-border-color: var(--border-color-lighter);
  --el-table-text-color: var(--text-color-regular);
  --el-table-header-text-color: var(--text-color-primary);
}

.radar-table :deep(.el-table__header th) {
  background-color: var(--dash-box-bg) !important;
  color: var(--text-color-primary) !important;
  font-size: 14px;
  font-weight: 600;
}

.radar-table :deep(.el-table__body td) {
  font-size: 15px;
  background-color: var(--capital-surface-bg);
  color: var(--text-color-regular);
}

.radar-table :deep(.el-table__body tr:hover > td) {
  background-color: var(--dash-box-hover) !important;
}

.rank-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  font-size: 14px;
  font-weight: 600;
  color: var(--text-color-secondary);
  background: var(--dash-tab-bg);
  border: 1px solid var(--border-color-lighter);
}

.rank-badge.rank-1 {
  background: linear-gradient(135deg, #ffd700, #ffaa00);
  color: #fff;
  border: none;
}

.rank-badge.rank-2 {
  background: linear-gradient(135deg, #c0c0c0, #a0a0a0);
  color: #fff;
  border: none;
}

.rank-badge.rank-3 {
  background: linear-gradient(135deg, #cd7f32, #b87333);
  color: #fff;
  border: none;
}

.col-code {
  font-size: 14px;
  color: var(--text-color-primary);
}

.col-name {
  font-size: 15px;
  color: var(--text-color-primary);
  font-weight: 500;
}

.col-gain {
  font-size: 16px;
  font-weight: 600;
}

.value-rise {
  color: #f56c6c;
}

.value-fall {
  color: #67c23a;
}

.col-price {
  font-size: 15px;
  color: var(--text-color-regular);
}

.col-deviation {
  font-size: 14px;
  color: var(--text-color-secondary);
}

.abnormal-tag {
  --el-tag-bg-color: rgba(64, 158, 255, 0.12);
  --el-tag-border-color: rgba(64, 158, 255, 0.3);
  --el-tag-text-color: #409eff;
}
</style>
