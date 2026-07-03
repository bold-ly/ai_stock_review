<template>
  <el-card class="macro-card exchange-rate-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
              <circle cx="9" cy="9" r="8" fill="#E6F0FA"/>
              <text x="9" y="13" font-size="10" font-weight="bold" fill="#409eff" text-anchor="middle">¥</text>
            </svg>
          </el-icon>
          <span class="header-title">人民币汇率</span>
        </div>
        <span class="hover-show-detail" @click.stop="handleHeaderClick">查看详情</span>
      </div>
    </template>
    
    <div class="exchange-body">
      <div class="rate-item">
        <div class="rate-top">
          <span class="currency-pair">USD/CNH</span>
          <span class="market-tag">HK</span>
        </div>
        <div class="rate-value">6.7591</div>
        <div class="rate-change up">
          <el-icon><CaretTop /></el-icon> +0.01%
        </div>
      </div>
      
      <div class="rate-item">
        <div class="rate-top">
          <span class="currency-pair">USD/CNY</span>
          <span class="market-tag">CN</span>
        </div>
        <div class="rate-value">6.7568</div>
        <div class="rate-change down">
          <el-icon><CaretBottom /></el-icon> -0.02%
        </div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { CaretTop, CaretBottom } from '@element-plus/icons-vue'

const emit = defineEmits(['show-detail'])

const handleHeaderClick = () => {
  emit('show-detail', {
    type: 'forex',
    title: '美元指数详情',
    icon: 'Money'
  })
}
</script>

<style scoped>
.exchange-rate-card {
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

.exchange-body {
  display: flex;
  gap: 20px;
}

.rate-item {
  flex: 1;
  background-color: var(--dash-box-bg);
  border-radius: 8px;
  padding: 16px;
}

.rate-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.currency-pair {
  font-size: 15px;
  color: var(--text-color-regular);
}

.market-tag {
  font-size: 14px;
  color: var(--text-color-secondary);
  font-weight: bold;
}

.rate-value {
  font-size: 28px;
  font-weight: bold;
  color: var(--dash-number);
  margin-bottom: 8px;
  font-family: Arial, sans-serif;
}

.rate-change {
  font-size: 14px;
  display: flex;
  align-items: center;
  font-weight: bold;
}

.rate-change.up {
  color: #f56c6c;
}

.rate-change.down {
  color: #67c23a;
}
</style>
