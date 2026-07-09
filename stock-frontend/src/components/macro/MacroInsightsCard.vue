<template>
  <el-card class="macro-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <el-icon class="header-icon"><Opportunity /></el-icon>
        <span class="header-title">今日宏观洞察</span>
      </div>
    </template>

    <div class="insights-container">
      <div 
        v-for="(item, index) in insights" 
        :key="index" 
        class="insight-item"
        @click="handleClick(item)"
      >
        <div class="insight-label">{{ item.label }}</div>
        <div class="insight-title-wrap">
          <el-icon class="insight-icon" :style="{ color: item.iconColor }">
            <component :is="item.icon" />
          </el-icon>
          <span class="insight-title">{{ item.title }}</span>
        </div>
        <div class="insight-desc">{{ item.desc }}</div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref } from 'vue'
import { Opportunity, DataAnalysis, WarningFilled, Promotion } from '@element-plus/icons-vue'

const emit = defineEmits(['show-detail'])

const insights = ref([
  {
    label: '经济周期',
    title: '复苏初期',
    icon: 'DataAnalysis',
    iconColor: '#00e599',
    desc: 'PMI连续3个月站上荣枯线，制造业回暖但消费仍待提振',
    popupData: {
      type: 'cycle',
      title: '经济周期分析',
      icon: 'DataAnalysis',
      stage: '复苏初期',
      duration: '3个月',
      chartTitle: 'PMI走势（近6个月）',
      chartLabels: ['1月', '2月', '3月', '4月', '5月', '6月'],
      chartData: [49.2, 49.1, 50.8, 50.4, 49.5, 51.5],
      advice: '经济处于复苏初期，PMI连续3个月站上50荣枯线，表明制造业景气度回升。<a href="#">建议关注周期股和制造业相关板块</a>，但需注意消费复苏仍显薄弱，需等待需求端改善信号。'
    }
  },
  {
    label: '货币政策',
    title: '宽松预期',
    icon: 'Promotion',
    iconColor: '#409eff',
    desc: '央行保持稳健偏宽松，LPR仍有下调空间',
    popupData: {
      type: 'policy',
      title: '货币政策分析',
      icon: 'Promotion'
    }
  },
  {
    label: '外部环境',
    title: '汇率承压',
    icon: 'WarningFilled',
    iconColor: '#f56c6c',
    desc: '美元指数维持高位，人民币汇率短期面临贬值压力',
    popupData: {
      type: 'exchange',
      title: '外部环境分析',
      icon: 'WarningFilled'
    }
  }
])

const handleClick = (item) => {
  emit('show-detail', item.popupData)
}
</script>

<style scoped>
.macro-card {
  margin-bottom: 20px;
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
  cursor: pointer;
}

.card-header {
  display: flex;
  align-items: center;
  font-weight: bold;
}

.header-icon {
  margin-right: 8px;
  color: var(--dash-link);
  font-size: var(--macro-card-title, 22px);
}

.insights-container {
  display: flex;
  gap: 16px;
}

.insight-item {
  flex: 1;
  background-color: var(--dash-box-bg);
  border-radius: 8px;
  padding: 16px;
  transition: transform 0.2s, box-shadow 0.2s;
  cursor: pointer;
}

.insight-item:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(0,0,0,0.1);
  background-color: var(--dash-box-hover);
}

.insight-label {
  font-size: var(--macro-label, 16px);
  color: var(--dash-text-sub);
  margin-bottom: 8px;
}

.insight-title-wrap {
  display: flex;
  align-items: center;
  margin-bottom: 12px;
}

.insight-icon {
  font-size: var(--macro-card-title, 22px);
  margin-right: 8px;
}

.insight-title {
  font-size: calc(var(--macro-card-title, 22px) - 1px);
  font-weight: 700;
  color: var(--dash-text-label);
}

.insight-desc {
  font-size: var(--macro-body, 17px);
  color: var(--dash-text-sub);
  line-height: 1.5;
}
</style>
