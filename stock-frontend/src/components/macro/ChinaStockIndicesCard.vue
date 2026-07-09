<template>
  <el-card class="macro-card stock-indices-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
              <rect x="1" y="1" width="16" height="16" rx="4" fill="#E6F0FA" />
              <path d="M4 12L8 8L10 10L14 5" stroke="#409eff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
              <path d="M4 14L8 10L10 12L14 7" stroke="#f56c6c" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </el-icon>
          <span class="header-title">中国股市指数</span>
        </div>
        <span class="hover-show-detail" @click.stop="handleHeaderClick">查看详情</span>
      </div>
    </template>
    
    <div class="indices-container">
      <div 
        v-for="(item, index) in indices" 
        :key="index" 
        class="index-item"
        @click.stop="handleIndicatorClick(item)"
      >
        <div class="index-logo">{{ item.logo }}</div>
        <div class="index-name">{{ item.name }}</div>
        <div class="index-value">{{ item.value }}</div>
        <div class="index-change up">
          <el-icon><CaretTop /></el-icon> +{{ item.change }}%
        </div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref } from 'vue'
import { CaretTop } from '@element-plus/icons-vue'

const emit = defineEmits(['show-detail'])

const handleHeaderClick = () => {
  emit('show-detail', {
    type: 'index-cn',
    title: '中国主要指数详情',
    icon: 'TrendCharts'
  })
}

const handleIndicatorClick = (item) => {
  emit('show-detail', {
    type: 'index-cn',
    title: item.name + '详情',
    icon: 'TrendCharts',
    activeItem: item.name
  })
}

const indices = ref([
  { logo: 'CN', name: '上证指数', value: '3,125', change: '0.54' },
  { logo: 'CN', name: '深证成指', value: '9,856', change: '0.38' },
  { logo: 'CN', name: '科创指数', value: '1,256', change: '0.65' },
  { logo: '◆◆', name: '创业板指', value: '1,856', change: '0.72' },
  { logo: '◆◆', name: '中证500', value: '5,256', change: '0.45' },
  { logo: 'N', name: '中证1000', value: '5,876', change: '0.52' }
])
</script>

<style scoped>
.stock-indices-card {
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
  height: 100%;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: bold;
}

.header-left {
  display: flex;
  align-items: center;
}

.header-icon {
  margin-right: 8px;
  font-size: 20px;
}

.header-title {
  font-size: var(--macro-card-title, 22px);
  font-weight: 700;
  color: var(--dash-text-label);
}

.hover-show-detail {
  opacity: 0;
  transition: opacity 0.3s ease;
  font-size: 12px;
  color: #409eff;
  cursor: pointer;
}

.macro-card:hover .hover-show-detail {
  opacity: 1;
}

.indices-container {
  display: flex;
  justify-content: space-between;
  gap: 12px;
}

.index-item {
  flex: 1;
  background-color: var(--dash-box-bg);
  border-radius: 8px;
  padding: 16px 8px;
  display: flex;
  flex-direction: column;
  align-items: center;
  cursor: pointer;
  transition: transform 0.2s, box-shadow 0.2s;
}

.index-item:hover {
  box-shadow: 0 4px 12px rgba(0,0,0,0.1);
}

.index-logo {
  font-size: var(--macro-label, 16px);
  color: var(--dash-text-sub);
  margin-bottom: 8px;
  font-weight: 700;
  height: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.index-name {
  font-size: var(--macro-label, 16px);
  color: var(--dash-text-sub);
  margin-bottom: 8px;
}

.index-value {
  font-size: var(--macro-value-md, 26px);
  font-weight: 700;
  color: var(--dash-number);
  margin-bottom: 8px;
  font-family: Arial, sans-serif;
}

.index-change {
  font-size: var(--macro-change, 16px);
  display: flex;
  align-items: center;
  font-weight: bold;
}

.index-change.up {
  color: #f56c6c;
}

.index-change.down {
  color: #67c23a;
}
</style>
