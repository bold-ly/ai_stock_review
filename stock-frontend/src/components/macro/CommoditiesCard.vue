<template>
  <el-card class="macro-card commodities-card" shadow="hover" v-loading="loading">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
              <rect x="3" y="3" width="12" height="14" rx="2" fill="#f56c6c"/>
              <rect x="5" y="1" width="8" height="2" fill="#333"/>
            </svg>
          </el-icon>
          <span class="header-title">大宗商品（日频）</span>
        </div>
      </div>
    </template>

    <div class="commodities-layout">
      <div class="macro-chart-panel">
        <div class="panel-title">CRB 指数（日频）</div>
        <MacroMiniChart
          v-if="crbChart.values?.length"
          :dates="crbChart.dates"
          :full-dates="crbChart.fullDates"
          :values="crbChart.values"
          color="#e6a23c"
          legend-name="路透CRB"
          :show-legend="true"
          large
          height="260px"
          :area="false"
          :show-x-axis="true"
        />
        <div v-else class="chart-empty sm">暂无 CRB 数据</div>
      </div>

      <div class="macro-chart-panel">
        <div class="panel-title">原油 · 沪铜（日频）</div>
        <MacroMiniChart
          v-if="oilCopperChart.series.length"
          :dates="oilCopperChart.dates"
          :full-dates="oilCopperChart.fullDates"
          :series="oilCopperChart.series"
          dual-y-axis
          unit="美元"
          right-unit="元/吨"
          :area="false"
          :show-legend="true"
          :show-x-axis="true"
          large
          height="260px"
        />
        <div v-else class="chart-empty sm">暂无原油/沪铜数据</div>
      </div>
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

const emptyChart = { dates: [], fullDates: [], values: [] }

const crbChart = computed(() => props.charts?.crb || emptyChart)

function toDateMap(chart) {
  const m = {}
  ;(chart?.fullDates || []).forEach((d, i) => {
    m[d] = chart?.values?.[i]
  })
  return m
}

const oilCopperChart = computed(() => {
  const oil = props.charts?.oil
  const copper = props.charts?.copper
  const fullDates = [...new Set([
    ...(oil?.fullDates || []),
    ...(copper?.fullDates || []),
  ])].sort()
  if (!fullDates.length) return { dates: [], fullDates: [], series: [] }

  const oilMap = toDateMap(oil)
  const copperMap = toDateMap(copper)
  const oilValues = fullDates.map((d) => oilMap[d] ?? null)
  const copperValues = fullDates.map((d) => copperMap[d] ?? null)
  const axisDates = fullDates.map((d) => (d.length >= 10 ? d.slice(2, 10) : d))
  const series = []
  if (oilValues.some((v) => v != null)) {
    series.push({
      name: 'WTI',
      values: oilValues,
      color: '#f56c6c',
      yAxisIndex: 0,
      unit: '美元',
    })
  }
  if (copperValues.some((v) => v != null)) {
    series.push({
      name: '沪铜 CU0',
      values: copperValues,
      color: '#409eff',
      yAxisIndex: 1,
      unit: '元/吨',
    })
  }
  return { dates: axisDates, fullDates, series }
})
</script>

<style scoped>
.commodities-card {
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

.header-title {
  font-size: var(--macro-card-title, 26px);
  font-weight: 700;
}

.commodities-layout {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.panel-title {
  font-size: var(--macro-panel-title, 26px);
  font-weight: 700;
  margin-bottom: 12px;
  color: var(--text-color-primary);
}

.chart-empty.sm {
  height: 240px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--dash-text-muted);
  font-size: 14px;
}

@media (max-width: 1100px) {
  .commodities-layout {
    grid-template-columns: 1fr;
  }
}
</style>
