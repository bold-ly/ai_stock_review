<template>
  <el-card class="macro-card stat-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
              <rect x="2" y="2" width="14" height="16" rx="2" fill="#E6F0FA"/>
              <path d="M5 6H13M5 9H13M5 12H13M5 15H9" stroke="#67C23A" stroke-width="2" stroke-linecap="round"/>
            </svg>
          </el-icon>
          <span class="header-title">加权平均市盈率</span>
        </div>
        <span class="hover-show-detail" @click.stop="handleClick">查看详情</span>
      </div>
    </template>
    
    <div class="stat-container">
      <div class="stat-item" @click.stop="handleClick">
        <div class="stat-top">
          <span class="stat-name">上交所PE</span>
          <span class="stat-icon">CN</span>
        </div>
        <div class="stat-value">13.6</div>
        <div class="stat-change down">
          <el-icon><CaretBottom /></el-icon> -0.15
        </div>
      </div>
      
      <div class="stat-item" @click.stop="handleClick">
        <div class="stat-top">
          <span class="stat-name">深交所PE</span>
          <span class="stat-icon">CN</span>
        </div>
        <div class="stat-value">23.8</div>
        <div class="stat-change down">
          <el-icon><CaretBottom /></el-icon> -0.28
        </div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { CaretTop, CaretBottom } from '@element-plus/icons-vue'

const emit = defineEmits(['show-detail'])

const handleClick = () => {
  emit('show-detail', {
    type: 'valuation-pe',
    title: '上交所市盈率',
    icon: 'DataAnalysis'
  })
}
</script>

<style scoped>
.stat-card {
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
  font-size: 18px;
  font-weight: bold;
  color: var(--text-color-primary);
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

.stat-container {
  display: flex;
  gap: 16px;
}

.stat-item {
  flex: 1;
  background-color: var(--dash-box-bg);
  border-radius: 8px;
  padding: 16px;
  display: flex;
  flex-direction: column;
  cursor: pointer;
  transition: transform 0.2s, box-shadow 0.2s;
}

.stat-item:hover {
  box-shadow: 0 4px 12px rgba(0,0,0,0.1);
}

.stat-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.stat-name {
  font-size: 15px;
  color: var(--text-color-regular);
}

.stat-icon {
  font-size: 14px;
  font-weight: bold;
  color: var(--text-color-secondary);
}

.stat-value {
  font-size: 28px;
  font-weight: bold;
  color: var(--dash-number);
  margin-bottom: 8px;
  font-family: Arial, sans-serif;
}

.stat-change {
  font-size: 14px;
  display: flex;
  align-items: center;
  font-weight: bold;
}

.up { color: #f56c6c; }
.down { color: #67c23a; }
</style>
