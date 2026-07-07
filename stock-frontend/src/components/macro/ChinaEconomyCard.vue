<template>
  <el-card class="macro-card stat-card" shadow="hover" v-loading="loading">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
              <rect x="2" y="10" width="14" height="6" fill="#f5c747" />
              <rect x="12" y="5" width="2" height="5" fill="#f5c747" />
              <path d="M4 10L6 6L8 10" fill="#409eff" />
              <path d="M8 10L10 6L12 10" fill="#e6a23c" />
            </svg>
          </el-icon>
          <span class="header-title">进出口同比 · 环比</span>
        </div>
      </div>
    </template>

    <div class="macro-chart-panel chart-only">
      <div class="panel-title">出口/进口 同比（实线）· 环比（虚线）</div>
      <MacroMiniChart
        v-if="chartSeries.length"
        :dates="chartDates"
        :full-dates="chartFullDates"
        :series="chartSeries"
        :reference-lines="referenceLines"
        :area="false"
        :show-legend="true"
        :show-x-axis="true"
        large
        height="300px"
        unit="%"
      />
      <div v-else-if="loading || syncInProgress" class="chart-empty">进出口数据同步中，请稍候…</div>
      <div v-else class="chart-empty">暂无进出口数据，请点击刷新</div>
    </div>
  </el-card>
</template>

<script setup>
import { computed } from 'vue'
import MacroMiniChart from '@/components/macro/MacroMiniChart.vue'

const props = defineProps({
  charts: { type: Object, default: () => ({}) },
  loading: { type: Boolean, default: false },
  syncInProgress: { type: Boolean, default: false }
})

const referenceLines = [{ value: 0, label: '零增长线', color: '#909399' }]

const SERIES_CONFIG = [
  { key: 'export_yoy', name: '出口同比', color: '#409eff', dashed: false },
  { key: 'import_yoy', name: '进口同比', color: '#e6a23c', dashed: false },
  { key: 'export_mom', name: '出口环比', color: '#67c23a', dashed: true },
  { key: 'import_mom', name: '进口环比', color: '#f56c6c', dashed: true },
]

const chartFullDates = computed(() => {
  const dates = new Set()
  SERIES_CONFIG.forEach(({ key }) => {
    ;(props.charts?.[key]?.fullDates || []).forEach((d) => dates.add(d))
  })
  return [...dates].sort()
})

const chartDates = computed(() =>
  chartFullDates.value.map((d) => (d.length >= 7 ? `${parseInt(d.slice(5, 7), 10)}月` : d))
)

const chartSeries = computed(() => {
  const fullDates = chartFullDates.value
  if (!fullDates.length) return []

  const toMap = (chart) => {
    const m = {}
    ;(chart?.fullDates || []).forEach((d, i) => {
      m[d] = chart?.values?.[i]
    })
    return m
  }

  return SERIES_CONFIG.flatMap(({ key, name, color, dashed }) => {
    const values = fullDates.map((d) => toMap(props.charts?.[key])[d] ?? null)
    if (!values.some((v) => v != null)) return []
    return [{ name, values, color, dashed }]
  })
})
</script>

<style scoped>
.stat-card {
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
  height: 100%;
}

.card-header {
  display: flex;
  align-items: center;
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

.chart-only {
  cursor: default;
}

.chart-empty {
  height: 300px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--dash-text-muted);
  font-size: var(--macro-body, 21px);
}
</style>
