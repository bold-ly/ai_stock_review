<template>
  <div class="panel-card operation-suggestion">
    <div class="panel-header">
      <el-icon class="panel-icon"><Document /></el-icon>
      综合复盘要点
    </div>
    
    <div class="suggestion-content" v-if="data">
      <div class="suggestion-title">{{ data.title }}</div>
      <div class="suggestion-lines">
        <div class="line" v-for="(line, idx) in data.lines" :key="idx" :class="{ 'indent': line.startsWith('  ') }">
          {{ line }}
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { Document } from '@element-plus/icons-vue'

defineProps({
  data: {
    type: Object,
    default: null
  }
})
</script>

<style scoped lang="scss">
.operation-suggestion {
  .suggestion-content {
    display: flex;
    flex-direction: column;
    gap: 12px;
    margin-top: 8px;
    flex: 1;
    overflow-y: auto;
  }

  .suggestion-title {
    font-size: 15px;
    font-weight: bold;
    color: #F56C6C; // 红色突出
    text-align: center;
  }

  .suggestion-lines {
    font-size: 13px;
    line-height: 1.6;
    color: #606266;
  }

  .line {
    margin-bottom: 4px;
    
    &.indent {
      padding-left: 16px;
      color: #909399;
    }
  }
}
</style>
