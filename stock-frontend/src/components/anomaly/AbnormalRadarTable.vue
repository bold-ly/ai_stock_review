<template>
  <div class="radar-panel">
    <div class="panel-title">
      <span class="title-bar"></span>
      密集异动雷达 · 10日频率榜
    </div>

    <el-table
      :data="list"
      stripe
      :header-cell-style="headerCellStyle"
      :cell-style="cellStyle"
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
          <el-tag class="abnormal-tag" size="small">{{ row.abnormalCount }}次异动</el-tag>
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

const headerCellStyle = {
  background: '#fafafa',
  fontSize: '12px',
  color: '#909399',
  fontWeight: 600,
}

const cellStyle = {
  fontSize: '13px',
}
</script>

<style scoped>
.radar-panel {
  background: #fff;
  border-radius: 8px;
  padding: 16px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.04);
}

.panel-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}

.title-bar {
  display: inline-block;
  width: 3px;
  height: 14px;
  background: #409eff;
  border-radius: 2px;
}

.rank-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border-radius: 50%;
  font-size: 12px;
  font-weight: 600;
  color: #909399;
  background: #e8eaed;
}

.rank-badge.rank-1 {
  background: linear-gradient(135deg, #ffd700, #ffaa00);
  color: #fff;
}

.rank-badge.rank-2 {
  background: linear-gradient(135deg, #c0c0c0, #a0a0a0);
  color: #fff;
}

.rank-badge.rank-3 {
  background: linear-gradient(135deg, #cd7f32, #b87333);
  color: #fff;
}

.col-code {
  font-size: 12px;
  color: #606266;
}

.col-name {
  font-size: 13px;
  color: #303133;
  font-weight: 500;
}

.col-gain {
  font-size: 14px;
  font-weight: 600;
}

.value-rise {
  color: #f56c6c;
}

.value-fall {
  color: #67c23a;
}

.col-price {
  font-size: 13px;
  color: #606266;
}

.col-deviation {
  font-size: 12px;
  color: #909399;
}

.abnormal-tag {
  --el-tag-bg-color: #f0f9ff;
  --el-tag-border-color: #d9ecff;
  --el-tag-text-color: #409eff;
}
</style>
