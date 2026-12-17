<template>
  <div class="nt-research-page">
    <!-- 顶部标题与复盘日控制 -->
    <header class="nt-header">
      <div class="nt-head-left">
        <div class="nt-title-row">
          <h1>国家队动向</h1>
          <el-tag size="small" type="success" effect="plain">实盘研究版 · 真实行情与披露</el-tag>
          <span class="nt-meta-chip" v-if="meta">业务日 <b>{{ currentDateLabel }}</b></span>
          <el-tooltip
            v-if="meta?.intradayStatus"
            :content="meta.intradayStatus.note"
            placement="bottom"
          >
            <el-tag size="small" type="warning" effect="plain">
              盘中行情 {{ meta.intradayStatus.tradeDate }}{{ meta.intradayStatus.quoteTime ? ` ${meta.intradayStatus.quoteTime}` : '' }} · 份额待盘后披露
            </el-tag>
          </el-tooltip>
          <span class="nt-meta-chip" v-if="meta">样本 {{ meta.totalFunds }} 只宽基</span>
        </div>
        <p class="nt-subtitle">识别护盘指纹，核对公开持仓，验证历史共振信号</p>
      </div>

      <div class="nt-head-tools">
        <span class="nt-tool-label">复盘日</span>
        <el-select v-model="state.t" size="small" style="width: 136px" @change="onDateChange">
          <el-option v-for="opt in reversedDateOptions" :key="opt.value" :label="opt.label" :value="opt.value" />
        </el-select>
        <el-button size="small" @click="openDictionary('method')">数据口径</el-button>
        <el-button size="small" type="primary" @click="handleStartReview">生成复盘</el-button>
      </div>
    </header>

    <!-- 吸顶 6 大研究 Tab -->
    <nav class="nt-tabs" role="tablist">
      <button
        v-for="tab in TABS"
        :key="tab.key"
        type="button"
        role="tab"
        :aria-selected="state.page === tab.key"
        class="nt-tab-btn"
        :class="{ active: state.page === tab.key }"
        @click="switchTab(tab.key)"
      >
        <span>{{ tab.label }}</span>
        <span v-if="!ACTIVE_TABS.has(tab.key)" class="nt-tab-wip">待确认</span>
      </button>
    </nav>

    <!-- 跨模块上下文联动条 -->
    <div v-if="contextChips.length" class="nt-context-bar">
      <div class="nt-context-info">
        <span>当前上下文：<b>{{ contextChips.join(' · ') }}</b></span>
        <el-tag size="small" type="primary" effect="plain">跨模块联动</el-tag>
      </div>
      <el-button size="small" @click="clearContext">清除关联筛选</el-button>
    </div>

    <!-- 主内容区 -->
    <main class="nt-workspace">
      <NtOverviewTab
        v-if="state.page === 'overview'"
        :data="overviewData"
        :indices="meta?.indices || []"
        :range-days="state.range"
        :selected-idx="state.idx"
        :loading="loading"
        @update:range-days="onRangeChange"
        @update:selected-idx="onIdxChange"
        @go-tab="goTabWithContext"
        @open-signal="openDetail('signal', $event)"
        @open-etf="openDetail('etf', $event)"
        @open-intraday="openDetail('intraday', 'all')"
        @start-review="handleStartReview"
      />

      <NtEtfTab
        v-else-if="state.page === 'etf'"
        :data="etfData"
        :indices="meta?.indices || []"
        :range-days="state.range"
        :selected-idx="state.idx"
        :selected-style="state.style"
        :selected-dir="state.dir"
        :query="state.query"
        :sort-key="state.sort"
        :sort-asc="state.asc"
        :compare-codes="state.compare"
        :loading="loading"
        @update:range-days="onRangeChange"
        @update:selected-idx="onIdxChange"
        @update:selected-style="(v) => { state.style = v; loadActiveTab() }"
        @update:selected-dir="(v) => { state.dir = v; loadActiveTab() }"
        @update:query="(v) => { state.query = v; loadActiveTab() }"
        @reset-filters="clearContext"
        @sort-change="onSortEtf"
        @toggle-compare="toggleCompare"
        @clear-compare="clearCompare"
        @heat-click="onHeatClick"
        @open-etf="openDetail('etf', $event)"
        @open-method="openDictionary('method')"
        @go-tab="goTabWithContext"
        @export-csv="exportEtfCsv"
      />

      <NtHoldingsTab
        v-else-if="state.page === 'institutions' || state.page === 'stocks'"
        :kind="state.page === 'institutions' ? 'etf' : 'stock'"
        :data="holdingsData"
        :indices="meta?.indices || []"
        :insts="meta?.insts || []"
        :selected-period="holdingsData?.period?.id || state.period"
        :selected-inst="state.inst"
        :selected-change="state.change"
        :selected-idx="state.idx"
        :selected-industry="state.industry"
        :query="state.query"
        :loading="loading"
        @update:period="(v) => { state.period = v; loadActiveTab() }"
        @update:inst="(v) => { state.inst = v; loadActiveTab() }"
        @update:change="(v) => { state.change = v; loadActiveTab() }"
        @update:idx="onIdxChange"
        @update:industry="(v) => { state.industry = v; loadActiveTab() }"
        @update:query="(v) => { state.query = v; loadActiveTab() }"
        @reset-filters="clearContext"
        @open-holding="openDetail('holding', $event)"
        @open-common="openDetail('common', $event)"
        @open-holding-method="openDictionary('holdingMethod')"
      />

      <NtSignalsTab
        v-else-if="state.page === 'signals'"
        :data="signalsData"
        :indices="meta?.indices || []"
        :range-days="state.range"
        :signal-scope="state.signalScope"
        :selected-idx="state.idx"
        :selected-signal="state.signal"
        :watched-set="watchedSet"
        :loading="loading"
        @update:range-days="onRangeChange"
        @update:signal-scope="(v) => { state.signalScope = v; loadActiveTab() }"
        @update:selected-idx="onIdxChange"
        @update:selected-signal="(v) => { state.signal = v; loadActiveTab() }"
        @open-rules="openDictionary('rules')"
        @reset-filters="clearContext"
        @open-signal="openDetail('signal', $event)"
      />

      <NtEventsTab
        v-else-if="state.page === 'events'"
        :data="eventsData"
        :review-override="reviewOverride"
        :full-report="state.report"
        :indices="meta?.indices || []"
        :selected-idx="state.idx"
        :selected-event-type="state.event"
        :loading="loading"
        :review-loading="reviewLoading"
        @update:selected-idx="onIdxChange"
        @update:selected-event-type="(v) => { state.event = v; state.eventId = null; loadActiveTab() }"
        @update:event-id="(v) => { state.eventId = v; loadActiveTab() }"
        @reset-filters="clearContext"
        @generate-review="handleGenerateReview"
        @export-review="exportReviewTxt"
        @open-event="openDetail('event', $event)"
        @open-signal="openDetail('signal', $event)"
        @go-tab="goTabWithContext"
      />
    </main>

    <!-- 底部合规声明 -->
    <footer class="nt-compliance-foot">
      数据说明：ETF 份额源自上交所/深交所每日公开披露，日频成交额与指数行情源自公开市场数据源，机构与个股持仓源自证监会基金定期报告及上市公司季/年报并严格按真实公告披露日过滤；无法核实或缺失字段均以 — 显示，不做估算填充。注：以上研判与 AI 复盘内容仅供投研参考，不构成任何投资建议。
    </footer>

    <!-- 右侧详情与口径字典抽屉 -->
    <NtDetailDrawer
      :visible="drawerVisible"
      :detail="drawerDetail"
      :watched="isCurrentSignalWatched"
      :refresh-loading="drawerRefreshLoading"
      @close="drawerVisible = false"
      @step="stepDrawer"
      @refresh="refreshCurrentDetail"
      @open-etf="openDetail('etf', $event)"
      @open-signal="openDetail('signal', $event)"
      @open-holding="openDetail('holding', $event)"
      @toggle-watch="toggleWatch"
      @jump="goTabWithContext"
    />
  </div>
</template>

<script setup>
import { reactive, ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import NtOverviewTab from '@/components/national-team-research/NtOverviewTab.vue'
import NtEtfTab from '@/components/national-team-research/NtEtfTab.vue'
import NtHoldingsTab from '@/components/national-team-research/NtHoldingsTab.vue'
import NtSignalsTab from '@/components/national-team-research/NtSignalsTab.vue'
import NtEventsTab from '@/components/national-team-research/NtEventsTab.vue'
import NtDetailDrawer from '@/components/national-team-research/NtDetailDrawer.vue'
import {
  generateNationalTeamResearchReview,
  getNationalTeamResearchDetail,
  getNationalTeamResearchEtf,
  getNationalTeamResearchEvents,
  getNationalTeamResearchHoldings,
  getNationalTeamResearchMeta,
  getNationalTeamResearchOverview,
  getNationalTeamResearchSignals,
} from '@/api/nationalTeamResearch'

const TABS = [
  { key: 'overview', label: '总览' },
  { key: 'etf', label: 'ETF 资金' },
  { key: 'institutions', label: '机构持仓' },
  { key: 'stocks', label: '个股持仓' },
  { key: 'signals', label: '异常信号' },
  { key: 'events', label: '历史事件 / AI 复盘' },
]

const ACTIVE_TABS = new Set(['overview', 'etf', 'institutions', 'stocks', 'signals', 'events'])

const meta = ref(null)
const overviewData = ref(null)
const etfData = ref(null)
const holdingsData = ref(null)
const signalsData = ref(null)
const eventsData = ref(null)
const reviewOverride = ref(null)
const loading = ref(false)
const reviewLoading = ref(false)
const drawerVisible = ref(false)
const drawerDetail = ref(null)
const watchedSet = ref(new Set())

const state = reactive({
  page: 'overview',
  t: 0,
  range: 20,
  idx: '全部',
  style: '全部',
  code: '',
  query: '',
  dir: '全部',
  sort: 'flow',
  asc: false,
  compare: ['510300', '588080'],
  period: '',
  inst: '全部',
  change: '全部',
  industry: '全部',
  signal: '全部',
  signalScope: '当日',
  event: '全部',
  eventId: null,
  report: false,
})

const reversedDateOptions = computed(() => {
  const dates = meta.value?.dates || []
  return dates
    .map((d, idx) => ({ label: d, value: idx }))
    .reverse()
})

const currentDateLabel = computed(() => meta.value?.dates?.[state.t] || '—')
const activeTabLabel = computed(() => TABS.find((t) => t.key === state.page)?.label || '')

const contextChips = computed(() =>
  [
    state.idx !== '全部' ? `指数 ${state.idx}` : '',
    state.style !== '全部' ? `风格 ${state.style}` : '',
    state.industry !== '全部' ? `行业 ${state.industry}` : '',
    state.inst !== '全部' ? `机构 ${state.inst}` : '',
    state.change !== '全部' ? `变化 ${state.change}` : '',
    state.code ? `ETF ${state.code}` : '',
    state.query ? `搜索 ${state.query}` : '',
    state.signal !== '全部' ? `信号 ${state.signal}` : '',
  ].filter(Boolean)
)

const isCurrentSignalWatched = computed(() => {
  if (drawerDetail.value?.type !== 'signal') return false
  return watchedSet.value.has(drawerDetail.value.data?.id)
})

let activeRequest = 0
const loadActiveTab = async () => {
  const requestId = ++activeRequest
  if (!ACTIVE_TABS.has(state.page)) return
  loading.value = true
  try {
    if (state.page === 'overview') {
      const res = await getNationalTeamResearchOverview({
        t: state.t,
        range: state.range,
        idx: state.idx,
        style: state.style,
        code: state.code,
        query: state.query,
        signal: state.signal,
      })
      if (requestId !== activeRequest) return
      overviewData.value = res?.data || null
    } else if (state.page === 'etf') {
      const res = await getNationalTeamResearchEtf({
        t: state.t,
        range: state.range,
        idx: state.idx,
        style: state.style,
        code: state.code,
        query: state.query,
        dir: state.dir,
        sort: state.sort,
        asc: state.asc,
        compareCodes: state.compare,
      })
      if (requestId !== activeRequest) return
      etfData.value = res?.data || null
    } else if (state.page === 'institutions' || state.page === 'stocks') {
      const kind = state.page === 'institutions' ? 'etf' : 'stock'
      const res = await getNationalTeamResearchHoldings(kind, {
        t: state.t,
        period: state.period,
        inst: state.inst,
        change: state.change,
        idx: state.idx,
        industry: state.industry,
        code: state.code,
        query: state.query,
      })
      if (requestId !== activeRequest) return
      holdingsData.value = res?.data || null

    } else if (state.page === 'signals') {
      const res = await getNationalTeamResearchSignals({
        t: state.t,
        range: state.range,
        idx: state.idx,
        style: state.style,
        code: state.code,
        query: state.query,
        signal: state.signal,
        signalScope: state.signalScope,
      })
      if (requestId !== activeRequest) return
      signalsData.value = res?.data || null
    } else if (state.page === 'events') {
      const res = await getNationalTeamResearchEvents({
        t: state.t,
        range: state.range,
        idx: state.idx,
        style: state.style,
        code: state.code,
        query: state.query,
        event: state.event,
        eventId: state.eventId,
        fullReport: state.report,
      })
      if (requestId !== activeRequest) return
      eventsData.value = res?.data || null
    }
  } catch (err) {
    if (requestId === activeRequest) ElMessage.error(err?.message || '加载国家队研究数据失败')
  } finally {
    if (requestId === activeRequest) loading.value = false
  }
}

const initMeta = async () => {
  const res = await getNationalTeamResearchMeta()
  meta.value = res?.data || null
  if (meta.value) {
    state.t = meta.value.latestIndex
  }
  await loadActiveTab()
}

const onDateChange = () => {
  state.eventId = null
  state.report = false
  reviewOverride.value = null
  drawerVisible.value = false
  loadActiveTab()
}

const onRangeChange = (r) => {
  state.range = r
  state.report = false
  reviewOverride.value = null
  loadActiveTab()
}

const onIdxChange = (idx) => {
  state.idx = idx
  state.code = ''
  state.report = false
  reviewOverride.value = null
  loadActiveTab()
}

const clearContext = () => {
  state.idx = '全部'
  state.style = '全部'
  state.code = ''
  state.query = ''
  state.dir = '全部'
  state.inst = '全部'
  state.change = '全部'
  state.industry = '全部'
  state.signal = '全部'
  state.event = '全部'
  state.eventId = null
  state.report = false
  reviewOverride.value = null
  loadActiveTab()
}

const switchTab = (key) => {
  const prevPage = state.page
  state.page = key
  if (key !== 'etf') state.dir = '全部'
  if (key !== 'signals' && key !== 'overview') state.signal = '全部'
  if ((key === 'institutions' || key === 'stocks') && prevPage !== key) {
    state.period = ''
  }
  drawerVisible.value = false
  loadActiveTab()
}

const goTabWithContext = (tabKey, ctx = {}) => {
  Object.assign(state, ctx)
  switchTab(tabKey)
}

const onSortEtf = (key) => {
  state.asc = state.sort === key ? !state.asc : false
  state.sort = key
  loadActiveTab()
}

const toggleCompare = (code, checked) => {
  if (checked && state.compare.length >= 4) {
    ElMessage.warning('最多同时对比 4 只 ETF')
    return
  }
  if (checked && !state.compare.includes(code)) {
    state.compare = [...state.compare, code]
  } else if (!checked) {
    state.compare = state.compare.filter((c) => c !== code)
  }
  loadActiveTab()
}

const clearCompare = () => {
  state.compare = []
  loadActiveTab()
}

const onHeatClick = (idx, t) => {
  state.idx = idx
  state.code = ''
  state.t = t
  drawerVisible.value = false
  loadActiveTab()
}

const exportEtfCsv = () => {
  const rows = etfData.value?.rows || []
  const header = ['数据性质', '日期', '代码', 'ETF', '指数', '风格组', '总份额(亿份)', '变化(亿份)', '变化率%', '估算(亿元)', '资金数据状态', '成交额(亿元)', '量比(20日)', '量比有效交易日', '折溢价%', '折溢价来源', '区间累计(亿元)']
  const lines = [
    header,
    ...rows.map((r) => [
      '真实归档',
      currentDateLabel.value,
      r.code,
      r.name,
      r.idx,
      r.style,
      r.shares,
      r.delta,
      r.rate,
      r.flow,
      { verified: '已核验', missing_shares: '缺当日份额', missing_previous_shares: '缺前一交易日份额', missing_nav: '缺当日净值', needs_review: '待核验', legacy: '历史来源待核验' }[r.flowStatus],
      r.turnover,
      r.volRatio,
      r.volSamples,
      r.premium,
      r.premiumSource === 'nav' ? '收盘价 / NAV' : r.premiumSource === 'iopv' ? 'IOPV' : '',
      r.cumulative,
    ]),
  ]
  const csv = '\ufeff' + lines.map((arr) => arr.map((v) => `"${String(v ?? '').replaceAll('"', '""')}"`).join(',')).join('\n')
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  const a = document.createElement('a')
  a.href = url
  a.download = `ETF资金_研究_${currentDateLabel.value}.csv`
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

const drawerRefreshLoading = ref(false)
const lastDetailTarget = ref({ type: '', id: '' })

const openDetail = async (type, id, { refresh = false } = {}) => {
  try {
    const res = await getNationalTeamResearchDetail(type, id, {
      t: state.t,
      range: state.range,
      idx: state.idx,
      style: state.style,
      code: state.code,
      query: state.query,
      period: state.period,
      inst: state.inst,
      change: state.change,
      industry: state.industry,
      event: state.event,
      signal: state.signal,
      signalScope: state.signalScope,
      refresh,
    })
    if (!res?.data) return
    lastDetailTarget.value = { type, id }
    drawerDetail.value = res.data
    drawerVisible.value = true
  } catch (err) {
    ElMessage.error(err?.message || '加载详情失败')
  }
}

const refreshCurrentDetail = async () => {
  const { type, id } = lastDetailTarget.value
  if (!type || !id) return
  drawerRefreshLoading.value = true
  try {
    await openDetail(type, id, { refresh: true })
    ElMessage.success('已更新盘中实时行情')
  } finally {
    drawerRefreshLoading.value = false
  }
}

const openDictionary = (kind) => openDetail('dict', kind)

const stepDrawer = (delta) => {
  const list = drawerDetail.value?.list || []
  const idx = drawerDetail.value?.index ?? -1
  const nextIdx = idx + delta
  if (nextIdx < 0 || nextIdx >= list.length) return
  openDetail(drawerDetail.value.type, list[nextIdx])
}

const toggleWatch = (sigId) => {
  const next = new Set(watchedSet.value)
  if (next.has(sigId)) next.delete(sigId)
  else next.add(sigId)
  watchedSet.value = next
}

const handleGenerateReview = async () => {
  reviewLoading.value = true
  try {
    const res = await generateNationalTeamResearchReview({
      t: state.t,
      range: state.range,
      idx: state.idx,
      style: state.style,
      code: state.code,
      query: state.query,
      signal: state.signal,
    })
    reviewOverride.value = res?.data || null
    state.report = true
    ElMessage.success('已根据当前数据生成动态复盘报告')
  } catch (err) {
    ElMessage.error(err?.message || '生成复盘报告失败')
  } finally {
    reviewLoading.value = false
  }
}

const handleStartReview = async () => {
  state.page = 'events'
  drawerVisible.value = false
  state.report = true
  await loadActiveTab()
  await handleGenerateReview()
}

const exportReviewTxt = () => {
  const rep = reviewOverride.value || eventsData.value?.review
  if (!rep) {
    ElMessage.warning('暂无可导出的复盘内容')
    return
  }
  const lines = [
    '开宝乐投研 · 国家队动向复盘',
    `复盘日：${currentDateLabel.value}`,
    `01 已确认的市场事实：${rep.facts}`,
    `02 关联与共振分析：${rep.analysis}`,
    `03 披露与合规边界：${rep.disclosure}`,
    rep.followUp ? `04 后续核查建议：${rep.followUp}` : '',
    '注：以上内容由 AI 自动生成，仅供投研参考，不构成任何投资建议。',
  ].filter(Boolean)
  const url = URL.createObjectURL(new Blob([lines.join('\n')], { type: 'text/plain;charset=utf-8' }))
  const a = document.createElement('a')
  a.href = url
  a.download = `国家队复盘_${currentDateLabel.value}.txt`
  a.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

onMounted(initMeta)
</script>

<style scoped>
.nt-research-page {
  min-width: 0;
  padding: 16px 20px 28px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  background: var(--dash-bg, var(--el-bg-color-page));
  color: var(--dash-text-label, var(--el-text-color-primary));
  box-sizing: border-box;
}
.nt-header {
  flex-shrink: 0;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}
.nt-title-row {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.nt-title-row h1 {
  margin: 0;
  font-size: 20px;
  font-weight: 800;
}
.nt-meta-chip {
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-subtitle {
  margin: 4px 0 0;
  font-size: 12.5px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-head-tools {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.nt-tool-label {
  font-size: 12px;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}

.nt-tabs {
  flex-shrink: 0;
  min-height: 44px;
  display: flex;
  gap: 20px;
  overflow-x: auto;
  background: var(--dash-metric-bg, var(--el-bg-color));
  padding: 0 16px;
  border: 1px solid var(--dash-metric-border, var(--el-border-color-light));
  border-radius: 10px;
}
.nt-tab-btn {
  border: 0;
  border-bottom: 2.5px solid transparent;
  background: transparent;
  padding: 11px 2px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  white-space: nowrap;
}
.nt-tab-btn:hover,
.nt-tab-btn.active {
  color: var(--dash-link, #2563eb);
}
.nt-tab-btn.active {
  border-bottom-color: var(--dash-link, #2563eb);
}
.nt-tab-wip {
  font-size: 10px;
  font-weight: 500;
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--dash-box-bg, var(--el-fill-color));
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}

.nt-context-bar {
  flex-shrink: 0;
  background: var(--dash-metric-bg, var(--el-bg-color));
  border: 1px solid var(--dash-metric-border, var(--el-border-color-light));
  border-left: 4px solid #2563eb;
  border-radius: 8px;
  padding: 9px 14px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.nt-context-info {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
}

.nt-pending-panel {
  background: var(--dash-metric-bg, var(--el-bg-color));
  border: 1px solid var(--dash-metric-border, var(--el-border-color-lighter));
  border-radius: 10px;
  padding: 40px 20px;
}

.nt-compliance-foot {
  margin-top: 4px;
  padding: 10px 14px;
  border-radius: 8px;
  background: var(--dash-ai-bg, var(--el-fill-color-light));
  border: 1px solid var(--dash-metric-border, var(--el-border-color-lighter));
  font-size: 11.5px;
  line-height: 1.55;
  color: var(--dash-text-sub, var(--el-text-color-secondary));
}
.nt-compliance-foot code {
  padding: 1px 4px;
  border-radius: 4px;
  background: var(--dash-box-bg, rgba(148, 163, 184, 0.14));
}
</style>
