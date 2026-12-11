<template>
  <div class="anomaly-card" @click="$emit('click', card)">
    <div class="anomaly-card-header">
      <div class="header-left">
        <a href="javascript:void(0)" class="stock-name stock-link" @click.prevent.stop="openStockDiagnosis?.(card.code, card.name)" style="cursor: pointer;">{{ card.name }}</a>
        <a href="javascript:void(0)" class="stock-code stock-link" @click.prevent.stop="openStockDiagnosis?.(card.code, card.name)" style="cursor: pointer;">{{ card.code }}</a>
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
import { computed, inject } from 'vue'

const openStockDiagnosis = inject('openStockDiagnosis', null)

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
  min-width: 0;
  background: var(--card-bg-color);
  border: 2px solid var(--dash-grid-border);
  border-radius: 8px;
  padding: 14px 16px;
  cursor: pointer;
  transition: border-color 0.3s ease, box-shadow 0.3s ease;
}

.anomaly-card:hover {
  border-color: var(--dash-grid-border-accent);
  box-shadow: 0 2px 10px rgba(59, 113, 255, 0.1);
}

.anomaly-card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
  padding-bottom: 10px;
  border-bottom: 1px dashed var(--dash-link);
}

.header-left {
  display: flex;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
}

.stock-name {
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
  color: var(--text-color-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.stock-code {
  flex-shrink: 0;
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
}

.status-tag {
  flex-shrink: 0;
  font-size: var(--dash-content-sm);
  font-weight: 700;
  padding: 2px 10px;
}

.status-tag.status-warning {
  --el-tag-bg-color: rgba(59, 113, 255, 0.12);
  --el-tag-border-color: rgba(59, 113, 255, 0.4);
  --el-tag-text-color: var(--dash-link);
}

.status-tag.status-triggered {
  --el-tag-bg-color: rgba(245, 108, 108, 0.12);
  --el-tag-border-color: rgba(245, 108, 108, 0.4);
  --el-tag-text-color: #f56c6c;
}

.card-indicators {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 6px;
  margin-bottom: 10px;
}

.indicator-item {
  min-width: 0;
  text-align: center;
  padding: 4px 2px;
  border-right: 1px dashed var(--dash-link);
}

.indicator-item:last-child {
  border-right: none;
}

.indicator-label {
  display: block;
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
  margin-bottom: 4px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.indicator-value {
  font-size: calc(var(--dash-content) + 1px);
  font-weight: 700;
  color: var(--text-color-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.window-text {
  color: var(--text-color-primary);
  font-weight: 600;
}

.value-rise {
  color: #f56c6c;
}

.value-fall {
  color: #67c23a;
}

.card-footer {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
  padding-top: 10px;
  border-top: 1px dashed var(--dash-link);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
