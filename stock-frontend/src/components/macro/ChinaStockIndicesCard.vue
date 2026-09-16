<template>
  <el-card class="macro-card stock-indices-card" shadow="hover" v-loading="loading">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <div class="header-icon-badge">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
              <path d="M2 13L6 8.5L9.5 11.5L15 4" stroke="#00f0ff" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
              <path d="M2 15L6 11L9.5 13.5L15 7" stroke="#ff0055" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" opacity="0.6"/>
            </svg>
          </div>
          <span class="header-title">中国股市指数（日频）</span>
        </div>
        <div class="header-tag-badge">
          <span class="tag-dot"></span>
          <span class="tag-text">上证 · 深证 · 科创多轴对照</span>
        </div>
      </div>
    </template>

    <div class="macro-chart-panel chart-only">
      <MacroMiniChart
        v-if="indexChart.series.length"
        :dates="indexChart.dates"
        :full-dates="indexChart.fullDates"
        :series="indexChart.series"
        dual-y-axis
        :y-split-number="5"
        :area="false"
        :show-legend="true"
        :show-x-axis="true"
        large
        height="300px"
      />
      <div v-else class="chart-empty">暂无股指走势，请点击刷新同步</div>
    </div>
  </el-card>
</template>

<script setup>
import { computed } from 'vue'
import MacroMiniChart from '@/components/macro/MacroMiniChart.vue'

const props = defineProps({
  charts: { type: Object, default: () => ({}) },
  loading: { type: Boolean, default: false },
})

// 深成指量级更大：右轴；上证/科创左轴，避免共轴压扁
const SERIES_CFG = [
  { key: 'idx_sh', name: '上证指数', color: '#00f0ff', yAxisIndex: 0 },
  { key: 'idx_sz', name: '深证成指', color: '#ffd000', yAxisIndex: 1 },
  { key: 'idx_kc', name: '科创综指', color: '#ff3366', yAxisIndex: 0 },
]

function toDateMap(chart) {
  const m = {}
  ;(chart?.fullDates || []).forEach((d, i) => {
    m[d] = chart?.values?.[i]
  })
  return m
}

const indexChart = computed(() => {
  const charts = props.charts || {}
  const dates = new Set()
  SERIES_CFG.forEach(({ key }) => {
    ;(charts[key]?.fullDates || []).forEach((d) => dates.add(d))
  })
  const fullDates = [...dates].sort()
  if (!fullDates.length) return { dates: [], fullDates: [], series: [] }

  const axisDates = fullDates.map((d) => (d.length >= 10 ? d.slice(2, 10) : d))
  const series = SERIES_CFG.flatMap(({ key, name, color, yAxisIndex }) => {
    const map = toDateMap(charts[key])
    const values = fullDates.map((d) => {
      const v = map[d]
      if (v == null || v === '') return null
      const num = Number(v)
      return Number.isFinite(num) && num > 0 ? num : null
    })
    if (!values.some((v) => v != null)) return []
    return [{ name, values, color, yAxisIndex }]
  })
  return { dates: axisDates, fullDates, series }
})
</script>

<style scoped>
.stock-indices-card {
  border-radius: 12px;
  background: linear-gradient(180deg, rgba(16, 24, 48, 0.8) 0%, rgba(10, 15, 30, 0.95) 100%);
  border: 1px solid rgba(0, 240, 255, 0.16);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.25), inset 0 0 16px rgba(0, 240, 255, 0.03);
  backdrop-filter: blur(12px);
  transition: all 0.3s ease;
  height: 100%;
}

.stock-indices-card:hover {
  border-color: rgba(0, 240, 255, 0.4);
  box-shadow: 0 8px 30px rgba(0, 240, 255, 0.12), inset 0 0 20px rgba(0, 240, 255, 0.06);
  transform: translateY(-2px);
}

:deep(.el-card__header) {
  padding: 14px 20px;
  border-bottom: 1px solid rgba(0, 240, 255, 0.12);
}

:deep(.el-card__body) {
  padding: 16px 20px 12px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 10px;
}

.header-icon-badge {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  background: linear-gradient(135deg, rgba(0, 240, 255, 0.15) 0%, rgba(112, 0, 255, 0.2) 100%);
  border: 1px solid rgba(0, 240, 255, 0.35);
  box-shadow: 0 0 10px rgba(0, 240, 255, 0.2);
  display: flex;
  align-items: center;
  justify-content: center;
}

.header-title {
  font-size: 16px;
  font-weight: 700;
  color: #f1f5f9;
  letter-spacing: 0.02em;
}

.header-tag-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 10px;
  border-radius: 20px;
  background: rgba(0, 240, 255, 0.06);
  border: 1px solid rgba(0, 240, 255, 0.2);
}

.tag-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #00f0ff;
  box-shadow: 0 0 6px #00f0ff;
}

.tag-text {
  font-size: 12px;
  color: rgba(226, 232, 240, 0.7);
}

.chart-only {
  padding: 0;
  background: transparent;
  border: none;
}

.chart-empty {
  height: 280px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #64748b;
  font-size: 14px;
  background: rgba(15, 23, 42, 0.4);
  border-radius: 8px;
  border: 1px dashed rgba(0, 240, 255, 0.15);
}

/* 简约主题兼容 */
html[data-theme="minimal"] .stock-indices-card {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04);
}

html[data-theme="minimal"] .stock-indices-card:hover {
  border-color: #cbd5e1;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
  transform: translateY(-2px);
}

html[data-theme="minimal"] :deep(.el-card__header) {
  border-bottom: 1px solid #e2e8f0;
}

html[data-theme="minimal"] .header-icon-badge {
  background: rgba(37, 99, 235, 0.1);
  border-color: rgba(37, 99, 235, 0.3);
  box-shadow: none;
}

html[data-theme="minimal"] .header-title {
  color: #0f172a;
}

html[data-theme="minimal"] .header-tag-badge {
  background: rgba(37, 99, 235, 0.06);
  border-color: rgba(37, 99, 235, 0.2);
}

html[data-theme="minimal"] .tag-dot {
  background: #2563eb;
  box-shadow: none;
}

html[data-theme="minimal"] .tag-text {
  color: #64748b;
}

html[data-theme="minimal"] .chart-empty {
  background: #f8fafc;
  color: #94a3b8;
  border-color: #e2e8f0;
}
</style>

