<template>
  <div class="summary-grid">
    <div
      v-for="(stat, index) in localStats"
      :key="index"
      class="summary-cell"
    >
      <div class="card-decor" :class="stat.decor"></div>
      <div class="summary-content">
        <div class="summary-label">{{ stat.title }}</div>
        <div class="summary-value" :class="stat.valueClass || ''">{{ stat.value }}</div>
        <div class="summary-desc">{{ stat.desc }}</div>
      </div>
      <div class="summary-icon">
        <el-icon :size="36"><component :is="stat.icon" /></el-icon>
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

const decorClasses = ['bg-blue', 'bg-teal', 'bg-coral', 'bg-pink']
const icons = [Histogram, Grid, Money, WalletFilled]

const localStats = computed(() => {
  if (props.stats && props.stats.length === 4) {
    return props.stats.map((s, i) => ({
      ...s,
      decor: decorClasses[i],
      icon: icons[i],
      valueClass: s.value.includes('+')
        ? 'text-red'
        : (s.value.includes('-') ? 'text-green' : '')
    }))
  }
  return [
    { title: '统计天数', value: '15 天', desc: '2026-05-04 ~ 2026-05-18', decor: 'bg-blue', icon: Histogram, valueClass: '' },
    { title: '涉及板块', value: '5 个', desc: '统计周期内活跃板块', decor: 'bg-teal', icon: Grid, valueClass: '' },
    { title: '参与游资', value: '35 家', desc: '近15日活跃游资', decor: 'bg-coral', icon: Money, valueClass: '' },
    { title: '总净额', value: '+245 亿', desc: '游资净买卖合计(亿)', decor: 'bg-pink', icon: WalletFilled, valueClass: 'text-red' },
  ]
})
</script>

<style scoped lang="scss">
.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.summary-cell {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 120px;
  padding: 18px 22px;
  overflow: hidden;
}

.summary-cell:not(:last-child)::after {
  content: '';
  position: absolute;
  top: 12px;
  right: 0;
  bottom: 12px;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
  z-index: 2;
}

.card-decor {
  position: absolute;
  top: 0;
  right: 0;
  width: 120px;
  height: 32px;
  clip-path: polygon(0 0, 100% 0, 100% 100%, 24px 100%);

  &.bg-blue { background: linear-gradient(90deg, #9ec3fb 0%, #6396e6 100%); }
  &.bg-teal { background: linear-gradient(90deg, #7ee8d6 0%, #3db9a5 100%); }
  &.bg-coral { background: linear-gradient(90deg, #ffc286 0%, #fb837e 100%); }
  &.bg-pink { background: linear-gradient(90deg, #ff86a2 0%, #ef6cc0 100%); }
}

.summary-content {
  display: flex;
  flex-direction: column;
  justify-content: center;
  position: relative;
  z-index: 1;
  min-width: 0;
}

.summary-label {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  margin-bottom: 8px;
}

.summary-value {
  color: var(--dash-number);
  font-size: var(--dash-number-stat);
  font-weight: 800;
  line-height: 1.1;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  margin-bottom: 6px;
  word-break: break-all;
}

.summary-desc {
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
}

.summary-icon {
  flex-shrink: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  width: 52px;
  height: 52px;
  border-radius: 10px;
  background: var(--dash-box-bg);
  color: var(--dash-link);
  position: relative;
  z-index: 1;
}

.summary-cell:nth-child(1) .summary-icon { color: #6396e6; background: rgba(100, 150, 230, 0.12); }
.summary-cell:nth-child(2) .summary-icon { color: #3db9a5; background: rgba(61, 185, 165, 0.12); }
.summary-cell:nth-child(3) .summary-icon { color: #fb837e; background: rgba(251, 131, 126, 0.12); }
.summary-cell:nth-child(4) .summary-icon { color: #ef6cc0; background: rgba(239, 108, 192, 0.12); }

.text-red { color: #f56c6c; }
.text-green { color: #67c23a; }

@media (max-width: 1200px) {
  .summary-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .summary-cell:nth-child(2n)::after {
    display: none;
  }
}

@media (max-width: 768px) {
  .summary-grid {
    grid-template-columns: 1fr;
  }

  .summary-cell::after {
    display: none;
  }

  .summary-cell:not(:last-child) {
    border-bottom: 1px solid var(--dash-grid-border);
  }
}
</style>
