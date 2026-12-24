<template>
  <div class="macro-wb" :class="{ 'is-tech': isTechTheme }">
    <!-- 顶部标题与时间/刷新控制条 -->
    <header class="macro-head">
      <div class="head-left">
        <div class="head-icon">
          <el-icon :size="18"><Connection /></el-icon>
        </div>
        <div class="head-titles">
          <div class="title-line">
            <h1 class="page-title">宏观数据看板</h1>
            <span class="meta-pill">
              <span class="dot" />
              24 项真实时序 · 派生剪刀差 & ERP
            </span>
            <span v-if="rawDashboard?.updateTime" class="update-pill tabular">
              更新 {{ rawDashboard.updateTime }}
            </span>
          </div>
          <p class="page-sub">
            流动性 · 景气与外贸 · 外部汇率与大宗 · A 股股债性价比（历史分位基于 2015 年以来全量样本）
          </p>
        </div>
      </div>

      <div class="head-actions">
        <div class="preset-group" role="group" aria-label="快捷时间区间">
          <button
            v-for="p in RANGE_PRESETS"
            :key="p.key"
            type="button"
            class="preset-btn"
            :class="{ on: activeRangePreset === p.key }"
            @click="applyRangePreset(p.key)"
          >
            {{ p.label }}
          </button>
        </div>

        <div class="date-range-box">
          <el-date-picker
            v-model="rangeStart"
            type="date"
            size="small"
            placeholder="开始日期"
            value-format="YYYY-MM-DD"
            :disabled-date="disableInvalidDate"
            :clearable="false"
            class="macro-date-input"
            @change="onManualRangeChange('start', $event)"
          />
          <span class="range-sep">至</span>
          <el-date-picker
            v-model="rangeEnd"
            type="date"
            size="small"
            placeholder="结束日期"
            value-format="YYYY-MM-DD"
            :disabled-date="disableInvalidDate"
            :clearable="false"
            class="macro-date-input"
            @change="onManualRangeChange('end', $event)"
          />
        </div>

        <el-button size="small" :loading="loading" @click="refreshDbData">
          <el-icon><Refresh /></el-icon>
          <span>刷新数据</span>
        </el-button>
        <el-button
          v-if="isAdmin"
          size="small"
          type="primary"
          plain
          :loading="syncLoading || rawDashboard?.syncInProgress"
          @click="triggerAdminSync"
        >
          {{ rawDashboard?.syncInProgress ? '后台同步中...' : '同步数据源' }}
        </el-button>
      </div>
    </header>

    <main class="macro-main" v-loading="loading && !rawDashboard">
      <!-- ① 首屏 4 张客观宏观锚 KPI 卡 -->
      <section class="kpi-grid" aria-label="核心宏观体征">
        <div
          v-for="card in kpiCards"
          :key="card.key"
          class="kpi-card"
          :class="{ active: activeGroup === card.group }"
          @click="toggleGroupFromKpi(card.group)"
          title="点击定位或筛选该维度图表"
        >
          <div class="kpi-top">
            <span class="kpi-title">{{ card.title }}</span>
            <span class="kpi-period tabular">{{ card.period }}</span>
          </div>
          <div class="kpi-main">
            <div class="kpi-main-left">
              <span class="kpi-main-label">{{ card.mainLabel }}</span>
              <span class="kpi-main-value tabular">{{ card.mainValue }}</span>
            </div>
            <div class="kpi-main-right">
              <span class="kpi-delta tabular" :class="`tone-${card.deltaTone}`">
                {{ card.deltaText }}
              </span>
              <span
                v-if="card.status"
                class="kpi-status-tag"
                :class="`tone-${card.status.tone}`"
              >
                {{ card.status.text }}
              </span>
            </div>
          </div>
          <div class="kpi-sub-row">
            <div v-for="m in card.metrics" :key="m.label" class="kpi-sub-item">
              <span class="sub-k">{{ m.label }}</span>
              <span class="sub-v tabular">
                {{ m.value }}
                <em v-if="m.sub" class="sub-rank">{{ m.sub }}</em>
              </span>
            </div>
          </div>
        </div>
      </section>

      <!-- ② 维度分段导航 -->
      <nav class="dim-bar" aria-label="宏观维度切换">
        <div class="dim-tabs">
          <button
            v-for="g in MACRO_GROUPS"
            :key="g.key"
            type="button"
            class="dim-tab"
            :class="{ on: activeGroup === g.key }"
            @click="activeGroup = g.key"
          >
            <span>{{ g.label }}</span>
            <span class="dim-cnt tabular">{{ groupChartCount(g.key) }}</span>
          </button>
        </div>
        <span class="dim-hint">
          展示区间：<b class="tabular">{{ dateRange?.[0] || '--' }}</b> 至 <b class="tabular">{{ dateRange?.[1] || '--' }}</b>
        </span>
      </nav>

      <!-- ③ 宏观图表矩阵（按维度组织） -->
      <section v-for="sec in visibleSections" :key="sec.key" class="macro-section">
        <div class="section-head">
          <div class="section-title-wrap">
            <span class="sec-bar" />
            <h2 class="sec-title">{{ sec.title }}</h2>
            <span class="sec-desc">{{ sec.desc }}</span>
          </div>
        </div>

        <div class="charts-grid">
          <div
            v-for="panel in sec.panels"
            :key="panel.key"
            class="chart-card"
            :class="{ 'span-2': panel.span === 2 }"
          >
            <div class="panel-head">
              <div class="panel-title-wrap">
                <span class="panel-title">{{ panel.title }}</span>
                <span class="freq-tag">{{ panel.freq }}</span>
                <span v-if="panel.derived" class="derived-tag">派生</span>
              </div>

              <div class="panel-right">
                <div v-if="panel.key === 'valuation_pe_pb'" class="mini-seg">
                  <button
                    type="button"
                    :class="{ on: valuationMode === 'pe' }"
                    @click="valuationMode = 'pe'"
                  >
                    PE 市盈率
                  </button>
                  <button
                    type="button"
                    :class="{ on: valuationMode === 'pb' }"
                    @click="valuationMode = 'pb'"
                  >
                    PB 市净率
                  </button>
                </div>
                <span v-if="panel.latestText" class="latest-val tabular">{{ panel.latestText }}</span>
                <span
                  v-if="panel.rank"
                  class="rank-badge tabular"
                  :class="`rank-${panel.rank.level}`"
                  :title="`基于 2015 年以来 ${panel.rank.count} 个有效样本`"
                >
                  {{ panel.rank.pct }}%分位
                </span>
              </div>
            </div>

            <div class="panel-body">
              <MacroMiniChart
                v-if="panel.hasData"
                :dates="panel.dates"
                :full-dates="panel.fullDates"
                :values="panel.values"
                :series="panel.series"
                :color="panel.color || '#2563eb'"
                :unit="panel.unit || ''"
                :right-unit="panel.rightUnit || ''"
                :dual-y-axis="Boolean(panel.dualYAxis)"
                :reference-lines="panel.referenceLines || []"
                :area="Boolean(panel.area)"
                :show-legend="panel.showLegend !== false"
                :show-x-axis="true"
                large
                height="268px"
              />
              <div v-else class="chart-empty">
                {{
                  loading || rawDashboard?.syncInProgress
                    ? '指标同步或加载中，请稍候…'
                    : panel.emptyText || '暂无有效历史数据'
                }}
              </div>
            </div>
          </div>
        </div>
      </section>
    </main>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { Connection, Refresh } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import { useTheme } from '@/composables/useTheme'
import { useUserStore } from '@/stores/user'
import { getMacroP0Dashboard, syncMacroData } from '@/api/macro'
import MacroMiniChart from '@/components/macro/MacroMiniChart.vue'
import {
  normalizeDateKey,
  toDateMap,
  toMonthlyMap,
  computeSeriesStats,
  computePercentileRank,
  getLatestPairFromValues,
  deriveMoneySpreadChart,
  deriveErpChart,
  buildAlignedFxSeries,
  buildMacroKpiCards,
} from '@/utils/macroAnalytics'

const { currentTheme } = useTheme()
const isTechTheme = computed(() => currentTheme.value === 'tech')
const userStore = useUserStore()
const isAdmin = computed(() =>
  Boolean(userStore.userInfo && (userStore.userInfo.is_admin || userStore.userInfo.role === 'admin')),
)

const HISTORY_START = '2015-01-01'
const RANGE_PRESETS = [
  { key: '1y', label: '近1年', days: 365 },
  { key: '2y', label: '近2年', days: 730 },
  { key: '5y', label: '近5年', days: 1825 },
  { key: 'all', label: '2015至今', days: null },
]

const MACRO_GROUPS = [
  { key: 'all', label: '全部全景' },
  { key: 'liquidity', label: '流动性 · 利率' },
  { key: 'growth', label: '景气 · 外贸' },
  { key: 'external', label: '汇率 · 商品' },
  { key: 'valuation', label: '估值 · 仓位' },
]

const loading = ref(false)
const syncLoading = ref(false)
const rawDashboard = ref(null)
const rangeStart = ref('')
const rangeEnd = ref('')
const activeRangePreset = ref('2y')
const activeGroup = ref('all')
const valuationMode = ref('pe')
const dateRangeReady = ref(false)

function formatDateStr(d) {
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

function getPresetRange(presetKey) {
  const end = formatDateStr(new Date())
  const preset = RANGE_PRESETS.find((p) => p.key === presetKey)
  if (!preset || preset.days == null) return [HISTORY_START, end]
  const start = formatDateStr(new Date(Date.now() - preset.days * 86400000))
  return [start < HISTORY_START ? HISTORY_START : start, end]
}

function applyRangePreset(presetKey) {
  const [start, end] = getPresetRange(presetKey)
  rangeStart.value = start
  rangeEnd.value = end
  activeRangePreset.value = presetKey
  dateRangeReady.value = true
}

function initDateRangeIfNeeded() {
  if (dateRangeReady.value) return
  applyRangePreset('2y')
}

const disableInvalidDate = (date) => {
  const t = date.getTime()
  return t > Date.now() || t < new Date(2015, 0, 1).getTime()
}

function onManualRangeChange(which, val) {
  activeRangePreset.value = 'custom'
  if (which === 'start' && val && rangeEnd.value && val > rangeEnd.value) {
    rangeEnd.value = val
  } else if (which === 'end' && val && rangeStart.value && val < rangeStart.value) {
    rangeStart.value = val
  }
}

const dateRange = computed(() => {
  if (!rangeStart.value || !rangeEnd.value) return null
  return rangeStart.value <= rangeEnd.value
    ? [rangeStart.value, rangeEnd.value]
    : [rangeEnd.value, rangeStart.value]
})

function inDateRange(d, start, end) {
  const key = normalizeDateKey(d)
  return key >= start && key <= end
}

function sliceSeriesByRange(fullDates, start, end, extraArrays = []) {
  const outDates = []
  const outArrays = extraArrays.map(() => [])
  ;(fullDates || []).forEach((d, idx) => {
    if (inDateRange(d, start, end)) {
      outDates.push(d)
      extraArrays.forEach((arr, arrIdx) => {
        outArrays[arrIdx].push(arr?.[idx] ?? null)
      })
    }
  })
  return { fullDates: outDates, arrays: outArrays }
}

function filterChartByRange(chart, start, end) {
  if (!chart?.fullDates?.length) return chart || { dates: [], fullDates: [], values: [] }
  const out = { dates: [], fullDates: [], values: [] }
  chart.fullDates.forEach((d, i) => {
    if (inDateRange(d, start, end)) {
      out.fullDates.push(chart.fullDates[i])
      out.dates.push(chart.dates?.[i] ?? chart.fullDates[i])
      out.values.push(chart.values?.[i])
    }
  })
  return out
}

function filterFxChartByRange(fxChart, start, end) {
  if (!fxChart?.fullDates?.length) return fxChart
  const idxs = fxChart.fullDates
    .map((d, i) => (inDateRange(d, start, end) ? i : -1))
    .filter((i) => i >= 0)
  return {
    dates: idxs.map((i) => fxChart.dates[i]),
    fullDates: idxs.map((i) => fxChart.fullDates[i]),
    series: (fxChart.series || []).map((s) => ({
      ...s,
      values: idxs.map((i) => s.values[i]),
    })),
  }
}

const filteredDashboard = computed(() => {
  const data = rawDashboard.value
  const range = dateRange.value
  if (!data || !range?.[0] || !range?.[1]) return null
  const [start, end] = range
  const charts = {}
  Object.entries(data.charts || {}).forEach(([k, chart]) => {
    charts[k] = filterChartByRange(chart, start, end)
  })
  return {
    ...data,
    charts,
    fxChart: filterFxChartByRange(data.fxChart, start, end),
  }
})

const kpiCards = computed(() => buildMacroKpiCards(rawDashboard.value))

function toggleGroupFromKpi(groupKey) {
  activeGroup.value = activeGroup.value === groupKey ? 'all' : groupKey
}

// ── 图表组装（统一使用 --dash 友好双主题色板 + 全量历史分位） ──────────
const palette = computed(() =>
  isTechTheme.value
    ? { blue: '#38bdf8', amber: '#fbbf24', rose: '#fb7185', green: '#34d399', violet: '#a78bfa' }
    : { blue: '#2563eb', amber: '#d97706', rose: '#dc2626', green: '#059669', violet: '#7c3aed' },
)

function buildMultiLine(configList, charts, axisMode = 'daily') {
  const dates = new Set()
  configList.forEach(({ key }) => {
    ;(charts?.[key]?.fullDates || []).forEach((d) => dates.add(normalizeDateKey(d)))
  })
  const fullDates = [...dates].sort()
  if (!fullDates.length) return { hasData: false, dates: [], fullDates: [], series: [] }

  const axisDates = fullDates.map((d) =>
    axisMode === 'monthly' ? d.slice(0, 7) : d.slice(2, 10),
  )
  const series = configList.flatMap((cfg) => {
    const map = toDateMap(charts?.[cfg.key])
    const values = fullDates.map((d) => {
      const v = map[d]
      if (v == null || v === '') return null
      const n = Number(v)
      return Number.isFinite(n) ? n : null
    })
    if (!values.some((v) => v != null)) return []
    return [{ ...cfg, values }]
  })
  return { hasData: series.length > 0, dates: axisDates, fullDates, series }
}

const allSections = computed(() => {
  const fullCharts = rawDashboard.value?.charts || {}
  const viewCharts = filteredDashboard.value?.charts || {}
  const range = dateRange.value || [HISTORY_START, formatDateStr(new Date())]
  const [start, end] = range
  const p = palette.value

  // 1. 货币供应 + 剪刀差
  const moneyFull = deriveMoneySpreadChart(fullCharts)
  const moneySliced = sliceSeriesByRange(moneyFull.fullDates, start, end, [
    moneyFull.m1Values,
    moneyFull.m2Values,
    moneyFull.spreadValues,
  ])
  const moneySpreadLatest = getLatestPairFromValues(moneyFull.fullDates, moneyFull.spreadValues)
  const moneySpreadRank = computePercentileRank(moneyFull.spreadValues, moneySpreadLatest.latest?.value)
  const moneySpreadStats = computeSeriesStats(moneyFull.spreadValues)

  // 2. 10Y 国债
  const bondFull = fullCharts.bond_10y || { fullDates: [], values: [] }
  const bondView = viewCharts.bond_10y || { dates: [], fullDates: [], values: [] }
  const bondLatest = getLatestPairFromValues(bondFull.fullDates, bondFull.values)
  const bondRank = computePercentileRank(bondFull.values, bondLatest.latest?.value)
  const bondStats = computeSeriesStats(bondFull.values)

  // 3. PMI & 进出口
  const pmiFullLatest = getLatestPairFromValues(fullCharts.pmi_man?.fullDates, fullCharts.pmi_man?.values)
  const pmiRank = computePercentileRank(fullCharts.pmi_man?.values, pmiFullLatest.latest?.value)
  const pmiView = buildMultiLine(
    [
      { key: 'pmi_man', name: '制造业 PMI', color: p.blue },
      { key: 'pmi_nman', name: '非制造业 PMI', color: p.amber },
    ],
    viewCharts,
    'monthly',
  )
  const tradeLatest = getLatestPairFromValues(fullCharts.export_yoy?.fullDates, fullCharts.export_yoy?.values)
  const tradeView = buildMultiLine(
    [
      { key: 'export_yoy', name: '出口同比', color: p.blue },
      { key: 'import_yoy', name: '进口同比', color: p.amber },
      { key: 'export_mom', name: '出口环比', color: p.green, dashed: true },
      { key: 'import_mom', name: '进口环比', color: p.rose, dashed: true },
    ],
    viewCharts,
    'monthly',
  )

  // 4. DXY & 汇率 & 汇差
  const dxyFull = fullCharts.dxy || { fullDates: [], values: [] }
  const dxyView = viewCharts.dxy || { dates: [], fullDates: [], values: [] }
  const dxyLatest = getLatestPairFromValues(dxyFull.fullDates, dxyFull.values)
  const dxyRank = computePercentileRank(dxyFull.values, dxyLatest.latest?.value)
  const dxyStats = computeSeriesStats(dxyFull.values)

  const fxFull = buildAlignedFxSeries(rawDashboard.value?.fxChart, fullCharts)
  const fxSliced = sliceSeriesByRange(fxFull.fullDates, start, end, [
    fxFull.cnyValues,
    fxFull.cnhValues,
    fxFull.spreadBpValues,
  ])
  const fxCnhLatest = getLatestPairFromValues(fxFull.fullDates, fxFull.cnhValues)
  const fxCnyLatest = getLatestPairFromValues(fxFull.fullDates, fxFull.cnyValues)
  const fxSpreadLatest = getLatestPairFromValues(fxFull.fullDates, fxFull.spreadBpValues)
  const fxSpreadRank = computePercentileRank(fxFull.spreadBpValues, fxSpreadLatest.latest?.value)

  // 5. 大宗商品
  const crbFull = fullCharts.crb || { fullDates: [], values: [] }
  const crbView = viewCharts.crb || { dates: [], fullDates: [], values: [] }
  const crbLatest = getLatestPairFromValues(crbFull.fullDates, crbFull.values)
  const crbRank = computePercentileRank(crbFull.values, crbLatest.latest?.value)

  const oilCopperView = buildMultiLine(
    [
      { key: 'oil', name: 'WTI 原油', color: p.rose, yAxisIndex: 0, unit: '美元' },
      { key: 'copper', name: '沪铜 CU0', color: p.amber, yAxisIndex: 1, unit: '元/吨' },
    ],
    viewCharts,
    'daily',
  )
  const oilLatest = getLatestPairFromValues(fullCharts.oil?.fullDates, fullCharts.oil?.values)
  const copperLatest = getLatestPairFromValues(fullCharts.copper?.fullDates, fullCharts.copper?.values)

  // 6. ERP + PE/PB + 股指 + 仓位
  const erpFull = deriveErpChart(fullCharts)
  const erpSliced = sliceSeriesByRange(erpFull.fullDates, start, end, [erpFull.values])
  const erpLatest = getLatestPairFromValues(erpFull.fullDates, erpFull.values)
  const erpRank = computePercentileRank(erpFull.values, erpLatest.latest?.value)

  const buildValChart = (shKey, szKey, shName, szName) => {
    const shFullMap = toMonthlyMap(fullCharts[shKey], { rejectSpikes: true })
    const szFullMap = toMonthlyMap(fullCharts[szKey], { rejectSpikes: true })
    const months = [...new Set([...Object.keys(shFullMap), ...Object.keys(szFullMap)])].sort()
    const shFullVals = months.map((m) => shFullMap[m]?.value ?? null)
    const shLatest = shFullVals.filter((v) => v != null).slice(-1)[0] ?? null
    const rank = computePercentileRank(shFullVals, shLatest)

    const visibleMonths = months.filter((m) => inDateRange(`${m}-01`, start, end))
    const fullDates = visibleMonths.map((m) => shFullMap[m]?.date || szFullMap[m]?.date || `${m}-01`)
    const shVals = visibleMonths.map((m) => shFullMap[m]?.value ?? null)
    const szVals = visibleMonths.map((m) => szFullMap[m]?.value ?? null)
    const series = []
    if (shVals.some((v) => v != null)) series.push({ name: shName, values: shVals, color: p.blue })
    if (szVals.some((v) => v != null)) series.push({ name: szName, values: szVals, color: p.green })
    return {
      hasData: series.length > 0,
      dates: visibleMonths,
      fullDates,
      series,
      latestText: shLatest != null ? `${shName} ${shLatest.toFixed(2)}` : '',
      rank,
    }
  }
  const valChart = valuationMode.value === 'pe'
    ? buildValChart('pe_sh', 'pe_sz', '上证PE', '深证PE')
    : buildValChart('pb_sh', 'pb_sz', '上证PB', '深证PB')

  const stockIdxView = buildMultiLine(
    [
      { key: 'idx_sh', name: '上证指数', color: p.blue, yAxisIndex: 0 },
      { key: 'idx_sz', name: '深证成指', color: p.amber, yAxisIndex: 1 },
      { key: 'idx_kc', name: '科创综指', color: p.rose, yAxisIndex: 0 },
    ],
    viewCharts,
    'daily',
  )
  const shIdxLatest = getLatestPairFromValues(fullCharts.idx_sh?.fullDates, fullCharts.idx_sh?.values)

  const fundPosView = buildMultiLine(
    [
      { key: 'fund_pos_stock', name: '股票型仓位', color: p.blue },
      { key: 'fund_pos_mix', name: '灵活配置仓位', color: p.green },
    ],
    viewCharts,
    'daily',
  )
  const fundStockLatest = getLatestPairFromValues(
    fullCharts.fund_pos_stock?.fullDates,
    fullCharts.fund_pos_stock?.values,
  )
  const fundStockRank = computePercentileRank(
    fullCharts.fund_pos_stock?.values,
    fundStockLatest.latest?.value,
  )

  return [
    {
      key: 'liquidity',
      title: '流动性 · 利率环境',
      desc: '货币活化程度（M1-M2 剪刀差）与无风险利率锚（10Y 国债）',
      panels: [
        {
          key: 'money_supply',
          title: '货币供应增速 M1 / M2',
          freq: '月频',
          hasData: moneySliced.fullDates.length > 0,
          dates: moneySliced.fullDates.map((d) => d.slice(0, 7)),
          fullDates: moneySliced.fullDates,
          series: [
            { name: 'M1增速', values: moneySliced.arrays[0], color: p.blue },
            { name: 'M2增速', values: moneySliced.arrays[1], color: p.amber },
            { name: 'M1-M2', values: moneySliced.arrays[2], color: p.rose, dashed: true },
          ],
          unit: '%',
          referenceLines: [{ value: 0, label: '0%', color: '#94a3b8' }],
          latestText: moneySpreadLatest.latest ? `剪刀差 ${moneySpreadLatest.latest.value.toFixed(2)}%` : '',
        },
        {
          key: 'money_spread',
          title: 'M1-M2 资金活化剪刀差',
          freq: '月频',
          derived: true,
          hasData: moneySliced.arrays[2].some((v) => v != null),
          dates: moneySliced.fullDates.map((d) => d.slice(0, 7)),
          fullDates: moneySliced.fullDates,
          series: [
            { name: 'M1-M2 剪刀差', type: 'bar', signedColors: true, values: moneySliced.arrays[2], color: p.blue },
          ],
          unit: '%',
          referenceLines: moneySpreadStats
            ? [
                { value: 0, label: '0%', color: '#94a3b8' },
                { value: moneySpreadStats.mean, label: `均值 ${moneySpreadStats.mean}%`, color: p.amber },
              ]
            : [{ value: 0, label: '0%', color: '#94a3b8' }],
          latestText: moneySpreadLatest.latest ? `${moneySpreadLatest.latest.value.toFixed(2)}%` : '',
          rank: moneySpreadRank,
        },
        {
          key: 'bond_10y',
          title: '10年期国债收益率',
          freq: '日频',
          span: 2,
          hasData: (bondView.values || []).some((v) => v != null),
          dates: bondView.dates || [],
          fullDates: bondView.fullDates || [],
          values: bondView.values || [],
          color: p.green,
          legendName: '10Y 国债收益率',
          unit: '%',
          area: true,
          referenceLines: bondStats
            ? [{ value: bondStats.mean, label: `2015至今均值 ${bondStats.mean}%`, color: p.amber }]
            : [],
          latestText: bondLatest.latest ? `${bondLatest.latest.value.toFixed(3)}%` : '',
          rank: bondRank,
        },
      ],
    },
    {
      key: 'growth',
      title: '经济景气 · 外贸需求',
      desc: '制造业 / 非制造业景气荣枯线（50）与进出口外需弹性',
      panels: [
        {
          key: 'pmi',
          title: '中国官方 PMI',
          freq: '月频',
          hasData: pmiView.hasData,
          dates: pmiView.dates,
          fullDates: pmiView.fullDates,
          series: pmiView.series,
          referenceLines: [{ value: 50, label: '荣枯线 50', color: '#94a3b8' }],
          latestText: pmiFullLatest.latest ? `制造业 ${pmiFullLatest.latest.value.toFixed(1)}` : '',
          rank: pmiRank,
        },
        {
          key: 'trade',
          title: '进出口同比 · 环比',
          freq: '月频',
          hasData: tradeView.hasData,
          dates: tradeView.dates,
          fullDates: tradeView.fullDates,
          series: tradeView.series,
          unit: '%',
          referenceLines: [{ value: 0, label: '零增长线', color: '#94a3b8' }],
          latestText: tradeLatest.latest ? `出口同比 ${tradeLatest.latest.value.toFixed(1)}%` : '',
        },
      ],
    },
    {
      key: 'external',
      title: '外部汇率 · 大宗通胀',
      desc: '美元强弱、人民币在/离岸汇差温度计及原油/沪铜工业周期脉冲',
      panels: [
        {
          key: 'dxy',
          title: '美元指数 DXY',
          freq: '日频',
          hasData: (dxyView.values || []).some((v) => v != null),
          dates: dxyView.dates || [],
          fullDates: dxyView.fullDates || [],
          values: dxyView.values || [],
          color: p.amber,
          legendName: '美元指数 DXY',
          referenceLines: dxyStats
            ? [{ value: dxyStats.mean, label: `均值 ${dxyStats.mean}`, color: p.blue }]
            : [],
          latestText: dxyLatest.latest ? `${dxyLatest.latest.value.toFixed(2)}` : '',
          rank: dxyRank,
        },
        {
          key: 'fx_rate',
          title: '人民币汇率（USD/CNY · CNH）',
          freq: '日频',
          hasData: fxSliced.arrays[0].some((v) => v != null) || fxSliced.arrays[1].some((v) => v != null),
          dates: fxSliced.fullDates.map((d) => d.slice(2, 10)),
          fullDates: fxSliced.fullDates,
          series: [
            { name: 'USD/CNY 在岸', values: fxSliced.arrays[0], color: p.blue },
            { name: 'USD/CNH 离岸', values: fxSliced.arrays[1], color: p.amber },
          ].filter((s) => s.values.some((v) => v != null)),
          latestText: fxCnhLatest.latest
            ? `离岸 ${fxCnhLatest.latest.value.toFixed(4)}`
            : (fxCnyLatest.latest ? `在岸 ${fxCnyLatest.latest.value.toFixed(4)}` : ''),
        },
        {
          key: 'fx_spread',
          title: '在 / 离岸汇差（CNH - CNY）',
          freq: '日频',
          derived: true,
          hasData: fxSliced.arrays[2].some((v) => v != null),
          dates: fxSliced.fullDates.map((d) => d.slice(2, 10)),
          fullDates: fxSliced.fullDates,
          values: fxSliced.arrays[2],
          color: p.violet,
          legendName: '汇差 (bp)',
          unit: 'bp',
          referenceLines: [{ value: 0, label: '0 bp 平价', color: '#94a3b8' }],
          latestText: fxSpreadLatest.latest ? `${Math.round(fxSpreadLatest.latest.value)} bp` : '',
          rank: fxSpreadRank,
        },
        {
          key: 'crb',
          title: '路透 CRB 大宗商品指数',
          freq: '日频',
          hasData: (crbView.values || []).some((v) => v != null),
          dates: crbView.dates || [],
          fullDates: crbView.fullDates || [],
          values: crbView.values || [],
          color: p.amber,
          legendName: '路透 CRB',
          latestText: crbLatest.latest ? `${crbLatest.latest.value.toFixed(2)}` : '',
          rank: crbRank,
        },
        {
          key: 'oil_copper',
          title: 'WTI 原油 · 沪铜 CU0 对照',
          freq: '日频',
          span: 2,
          hasData: oilCopperView.hasData,
          dates: oilCopperView.dates,
          fullDates: oilCopperView.fullDates,
          series: oilCopperView.series,
          dualYAxis: true,
          unit: '美元',
          rightUnit: '元/吨',
          latestText: oilLatest.latest && copperLatest.latest
            ? `油 ${oilLatest.latest.value.toFixed(1)}美元 · 铜 ${Math.round(copperLatest.latest.value)}`
            : '',
        },
      ],
    },
    {
      key: 'valuation',
      title: 'A 股估值 · 股债性价比 · 仓位',
      desc: '风险溢价 ERP (1/PE - 国债10Y)、宽基指数走势与公募整体股票仓位',
      panels: [
        {
          key: 'erp',
          title: 'A 股股债性价比 ERP（1/上证PE - 10Y国债）',
          freq: '月频',
          derived: true,
          hasData: erpSliced.fullDates.length > 0,
          dates: erpSliced.fullDates.map((d) => d.slice(0, 7)),
          fullDates: erpSliced.fullDates,
          values: erpSliced.arrays[0],
          color: p.blue,
          legendName: '风险溢价 ERP',
          unit: '%',
          area: true,
          referenceLines: erpFull.stats
            ? [
                { value: erpFull.stats.mean, label: `均值 ${erpFull.stats.mean}%`, color: p.amber },
                { value: erpFull.stats.upper1Std, label: `+1σ ${erpFull.stats.upper1Std}%`, color: p.rose },
              ]
            : [],
          latestText: erpLatest.latest ? `${erpLatest.latest.value.toFixed(2)}%` : '',
          rank: erpRank,
        },
        {
          key: 'valuation_pe_pb',
          title: 'A 股估值水位（上证 · 深证）',
          freq: '月频',
          hasData: valChart.hasData,
          dates: valChart.dates,
          fullDates: valChart.fullDates,
          series: valChart.series,
          latestText: valChart.latestText,
          rank: valChart.rank,
        },
        {
          key: 'cn_indices',
          title: '中国主要股指对照（上证 · 深证 · 科创）',
          freq: '日频',
          hasData: stockIdxView.hasData,
          dates: stockIdxView.dates,
          fullDates: stockIdxView.fullDates,
          series: stockIdxView.series,
          dualYAxis: true,
          latestText: shIdxLatest.latest ? `上证 ${shIdxLatest.latest.value.toFixed(2)}` : '',
        },
        {
          key: 'fund_position',
          title: '公募基金整体仓位',
          freq: '周频',
          hasData: fundPosView.hasData,
          dates: fundPosView.dates,
          fullDates: fundPosView.fullDates,
          series: fundPosView.series,
          unit: '%',
          latestText: fundStockLatest.latest ? `股票型 ${fundStockLatest.latest.value.toFixed(1)}%` : '',
          rank: fundStockRank,
        },
      ],
    },
  ]
})

const visibleSections = computed(() => {
  if (activeGroup.value === 'all') return allSections.value
  return allSections.value.filter((s) => s.key === activeGroup.value)
})

function groupChartCount(groupKey) {
  if (groupKey === 'all') {
    return allSections.value.reduce((acc, s) => acc + s.panels.length, 0)
  }
  const sec = allSections.value.find((s) => s.key === groupKey)
  return sec ? sec.panels.length : 0
}

// ── 数据加载与安全刷新（普通用户只读，管理员触发 sync） ──────────────
async function loadDashboard(showLoading = true) {
  if (showLoading) loading.value = true
  try {
    const res = await getMacroP0Dashboard()
    if (res?.success && res.data) {
      rawDashboard.value = res.data
      initDateRangeIfNeeded()
      return true
    }
    return false
  } catch (err) {
    console.error(err)
    if (showLoading) ElMessage.warning('宏观数据加载失败')
    return false
  } finally {
    if (showLoading) loading.value = false
  }
}

let syncPollTimer = null
function clearSyncPoll() {
  if (syncPollTimer) {
    clearInterval(syncPollTimer)
    syncPollTimer = null
  }
}

function startSyncPoll() {
  clearSyncPoll()
  let attempts = 0
  syncPollTimer = setInterval(async () => {
    attempts += 1
    await loadDashboard(false)
    const syncing = rawDashboard.value?.syncInProgress
    if (!syncing && attempts >= 2) {
      clearSyncPoll()
      ElMessage.success('宏观指标同步已完成')
    } else if (attempts >= 15) {
      clearSyncPoll()
    }
  }, 8000)
}

async function refreshDbData() {
  const ok = await loadDashboard(true)
  if (ok) ElMessage.success('已刷新最新库内宏观数据')
}

async function triggerAdminSync() {
  if (!isAdmin.value) return
  syncLoading.value = true
  try {
    const syncRes = await syncMacroData(true, { background: true })
    if (syncRes?.data?.background) {
      ElMessage.info(
        syncRes.data.started === false
          ? '同步任务已在后台运行，页面将自动轮询更新'
          : '已触发后台全量宏观同步，完成后自动刷新',
      )
      startSyncPoll()
    } else {
      await loadDashboard(false)
      ElMessage.success('宏观数据源同步完成')
    }
  } catch (err) {
    ElMessage.warning(err?.response?.data?.detail || err?.message || '触发宏观同步失败')
  } finally {
    syncLoading.value = false
  }
}

useAutoRefresh('MacroData', async (silent = true) => {
  await loadDashboard(!silent)
})

onMounted(() => {
  loadDashboard(true).then(() => {
    if (rawDashboard.value?.syncInProgress && isAdmin.value) {
      startSyncPoll()
    }
  })
})

onBeforeUnmount(() => {
  clearSyncPoll()
})
</script>

<style scoped>
.macro-wb {
  min-height: 100%;
  background: var(--page-bg-color, #f4f6fa);
  color: var(--dash-text-label, var(--text-color-primary, #0f172a));
  font-family: 'Microsoft YaHei', 'PingFang SC', 'Arial', sans-serif;
}
.tabular {
  font-variant-numeric: tabular-nums;
}

/* 顶部工作台标题与时间区 */
.macro-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px 16px;
  padding: 14px 20px;
  background: var(--dash-metric-bg, #ffffff);
  border-bottom: 1px solid var(--dash-grid-divider, #edf2f7);
}
.head-left {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}
.head-icon {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--dash-box-bg, #f7f9fc);
  border: 1px solid var(--dash-grid-border, #e2e8f0);
  color: var(--dash-link, #2563eb);
  flex-shrink: 0;
}
.head-titles {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}
.title-line {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.page-title {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--dash-text-label, #0f172a);
}
.meta-pill,
.update-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 12px;
  background: var(--dash-box-bg, #f7f9fc);
  border: 1px solid var(--dash-grid-border, #e2e8f0);
  color: var(--dash-text-sub, #64748b);
}
.meta-pill .dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--dash-link, #2563eb);
}
.page-sub {
  margin: 0;
  font-size: 12px;
  color: var(--dash-text-sub, #64748b);
}

.head-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.preset-group {
  display: inline-flex;
  border: 1px solid var(--dash-grid-border, #e2e8f0);
  background: var(--dash-tab-bg, #f7f9fc);
  border-radius: 6px;
  overflow: hidden;
}
.preset-btn {
  border: 0;
  background: transparent;
  padding: 4px 10px;
  font-size: 12px;
  color: var(--dash-text-sub, #475569);
  cursor: pointer;
  white-space: nowrap;
}
.preset-btn:hover {
  background: var(--dash-tab-hover, #eef3fa);
}
.preset-btn.on {
  background: var(--dash-link, #2563eb);
  color: #ffffff;
  font-weight: 600;
}
.macro-wb.is-tech .preset-btn.on {
  background: rgba(34, 211, 238, 0.2);
  color: #22d3ee;
}

.date-range-box {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.macro-date-input {
  width: 122px;
}
.range-sep {
  font-size: 12px;
  color: var(--dash-text-sub, #64748b);
}

/* 主内容区（统一 12px 间距与 1px 细线边框） */
.macro-main {
  padding: 14px 20px 28px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

/* ① 4 张核心宏观锚 KPI 卡 */
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}
.kpi-card {
  background: var(--dash-metric-bg, #ffffff);
  border: 1px solid var(--dash-grid-border, #e2e8f0);
  border-radius: 10px;
  padding: 12px 14px;
  box-shadow: var(--dash-panel-shadow);
  cursor: pointer;
  transition: border-color 0.16s, background-color 0.16s;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.kpi-card:hover {
  border-color: var(--dash-grid-border-accent, #cbd5e1);
}
.kpi-card.active {
  border-color: var(--dash-link, #2563eb);
  background: var(--dash-box-bg, #f7f9fc);
}
.kpi-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}
.kpi-title {
  font-size: 12.5px;
  font-weight: 700;
  color: var(--dash-text-label, #0f172a);
}
.kpi-period {
  font-size: 11px;
  color: var(--dash-text-sub, #64748b);
}
.kpi-main {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 8px;
}
.kpi-main-left {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.kpi-main-label {
  font-size: 11px;
  color: var(--dash-text-sub, #64748b);
}
.kpi-main-value {
  font-size: 22px;
  font-weight: 700;
  line-height: 1.15;
  color: var(--dash-number, #0f172a);
}
.kpi-main-right {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
}
.kpi-delta {
  font-size: 11.5px;
  font-weight: 600;
}
.kpi-status-tag {
  font-size: 10.5px;
  padding: 1px 7px;
  border-radius: 10px;
  white-space: nowrap;
  border: 1px solid transparent;
}
.tone-rise { color: var(--color-rise, #d93025); }
.tone-fall { color: var(--color-fall, #0f9960); }
.tone-warn { color: #d97706; }
.tone-neutral { color: var(--dash-text-sub, #64748b); }
.kpi-status-tag.tone-rise {
  background: rgba(217, 48, 37, 0.08);
  border-color: rgba(217, 48, 37, 0.2);
}
.kpi-status-tag.tone-fall {
  background: rgba(15, 153, 96, 0.08);
  border-color: rgba(15, 153, 96, 0.2);
}
.kpi-status-tag.tone-warn {
  background: rgba(217, 119, 6, 0.1);
  border-color: rgba(217, 119, 6, 0.25);
}
.kpi-status-tag.tone-neutral {
  background: var(--dash-tab-bg, #f7f9fc);
  border-color: var(--dash-grid-border, #e2e8f0);
}

.kpi-sub-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
  padding-top: 8px;
  border-top: 1px dashed var(--dash-grid-divider, #edf2f7);
}
.kpi-sub-item {
  display: flex;
  flex-direction: column;
  gap: 1px;
  min-width: 0;
}
.sub-k {
  font-size: 10.5px;
  color: var(--dash-text-sub, #64748b);
}
.sub-v {
  font-size: 12px;
  font-weight: 600;
  color: var(--dash-text-label, #0f172a);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.sub-rank {
  font-style: normal;
  font-size: 10px;
  font-weight: 500;
  color: var(--dash-link, #2563eb);
  margin-left: 3px;
}

/* ② 维度导航条 */
.dim-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 12px;
  padding: 6px 12px;
  background: var(--dash-metric-bg, #ffffff);
  border: 1px solid var(--dash-grid-border, #e2e8f0);
  border-radius: 8px;
}
.dim-tabs {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
}
.dim-tab {
  border: 1px solid var(--dash-grid-border, #e2e8f0);
  background: var(--dash-tab-bg, #f7f9fc);
  color: var(--dash-text-sub, #475569);
  border-radius: 14px;
  padding: 4px 12px;
  font-size: 12.5px;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  white-space: nowrap;
}
.dim-tab:hover {
  background: var(--dash-tab-hover, #eef3fa);
}
.dim-tab.on {
  border-color: var(--dash-link, #2563eb);
  background: var(--el-color-primary-light-9, #eff6ff);
  color: var(--dash-link, #2563eb);
  font-weight: 600;
}
.macro-wb.is-tech .dim-tab.on {
  background: rgba(34, 211, 238, 0.14);
  border-color: rgba(34, 211, 238, 0.45);
  color: #22d3ee;
}
.dim-cnt {
  font-size: 10.5px;
  opacity: 0.78;
}
.dim-hint {
  font-size: 11.5px;
  color: var(--dash-text-sub, #64748b);
}

/* ③ 维度区块与双列图表卡 */
.macro-section {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.section-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.section-title-wrap {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.sec-bar {
  width: 3px;
  height: 14px;
  border-radius: 2px;
  background: var(--dash-link, #2563eb);
}
.sec-title {
  margin: 0;
  font-size: 14.5px;
  font-weight: 700;
  color: var(--dash-text-label, #0f172a);
}
.sec-desc {
  font-size: 12px;
  color: var(--dash-text-sub, #64748b);
}

.charts-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}
.chart-card {
  background: var(--dash-metric-bg, #ffffff);
  border: 1px solid var(--dash-grid-border, #e2e8f0);
  border-radius: 10px;
  padding: 12px 14px 10px;
  box-shadow: var(--dash-panel-shadow);
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
}
.chart-card.span-2 {
  grid-column: span 2;
}
.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px 10px;
  padding-bottom: 6px;
  border-bottom: 1px solid var(--dash-grid-divider, #edf2f7);
}
.panel-title-wrap {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}
.panel-title {
  font-size: 13.5px;
  font-weight: 700;
  color: var(--dash-text-label, #0f172a);
}
.freq-tag,
.derived-tag {
  font-size: 10px;
  padding: 1px 6px;
  border-radius: 4px;
  white-space: nowrap;
}
.freq-tag {
  background: var(--dash-tab-bg, #f7f9fc);
  color: var(--dash-text-sub, #64748b);
  border: 1px solid var(--dash-grid-border, #e2e8f0);
}
.derived-tag {
  background: rgba(124, 58, 237, 0.1);
  color: #7c3aed;
  border: 1px solid rgba(124, 58, 237, 0.25);
}
.macro-wb.is-tech .derived-tag {
  color: #c4b5fd;
  border-color: rgba(167, 139, 250, 0.35);
}

.panel-right {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.latest-val {
  font-size: 12px;
  font-weight: 600;
  color: var(--dash-text-label, #0f172a);
}
.rank-badge {
  font-size: 10.5px;
  padding: 1px 7px;
  border-radius: 10px;
  border: 1px solid var(--dash-grid-border, #e2e8f0);
  background: var(--dash-box-bg, #f7f9fc);
  color: var(--dash-text-sub, #475569);
}
.rank-badge.rank-high {
  color: var(--color-rise, #d93025);
  border-color: rgba(217, 48, 37, 0.25);
  background: rgba(217, 48, 37, 0.08);
}
.rank-badge.rank-low {
  color: var(--color-fall, #0f9960);
  border-color: rgba(15, 153, 96, 0.25);
  background: rgba(15, 153, 96, 0.08);
}

.mini-seg {
  display: inline-flex;
  border: 1px solid var(--dash-grid-border, #e2e8f0);
  border-radius: 6px;
  overflow: hidden;
}
.mini-seg button {
  border: 0;
  background: var(--dash-tab-bg, #f7f9fc);
  color: var(--dash-text-sub, #475569);
  padding: 2px 8px;
  font-size: 11px;
  cursor: pointer;
}
.mini-seg button.on {
  background: var(--dash-link, #2563eb);
  color: #ffffff;
  font-weight: 600;
}
.macro-wb.is-tech .mini-seg button.on {
  background: rgba(34, 211, 238, 0.2);
  color: #22d3ee;
}

.panel-body {
  min-height: 268px;
}
.chart-empty {
  height: 268px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12.5px;
  color: var(--dash-text-sub, #64748b);
  background: var(--dash-box-bg, #f7f9fc);
  border: 1px dashed var(--dash-grid-border, #e2e8f0);
  border-radius: 8px;
}

@media (max-width: 1280px) {
  .kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 960px) {
  .macro-head {
    padding: 12px;
  }
  .macro-main {
    padding: 12px;
  }
  .kpi-grid,
  .charts-grid {
    grid-template-columns: 1fr;
  }
  .chart-card.span-2 {
    grid-column: span 1;
  }
}
</style>
