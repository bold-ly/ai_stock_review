<template>
  <article
    class="anomaly-card"
    tabindex="0"
    @click="emit('click', card)"
    @keydown.enter="emit('click', card)"
  >
    <div class="card-top">
      <div class="card-identity">
        <span class="stock-name" :title="card.name">{{ card.name }}</span>
        <span class="stock-code num">{{ card.code }}</span>
      </div>
      <span class="status-tag" :class="statusClass">{{ statusText }}</span>
    </div>

    <div class="primary-metric">
      <span class="primary-label">区间偏离（{{ card.window || '--' }}）</span>
      <strong class="primary-value num" :class="changeColor(card.rangeDeviation)">
        {{ formatPercent(card.rangeDeviation) }}
      </strong>
    </div>

    <div class="sub-metrics">
      <div class="sub-metric">
        <span class="indicator-label">今日涨跌</span>
        <span class="indicator-value num" :class="changeColor(card.todayChange)">{{ formatPercent(card.todayChange) }}</span>
      </div>
      <div class="sub-metric">
        <span class="indicator-label">异常窗口</span>
        <span class="indicator-value">{{ card.window || '--' }}</span>
      </div>
      <div class="sub-metric">
        <span class="indicator-label">异动涨幅</span>
        <span class="indicator-value num" :class="changeColor(card.abnormalGain)">{{ formatPercent(card.abnormalGain) }}</span>
      </div>
    </div>

    <div class="redline-progress-box">
      <div class="redline-meta">
        <span class="redline-target" title="按10日滚动相对基准指数偏离判定">
          10日滚动红线 ({{ redlineTargetLabel }})
        </span>
        <span class="redline-dist num" :class="progressToneClass">{{ redlineDistanceText }}</span>
      </div>
      <div class="redline-track">
        <div
          class="redline-fill"
          :class="progressToneClass"
          :style="{ width: `${redlineProgressPct}%` }"
        />
        <span class="redline-tick" title="80% 预警线" />
      </div>
    </div>

    <div class="card-footer">
      <div class="footer-row">
        <span class="footer-text">异动类型：{{ card.threshold || '--' }}</span>
        <span v-if="benchmarkLabel" class="benchmark-chip">{{ benchmarkLabel }}</span>
      </div>
      <div class="footer-row">
        <span class="footer-text num">公告日 {{ card.noticeDate || '--' }}</span>
        <span class="footer-text num" title="10日滚动相对基准指数偏离，用于红线判定">
          10日偏离 {{ formatPercent(deviation10d) }}
        </span>
      </div>
      <div class="reason-line" :title="card.reason || ''">
        {{ card.reason || '暂无监管公告说明' }}
      </div>
    </div>
  </article>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  card: {
    type: Object,
    required: true,
  },
})

const emit = defineEmits(['click'])

const deviation10d = computed(() => {
  const val = props.card.deviation10d
  return typeof val === 'number' ? val : null
})

const benchmarkLabel = computed(() => {
  if (props.card.benchmarkName) return props.card.benchmarkName
  const code = String(props.card.code || '')
  if (code.startsWith('68')) return '科创50'
  if (code.startsWith('30')) return '创业板综'
  if (code.startsWith('60')) return '上证A指'
  if (code.startsWith('00')) return '深证A指'
  return ''
})

const isPositiveDev = computed(() => (props.card.rangeDeviation ?? 0) >= 0)
const redlineTargetLabel = computed(() => (isPositiveDev.value ? '+100%' : '-50%'))

const redlineProgressPct = computed(() => {
  if (typeof props.card.redlineProgress === 'number') {
    return Math.min(100, Math.max(0, props.card.redlineProgress))
  }
  const dev = Math.abs(deviation10d.value ?? (Number(props.card.rangeDeviation) || 0))
  const denom = isPositiveDev.value ? 100 : 50
  return Math.min(100, Number(((dev / denom) * 100).toFixed(1)))
})

const redlineDistanceText = computed(() => {
  const dist = typeof props.card.distanceToRedline === 'number'
    ? props.card.distanceToRedline
    : (isPositiveDev.value
        ? 100 - (deviation10d.value ?? (Number(props.card.rangeDeviation) || 0))
        : (deviation10d.value ?? (Number(props.card.rangeDeviation) || 0)) - (-50))
  return dist <= 0 ? '已触及监管红线' : `距红线余 ${dist.toFixed(1)}%`
})

const progressToneClass = computed(() => {
  if (redlineProgressPct.value >= 80) return 'tone-danger'
  if (redlineProgressPct.value >= 50) return 'tone-warn'
  return 'tone-safe'
})

const statusText = computed(() => (props.card.status === '已触发' ? '已触发' : '临界'))
const statusClass = computed(() => (props.card.status === '已触发' ? 'status-triggered' : 'status-warning'))

function changeColor(val) {
  if (typeof val !== 'number' || Number.isNaN(val)) return ''
  if (val > 0) return 'value-rise'
  if (val < 0) return 'value-fall'
  return ''
}

function formatPercent(val) {
  if (typeof val !== 'number' || Number.isNaN(val)) return '--'
  const fixed = val.toFixed(2)
  return val > 0 ? `+${fixed}%` : `${fixed}%`
}
</script>

<style scoped lang="scss">
.anomaly-card {
  min-width: 0;
  background: var(--card-bg-color);
  border: 1px solid var(--dash-panel-border-color);
  border-radius: 8px;
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 16px;
  cursor: pointer;
  transition: border-color 150ms ease, box-shadow 150ms ease;

  &:hover,
  &:focus-visible {
    border-color: var(--dash-link);
    box-shadow: var(--dash-panel-shadow);
    outline: none;
  }
}

.card-top {
  display: flex;
  align-items: center;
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
  font-size: 16px;
  font-weight: 600;
  color: var(--text-color-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.stock-code {
  flex-shrink: 0;
  font-size: 12px;
  color: var(--dash-text-sub);
}

.status-tag {
  flex-shrink: 0;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.4;
  padding: 0 8px;
  border-radius: 2px;
  border: 1px solid transparent;

  &.status-triggered {
    color: var(--anomaly-tag-triggered-text);
    background: var(--anomaly-tag-triggered-bg);
    border-color: var(--anomaly-tag-triggered-text);
  }

  &.status-warning {
    color: var(--anomaly-tag-warning-text);
    background: var(--anomaly-tag-warning-bg);
    border-color: var(--anomaly-tag-warning-text);
  }
}

.primary-metric {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}

.primary-label {
  font-size: 12px;
  color: var(--dash-text-sub);
}

.primary-value {
  font-size: 20px;
  font-weight: 600;
  line-height: 1.4;
  color: var(--dash-number);
}

.sub-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  padding: 12px;
  background: var(--anomaly-sub-bg);
  border: 1px solid var(--dash-panel-border-color);
  border-radius: 4px;
}

.sub-metric {
  min-width: 0;
}

.indicator-label {
  display: block;
  font-size: 12px;
  color: var(--dash-text-sub);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.indicator-value {
  display: block;
  font-size: 14px;
  font-weight: 600;
  color: var(--dash-number);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.value-rise {
  color: var(--color-rise);
}

.value-fall {
  color: var(--color-fall);
}

.redline-progress-box {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.redline-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--dash-text-sub);
}

.redline-target {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.redline-dist {
  flex-shrink: 0;
  font-weight: 600;

  &.tone-danger { color: var(--anomaly-tag-triggered-text); }
  &.tone-warn { color: var(--anomaly-warn); }
  &.tone-safe { color: var(--dash-link); }
}

.redline-track {
  position: relative;
  height: 6px;
  background: var(--anomaly-track);
  border-radius: 2px;
}

.redline-fill {
  height: 6px;
  border-radius: 2px;
  transition: width 200ms ease;

  &.tone-danger { background: var(--color-rise); }
  &.tone-warn { background: var(--anomaly-warn); }
  &.tone-safe { background: var(--dash-link); }
}

.redline-tick {
  position: absolute;
  left: 80%;
  top: -2px;
  bottom: -2px;
  width: 2px;
  background: var(--anomaly-tick);
}

.card-footer {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding-top: 12px;
  border-top: 1px solid var(--dash-panel-border-color);
}

.footer-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.footer-text {
  font-size: 12px;
  color: var(--dash-text-sub);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.benchmark-chip {
  flex-shrink: 0;
  font-size: 12px;
  padding: 0 8px;
  border-radius: 2px;
  background: var(--anomaly-tag-neutral-bg);
  color: var(--anomaly-tag-neutral-text);
  white-space: nowrap;
}

.reason-line {
  font-size: 12px;
  color: var(--dash-text-sub);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
</style>
