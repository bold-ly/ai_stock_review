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
    padding: 10px 12px;
    border-bottom: 1px solid var(--border-color-base, #ebeef5);
    cursor: pointer;
    border-radius: 6px;
    transition: all 0.2s ease;
    background: transparent;
    
    &:last-child {
      border-bottom: none;
    }
    
    &:hover {
      background-color: var(--tab-hover-bg, rgba(0, 240, 255, 0.05));
    }

    &.is-active {
      background: var(--el-color-primary-light-9, #ecf5ff);
      border: 1px solid var(--el-color-primary, #409eff);
    }

    &.is-top3 {
      .theme-name {
        font-size: 15px;
        font-weight: 700;
      }
      .theme-score {
        font-weight: 700;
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
    background: var(--surface-muted-bg, #f4f4f5);
    color: var(--text-color-secondary, #909399);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 13px;
    font-weight: bold;
    margin-right: 12px;

    &.rank-1 { background: rgba(245, 108, 108, 0.18); color: #F56C6C; }
    &.rank-2 { background: rgba(230, 162, 60, 0.18); color: #E6A23C; }
    &.rank-3 { background: rgba(64, 158, 255, 0.18); color: #409EFF; }
  }

  .theme-name {
    display: flex;
    align-items: center;
    font-size: 14px;
    font-weight: 600;
    color: var(--text-color-primary, #303133);
    gap: 4px;
    flex: 1;

    .fire-icon {
      font-size: 14px;
    }
  }

  .theme-score {
    font-size: 15px;
    font-weight: 600;
    color: var(--text-color-regular, #606266);
    font-family: var(--font-family-sans);
    font-variant-numeric: tabular-nums;
  }

  .item-details {
    padding-left: 36px;
    font-size: 12px;
    color: var(--text-color-secondary, #909399);
    line-height: 1.5;
  }
}
</style>
