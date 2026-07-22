<template>
  <el-card class="macro-card fund-position-card" shadow="hover" v-loading="loading">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
              <circle cx="9" cy="9" r="8" fill="#Fdf1e6"/>
              <path d="M9 4C6.24 4 4 6.24 4 9C4 11.76 6.24 14 9 14C11.76 14 14 11.76 14 9C14 6.24 11.76 4 9 4ZM9 13C6.79 13 5 11.21 5 9C5 6.79 6.79 5 9 5C11.21 5 13 6.79 13 9C13 11.21 11.21 13 9 13Z" fill="#e6a23c"/>
              <path d="M9 7C7.9 7 7 7.9 7 9C7 10.1 7.9 11 9 11C10.1 11 11 10.1 11 9C11 7.9 10.1 7 9 7Z" fill="#e6a23c"/>
            </svg>
          </el-icon>
          <span class="header-title">公募基金整体仓位（周频）</span>
        </div>
      </div>
    </template>

    <div class="macro-chart-panel chart-only">
      <MacroMiniChart
        v-if="fundChart.series.length"
        :dates="fundChart.dates"
        :full-dates="fundChart.fullDates"
        :series="fundChart.series"
        :area="false"
        :show-legend="true"
        :show-x-axis="true"
        large
        height="300px"
        unit="%"
      />
      <div v-else class="chart-empty">暂无公募仓位数据，请点击刷新同步</div>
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

const SERIES_CFG = [
  { key: 'fund_pos_stock', name: '股票型仓位', color: '#409eff' },
  { key: 'fund_pos_mix', name: '灵活配置仓位', color: '#e6a23c' },
]

function toDateMap(chart) {
  const m = {}
  ;(chart?.fullDates || []).forEach((d, i) => {
    m[d] = chart?.values?.[i]
  })
  return m
}

const fundChart = computed(() => {
  const charts = props.charts || {}
  const dates = new Set()
  SERIES_CFG.forEach(({ key }) => {
    ;(charts[key]?.fullDates || []).forEach((d) => dates.add(d))
  })
  const fullDates = [...dates].sort()
  if (!fullDates.length) return { dates: [], fullDates: [], series: [] }

  const axisDates = fullDates.map((d) => (d.length >= 10 ? d.slice(2, 10) : d))
  const series = SERIES_CFG.flatMap(({ key, name, color }) => {
    const map = toDateMap(charts[key])
    const values = fullDates.map((d) => map[d] ?? null)
    if (!values.some((v) => v != null)) return []
    return [{ name, values, color }]
  })
  return { dates: axisDates, fullDates, series }
})
</script>

<style scoped>
.fund-position-card {
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
  height: 100%;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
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
