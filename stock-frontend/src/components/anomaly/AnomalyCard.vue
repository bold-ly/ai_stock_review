<template>
  <div class="anomaly-card" @click="handleOpenDiagnosis">
    <div class="anomaly-card-header">
      <div class="header-left">
        <a href="javascript:void(0)" class="stock-name stock-link" @click.prevent.stop="handleOpenDiagnosis" style="cursor: pointer;">{{ card.name }}</a>
        <a href="javascript:void(0)" class="stock-code stock-link" @click.prevent.stop="handleOpenDiagnosis" style="cursor: pointer;">{{ card.code }}</a>
      </div>
      <div class="header-actions">
        <el-button
          link
          type="primary"
          size="small"
          class="wb-jump-btn"
          @click.stop="goWorkbench"
        >
          工作台
        </el-button>
        <el-tag
          class="status-tag"
          :class="statusClass"
        >{{ statusText }}</el-tag>
      </div>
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

    <!-- 监管红线偏离进度 -->
    <div class="redline-progress-box">
      <div class="redline-meta">
        <span>10日红线 ({{ redlineTargetLabel }})</span>
        <span class="redline-dist" :class="progressToneClass">
          {{ redlineDistanceText }}
        </span>
      </div>
      <div class="redline-track">
        <div
          class="redline-fill"
          :class="progressToneClass"
          :style="{ width: `${redlineProgressPct}%` }"
        />
      </div>
    </div>

    <div class="card-footer" :title="card.reason || ''">
      <span>临界阈值: {{ card.threshold }}触发</span>
      <span v-if="benchmarkLabel" class="benchmark-chip">{{ benchmarkLabel }}</span>
    </div>
  </div>
</template>

<script setup>
import { computed, inject } from 'vue'
import { useRouter } from 'vue-router'
import { normalizeStockCode } from '@/utils/stockUtils'

const openStockDiagnosis = inject('openStockDiagnosis', null)
const router = useRouter()

const props = defineProps({
  card: {
    type: Object,
    required: true,
  },
})

const emit = defineEmits(['click'])

function handleOpenDiagnosis() {
  emit('click', props.card)
  const code = normalizeStockCode(props.card.code)
  if (code && typeof openStockDiagnosis === 'function') {
    openStockDiagnosis(code, props.card.name)
  }
}

function goWorkbench() {
  const code = normalizeStockCode(props.card.code)
  router.push({ path: '/anomaly-workbench', query: code ? { code } : {} })
}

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
  const dev = Math.abs(Number(props.card.rangeDeviation) || 0)
  const denom = isPositiveDev.value ? 100 : 50
  return Math.min(100, Number(((dev / denom) * 100).toFixed(1)))
})

const redlineDistanceText = computed(() => {
  const dist = typeof props.card.distanceToRedline === 'number'
    ? props.card.distanceToRedline
    : (isPositiveDev.value
        ? 100 - (Number(props.card.rangeDeviation) || 0)
        : (Number(props.card.rangeDeviation) || 0) - (-50))
  if (dist <= 0) return '已触及监管红线'
  return `距红线余 ${dist.toFixed(1)}%`
})

const progressToneClass = computed(() => {
  if (redlineProgressPct.value >= 80) return 'tone-danger'
  if (redlineProgressPct.value >= 50) return 'tone-warn'
  return 'tone-safe'
})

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

<style scoped lang="scss">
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

.header-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.benchmark-chip {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  color: var(--dash-text-sub);
  white-space: nowrap;
}

.wb-jump-btn {
  padding: 0 4px;
  font-size: 12px;
  font-weight: 600;
}

.redline-progress-box {
  margin-bottom: 10px;
}

.redline-meta {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 11.5px;
  color: var(--dash-text-sub);
  margin-bottom: 4px;
}

.redline-dist {
  font-weight: 700;
  &.tone-danger { color: #f56c6c; }
  &.tone-warn { color: #e6a23c; }
  &.tone-safe { color: var(--dash-link); }
}

.redline-track {
  height: 6px;
  border-radius: 999px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border-accent);
  overflow: hidden;
}

.redline-fill {
  height: 100%;
  border-radius: 999px;
  transition: width 0.3s ease;
  &.tone-danger { background: linear-gradient(90deg, #f56c6c, #ef4444); }
  &.tone-warn { background: linear-gradient(90deg, #e6a23c, #f59e0b); }
  &.tone-safe { background: linear-gradient(90deg, #3b82f6, var(--dash-link)); }
}

.card-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
  padding-top: 10px;
  border-top: 1px dashed var(--dash-link);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.notice-date {
  font-size: 11px;
  color: var(--dash-text-sub);
  flex-shrink: 0;
}
</style>
