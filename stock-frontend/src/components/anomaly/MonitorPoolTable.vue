<template>
  <div class="monitor-pool-panel">
    <div class="panel-title">
      <span class="title-bar"></span>
      监控期货 · 重点监控池
    </div>

    <el-table
      :data="list"
      stripe
      :header-cell-style="headerCellStyle"
      :cell-style="cellStyle"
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
.monitor-pool-panel {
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

.col-code {
  font-size: 12px;
  color: #606266;
  font-family: 'Courier New', Courier, monospace;
}

.col-name {
  font-size: 13px;
  color: #303133;
  font-weight: 500;
}

.col-date {
  font-size: 12px;
  color: #909399;
}

.col-status {
  font-size: 12px;
  color: #f56c6c;
}

.table-footer {
  font-size: 11px;
  color: #c0c4cc;
  margin-top: 10px;
}
</style>
