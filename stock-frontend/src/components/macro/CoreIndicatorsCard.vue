<template>
  <el-card class="macro-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
              <circle cx="9" cy="9" r="6.5" stroke="#E63F3F" stroke-width="3"/>
              <circle cx="9" cy="9" r="2.5" fill="#2E67F8"/>
            </svg>
          </el-icon>
          <span class="header-title">核心宏观指标</span>
        </div>
        <span class="hover-show-detail" @click="handleHeaderClick">查看详情 →</span>
      </div>
    </template>

    <div class="indicators-container">
      <div 
        v-for="(item, index) in indicators" 
        :key="index" 
        class="indicator-card"
        :style="{ borderLeftColor: item.borderColor || '#409eff' }"
        @click="handleIndicatorClick(item)"
      >
        <div class="indicator-label">{{ item.label }}</div>
        <div class="indicator-value">{{ item.value }}</div>
        <div class="indicator-desc">{{ item.desc }}</div>
        <div class="indicator-change" :class="item.trend > 0 ? 'up' : 'down'">
          <el-icon><CaretTop v-if="item.trend > 0" /><CaretBottom v-else /></el-icon>
          {{ item.trend > 0 ? '+' : '' }}{{ item.trend }}{{ item.unit }}
        </div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref } from 'vue'
import { Aim, ArrowRight, CaretTop, CaretBottom, Odometer } from '@element-plus/icons-vue'

const emit = defineEmits(['show-detail'])

const handleHeaderClick = () => {
  emit('show-detail', {
    type: 'core',
    title: '核心宏观指标详情',
    icon: 'Aim'
  })
}

const handleIndicatorClick = (item) => {
  emit('show-detail', {
    type: 'core',
    title: item.label + '数据',
    icon: 'Odometer'
  })
}

const indicators = ref([
  {
    label: 'M1增速（5月）',
    value: '4.2%',
    desc: '同比 -0.3%',
    trend: -0.3,
    unit: '%',
    borderColor: '#409eff'
  },
  {
    label: 'M2增速（5月）',
    value: '8.5%',
    desc: '同比 +0.1%',
    trend: 0.1,
    unit: '%',
    borderColor: '#409eff'
  },
  {
    label: '10年期国债利率',
    value: '2.28%',
    desc: '↓ -2bp',
    trend: -2,
    unit: 'bp',
    borderColor: '#409eff'
  }
])
</script>

<style scoped>
.macro-card {
  margin-bottom: 20px;
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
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
  color: #f56c6c;
  font-size: 20px;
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

.indicators-container {
  display: flex;
  gap: 20px;
}

.indicator-card {
  flex: 1;
  background-color: var(--dash-metric-bg);
  border-radius: 8px;
  padding: 16px;
  border: 1px solid var(--dash-metric-border);
  border-left-width: 4px;
  border-left-style: solid;
  transition: transform 0.2s, box-shadow 0.2s;
  cursor: pointer;
}

.indicator-item:hover {
  box-shadow: 0 4px 12px rgba(0,0,0,0.1);
}

.indicator-label {
  font-size: var(--macro-label, 16px);
  color: var(--dash-text-sub);
  margin-bottom: 8px;
}

.indicator-value {
  font-size: var(--macro-value-lg, 36px);
  font-weight: 700;
  color: var(--dash-number);
  margin-bottom: 8px;
  font-family: Arial, sans-serif;
}

.indicator-desc {
  font-size: var(--macro-body, 17px);
  color: var(--dash-text-sub);
  margin-bottom: 8px;
}

.indicator-change {
  font-size: var(--macro-change, 16px);
  display: flex;
  align-items: center;
  font-weight: bold;
}

.indicator-change.up {
  color: #f56c6c;
}

.indicator-change.down {
  color: #67c23a;
}
</style>
