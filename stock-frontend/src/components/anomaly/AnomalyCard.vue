<template>
  <div class="anomaly-card" @click="$emit('click', card)">
    <div class="card-header">
      <div class="header-left">
        <span class="stock-name">{{ card.name }}</span>
        <span class="stock-code">{{ card.code }}</span>
      </div>
      <el-tag
        class="status-tag"
        :class="statusClass"
      >{{ statusText }}</el-tag>
    </div>

    <div class="card-indicators">
      <div class="indicator-item">
        <span class="indicator-label">今日涨跌</span>
        <span class="indicator-value" :class="changeColor(card.todayChange)">{{ formatPercent(card.todayChange) }}</span>
      </div>
      <div class="indicator-item">
        <span class="indicator-label">区间偏离</span>
        <span class="indicator-value" :class="changeColor(card.rangeDeviation)">{{ formatPercent(card.rangeDeviation) }}</span>
      </div>
      <div class="indicator-item">
        <span class="indicator-label">异常窗口</span>
        <span class="indicator-value window-text">{{ card.window }}</span>
      </div>
      <div class="indicator-item">
        <span class="indicator-label">异动涨幅</span>
        <span class="indicator-value" :class="changeColor(card.abnormalGain)">{{ formatPercent(card.abnormalGain) }}</span>
      </div>
    </div>

    <div class="card-footer">
      临界阈值: {{ card.threshold }}触发
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  card: {
    type: Object,
    required: true,
  },
})

defineEmits(['click'])

const statusText = computed(() => {
  return props.card.status === '已触发' ? '已触发' : '临界'
})

const statusClass = computed(() => {
  return props.card.status === '已触发' ? 'status-triggered' : 'status-warning'
})

function changeColor(val) {
  if (val > 0) return 'value-rise'
  if (val < 0) return 'value-fall'
  return ''
}

function formatPercent(val) {
  if (val == null) return '--'
  const fixed = val.toFixed(2)
  return val > 0 ? `+${fixed}%` : `${fixed}%`
}
</script>

<style scoped>
.anomaly-card {
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  padding: 18px;
  cursor: pointer;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.04);
  transition: all 0.3s ease;
}

.anomaly-card:hover {
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.08);
  transform: translateY(-2px);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.header-left {
  display: flex;
  align-items: baseline;
  gap: 10px;
}

.stock-name {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-color-primary);
}

.stock-code {
  font-size: 13px;
  color: var(--text-color-secondary);
}

.status-tag.status-warning {
  --el-tag-bg-color: rgba(64, 158, 255, 0.12);
  --el-tag-border-color: rgba(64, 158, 255, 0.3);
  --el-tag-text-color: #409eff;
}

.status-tag.status-triggered {
  --el-tag-bg-color: rgba(245, 108, 108, 0.12);
  --el-tag-border-color: rgba(245, 108, 108, 0.3);
  --el-tag-text-color: #f56c6c;
}

.card-indicators {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
  margin-bottom: 12px;
}

.indicator-item {
  text-align: center;
}

.indicator-label {
  display: block;
  font-size: 12px;
  color: var(--text-color-secondary);
  margin-bottom: 6px;
}

.indicator-value {
  font-size: 15px;
  font-weight: 600;
}

.window-text {
  color: var(--text-color-regular);
  font-weight: 400;
}

.value-rise {
  color: #f56c6c;
}

.value-fall {
  color: #67c23a;
}

.card-footer {
  font-size: 12px;
  color: var(--text-color-secondary);
  padding-top: 12px;
  border-top: 1px solid var(--border-color-lighter);
}
</style>
