<template>
  <div class="stats-row">
    <div
      v-for="(stat, index) in localStats"
      :key="index"
      :class="['stat-card', `stat-card-${index}`]"
    >
      <div class="stat-content">
        <div class="stat-title">{{ stat.title }}</div>
        <div class="stat-value" :class="stat.valueClass || ''">{{ stat.value }}</div>
        <div class="stat-desc">{{ stat.desc }}</div>
      </div>
      <div class="stat-icon-wrapper">
        <el-icon size="40"><component :is="stat.icon" /></el-icon>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { Histogram, Grid, Money, WalletFilled } from '@element-plus/icons-vue'

const props = defineProps({
  stats: {
    type: Array,
    default: () => []
  }
})

// Provide default fallback to avoid empty state, map icons correctly
const localStats = computed(() => {
  if (props.stats && props.stats.length === 4) {
    const icons = ['Histogram', 'Grid', 'Money', 'WalletFilled']
    return props.stats.map((s, i) => ({
      ...s,
      icon: icons[i],
      valueClass: s.value.includes('+') ? 'text-red' : (s.value.includes('-') ? 'text-green' : '')
    }))
  }
  return [
    { title: '统计天数', value: '15 天', desc: '2026-05-04 ~ 2026-05-18', icon: 'Histogram', valueClass: '' },
    { title: '涉及模块', value: '5 个', desc: '机器人/国产芯片等', icon: 'Grid', valueClass: '' },
    { title: '参与游资', value: '35 家', desc: '近15日活跃', icon: 'Money', valueClass: '' },
    { title: '总净额', value: '+245 亿', desc: '游资净买入', icon: 'WalletFilled', valueClass: 'text-red' },
  ]
})
</script>

<style scoped>
.stats-row {
  margin-bottom: 20px;
  display: flex;
  gap: 20px;
}

.stat-card {
  flex: 1;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 24px 20px;
  background: var(--card-bg-color);
  border: 1px solid var(--border-color-lighter);
  border-radius: 12px;
  position: relative;
  overflow: hidden;
  box-shadow: 0 2px 12px 0 rgba(0,0,0,0.05);
  min-width: 0;
}

.stat-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 4px;
}

.stat-card-0::before { background-color: #409EFF; }
.stat-card-0 .stat-icon-wrapper { color: #409EFF; }

.stat-card-1::before { background-color: #00bcd4; }
.stat-card-1 .stat-icon-wrapper { color: #00bcd4; }

.stat-card-2::before { background-color: #ff9800; }
.stat-card-2 .stat-icon-wrapper { color: #ff9800; }

.stat-card-3::before { background-color: #f56c6c; }
.stat-card-3 .stat-icon-wrapper { color: #f56c6c; }

.stat-content {
  display: flex;
  flex-direction: column;
  justify-content: flex-start;
  z-index: 1;
}

.stat-title {
  font-size: 16px;
  color: var(--text-color-secondary);
  margin-bottom: 8px;
}

.stat-value {
  font-size: 28px;
  font-weight: bold;
  color: var(--dash-number);
  margin-bottom: 8px;
}

.stat-desc {
  font-size: 14px;
  color: var(--text-color-secondary);
}

.stat-icon-wrapper {
  z-index: 1;
  opacity: 0.8;
  background-color: var(--dash-box-bg);
  border-radius: 8px;
  padding: 10px;
}

.stat-card-0 .stat-icon-wrapper { background-color: rgba(64, 158, 255, 0.12); }
.stat-card-1 .stat-icon-wrapper { background-color: rgba(0, 188, 212, 0.12); }
.stat-card-2 .stat-icon-wrapper { background-color: rgba(255, 152, 0, 0.12); }
.stat-card-3 .stat-icon-wrapper { background-color: rgba(245, 108, 108, 0.12); }

.text-red { color: #f56c6c; }
.text-green { color: #67c23a; }
</style>
