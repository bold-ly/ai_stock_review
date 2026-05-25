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
        size="small"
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
  return props.card.status === '已触发' ? '已触发' : '雷炸'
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
  background: #fff;
  border-radius: 8px;
  padding: 16px;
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
  margin-bottom: 14px;
}

.header-left {
  display: flex;
  align-items: baseline;
  gap: 8px;
}

.stock-name {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.stock-code {
  font-size: 12px;
  color: #909399;
}

.status-tag.status-warning {
  --el-tag-bg-color: #ecf5ff;
  --el-tag-border-color: #d9ecff;
  --el-tag-text-color: #409eff;
}

.status-tag.status-triggered {
  --el-tag-bg-color: #fef0f0;
  --el-tag-border-color: #fde2e2;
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
  font-size: 11px;
  color: #909399;
  margin-bottom: 4px;
}

.indicator-value {
  font-size: 14px;
  font-weight: 600;
}

.window-text {
  color: #606266;
  font-weight: 400;
}

.value-rise {
  color: #f56c6c;
}

.value-fall {
  color: #67c23a;
}

.card-footer {
  font-size: 11px;
  color: #c0c4cc;
  padding-top: 10px;
  border-top: 1px solid #ebeef5;
}
</style>
