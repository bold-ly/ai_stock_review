<template>
  <div class="panel-card key-metrics">
    <div class="panel-header">
      <el-icon class="panel-icon" color="#67C23A"><DataLine /></el-icon>
      盘口关键指标
      <span class="sub-link text-blue">{{ stockName }}</span>
    </div>
    
    <div class="metrics-list" v-if="data && data.length">
      <div class="metric-item" v-for="(item, index) in data" :key="index">
        <span class="metric-label">{{ item.label }}</span>
        <span class="metric-value" :class="getValueClass(item.type)">{{ item.value }}</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { DataLine } from '@element-plus/icons-vue'

defineProps({
  data: {
    type: Array,
    default: () => []
  },
  stockName: {
    type: String,
    default: '--'
  }
})

function getValueClass(type) {
  if (type === 'danger') return 'text-red'
  if (type === 'success') return 'text-green'
  if (type === 'warning') return 'text-yellow'
  if (type === 'error') return 'text-red font-bold'
  return 'text-normal'
}
</script>

<style scoped lang="scss">
.key-metrics {
  .panel-header {
    .sub-link {
      margin-left: auto;
      font-size: 14px;
      cursor: pointer;
    }
  }

  .text-blue { color: #409EFF; }

  .metrics-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
    margin-top: 8px;
    flex: 1;
    overflow-y: auto;
  }

  .metric-item {
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-bottom: 1px dashed #ebeef5;
    padding-bottom: 8px;
    
    &:last-child {
      border-bottom: none;
    }
  }

  .metric-label {
    font-size: 13px;
    color: #606266;
  }

  .metric-value {
    font-size: 14px;
    font-weight: 500;
  }

  .text-normal { color: #303133; }
  .text-red { color: #F56C6C; }
  .text-green { color: #67C23A; }
  .text-yellow { color: #E6A23C; }
  .font-bold { font-weight: bold; }
}
</style>
