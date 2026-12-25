<template>
  <div class="cycle-index-page">
    <header class="page-header">
      <div class="title-group">
        <h1 class="page-title">指数周期</h1>
        <p class="page-sub">全市场均价与核心指数阶段对照 · 日K来自既有指数接口</p>
      </div>
      <div class="header-right">
        <span v-if="!dateMismatch" class="date-flag num">数据截至 {{ alignedDate || '--' }}</span>
        <div v-else class="date-flag date-split num">
          <span>各指数日期</span>
          <span v-for="item in indexDateFlags" :key="item.key">{{ item.name }} {{ item.date || '--' }}</span>
        </div>
        <div class="segmented" role="group" aria-label="K线周期">
          <button
            v-for="opt in monthOptions"
            :key="opt.value"
            type="button"
            :class="{ active: months === opt.value }"
            @click="changeMonths(opt.value)"
          >{{ opt.label }}</button>
        </div>
        <button
          type="button"
          class="icon-btn"
          :class="{ loading }"
          :disabled="loading"
          title="刷新"
          aria-label="刷新指数周期"
          @click="fetchCoreIndices"
        >↻</button>
      </div>
    </header>

    <div v-if="dateMismatch" class="date-mismatch">
      各指数最新交易日不一致，对照时请以各卡片和图表上的日期为准。
    </div>

    <section class="kpi-row">
      <button
        v-for="card in kpiCards"
        :key="card.key"
        type="button"
        class="kpi-card"
        :class="{ active: activeKey === card.key, failed: card.failed }"
        @click="focusChart(card.key)"
      >
        <div class="kpi-label">{{ card.name }}</div>
        <div class="kpi-value num" :class="card.tone">{{ card.closeText }}</div>
        <div class="kpi-meta num">
          <span :class="card.tone">{{ card.chgText }}</span>
          <span>{{ card.date || '--' }}</span>
        </div>
      </button>
    </section>

    <section :id="'chart-a_avg'" class="overview-panel" :class="{ focused: activeKey === 'a_avg' }">
      <div class="overview-header">
        <div>
          <h2 class="panel-title">A股平均价格</h2>
          <p class="panel-sub">全市场高开低收均价与量能</p>
        </div>
        <div v-if="latestAvg" class="header-stats">
          <span class="stat-pill">开 {{ latestAvg.open }}</span>
          <span class="stat-pill rise">高 {{ latestAvg.high }}</span>
          <span class="stat-pill fall">低 {{ latestAvg.low }}</span>
          <span class="stat-pill">量 {{ formatVol(latestAvg.vol) }}</span>
        </div>
      </div>
      <div class="main-chart-body">
        <AShareAvgPrice v-if="data_a_avg.length" :data="data_a_avg" class="main-chart-wrap" />
        <div v-else class="empty-band">
          <span>{{ chartState.a_avg }}</span>
          <button v-if="errors.a_avg" type="button" class="retry-btn" @click="fetchOne('a_avg')">重试</button>
        </div>
      </div>
    </section>

    <div class="indices-grid">
      <section
        v-for="item in miniCharts"
        :id="`chart-${item.key}`"
        :key="item.key"
        class="grid-card"
        :class="{ focused: activeKey === item.key }"
      >
        <div class="grid-card-head">
          <h3 class="grid-card-title">{{ item.name }}</h3>
          <span class="grid-card-chg num" :class="snapshotTone(item.key)">
            {{ snapshotText(item.key) }}
            <small>{{ snapshotDate(item.key) }}</small>
          </span>
        </div>
        <component
          :is="item.comp"
          v-if="chartData[item.key].length"
          :data="chartData[item.key]"
          class="mini-chart-wrap"
        />
        <div v-else class="mini-empty">
          <span>{{ chartState[item.key] }}</span>
          <button v-if="errors[item.key]" type="button" class="retry-btn" @click="fetchOne(item.key)">重试</button>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onActivated, onBeforeUnmount, nextTick } from 'vue'
import { getIndexKline } from '@/api/cycleIndex'

import AShareAvgPrice from './cycle-tabs/AShareAvgPrice.vue'
import ShanghaiIndex from './cycle-tabs/ShanghaiIndex.vue'
import ShenzhenIndex from './cycle-tabs/ShenzhenIndex.vue'
import StarMarketIndex from './cycle-tabs/StarMarketIndex.vue'
import Star50Index from './cycle-tabs/Star50Index.vue'

const monthOptions = [
  { value: 1, label: '近1月' },
  { value: 3, label: '近3月' },
  { value: 6, label: '近6月' },
  { value: 12, label: '近1年' },
]

const INDEX_META = [
  { key: 'a_avg', name: 'A股均价', code: '800005' },
  { key: 'sh', name: '上证指数', code: 'sh000001' },
  { key: 'sz', name: '深成指数', code: 'sz399001' },
  { key: 'kc', name: '科创综指', code: 'sh000046' },
  { key: 'kc50', name: '科创50', code: 'sh000688' },
]

const months = ref(3)
const loading = ref(false)
const activeKey = ref('a_avg')

const data_a_avg = ref([])
const data_sh000001 = ref([])
const data_sz399001 = ref([])
const data_kc_index = ref([])
const data_sh000688 = ref([])

const errors = ref({ a_avg: '', sh: '', sz: '', kc: '', kc50: '' })
const loaded = ref({ a_avg: false, sh: false, sz: false, kc: false, kc50: false })

const chartData = computed(() => ({
  sh: data_sh000001.value,
  sz: data_sz399001.value,
  kc: data_kc_index.value,
  kc50: data_sh000688.value,
}))

const miniCharts = [
  { key: 'sh', name: '上证指数', comp: ShanghaiIndex },
  { key: 'sz', name: '深成指数', comp: ShenzhenIndex },
  { key: 'kc', name: '科创综指', comp: StarMarketIndex },
  { key: 'kc50', name: '科创50', comp: Star50Index },
]

const seriesMap = {
  a_avg: data_a_avg,
  sh: data_sh000001,
  sz: data_sz399001,
  kc: data_kc_index,
  kc50: data_sh000688,
}

const snapshotOf = (rows) => {
  if (!rows || !rows.length) return null
  const last = rows[rows.length - 1]
  const prev = rows.length > 1 ? rows[rows.length - 2] : null
  const close = Number(last.close) || 0
  const prevClose = prev ? (Number(prev.close) || close) : (Number(last.open) || close)
  const chgPct = prevClose > 0 ? ((close - prevClose) / prevClose) * 100 : 0
  return {
    date: last.date || '',
    open: (Number(last.open) || 0).toFixed(2),
    close: close.toFixed(2),
    high: (Number(last.high) || 0).toFixed(2),
    low: (Number(last.low) || 0).toFixed(2),
    vol: last.vol || last.volume || 0,
    chgPct,
  }
}

const latestAvg = computed(() => snapshotOf(data_a_avg.value))

const indexDateFlags = computed(() => INDEX_META.map((meta) => ({
  key: meta.key,
  name: meta.name,
  date: snapshotOf(seriesMap[meta.key].value)?.date || '',
})))

const knownDates = computed(() => [...new Set(indexDateFlags.value.map((item) => item.date).filter(Boolean))])
const alignedDate = computed(() => (knownDates.value.length === 1 ? knownDates.value[0] : ''))
const dateMismatch = computed(() => knownDates.value.length > 1)

const toneOf = (chg) => (chg > 0 ? 'rise' : chg < 0 ? 'fall' : '')

const kpiCards = computed(() => INDEX_META.map((meta) => {
  const snap = snapshotOf(seriesMap[meta.key].value)
  const failed = !!errors.value[meta.key]
  return {
    key: meta.key,
    name: meta.name,
    failed,
    date: snap?.date || '',
    closeText: snap ? snap.close : (failed ? '失败' : '--'),
    chgText: snap ? `${snap.chgPct > 0 ? '+' : ''}${snap.chgPct.toFixed(2)}%` : (failed ? '点击重试' : '暂无'),
    tone: snap ? toneOf(snap.chgPct) : '',
  }
}))

const chartState = computed(() => {
  const state = {}
  INDEX_META.forEach((meta) => {
    if (errors.value[meta.key]) state[meta.key] = `${meta.name}获取失败`
    else if (!loaded.value[meta.key] || loading.value) state[meta.key] = '加载中...'
    else state[meta.key] = '该指数暂无K线'
  })
  return state
})

const snapshotText = (key) => {
  const snap = snapshotOf(seriesMap[key].value)
  if (!snap) return errors.value[key] ? '失败' : '--'
  return `${snap.close}  ${snap.chgPct > 0 ? '+' : ''}${snap.chgPct.toFixed(2)}%`
}

const snapshotDate = (key) => snapshotOf(seriesMap[key].value)?.date || '--'

const snapshotTone = (key) => {
  const snap = snapshotOf(seriesMap[key].value)
  return snap ? toneOf(snap.chgPct) : ''
}

const formatVol = (val) => {
  if (!val) return '0 股'
  if (val >= 1e8) return `${(val / 1e8).toFixed(2)} 亿股`
  if (val >= 1e4) return `${(val / 1e4).toFixed(2)} 万股`
  return `${val} 股`
}

const assignSeries = (key, rows) => {
  seriesMap[key].value = Array.isArray(rows) ? rows : []
}

const fetchOne = async (key) => {
  const meta = INDEX_META.find((item) => item.key === key)
  if (!meta) return
  errors.value[key] = ''
  try {
    const res = await getIndexKline(meta.code, months.value)
    if (res?.success && Array.isArray(res.data)) {
      assignSeries(key, res.data)
    } else {
      assignSeries(key, [])
      errors.value[key] = res?.message || '获取失败'
    }
  } catch (e) {
    assignSeries(key, [])
    errors.value[key] = e?.message || '获取失败'
  } finally {
    loaded.value[key] = true
  }
}

const fetchCoreIndices = async () => {
  loading.value = true
  await Promise.all(INDEX_META.map((meta) => fetchOne(meta.key)))
  loading.value = false
  nextTick(() => window.dispatchEvent(new Event('resize-echarts')))
}

const changeMonths = (value) => {
  if (months.value === value) return
  months.value = value
  fetchCoreIndices()
}

const focusChart = (key) => {
  activeKey.value = key
  if (errors.value[key]) fetchOne(key)
  const el = document.getElementById(`chart-${key}`)
  if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' })
}

let resizeTimeout
const handleResize = () => {
  clearTimeout(resizeTimeout)
  resizeTimeout = setTimeout(() => {
    window.dispatchEvent(new Event('resize-echarts'))
  }, 100)
}

onMounted(() => {
  fetchCoreIndices()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
})

onActivated(() => {
  nextTick(() => window.dispatchEvent(new Event('resize')))
})
</script>

<style scoped>
.cycle-index-page {
  padding: 20px 24px 32px;
  min-height: 100%;
  height: auto;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.cycle-index-page > * {
  flex-shrink: 0;
}

.page-header,
.overview-panel,
.grid-card,
.kpi-card {
  background: var(--card-bg-color);
  border: 1px solid var(--dash-grid-border, #e5e9f2);
  border-radius: 12px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 16px;
  padding: 16px 18px;
  flex-wrap: wrap;
}

.page-title {
  margin: 0;
  font-size: 22px;
  font-weight: 700;
}

.page-sub,
.panel-sub {
  margin: 4px 0 0;
  color: var(--dash-text-label, #64748b);
  font-size: 12px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.date-flag {
  color: var(--dash-text-label, #64748b);
  font-size: 12px;
}

.date-split {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  max-width: 520px;
  justify-content: flex-end;
}

.date-mismatch {
  padding: 10px 14px;
  border-radius: 10px;
  border: 1px solid rgba(230, 162, 60, 0.4);
  background: rgba(230, 162, 60, 0.1);
  color: #b88230;
  font-size: 13px;
}

.segmented {
  display: inline-flex;
  padding: 3px;
  border-radius: 8px;
  background: var(--dash-box-bg, #f8fafc);
  border: 1px solid var(--dash-grid-border, #e5e9f2);
}

.segmented button,
.icon-btn,
.retry-btn {
  border: 0;
  background: transparent;
  color: var(--text-color-primary);
  cursor: pointer;
}

.segmented button {
  height: 28px;
  padding: 0 10px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 600;
}

.segmented button.active {
  background: var(--dash-link, #3b71ff);
  color: #fff;
}

.icon-btn {
  width: 32px;
  height: 32px;
  border-radius: 8px;
  border: 1px solid var(--dash-grid-border, #e5e9f2);
  font-size: 16px;
}

.icon-btn.loading {
  opacity: 0.6;
}

.kpi-row {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
}

.kpi-card {
  text-align: left;
  padding: 12px 14px;
  cursor: pointer;
}

.kpi-card.active,
.overview-panel.focused,
.grid-card.focused {
  border-color: var(--dash-link, #3b71ff);
}

.kpi-card.failed {
  border-color: rgba(239, 68, 68, 0.45);
}

.kpi-label {
  font-size: 12px;
  color: var(--dash-text-label, #64748b);
}

.kpi-value {
  margin-top: 6px;
  font-size: 22px;
  font-weight: 800;
}

.kpi-meta {
  margin-top: 4px;
  display: flex;
  justify-content: space-between;
  gap: 8px;
  font-size: 12px;
  color: var(--dash-text-label, #64748b);
}

.overview-panel {
  overflow: hidden;
  min-height: 480px;
}

.overview-header,
.grid-card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  border-bottom: 1px solid var(--dash-grid-border, #e5e9f2);
}

.panel-title,
.grid-card-title {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
}

.grid-card-chg small {
  display: block;
  margin-top: 2px;
  font-size: 11px;
  font-weight: 500;
  color: var(--dash-text-label, #64748b);
  text-align: right;
}

.header-stats {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.stat-pill {
  font-size: 12px;
  padding: 4px 8px;
  border-radius: 999px;
  background: var(--dash-box-bg, #f8fafc);
}

.main-chart-body {
  height: 420px;
  padding: 12px 16px 16px;
}

.main-chart-wrap,
.mini-chart-wrap {
  width: 100%;
  height: 100%;
}

.indices-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.grid-card {
  height: 380px;
  display: flex;
  flex-direction: column;
}

.mini-chart-wrap {
  flex: 1;
  min-height: 0;
  padding: 8px 12px 12px;
}

.empty-band,
.mini-empty {
  flex: 1;
  min-height: 180px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  color: var(--dash-text-label, #64748b);
}

.retry-btn {
  padding: 4px 10px;
  border-radius: 6px;
  background: var(--dash-link, #3b71ff);
  color: #fff;
}

.num { font-variant-numeric: tabular-nums; }
.rise { color: var(--color-rise, #d93025); }
.fall { color: var(--color-fall, #0f9960); }

@media (max-width: 1100px) {
  .kpi-row { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .indices-grid { grid-template-columns: 1fr; }
}
</style>
