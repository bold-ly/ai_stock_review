<template>
  <el-card class="macro-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon"><DataLine /></el-icon>
          <span class="header-title">全球股市指数</span>
        </div>
        <span class="hover-show-detail" @click="handleHeaderClick">查看详细</span>
      </div>
    </template>

    <div class="indices-grid">
      <div 
        v-for="(item, index) in indices" 
        :key="index" 
        class="index-item"
        @click="handleIndexClick(item)"
      >
        <div class="index-country">{{ item.country }}</div>
        <div class="index-name">{{ item.name }}</div>
        <div class="index-val" :class="getChangeClass(item.change)">{{ item.value }}</div>
        <div class="index-change" :class="getChangeClass(item.change)">
          <el-icon><CaretTop v-if="item.change > 0" /><CaretBottom v-else /></el-icon>
          {{ Math.abs(item.change) }}%
        </div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref } from 'vue'
import { DataLine, CaretTop, CaretBottom } from '@element-plus/icons-vue'

const emit = defineEmits(['show-detail'])

const handleHeaderClick = () => {
  emit('show-detail', {
    type: 'index',
    title: '全球股市指数详情',
    icon: 'DataLine'
  })
}

const handleIndexClick = (item) => {
  emit('show-detail', {
    type: 'index',
    title: `${item.country} ${item.name}详情`,
    icon: 'DataLine'
  })
}

const indices = ref([
  { country: 'US', name: '道琼斯', value: '42,658', change: 0.87 },
  { country: 'US', name: '纳斯达克', value: '18,342', change: 1.23 },
  { country: 'US', name: '标普500', value: '5,789', change: 0.92 },
  { country: 'CN', name: '上证指数', value: '3,125', change: 0.54 },
  { country: 'CN', name: '深证成指', value: '9,856', change: 0.38 },
  { country: 'CN', name: '创业板指', value: '1,856', change: 0.72 },
  { country: 'HK', name: '恒生指数', value: '19,234', change: -0.23 },
  { country: 'JP', name: '日经225', value: '38,456', change: 0.45 },
  { country: 'GB', name: '英国富时', value: '8,234', change: -0.12 },
  { country: 'DE', name: '德国DAX', value: '18,456', change: 0.34 },
  { country: 'FR', name: '法国CAC', value: '7,634', change: 0.21 },
  { country: 'IN', name: '印度Sensex', value: '73,456', change: 0.56 }
])

const getChangeClass = (change) => {
  return change >= 0 ? 'up' : 'down'
}
</script>

<style scoped>
.macro-card {
  margin-bottom: 20px;
  border-radius: 8px;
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

.hover-show-detail {
  opacity: 0;
  transition: opacity 0.3s ease;
  font-size: 15px;
  color: #409eff;
  cursor: pointer;
}

.macro-card:hover .hover-show-detail {
  opacity: 1;
}

.header-icon {
  margin-right: 8px;
  color: #409eff;
  font-size: 20px;
}

.indices-grid {
  display: grid;
  grid-template-columns: repeat(6, 1fr);
  gap: 16px;
}

.index-item {
  background-color: var(--dash-box-bg);
  border-radius: 8px;
  padding: 16px 8px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  transition: transform 0.2s, box-shadow 0.2s;
  cursor: pointer;
}

.index-item:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0,0,0,0.1);
}

.index-country {
  font-size: 14px;
  color: var(--text-color-secondary);
  font-weight: bold;
}

.index-name {
  font-size: 15px;
  color: var(--text-color-regular);
  margin-bottom: 8px;
  font-weight: bold;
}

.index-val {
  font-size: 18px;
  font-weight: bold;
  font-family: var(--font-family-sans);
  margin-bottom: 4px;
  color: var(--dash-number);
}

.index-change {
  font-size: 14px;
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

@media (max-width: 1400px) {
  .indices-grid {
    grid-template-columns: repeat(4, 1fr);
  }
}

@media (max-width: 992px) {
  .indices-grid {
    grid-template-columns: repeat(3, 1fr);
  }
}
</style>
