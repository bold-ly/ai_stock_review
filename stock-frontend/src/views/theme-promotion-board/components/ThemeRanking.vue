<template>
  <div class="panel-card theme-ranking">
    <div class="panel-header">
      <el-icon class="panel-icon" color="#E6A23C"><Trophy /></el-icon>
      题材强度排名
      <span class="sub-desc">6维评分 · 点击切换 · 固定 Top10 · 新题材 5个 · 火焰点击展开板块原因</span>
    </div>

    <div class="ranking-list" v-if="data && data.length">
      <div 
        class="ranking-item" 
        v-for="(item, index) in data" 
        :key="index"
        :class="{ 'is-top3': index < 3, 'is-active': activeTheme === item.name }"
        @click="handleClick(item)"
      >
        <div class="item-main">
          <div class="rank-num" :class="'rank-' + (index + 1)">{{ item.rank }}</div>
          <div class="theme-name">
            {{ item.name }}
            <el-icon class="fire-icon" color="#F56C6C"><CaretTop /></el-icon>
          </div>
          <div class="theme-score">{{ item.score }}</div>
        </div>
        <div class="item-details">
          {{ item.details }}
        </div>
      </div>
    </div>
    <el-empty v-else description="暂无数据" :image-size="60" />
  </div>
</template>

<script setup>
import { Trophy, CaretTop } from '@element-plus/icons-vue'

const props = defineProps({
  data: {
    type: Array,
    default: () => []
  },
  activeTheme: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['select'])

function handleClick(item) {
  emit('select', item)
}
</script>

<style scoped lang="scss">
.theme-ranking {
  .panel-header {
    margin-bottom: 20px;
    
    .sub-desc {
      margin-left: auto;
      font-size: 12px;
      color: #909399;
      font-weight: normal;
    }
  }

  .ranking-list {
    display: flex;
    flex-direction: column;
    gap: 16px;
    overflow-y: auto;
    flex: 1;
    padding-right: 8px;
  }

  .ranking-item {
    display: flex;
    flex-direction: column;
    padding: 8px;
    border-bottom: 1px solid #ebeef5;
    cursor: pointer;
    border-radius: 4px;
    transition: background-color 0.2s;
    
    &:last-child {
      border-bottom: none;
    }
    
    &:hover {
      background-color: #f5f7fa;
    }

    &.is-active {
      background-color: #ecf5ff;
      border: 1px solid #b3d8ff;
    }

    &.is-top3 {
      .theme-name {
        font-size: 16px;
        font-weight: bold;
      }
      .theme-score {
        font-weight: bold;
        color: #E6A23C;
      }
    }
  }

  .item-main {
    display: flex;
    align-items: center;
    margin-bottom: 6px;
  }

  .rank-num {
    width: 24px;
    height: 24px;
    border-radius: 50%;
    background: #f4f4f5;
    color: #909399;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 13px;
    font-weight: bold;
    margin-right: 12px;

    &.rank-1 { background: #fef0f0; color: #F56C6C; }
    &.rank-2 { background: #fdf6ec; color: #E6A23C; }
    &.rank-3 { background: #ecf5ff; color: #409EFF; }
  }

  .theme-name {
    display: flex;
    align-items: center;
    font-size: 15px;
    color: #303133;
    gap: 4px;
    flex: 1;

    .fire-icon {
      font-size: 14px;
    }
  }

  .theme-score {
    font-size: 16px;
    font-weight: 500;
    color: #606266;
  }

  .item-details {
    padding-left: 36px;
    font-size: 12px;
    color: #909399;
    line-height: 1.5;
  }
}
</style>
