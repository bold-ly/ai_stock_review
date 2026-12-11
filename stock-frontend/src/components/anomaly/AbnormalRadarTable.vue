<template>
  <div class="table-module">
    <div class="panel-header">
      <div class="header-main">
        <h3 class="panel-title">
          <span class="title-bar"></span>
          密集异动雷达 · 10日频率榜
        </h3>
        <span class="header-meta">共 {{ list.length }} 条上榜记录</span>
      </div>
    </div>

    <div class="table-wrap">
      <el-table
        :data="list"
        stripe
        class="radar-table"
        style="width: 100%"
      >
        <el-table-column prop="rank" label="排名" min-width="56" align="center" sortable>
          <template #default="{ row }">
            <span class="rank-badge" :class="`rank-${row.rank}`">{{ row.rank }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="code" label="股票代码" min-width="88" align="center">
          <template #default="{ row }">
            <a href="javascript:void(0)" class="col-code stock-link" @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)" style="cursor: pointer;">{{ row.code }}</a>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="股票名称" min-width="88" align="center" show-overflow-tooltip>
          <template #default="{ row }">
            <a href="javascript:void(0)" class="col-name stock-link" @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)" style="cursor: pointer;">{{ row.name }}</a>
          </template>
        </el-table-column>
        <el-table-column prop="gain" label="涨幅" min-width="72" align="center" sortable>
          <template #default="{ row }">
            <span class="col-gain" :class="row.gain > 0 ? 'value-rise' : 'value-fall'">
              {{ formatGain(row.gain) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="price" label="现价" min-width="72" align="center" sortable>
          <template #default="{ row }">
            <span class="col-price">&yen;{{ row.price.toFixed(2) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="maxDeviation" label="10日最大偏离" min-width="110" align="center" sortable>
          <template #default="{ row }">
            <span class="col-deviation">{{ row.maxDeviation.toFixed(2) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="abnormalCount" label="异动次数" min-width="96" align="center" sortable>
          <template #default="{ row }">
            <el-tag class="abnormal-tag">{{ row.abnormalCount }}次异动</el-tag>
          </template>
        </el-table-column>
      </el-table>
    </div>
  </div>
</template>

<script setup>
import { inject } from 'vue'

const openStockDiagnosis = inject('openStockDiagnosis', null)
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
.table-module {
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 56px;
  padding: 14px 18px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.header-main {
  display: flex;
  align-items: baseline;
  gap: 12px;
  flex-wrap: wrap;
  min-width: 0;
}

.panel-title {
  margin: 0;
  font-size: calc(var(--dash-card-title) + 4px);
  font-weight: 700;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.header-meta {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
  white-space: nowrap;
}

.title-bar {
  display: inline-block;
  width: 4px;
  height: 28px;
  background: var(--dash-link);
  border-radius: 2px;
  flex-shrink: 0;
}

.table-wrap {
  min-width: 0;
  overflow-x: auto;
  padding: 0 12px 14px;
}

.radar-table {
  --el-table-bg-color: var(--card-bg-color);
  --el-table-tr-bg-color: var(--card-bg-color);
  --el-table-header-bg-color: var(--dash-box-bg);
  --el-table-row-hover-bg-color: var(--dash-box-hover);
  --el-table-border-color: transparent;
  --el-table-text-color: var(--text-color-primary);
  --el-table-header-text-color: var(--text-color-primary);
}

.radar-table :deep(.el-table__header th) {
  background-color: var(--dash-box-bg) !important;
  color: var(--text-color-primary) !important;
  font-size: var(--dash-content);
  font-weight: 700;
  height: 48px;
  border-bottom: 1px dashed var(--dash-link) !important;
}

.radar-table :deep(.el-table__body td) {
  font-size: var(--dash-content);
  font-weight: 600;
  height: 44px;
  padding: 0 8px;
  background-color: var(--card-bg-color);
  color: var(--text-color-primary);
  border-bottom: 1px dashed var(--dash-link) !important;
}

.radar-table :deep(.el-table__body tr:last-child td) {
  border-bottom: none !important;
}

.radar-table :deep(.el-table__body tr:hover > td) {
  background-color: var(--dash-box-hover) !important;
  border-bottom-color: var(--dash-grid-border-accent) !important;
}

.rank-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  font-size: var(--dash-content-sm);
  font-weight: 700;
  color: var(--dash-text-label);
  background: var(--dash-box-bg);
  border: 2px solid var(--dash-grid-border);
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
  color: var(--dash-link);
  font-weight: 700;
}

.col-name {
  color: var(--text-color-primary);
  font-weight: 700;
}

.col-gain {
  font-size: calc(var(--dash-content) + 1px);
  font-weight: 700;
}

.value-rise {
  color: #f56c6c;
}

.value-fall {
  color: #67c23a;
}

.col-price {
  color: var(--text-color-primary);
  font-weight: 600;
}

.col-deviation {
  color: var(--dash-text-label);
  font-weight: 600;
}

.abnormal-tag {
  font-size: var(--dash-content-sm);
  font-weight: 700;
  padding: 2px 10px;
  --el-tag-bg-color: rgba(59, 113, 255, 0.12);
  --el-tag-border-color: rgba(59, 113, 255, 0.4);
  --el-tag-text-color: var(--dash-link);
}
</style>
