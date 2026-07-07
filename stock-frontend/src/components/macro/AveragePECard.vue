<template>
  <el-card class="macro-card stat-card" shadow="hover" v-loading="loading">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
              <rect x="2" y="2" width="14" height="16" rx="2" fill="#E6F0FA"/>
              <path d="M5 6H13M5 9H13M5 12H13M5 15H9" stroke="#67C23A" stroke-width="2" stroke-linecap="round"/>
            </svg>
          </el-icon>
          <span class="header-title">加权平均市盈率</span>
        </div>
      </div>
    </template>

    <div class="macro-chart-panel chart-only">
      <div class="panel-title">上交所 PE · 深交所 PE</div>
      <MacroMiniChart
        v-if="chartSeries.length"
        :dates="chartDates"
        :full-dates="chartFullDates"
        :series="chartSeries"
        :area="false"
        :show-legend="true"
        :show-x-axis="true"
        large
        height="280px"
      />
      <div v-else class="chart-empty">暂无 PE 走势数据</div>
    </div>
  </el-card>
</template>

<script setup>
import { computed } from 'vue'
import MacroMiniChart from '@/components/macro/MacroMiniChart.vue'

const props = defineProps({
  charts: { type: Object, default: () => ({}) },
  loading: { type: Boolean, default: false }
})

const chartDates = computed(() => props.charts?.pe_sh?.dates || props.charts?.pe_sz?.dates || [])
const chartFullDates = computed(() => props.charts?.pe_sh?.fullDates || props.charts?.pe_sz?.fullDates || [])

const chartSeries = computed(() => {
  const list = []
  if (props.charts?.pe_sh?.values?.length) {
    list.push({ name: '上证PE', values: props.charts.pe_sh.values, color: '#409eff' })
  }
  if (props.charts?.pe_sz?.values?.length) {
    list.push({ name: '深证PE', values: props.charts.pe_sz.values, color: '#67c23a' })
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
