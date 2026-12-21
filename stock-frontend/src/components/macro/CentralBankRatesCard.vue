<template>
  <el-card class="macro-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon"><Odometer /></el-icon>
          <span class="header-title">全球央行基准利率</span>
        </div>
        <span class="hover-show-detail" @click="handleHeaderClick">查看详细</span>
      </div>
    </template>

    <div class="rates-list">
      <div 
        v-for="(item, index) in rates" 
        :key="index" 
        class="rate-item clickable-row"
        @click="handleRowClick(item)"
      >
        <div class="rate-left">
          <div class="bank-info">
            <span class="country-badge">{{ item.country }}</span>
            <span class="bank-name">{{ item.name }}</span>
          </div>
          <div class="rate-val">{{ item.value }}</div>
          <div class="rate-next">下次决议：{{ item.nextDate }}</div>
        </div>
        <div class="rate-right">
          <span class="status-badge" :class="item.statusType">{{ item.status }}</span>
        </div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref } from 'vue'
import { Odometer } from '@element-plus/icons-vue'

const emit = defineEmits(['show-detail'])

const handleHeaderClick = () => {
  emit('show-detail', {
    type: 'central-bank',
    title: '全球央行基准利率详情',
    icon: 'Odometer'
  })
}

const handleRowClick = (row) => {
  emit('show-detail', {
    type: 'central-bank',
    title: `${row.country} ${row.name}`,
    icon: 'Odometer'
  })
}

const rates = ref([
  { country: 'US', name: '美联储', value: '5.50%', nextDate: '07-31', status: '鹰派暂停', statusType: 'warning' },
  { country: 'CN', name: '中国央行', value: '3.45%', nextDate: '随时', status: 'LPR基准', statusType: 'success' },
  { country: 'EU', name: '欧洲央行', value: '4.50%', nextDate: '07-18', status: '中性', statusType: 'warning' },
  { country: 'GB', name: '英国央行', value: '5.25%', nextDate: '08-01', status: '维持不变', statusType: 'warning' }
])
</script>

<style scoped>
.macro-card {
  height: 100%;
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

.rates-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.rate-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: var(--dash-box-bg);
  padding: 16px 20px;
  border-radius: 8px;
  transition: background-color 0.2s;
}

.rate-item.clickable-row {
  cursor: pointer;
}

.rate-item.clickable-row:hover {
  background-color: var(--dash-box-hover);
}

.rate-left {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.bank-info {
  display: flex;
  align-items: center;
  margin-bottom: 4px;
}

.country-badge {
  font-size: 14px;
  color: var(--text-color-secondary);
  font-weight: bold;
  margin-right: 8px;
}

.bank-name {
  font-size: 15px;
  color: var(--text-color-regular);
  font-weight: bold;
}

.rate-val {
  font-size: 22px;
  font-weight: bold;
  font-family: var(--font-family-sans);
  color: var(--dash-number);
}

.rate-next {
  font-size: 14px;
  color: var(--text-color-secondary);
}

.status-badge {
  padding: 4px 10px;
  border-radius: 12px;
  font-size: 14px;
  font-weight: bold;
}

.status-badge.warning {
  background: rgba(230, 162, 60, 0.1);
  color: #e6a23c;
}

.status-badge.success {
  background: rgba(103, 194, 58, 0.1);
  color: #67c23a;
}
</style>
