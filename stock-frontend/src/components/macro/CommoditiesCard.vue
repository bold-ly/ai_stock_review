<template>
  <el-card class="macro-card commodities-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
              <rect x="3" y="3" width="12" height="14" rx="2" fill="#f56c6c"/>
              <rect x="5" y="1" width="8" height="2" fill="#333"/>
            </svg>
          </el-icon>
          <span class="header-title">大宗商品</span>
        </div>
        <span class="hover-show-detail" @click.stop="handleHeaderClick">查看详情</span>
      </div>
    </template>

    <div class="commodities-container">
      <div 
        v-for="(item, index) in commodities" 
        :key="index" 
        class="commodity-item"
        @click.stop="handleIndicatorClick(item)"
      >
        <div class="commodity-icon-wrap" v-html="item.svg"></div>
        <div class="commodity-name">{{ item.name }}</div>
        <div class="commodity-value">{{ item.value }}</div>
        <div class="commodity-change" :class="item.change > 0 ? 'up' : 'down'">
          <el-icon><CaretTop v-if="item.change > 0" /><CaretBottom v-else /></el-icon>
          {{ Math.abs(item.change) }}%
        </div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref } from 'vue'
import { CaretTop, CaretBottom } from '@element-plus/icons-vue'

const emit = defineEmits(['show-detail'])

const handleHeaderClick = () => {
  emit('show-detail', {
    type: 'commodity-detail',
    title: '大宗商品详情',
    icon: 'TrendCharts'
  })
}

const handleIndicatorClick = (item) => {
  emit('show-detail', {
    type: 'commodity-detail',
    title: item.name + '详情',
    icon: 'TrendCharts'
  })
}

const commodities = ref([
  {
    name: '石油',
    value: '78.45',
    change: -0.32,
    svg: `<svg width="24" height="24" viewBox="0 0 24 24" fill="none"><rect x="6" y="4" width="12" height="16" rx="2" fill="#E63F3F"/><rect x="8" y="2" width="8" height="2" fill="#333"/></svg>`
  },
  {
    name: '铜',
    value: '9,852',
    change: 0.18,
    svg: `<svg width="24" height="24" viewBox="0 0 24 24" fill="none"><path d="M12 2L22 12L12 22L2 12L12 2Z" fill="#E6A23C"/></svg>`
  },
  {
    name: '黄金',
    value: '2,385',
    change: 0.45,
    svg: `<svg width="24" height="24" viewBox="0 0 24 24" fill="none"><circle cx="12" cy="10" r="6" fill="#F5C747"/><path d="M9 15L7 22L12 20L17 22L15 15" fill="#E6A23C"/></svg>`
  },
  {
    name: 'CRB',
    value: '285.6',
    change: 0.25,
    svg: `<svg width="24" height="24" viewBox="0 0 24 24" fill="none"><rect x="4" y="14" width="4" height="6" fill="#67C23A"/><rect x="10" y="10" width="4" height="10" fill="#409EFF"/><rect x="16" y="6" width="4" height="14" fill="#F56C6C"/></svg>`
  }
])
</script>

<style scoped>
.commodities-card {
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
  height: 100%;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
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

.commodities-container {
  display: flex;
  gap: 12px;
  flex: 1;
  align-items: stretch;
}

.commodity-item {
  flex: 1;
  background-color: var(--dash-box-bg);
  border-radius: 8px;
  padding: 16px 8px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: transform 0.2s, box-shadow 0.2s;
}

.commodity-item:hover {
  box-shadow: 0 4px 12px rgba(0,0,0,0.1);
}

.commodity-icon-wrap {
  margin-bottom: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  height: 24px;
}

.commodity-name {
  font-size: var(--macro-label, 16px);
  color: var(--dash-text-sub);
  margin-bottom: 8px;
}

.commodity-value {
  font-size: var(--macro-value-md, 26px);
  font-weight: 700;
  font-family: Arial, sans-serif;
  margin-bottom: 4px;
  color: var(--dash-number);
}

.commodity-change {
  font-size: var(--macro-change, 16px);
  display: flex;
  align-items: center;
  font-weight: bold;
}

.up {
  color: #f56c6c;
}

.down {
  color: #67c23a;
}
</style>
