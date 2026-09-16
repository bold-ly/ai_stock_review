<template>
  <div class="macro-charts-block" v-loading="loading">
    <div class="charts-layout">
      <div class="macro-chart-panel">
        <div class="panel-header">
          <div class="panel-title-badge">
            <span class="badge-bar"></span>
            <span class="panel-title-text">货币供应增速（月频）</span>
          </div>
        </div>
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
        <div class="panel-header">
          <div class="panel-title-badge">
            <span class="badge-bar"></span>
            <span class="panel-title-text">国债利率（日频）</span>
          </div>
        </div>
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
        <div class="panel-header">
          <div class="panel-title-badge">
            <span class="badge-bar"></span>
            <span class="panel-title-text">美元指数（日频）</span>
          </div>
        </div>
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
        <div class="panel-header">
          <div class="panel-title-badge">
            <span class="badge-bar"></span>
            <span class="panel-title-text">人民币汇率（日频）</span>
          </div>
        </div>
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
        <div class="panel-header">
          <div class="panel-title-badge">
            <span class="badge-bar"></span>
            <span class="panel-title-text">中国官方 PMI（月频）</span>
          </div>
        </div>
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
        <div class="panel-header">
          <div class="panel-title-badge">
            <span class="badge-bar"></span>
            <span class="panel-title-text">进出口同比 · 环比（月频）</span>
          </div>
        </div>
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
        <div class="panel-header">
          <div class="panel-title-badge">
            <span class="badge-bar"></span>
            <span class="panel-title-text">加权平均市盈率（月频）</span>
          </div>
        </div>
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
        <div class="panel-header">
          <div class="panel-title-badge">
            <span class="badge-bar"></span>
            <span class="panel-title-text">加权平均市净率（月频）</span>
          </div>
        </div>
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

/** USD/CNY·CNH 合理区间；过滤错误中间价/未换算百分数导致的垂直跳水 */
function sanitizeFxValue(v) {
  if (v == null || v === '') return null
  let num = Number(v)
  if (!Number.isFinite(num) || num <= 0) return null
  // 中间价常以「人民币/100外币」报出，如 714.xx
  if (num > 50 && num < 2000) num = num / 100
  if (num < 5.5 || num > 8.5) return null
  return +num.toFixed(4)
}

function filterFxOutliers(values) {
  const cleaned = values.map(sanitizeFxValue)
  const valid = cleaned.filter((v) => v != null)
  if (valid.length < 5) return cleaned
  const sorted = [...valid].sort((a, b) => a - b)
  const median = sorted[Math.floor(sorted.length / 2)]
  return cleaned.map((v) => {
    if (v == null) return null
    // 偏离中位数超过 12% 视为脏点（如尾部垂直下跌到 4.x）
    if (Math.abs(v - median) / median > 0.12) return null
    return v
  })
}

function buildFxChart(fxChart, charts) {
  const finish = (fullDates, cnyValues, cnhValues, dates) => {
    const cny = filterFxOutliers(cnyValues)
    const cnh = filterFxOutliers(cnhValues)
    const series = []
    if (cny.some((v) => v != null)) {
      series.push({ name: 'USD/CNY', values: cny, color: '#409eff' })
    }
    if (cnh.some((v) => v != null)) {
      series.push({ name: 'USD/CNH', values: cnh, color: '#e6a23c' })
    }
    return {
      hasData: series.length > 0,
      dates: dates || fullDates.map((d) => (d.length >= 10 ? d.slice(2, 10) : d)),
      fullDates,
      series,
    }
  }

  if (fxChart?.series?.length && fxChart?.dates?.length) {
    const hasCny = fxChart.series.some(
      (s) => s.name === 'USD/CNY' && s.values?.filter((v) => v != null).length > 0
    )
    if (hasCny) {
      const fullDates = (fxChart.fullDates || []).map(normalizeDateKey)
      const cnySeries = fxChart.series.find((s) => s.name === 'USD/CNY')
      const cnhSeries = fxChart.series.find((s) => s.name === 'USD/CNH')
      return finish(
        fullDates,
        cnySeries?.values || [],
        cnhSeries?.values || [],
        fxChart.dates,
      )
    }
  }

  const cnyRaw = charts?.usd_cny
  const cnhRaw = charts?.usd_cnh

  const toPointList = (chart) => {
    const list = []
    ;(chart?.fullDates || []).forEach((d, i) => {
      const key = normalizeDateKey(d)
      const v = sanitizeFxValue(chart?.values?.[i])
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

  return finish(fullDates, cnyValues, cnhValues)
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

function filterSpikeValues(values, maxJumpRatio = 0.35) {
  const out = values.map((v) => (v == null || v === '' ? null : Number(v)))
  for (let i = 1; i < out.length - 1; i += 1) {
    const prev = out[i - 1]
    const cur = out[i]
    const next = out[i + 1]
    if (prev == null || cur == null || next == null) continue
    if (!Number.isFinite(prev) || !Number.isFinite(cur) || !Number.isFinite(next) || prev === 0) continue
    const jumpUp = Math.abs(cur - prev) / Math.abs(prev)
    const back = Math.abs(next - prev) / Math.abs(prev)
    // 单点异常尖刺：相对前后跳变大，且下一点回到附近
    if (jumpUp > maxJumpRatio && back < maxJumpRatio * 0.5) {
      out[i] = null
    }
  }
  return out
}

/** PE/PB 源为月频：按 YYYY-MM 取月末一点，去掉旧日频残留尖刺 */
function toMonthlyMap(chart) {
  const byMonth = {}
  ;(chart?.fullDates || []).forEach((d, i) => {
    const v = chart?.values?.[i]
    if (v == null || v === '') return
    const num = Number(v)
    if (!Number.isFinite(num)) return
    const key = String(d).slice(0, 7)
    if (key.length < 7) return
    byMonth[key] = { date: String(d).slice(0, 10), value: num }
  })
  return byMonth
}

function buildAlignedPairChart(leftKey, rightKey, leftName, rightName, leftColor, rightColor) {
  const leftMonthly = toMonthlyMap(chartMap.value[leftKey])
  const rightMonthly = toMonthlyMap(chartMap.value[rightKey])
  const months = [...new Set([
    ...Object.keys(leftMonthly),
    ...Object.keys(rightMonthly),
  ])].sort()
  if (!months.length) return { dates: [], fullDates: [], series: [] }

  const fullDates = months.map((m) => leftMonthly[m]?.date || rightMonthly[m]?.date || `${m}-01`)
  const leftValues = filterSpikeValues(months.map((m) => leftMonthly[m]?.value ?? null))
  const rightValues = filterSpikeValues(months.map((m) => rightMonthly[m]?.value ?? null))
  const axisDates = fullDates.map((d) => (d.length >= 7 ? d.slice(0, 7) : d))
  const series = []
  if (leftValues.some((v) => v != null)) {
    series.push({ name: leftName, values: leftValues, color: leftColor })
  }
  if (rightValues.some((v) => v != null)) {
    series.push({ name: rightName, values: rightValues, color: rightColor })
  }
  return { dates: axisDates, fullDates, series }
}

const pbChart = computed(() =>
  buildAlignedPairChart('pb_sh', 'pb_sz', '上证PB', '深证PB', '#409eff', '#67c23a')
)

const peChart = computed(() =>
  buildAlignedPairChart('pe_sh', 'pe_sz', '上证PE', '深证PE', '#409eff', '#67c23a')
)

const tradeChart = computed(() => buildMultiSeriesChart(TRADE_SERIES_CONFIG, chartMap.value))
</script>

<style scoped>
.macro-charts-block {
  width: 100%;
}

.charts-layout {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px;
}

.macro-chart-panel {
  padding: 16px 20px 12px;
  background: linear-gradient(180deg, rgba(16, 24, 48, 0.75) 0%, rgba(10, 15, 30, 0.9) 100%);
  border: 1px solid rgba(0, 240, 255, 0.16);
  border-radius: 12px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.25), inset 0 0 16px rgba(0, 240, 255, 0.03);
  backdrop-filter: blur(12px);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  display: flex;
  flex-direction: column;
}

.macro-chart-panel:hover {
  border-color: rgba(0, 240, 255, 0.4);
  box-shadow: 0 8px 30px rgba(0, 240, 255, 0.12), inset 0 0 20px rgba(0, 240, 255, 0.06);
  transform: translateY(-2px);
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
  height: 15px;
  border-radius: 2px;
  background: linear-gradient(180deg, #00f0ff 0%, #7000ff 100%);
  box-shadow: 0 0 8px rgba(0, 240, 255, 0.6);
}

.panel-title-text {
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 0.02em;
  color: #f1f5f9;
}

.chart-empty {
  height: 300px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #64748b;
  font-size: 14px;
  background: rgba(15, 23, 42, 0.4);
  border-radius: 8px;
  border: 1px dashed rgba(0, 240, 255, 0.15);
}

@media (max-width: 900px) {
  .charts-layout {
    grid-template-columns: 1fr;
  }
}

/* 简约主题兼容 */
html[data-theme="minimal"] .macro-chart-panel {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04);
}

html[data-theme="minimal"] .macro-chart-panel:hover {
  border-color: #cbd5e1;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
  transform: translateY(-2px);
}

html[data-theme="minimal"] .badge-bar {
  background: #2563eb;
  box-shadow: none;
}

html[data-theme="minimal"] .panel-title-text {
  color: #1e293b;
}

html[data-theme="minimal"] .chart-empty {
  background: #f8fafc;
  color: #94a3b8;
  border-color: #e2e8f0;
}
</style>
