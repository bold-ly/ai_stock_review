<template>
  <el-card class="macro-card exchange-rate-card" shadow="hover" v-loading="loading">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
              <circle cx="9" cy="9" r="8" fill="#E6F0FA"/>
              <text x="9" y="13" font-size="12" font-weight="bold" fill="#409eff" text-anchor="middle">¥</text>
            </svg>
          </el-icon>
          <span class="header-title">人民币汇率</span>
        </div>
      </div>
    </template>

    <div class="chart-wrap">
      <MacroMiniChart
        v-if="hasChart"
        :dates="chartDates"
        :full-dates="chartFullDates"
        :series="chartSeries"
        :area="false"
        :show-legend="true"
        :show-x-axis="true"
        height="220px"
      />
      <div v-else class="chart-empty text-muted">暂无汇率走势数据，请点击刷新</div>
    </div>
  </el-card>
</template>

<script setup>
import { computed } from 'vue'
import MacroMiniChart from '@/components/macro/MacroMiniChart.vue'

const props = defineProps({
  data: { type: Array, default: () => [] },
  fxChart: { type: Object, default: null },
  charts: { type: Object, default: () => ({}) },
  loading: { type: Boolean, default: false }
})

const chartDates = computed(() => {
  if (props.fxChart?.dates?.length) return props.fxChart.dates
  const cnyDates = props.charts?.usd_cny?.dates
  const cnhDates = props.charts?.usd_cnh?.dates
  if (cnyDates?.length) return cnyDates
  if (cnhDates?.length) return cnhDates
  return []
})

const chartFullDates = computed(() => {
  if (props.fxChart?.fullDates?.length) return props.fxChart.fullDates
  return props.charts?.usd_cnh?.fullDates || props.charts?.usd_cny?.fullDates || []
})

const chartSeries = computed(() => {
  if (props.fxChart?.series?.length) return props.fxChart.series
  const list = []
  const cny = props.charts?.usd_cny
  const cnh = props.charts?.usd_cnh
  if (cny?.values?.length) list.push({ name: 'USD/CNY', values: cny.values, color: '#409eff' })
  if (cnh?.values?.length) list.push({ name: 'USD/CNH', values: cnh.values, color: '#e6a23c' })
  return list
})

const hasChart = computed(() =>
  chartDates.value.length > 0 &&
  chartSeries.value.some((s) => s.values?.some((v) => v != null))
)
</script>

<style scoped>
.exchange-rate-card {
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
  font-size: var(--macro-card-title, 22px);
  font-weight: 700;
  color: var(--dash-text-label);
}

.chart-wrap {
  padding: 4px 0 0;
}

.chart-empty {
  height: 220px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
}
</style>
