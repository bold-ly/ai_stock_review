<template>
  <el-card class="macro-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon"><Aim /></el-icon>
          <span class="header-title">核心宏观指标</span>
        </div>
        <span class="hover-show-detail" @click="handleHeaderClick">查看详细</span>
      </div>
    </template>

    <div class="indicators-container">
      <div 
        v-for="(item, index) in indicators" 
        :key="index" 
        class="indicator-card"
        :style="{ borderLeftColor: item.borderColor || 'transparent' }"
        @click="handleIndicatorClick(item)"
      >
        <div class="indicator-label">{{ item.label }}</div>
        <div class="indicator-value">{{ item.value }}</div>
        <div class="indicator-desc">{{ item.desc }}</div>
        <div class="indicator-change" :class="item.trend > 0 ? 'up' : 'down'">
          <el-icon><CaretTop v-if="item.trend > 0" /><CaretBottom v-else /></el-icon>
          {{ Math.abs(item.trend) }}{{ item.unit }}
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
    label: 'GDP同比 (2025Q1)',
    value: '5.4%',
    desc: '超预期增长',
    trend: 0.2,
    unit: '%',
    borderColor: '#00e599'
  },
  {
    label: 'CPI同比 (5月)',
    value: '0.2%',
    desc: '温和通胀',
    trend: 0.1,
    unit: '%',
    borderColor: '#409eff'
  },
  {
    label: 'PPI同比 (5月)',
    value: '-1.8%',
    desc: '工业通缩收窄',
    trend: 0.3,
    unit: '%',
    borderColor: '#f56c6c'
  },
  {
    label: '制造业PMI (5月)',
    value: '50.3',
    desc: '连续3月扩张',
    trend: 0.2,
    unit: '',
    borderColor: '#00e599'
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
  font-size: 18px;
}

.hover-show-detail {
  opacity: 0;
  transition: opacity 0.3s ease;
  font-size: 13px;
  color: #409eff;
  cursor: pointer;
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
  background-color: #ffffff;
  border-radius: 8px;
  padding: 16px;
  border: 1px solid #ebeef5;
  border-left-width: 4px;
  border-left-style: solid;
  transition: transform 0.2s, box-shadow 0.2s;
  cursor: pointer;
}

.indicator-item:hover {
  box-shadow: 0 4px 12px rgba(0,0,0,0.1);
}

.indicator-label {
  font-size: 12px;
  color: #909399;
  margin-bottom: 8px;
}

.indicator-value {
  font-size: 24px;
  font-weight: bold;
  color: #303133;
  margin-bottom: 8px;
  font-family: Arial, sans-serif;
}

.indicator-desc {
  font-size: 12px;
  color: #606266;
  margin-bottom: 8px;
}

.indicator-change {
  font-size: 12px;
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
