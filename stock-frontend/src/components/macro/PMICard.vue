<template>
  <el-card class="macro-card stat-card" shadow="hover" v-loading="loading">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
              <rect x="2" y="2" width="14" height="16" rx="2" fill="#E8F5E9"/>
              <path d="M5 12L8 8L11 10L13 6" stroke="#67c23a" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
          </el-icon>
          <span class="header-title">中国官方 PMI</span>
        </div>
      </div>
    </template>

    <div class="macro-chart-panel chart-only">
      <div class="panel-title">制造业 · 非制造业</div>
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
        height="280px"
      />
      <div v-else-if="loading || syncInProgress" class="chart-empty">PMI 数据同步中，请稍候…</div>
      <div v-else class="chart-empty">暂无 PMI 走势数据，请点击刷新</div>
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

const referenceLines = [{ value: 50, label: '荣枯线 50', color: '#909399' }]

const chartFullDates = computed(() => {
  const man = props.charts?.pmi_man?.fullDates || []
  const nman = props.charts?.pmi_nman?.fullDates || []
  return [...new Set([...man, ...nman])].sort()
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

  const manMap = toMap(props.charts?.pmi_man)
  const nmanMap = toMap(props.charts?.pmi_nman)
  const list = []

  const manValues = fullDates.map((d) => manMap[d] ?? null)
  const nmanValues = fullDates.map((d) => nmanMap[d] ?? null)

  if (manValues.some((v) => v != null)) {
    list.push({ name: '制造业 PMI', values: manValues, color: '#409eff' })
  }
  if (nmanValues.some((v) => v != null)) {
    list.push({ name: '非制造业 PMI', values: nmanValues, color: '#e6a23c' })
  }
  return list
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
  height: 280px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--dash-text-muted);
  font-size: var(--macro-body, 21px);
}
</style>
