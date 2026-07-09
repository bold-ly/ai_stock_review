<template>
  <div class="macro-charts-block" v-loading="loading">
    <div class="charts-layout">
      <div class="macro-chart-panel">
        <div class="panel-title">货币供应增速</div>
        <MacroMiniChart
          v-if="moneySupplyChart.hasData"
          :dates="moneySupplyChart.dates"
          :full-dates="moneySupplyChart.fullDates"
          :series="moneySupplyChart.series"
          :area="false"
          :show-legend="true"
          :show-x-axis="true"
          large
          height="300px"
          unit="%"
        />
        <div v-else class="chart-empty">暂无 M1/M2 数据</div>
      </div>

      <div class="macro-chart-panel">
        <div class="panel-title">国债利率</div>
        <MacroMiniChart
          v-if="bondChart.values?.length"
          :dates="bondChart.dates"
          :full-dates="bondChart.fullDates"
          :values="bondChart.values"
          color="#67c23a"
          legend-name="国债利率"
          :show-legend="true"
          large
          height="300px"
          :area="false"
          :show-x-axis="true"
          unit="%"
        />
        <div v-else class="chart-empty">暂无国债利率数据</div>
      </div>

      <div class="macro-chart-panel">
        <div class="panel-title">美元指数</div>
        <MacroMiniChart
          v-if="dxyChart.values?.length"
          :dates="dxyChart.dates"
          :full-dates="dxyChart.fullDates"
          :values="dxyChart.values"
          color="#f5c747"
          legend-name="美元指数 DXY"
          :show-legend="true"
          large
          height="300px"
          :area="false"
          :show-x-axis="true"
        />
        <div v-else class="chart-empty">暂无 DXY 走势数据</div>
      </div>

      <div class="macro-chart-panel">
        <div class="panel-title">人民币汇率</div>
        <MacroMiniChart
          v-if="fxChartBuilt.hasData"
          :dates="fxChartBuilt.dates"
          :full-dates="fxChartBuilt.fullDates"
          :series="fxChartBuilt.series"
          :area="false"
          :show-legend="true"
          :show-x-axis="true"
          large
          height="300px"
        />
        <div v-else class="chart-empty">暂无汇率走势数据，请点击刷新</div>
      </div>

      <div class="macro-chart-panel">
        <div class="panel-title">中国官方 PMI</div>
        <MacroMiniChart
          v-if="pmiChart.series.length"
          :dates="pmiChart.dates"
          :full-dates="pmiChart.fullDates"
          :series="pmiChart.series"
          :reference-lines="pmiReferenceLines"
          :area="false"
          :show-legend="true"
          :show-x-axis="true"
          large
          height="300px"
        />
        <div v-else-if="loading || syncInProgress" class="chart-empty">PMI 数据同步中，请稍候…</div>
        <div v-else class="chart-empty">暂无 PMI 走势数据，请点击刷新</div>
      </div>

      <div class="macro-chart-panel">
        <div class="panel-title">进出口同比 · 环比</div>
        <MacroMiniChart
          v-if="tradeChart.series.length"
          :dates="tradeChart.dates"
          :full-dates="tradeChart.fullDates"
          :series="tradeChart.series"
          :reference-lines="tradeReferenceLines"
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

      <div class="macro-chart-panel">
        <div class="panel-title">加权平均市盈率</div>
        <MacroMiniChart
          v-if="peChart.series.length"
          :dates="peChart.dates"
          :full-dates="peChart.fullDates"
          :series="peChart.series"
          :area="false"
          :show-legend="true"
          :show-x-axis="true"
          large
          height="300px"
        />
        <div v-else class="chart-empty">暂无 PE 走势数据</div>
      </div>

      <div class="macro-chart-panel">
        <div class="panel-title">加权平均市净率</div>
        <MacroMiniChart
          v-if="pbChart.series.length"
          :dates="pbChart.dates"
          :full-dates="pbChart.fullDates"
          :series="pbChart.series"
          :area="false"
          :show-legend="true"
          :show-x-axis="true"
          large
          height="300px"
        />
        <div v-else class="chart-empty">暂无 PB 走势数据</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import MacroMiniChart from '@/components/macro/MacroMiniChart.vue'

const props = defineProps({
  charts: { type: Object, default: () => ({}) },
  fxChart: { type: Object, default: null },
  loading: { type: Boolean, default: false },
  syncInProgress: { type: Boolean, default: false }
})

const chartMap = computed(() => props.charts || {})

const pmiReferenceLines = [{ value: 50, label: '荣枯线 50', color: '#909399' }]
const tradeReferenceLines = [{ value: 0, label: '零增长线', color: '#909399' }]

const TRADE_SERIES_CONFIG = [
  { key: 'export_yoy', name: '出口同比', color: '#409eff', dashed: false },
  { key: 'import_yoy', name: '进口同比', color: '#e6a23c', dashed: false },
  { key: 'export_mom', name: '出口环比', color: '#67c23a', dashed: true },
  { key: 'import_mom', name: '进口环比', color: '#f56c6c', dashed: true },
]

function toDateMap(chart) {
  const m = {}
  ;(chart?.fullDates || []).forEach((d, i) => {
    m[d] = chart?.values?.[i]
  })
  return m
}

function buildMultiSeriesChart(configList, charts) {
  const dates = new Set()
  configList.forEach(({ key }) => {
    ;(charts?.[key]?.fullDates || []).forEach((d) => dates.add(d))
  })
  const fullDates = [...dates].sort()
  if (!fullDates.length) {
    return { dates: [], fullDates: [], series: [] }
  }

  const axisDates = fullDates.map((d) => (d.length >= 7 ? `${parseInt(d.slice(5, 7), 10)}月` : d))
  const series = configList.flatMap(({ key, name, color, dashed }) => {
    const values = fullDates.map((d) => toDateMap(charts?.[key])[d] ?? null)
    if (!values.some((v) => v != null)) return []
    return [{ name, values, color, dashed }]
  })

  return { dates: axisDates, fullDates, series }
}

function normalizeDateKey(d) {
  return String(d || '').slice(0, 10)
}

function buildFxChart(fxChart, charts) {
  if (fxChart?.series?.length && fxChart?.dates?.length) {
    const hasCny = fxChart.series.some(
      (s) => s.name === 'USD/CNY' && s.values?.filter((v) => v != null).length > 0
    )
    if (hasCny) {
      return {
        hasData: true,
        dates: fxChart.dates,
        fullDates: (fxChart.fullDates || []).map(normalizeDateKey),
        series: fxChart.series,
      }
    }
  }

  const cnyRaw = charts?.usd_cny
  const cnhRaw = charts?.usd_cnh

  const toPointList = (chart) => {
    const list = []
    ;(chart?.fullDates || []).forEach((d, i) => {
      const key = normalizeDateKey(d)
      const v = chart?.values?.[i]
      if (key.length >= 10 && v != null) list.push({ date: key, value: v })
    })
    return list
  }

  const cnyPoints = toPointList(cnyRaw)
  const cnhPoints = toPointList(cnhRaw)

  if (!cnyPoints.length && !cnhPoints.length) {
    return { hasData: false, dates: [], fullDates: [], series: [] }
  }

  let fullDates = []
  let cnyValues = []
  let cnhValues = []

  if (cnyPoints.length >= 30) {
    fullDates = cnyPoints.map((p) => p.date)
    cnyValues = cnyPoints.map((p) => p.value)
    const cnhMap = Object.fromEntries(cnhPoints.map((p) => [p.date, p.value]))
    cnhValues = fullDates.map((d) => cnhMap[d] ?? null)
  } else {
    fullDates = [...new Set([
      ...cnyPoints.map((p) => p.date),
      ...cnhPoints.map((p) => p.date),
    ])].sort()
    const cnyMap = Object.fromEntries(cnyPoints.map((p) => [p.date, p.value]))
    const cnhMap = Object.fromEntries(cnhPoints.map((p) => [p.date, p.value]))
    cnyValues = fullDates.map((d) => cnyMap[d] ?? null)
    cnhValues = fullDates.map((d) => cnhMap[d] ?? null)
  }

  const axisDates = fullDates.map((d) => (d.length >= 10 ? d.slice(2, 10) : d))
  const series = []
  if (cnyValues.some((v) => v != null)) {
    series.push({ name: 'USD/CNY', values: cnyValues, color: '#409eff' })
  }
  if (cnhValues.some((v) => v != null)) {
    series.push({ name: 'USD/CNH', values: cnhValues, color: '#e6a23c' })
  }

  return {
    hasData: series.length > 0,
    dates: axisDates,
    fullDates,
    series,
  }
}

const moneySupplyChart = computed(() => {
  const m1 = chartMap.value.m1_yoy
  const m2 = chartMap.value.m2_yoy
  if (!m1?.fullDates?.length && !m2?.fullDates?.length) {
    return { hasData: false, dates: [], fullDates: [], series: [] }
  }

  const m1Map = {}
  const m2Map = {}
  ;(m1?.fullDates || []).forEach((d, i) => { m1Map[d] = m1.values[i] })
  ;(m2?.fullDates || []).forEach((d, i) => { m2Map[d] = m2.values[i] })

  const fullDates = [...new Set([...(m1?.fullDates || []), ...(m2?.fullDates || [])])].sort()
  const m1Values = fullDates.map((d) => m1Map[d] ?? null)
  const m2Values = fullDates.map((d) => m2Map[d] ?? null)
  const spreadValues = fullDates.map((d) => {
    const a = m1Map[d]
    const b = m2Map[d]
    if (a == null || b == null) return null
    return +(a - b).toFixed(2)
  })
  const axisDates = fullDates.map((d) => (d.length >= 7 ? d.slice(0, 7) : d))

  return {
    hasData: [...m1Values, ...m2Values, ...spreadValues].some((v) => v != null),
    dates: axisDates,
    fullDates,
    series: [
      { name: 'M1增速', values: m1Values, color: '#409eff' },
      { name: 'M2增速', values: m2Values, color: '#e6a23c' },
      { name: 'M1-M2', values: spreadValues, color: '#f56c6c' },
    ],
  }
})

const bondChart = computed(() => chartMap.value.bond_10y || { dates: [], fullDates: [], values: [] })
const dxyChart = computed(() => chartMap.value.dxy || { dates: [], fullDates: [], values: [] })
const fxChartBuilt = computed(() => buildFxChart(props.fxChart, chartMap.value))

const pmiChart = computed(() => {
  const fullDates = [...new Set([
    ...(chartMap.value.pmi_man?.fullDates || []),
    ...(chartMap.value.pmi_nman?.fullDates || []),
  ])].sort()
  if (!fullDates.length) return { dates: [], fullDates: [], series: [] }

  const manMap = toDateMap(chartMap.value.pmi_man)
  const nmanMap = toDateMap(chartMap.value.pmi_nman)
  const manValues = fullDates.map((d) => manMap[d] ?? null)
  const nmanValues = fullDates.map((d) => nmanMap[d] ?? null)
  const axisDates = fullDates.map((d) => (d.length >= 7 ? `${parseInt(d.slice(5, 7), 10)}月` : d))
  const series = []
  if (manValues.some((v) => v != null)) {
    series.push({ name: '制造业 PMI', values: manValues, color: '#409eff' })
  }
  if (nmanValues.some((v) => v != null)) {
    series.push({ name: '非制造业 PMI', values: nmanValues, color: '#e6a23c' })
  }
  return { dates: axisDates, fullDates, series }
})

const pbChart = computed(() => {
  const dates = chartMap.value.pb_sh?.dates || chartMap.value.pb_sz?.dates || []
  const fullDates = chartMap.value.pb_sh?.fullDates || chartMap.value.pb_sz?.fullDates || []
  const series = []
  if (chartMap.value.pb_sh?.values?.length) {
    series.push({ name: '上证PB', values: chartMap.value.pb_sh.values, color: '#409eff' })
  }
  if (chartMap.value.pb_sz?.values?.length) {
    series.push({ name: '深证PB', values: chartMap.value.pb_sz.values, color: '#67c23a' })
  }
  return { dates, fullDates, series }
})

const peChart = computed(() => {
  const dates = chartMap.value.pe_sh?.dates || chartMap.value.pe_sz?.dates || []
  const fullDates = chartMap.value.pe_sh?.fullDates || chartMap.value.pe_sz?.fullDates || []
  const series = []
  if (chartMap.value.pe_sh?.values?.length) {
    series.push({ name: '上证PE', values: chartMap.value.pe_sh.values, color: '#409eff' })
  }
  if (chartMap.value.pe_sz?.values?.length) {
    series.push({ name: '深证PE', values: chartMap.value.pe_sz.values, color: '#67c23a' })
  }
  return { dates, fullDates, series }
})

const tradeChart = computed(() => buildMultiSeriesChart(TRADE_SERIES_CONFIG, chartMap.value))
</script>

<style scoped>
.macro-charts-block {
  width: 100%;
}

.charts-layout {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

@media (max-width: 768px) {
  .charts-layout {
    grid-template-columns: 1fr;
  }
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
