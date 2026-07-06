<template>
  <el-card class="macro-card stat-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
              <circle cx="9" cy="9" r="8" fill="#Fdf1e6"/>
              <path d="M9 4C6.24 4 4 6.24 4 9C4 11.76 6.24 14 9 14C11.76 14 14 11.76 14 9C14 6.24 11.76 4 9 4ZM9 13C6.79 13 5 11.21 5 9C5 6.79 6.79 5 9 5C11.21 5 13 6.79 13 9C13 11.21 11.21 13 9 13Z" fill="#e6a23c"/>
              <path d="M9 7C7.9 7 7 7.9 7 9C7 10.1 7.9 11 9 11C10.1 11 11 10.1 11 9C11 7.9 10.1 7 9 7Z" fill="#e6a23c"/>
            </svg>
          </el-icon>
          <span class="header-title">公募基金整体仓位</span>
        </div>
      </div>
    </template>
    
    <div class="stat-container">
      <div class="stat-item">
        <div class="stat-top">
          <span class="stat-name">股票型基金</span>
          <span class="stat-icon">📈</span>
        </div>
        <div class="stat-value">87.5%</div>
        <div class="stat-change up">
          <el-icon><CaretTop /></el-icon> +0.8%
        </div>
      </div>
      
      <div class="stat-item">
        <div class="stat-top">
          <span class="stat-name">混合型基金</span>
          <span class="stat-icon">📊</span>
        </div>
        <div class="stat-value">72.3%</div>
        <div class="stat-change up">
          <el-icon><CaretTop /></el-icon> +1.2%
        </div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { CaretTop, CaretBottom } from '@element-plus/icons-vue'
</script>

<style scoped>
.stat-card {
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
  height: 100%;
}

.card-header {
  display: flex;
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
}

.stat-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.stat-name {
  font-size: var(--macro-body, 17px);
  color: var(--dash-text-sub);
}

.stat-icon {
  font-size: 16px;
}

.stat-value {
  font-size: var(--macro-value-lg, 36px);
  font-weight: 700;
  color: var(--dash-number);
  margin-bottom: 8px;
  font-family: Arial, sans-serif;
}

.stat-change {
  font-size: var(--macro-change, 16px);
  display: flex;
  align-items: center;
  font-weight: bold;
}

.up { color: #f56c6c; }
.down { color: #67c23a; }
</style>
