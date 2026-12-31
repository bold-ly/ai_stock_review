<template>
  <button type="button" class="anomaly-card" @click="emit('click', card)">
    <span class="card-top">
      <span class="card-identity">
        <strong class="stock-name" :title="card.name">{{ card.name }}</strong>
        <span class="stock-code num">{{ card.code }}</span>
      </span>
      <span class="status-tag" :class="{
        'status-triggered': card.predictionState === '已触发',
        'status-warning': card.predictionState === '次日预警',
      }">{{ card.predictionState }}</span>
    </span>

    <span class="rule-label">{{ card.rule }}</span>
    <span class="primary-metric">
      <span class="indicator-label">区间偏离<span v-if="card.window"> · {{ card.window }}</span></span>
      <strong class="primary-value num" :class="changeColor(card.rangeDeviation)">{{ formatPercent(card.rangeDeviation) }}</strong>
    </span>

    <span class="sub-metrics">
      <span>
        <span class="indicator-label">当日涨跌</span>
        <strong class="num" :class="changeColor(card.todayChange)">{{ formatPercent(card.todayChange) }}</strong>
      </span>
      <span>
        <span class="indicator-label">触发所需涨跌幅</span>
        <strong class="num" :class="changeColor(card.triggerChange)">{{ formatPercent(card.triggerChange) }}</strong>
      </span>
    </span>
  </button>
</template>

<script setup>
defineProps({ card: { type: Object, required: true } })
const emit = defineEmits(['click'])

function changeColor(val) {
  if (val > 0) return 'value-rise'
  if (val < 0) return 'value-fall'
  return ''
}

function formatPercent(val) {
  if (!Number.isFinite(val)) return '--'
  return `${val > 0 ? '+' : ''}${val.toFixed(2)}%`
}
</script>

<style scoped lang="scss">
.anomaly-card {
  min-width: 0;
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 14px;
  background: var(--card-bg-color);
  color: var(--text-color-primary);
  border: 1px solid var(--dash-panel-border-color);
  border-radius: 8px;
  text-align: start;
  font: inherit;
  cursor: pointer;

  &:hover, &:focus-visible {
    outline: 2px solid var(--dash-link);
    outline-offset: -2px;
  }
}

.card-top, .primary-metric {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}

.card-identity {
  display: flex;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
}

.stock-name {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.stock-code, .indicator-label {
  font-size: 12px;
  color: var(--dash-text-sub);
}

.status-tag {
  flex-shrink: 0;
  padding: 0 8px;
  border-radius: 2px;
  font-size: 12px;
  line-height: 1.5;
  color: var(--anomaly-tag-neutral-text);
  background: var(--anomaly-tag-neutral-bg);

  &.status-triggered {
    color: var(--anomaly-tag-triggered-text);
    background: var(--anomaly-tag-triggered-bg);
  }

  &.status-warning {
    color: var(--anomaly-tag-warning-text);
    background: var(--anomaly-tag-warning-bg);
  }
}

.rule-label { font-size: 14px; }
.primary-value { font-size: 20px; }

.sub-metrics {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  padding: 12px;
  background: var(--anomaly-sub-bg);
  border: 1px solid var(--dash-panel-border-color);
  border-radius: 4px;

  .indicator-label { display: block; }
  strong { font-size: 14px; }
}

.value-rise { color: var(--color-rise); }
.value-fall { color: var(--color-fall); }
</style>
