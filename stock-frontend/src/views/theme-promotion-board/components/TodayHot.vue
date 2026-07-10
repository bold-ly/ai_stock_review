<template>
  <div class="panel-card today-hot">
    <div class="panel-header">
      <el-icon class="panel-icon" color="#409EFF"><Document /></el-icon>
      今天炒什么
    </div>
    
    <div class="hot-list" v-if="data && data.length">
      <div class="hot-item" v-for="(item, index) in data" :key="index">
        <div class="hot-title">{{ item.title }}</div>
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
  .hot-list {
    display: flex;
    flex-direction: column;
    gap: 12px;
    overflow-y: auto;
    flex: 1;
  }

  .hot-item {
    padding-bottom: 12px;
    border-bottom: 1px dashed #ebeef5;
    
    &:last-child {
      border-bottom: none;
      padding-bottom: 0;
    }
  }

  .hot-title {
    font-size: 14px;
    font-weight: bold;
    color: #E6A23C; // 金黄色
    margin-bottom: 4px;
  }

  .hot-desc {
    font-size: 12px;
    color: #606266;
    line-height: 1.5;
  }
}
</style>
