<template>
  <el-card class="macro-card dxy-card" shadow="hover" v-loading="loading">
    <div class="dxy-header">
      <div class="header-left">
        <span class="icon-us">us</span>
        <span class="header-title">美元指数 DXY</span>
      </div>
    </div>
    <div class="dxy-body">
      <MacroMiniChart
        v-if="chart.values?.length"
        :dates="chart.dates"
        :full-dates="chart.fullDates"
        :values="chart.values"
        color="#f5c747"
        height="220px"
        :area="false"
        :show-x-axis="true"
      />
      <div v-else class="chart-empty">暂无 DXY 走势数据</div>
    </div>
  </el-card>
</template>

<script setup>
import { computed } from 'vue'
import MacroMiniChart from '@/components/macro/MacroMiniChart.vue'

const props = defineProps({
  data: { type: Object, default: null },
  chart: { type: Object, default: () => ({ dates: [], values: [] }) },
  loading: { type: Boolean, default: false }
})

const chart = computed(() => props.chart || { dates: [], fullDates: [], values: [] })
</script>

<style scoped>
.dxy-card {
  background: var(--macro-dxy-bg);
  color: var(--macro-dxy-text);
  border-radius: var(--macro-inner-radius, 8px);
  height: 100%;
}

.dxy-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.header-left {
  display: flex;
  align-items: center;
}

.icon-us {
  font-size: var(--macro-dxy-icon, 17px);
  font-weight: 700;
  font-style: italic;
  margin-right: 10px;
  background-color: var(--macro-dxy-icon-bg);
  color: var(--macro-dxy-text);
  padding: 3px 8px;
  border-radius: 4px;
}

.header-title {
  font-size: var(--macro-card-title, 22px);
  font-weight: 700;
  color: var(--macro-dxy-text);
}

.chart-empty {
  height: 220px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  opacity: 0.75;
}
</style>
