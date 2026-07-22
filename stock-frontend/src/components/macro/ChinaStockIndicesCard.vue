<template>
  <el-card class="macro-card stock-indices-card" shadow="hover" v-loading="loading">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
              <rect x="1" y="1" width="16" height="16" rx="4" fill="#E6F0FA" />
              <path d="M4 12L8 8L10 10L14 5" stroke="#409eff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
              <path d="M4 14L8 10L10 12L14 7" stroke="#f56c6c" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </el-icon>
          <span class="header-title">中国股市指数（日频）</span>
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
  { key: 'idx_sh', name: '上证指数', color: '#409eff', yAxisIndex: 0 },
  { key: 'idx_sz', name: '深证成指', color: '#e6a23c', yAxisIndex: 1 },
  { key: 'idx_kc', name: '科创综指', color: '#f56c6c', yAxisIndex: 0 },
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
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
  height: 100%;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-weight: bold;
}

.header-left {
  display: flex;
  align-items: center;
}

.header-icon {
  margin-right: 8px;
  font-size: 20px;
}

.header-title {
  font-size: var(--macro-card-title, 26px);
  font-weight: 700;
}

.chart-only {
  padding: 4px 0 8px;
}

.chart-empty {
  height: 280px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--dash-text-muted);
  font-size: var(--macro-body, 16px);
}
</style>
