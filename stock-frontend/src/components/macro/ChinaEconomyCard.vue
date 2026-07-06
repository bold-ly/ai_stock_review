<template>
  <el-card class="macro-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
              <rect x="2" y="10" width="14" height="6" fill="#f5c747" />
              <rect x="12" y="5" width="2" height="5" fill="#f5c747" />
              <path d="M4 10L6 6L8 10" fill="#f5c747" />
              <path d="M8 10L10 6L12 10" fill="#f5c747" />
              <path d="M12 4C12 3 13 2 13 2C13 2 14 3 14 4H12Z" fill="#a0a5b3" />
            </svg>
          </el-icon>
          <span class="header-title">中国经济数据</span>
        </div>
        <span class="hover-show-detail" @click="handleHeaderClick">查看详情 →</span>
      </div>
    </template>

    <div class="data-list">
      <div 
        v-for="(item, index) in dataList" 
        :key="index" 
        class="data-item clickable-row"
        @click="handleRowClick(item)"
      >
        <div class="data-name">{{ item.name }}</div>
        <div class="data-value">{{ item.value }}</div>
        <div class="data-desc" :class="item.trend === 'up' ? 'up' : (item.trend === 'down' ? 'down' : '')">{{ item.desc }}</div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref } from 'vue'
import { PieChart } from '@element-plus/icons-vue'

const emit = defineEmits(['show-detail'])

const handleHeaderClick = () => {
  emit('show-detail', {
    type: 'china-economy',
    title: '中国经济数据详情',
    icon: 'PieChart'
  })
}

const handleRowClick = (row) => {
  emit('show-detail', {
    type: 'china-economy',
    title: `${row.name}详情`,
    icon: 'PieChart'
  })
}

const dataList = ref([
  { name: '社会融资规模增量(5月)', value: '2.07万亿', valueColor: '', desc: '同比多增', trend: 'up' },
  { name: 'M2货币供应(5月)', value: '8.5%', valueColor: '', desc: '同比+0.1%', trend: 'up' },
  { name: '出口同比(5月)', value: '+7.6%', valueColor: '', desc: '超预期', trend: 'up' },
  { name: '进口同比(5月)', value: '+3.2%', valueColor: '', desc: '好于预期', trend: 'up' },
  { name: '工业增加值', value: '4.1%', valueColor: '', desc: '同比-0.2%', trend: 'down' },
  { name: '固定资产投资', value: '-1.6%', valueColor: '', desc: '降幅收窄', trend: 'up' }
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
  font-size: var(--macro-body, 17px);
  color: var(--dash-link);
  cursor: pointer;
  font-weight: 600;
}

.macro-card:hover .hover-show-detail {
  opacity: 1;
}

.header-icon {
  margin-right: 8px;
  color: #409eff;
  font-size: 20px;
}

.data-list {
  display: flex;
  flex-direction: column;
}

.data-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 10px;
  border-bottom: 1px solid var(--border-color-lighter);
  transition: background-color 0.2s;
}

.data-item.clickable-row {
  cursor: pointer;
}

.data-item.clickable-row:hover {
  background-color: var(--dash-box-hover);
}

.data-item:last-child {
  border-bottom: none;
}

.data-name {
  flex: 2;
  font-size: var(--macro-body, 17px);
  color: var(--dash-text-label);
  font-weight: 500;
}

.data-value {
  flex: 1;
  font-size: var(--macro-body, 17px);
  font-family: Arial, sans-serif;
  text-align: right;
  padding-right: 20px;
  color: var(--dash-link);
  font-weight: 600;
}

.data-desc {
  flex: 1;
  font-size: var(--macro-change, 16px);
  font-weight: 700;
  text-align: right;
}

.up {
  color: #f56c6c;
}

.down {
  color: #67c23a;
}
</style>
