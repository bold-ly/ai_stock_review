<template>
  <el-card class="macro-card commodities-card" shadow="hover" v-loading="loading">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <div class="header-icon-badge">
            <svg width="18" height="18" viewBox="0 0 18 18" fill="none" xmlns="http://www.w3.org/2000/svg">
              <circle cx="9" cy="9" r="7" stroke="#ffd000" stroke-width="1.8" />
              <path d="M9 5V13M6 9H12" stroke="#00f0ff" stroke-width="1.6" stroke-linecap="round"/>
            </svg>
          </div>
          <span class="header-title">大宗商品（日频）</span>
        </div>
        <div class="header-tag-badge">
          <span class="tag-dot"></span>
          <span class="tag-text">全球工业原料 · 通胀锚定</span>
        </div>
      </div>
    </template>

    <div class="commodities-layout">
      <div class="macro-chart-panel">
        <div class="panel-header">
          <div class="panel-title-badge">
            <span class="badge-bar"></span>
            <span class="panel-title-text">CRB 指数（日频）</span>
          </div>
        </div>
        <MacroMiniChart
          v-if="crbChart.values?.length"
          :dates="crbChart.dates"
          :full-dates="crbChart.fullDates"
          :values="crbChart.values"
          color="#ffd000"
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
        <div class="panel-header">
          <div class="panel-title-badge">
            <span class="badge-bar"></span>
            <span class="panel-title-text">原油 · 沪铜（日频）</span>
          </div>
        </div>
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
      name: 'WTI 原油',
      values: oilValues,
      color: '#ff3366',
      yAxisIndex: 0,
      unit: '美元',
    })
  }
  if (copperValues.some((v) => v != null)) {
    series.push({
      name: '沪铜 CU0',
      values: copperValues,
      color: '#00f0ff',
      yAxisIndex: 1,
      unit: '元/吨',
    })
  }
  return { dates: axisDates, fullDates, series }
})
</script>

<style scoped>
.commodities-card {
  border-radius: 12px;
  background: linear-gradient(180deg, rgba(16, 24, 48, 0.8) 0%, rgba(10, 15, 30, 0.95) 100%);
  border: 1px solid rgba(0, 240, 255, 0.16);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.25), inset 0 0 16px rgba(0, 240, 255, 0.03);
  backdrop-filter: blur(12px);
  transition: all 0.3s ease;
  height: 100%;
}

.commodities-card:hover {
  border-color: rgba(0, 240, 255, 0.4);
  box-shadow: 0 8px 30px rgba(0, 240, 255, 0.12), inset 0 0 20px rgba(0, 240, 255, 0.06);
  transform: translateY(-2px);
}

:deep(.el-card__header) {
  padding: 14px 20px;
  border-bottom: 1px solid rgba(0, 240, 255, 0.12);
}

:deep(.el-card__body) {
  padding: 16px 20px 16px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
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
  background: linear-gradient(135deg, rgba(255, 208, 0, 0.15) 0%, rgba(255, 51, 102, 0.2) 100%);
  border: 1px solid rgba(255, 208, 0, 0.35);
  box-shadow: 0 0 10px rgba(255, 208, 0, 0.2);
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
  background: rgba(255, 208, 0, 0.06);
  border: 1px solid rgba(255, 208, 0, 0.2);
}

.tag-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #ffd000;
  box-shadow: 0 0 6px #ffd000;
}

.tag-text {
  font-size: 12px;
  color: rgba(226, 232, 240, 0.7);
}

.commodities-layout {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.macro-chart-panel {
  padding: 14px 16px 10px;
  background: rgba(10, 15, 30, 0.6);
  border: 1px solid rgba(0, 240, 255, 0.12);
  border-radius: 10px;
  transition: all 0.25s ease;
}

.macro-chart-panel:hover {
  border-color: rgba(0, 240, 255, 0.35);
  background: rgba(15, 23, 42, 0.7);
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.panel-title-badge {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.badge-bar {
  width: 3.5px;
  height: 14px;
  border-radius: 2px;
  background: linear-gradient(180deg, #ffd000 0%, #ff3366 100%);
  box-shadow: 0 0 6px rgba(255, 208, 0, 0.6);
}

.panel-title-text {
  font-size: 14px;
  font-weight: 700;
  color: #e2e8f0;
}

.chart-empty.sm {
  height: 260px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #64748b;
  font-size: 13px;
  background: rgba(15, 23, 42, 0.4);
  border-radius: 8px;
  border: 1px dashed rgba(0, 240, 255, 0.15);
}

@media (max-width: 1100px) {
  .commodities-layout {
    grid-template-columns: 1fr;
  }
}

/* 简约主题兼容 */
html[data-theme="minimal"] .commodities-card {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04);
}

html[data-theme="minimal"] .commodities-card:hover {
  border-color: #cbd5e1;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
  transform: translateY(-2px);
}

html[data-theme="minimal"] :deep(.el-card__header) {
  border-bottom: 1px solid #e2e8f0;
}

html[data-theme="minimal"] .header-icon-badge {
  background: rgba(234, 179, 8, 0.1);
  border-color: rgba(234, 179, 8, 0.3);
  box-shadow: none;
}

html[data-theme="minimal"] .header-title {
  color: #0f172a;
}

html[data-theme="minimal"] .header-tag-badge {
  background: rgba(234, 179, 8, 0.06);
  border-color: rgba(234, 179, 8, 0.2);
}

html[data-theme="minimal"] .tag-dot {
  background: #eab308;
  box-shadow: none;
}

html[data-theme="minimal"] .tag-text {
  color: #64748b;
}

html[data-theme="minimal"] .macro-chart-panel {
  background: #f8fafc;
  border-color: #e2e8f0;
}

html[data-theme="minimal"] .macro-chart-panel:hover {
  background: #f1f5f9;
  border-color: #cbd5e1;
}

html[data-theme="minimal"] .badge-bar {
  background: #eab308;
  box-shadow: none;
}

html[data-theme="minimal"] .panel-title-text {
  color: #1e293b;
}

html[data-theme="minimal"] .chart-empty.sm {
  background: #ffffff;
  color: #94a3b8;
  border-color: #e2e8f0;
}
</style>

