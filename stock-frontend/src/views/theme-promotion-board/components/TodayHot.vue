<template>
  <div class="today-hot">
    <div class="panel-header">
      <el-icon class="panel-icon" color="#409EFF"><Document /></el-icon>
      今天炒什么
    </div>
    
    <div class="hot-list" v-if="data && data.length">
      <div class="hot-item" v-for="(item, index) in data" :key="index">
        <div class="hot-tag">{{ item.title }}</div>
        <div class="hot-desc">{{ item.desc }}</div>
      </div>
    </div>
    <el-empty v-else description="暂无数据" :image-size="60" />
  </div>
</template>

<script setup>
import { Document } from '@element-plus/icons-vue'

defineProps({
  data: {
    type: Array,
    default: () => []
  }
})
</script>

<style scoped lang="scss">
.today-hot {
  flex: 1; // 占满剩余高度
  display: flex;
  flex-direction: column;
  min-height: 0; // 必须加，否则 flex 不会溢出滚动
  
  .panel-header {
    flex-shrink: 0;
    display: flex;
    align-items: center;
    margin-bottom: 12px;
    font-size: 16px;
    font-weight: bold;
    color: var(--el-text-color-primary, #303133);
    
    .panel-icon {
      margin-right: 8px;
    }
  }

  .hot-list {
    display: flex;
    flex-direction: column;
    gap: 16px;
    overflow-y: auto;
    flex: 1;
    padding-right: 4px; /* 为滚动条预留空间 */
  }

  .hot-item {
    display: flex;
    flex-direction: column;
    align-items: flex-start;
  }

  .hot-tag {
    font-size: 13px;
    font-weight: 500;
    color: #E6A23C;
    border: 1px solid #faecd8;
    background-color: #fdf6ec;
    padding: 2px 8px;
    border-radius: 4px;
    margin-bottom: 6px;
    display: inline-block;
  }

  .hot-desc {
    font-size: 12px;
    color: #606266;
    line-height: 1.5;
    padding-left: 4px;
  }
}
</style>
