<template>
  <div class="sa-page">
    <!-- 顶部标题与全局控制栏 -->
    <header class="sa-topbar">
      <div class="sa-topbar-left">
        <div class="sa-title-row">
          <h1 class="sa-page-title">板块异动监控</h1>
          <span class="sa-page-desc">实时捕捉板块异动波动，发现热点轮动与资金聚集方向</span>
        </div>

        <nav class="sa-top-tabs" role="tablist">
          <button
            v-for="tab in topTabs"
            :key="tab.key"
            type="button"
            class="sa-top-tab"
            :class="{ 'is-active': activeTopTab === tab.key }"
            @click="switchTopTab(tab.key)"
          >
            {{ tab.label }}
          </button>
        </nav>
      </div>

      <div class="sa-topbar-right">
        <div class="sa-status-meta">
          <el-tag
            size="small"
            :type="degraded ? 'warning' : 'success'"
            effect="plain"
          >
            {{ degraded ? '部分降级' : (marketStatus === '交易中' ? '实时行情' : marketStatus || '行情快照') }}
          </el-tag>
          <span v-if="sourceLabel" class="sa-source-tag">{{ sourceLabel }}</span>
          <span class="sa-update-time">{{ marketStatus || '' }} · 采集 {{ updatedAt || '时间未知' }}</span>
        </div>

        <div class="sa-refresh-controls">
          <el-switch
            v-model="autoRefresh"
            size="small"
            active-text="自动刷新"
          />
          <el-select
            v-model="refreshIntervalSec"
            size="small"
            class="sa-interval-select"
            :disabled="!autoRefresh"
          >
            <el-option :value="5" label="5秒" />
            <el-option :value="10" label="10秒" />
            <el-option :value="30" label="30秒" />
          </el-select>
          <el-button
            size="small"
            type="primary"
            plain
            :loading="manualRefreshing"
            :icon="Refresh"
            @click="handleManualRefresh"
          >
            刷新
          </el-button>
        </div>
      </div>
    </header>

    <!-- 全局异常/降级提示 -->
    <el-alert
      v-if="listError && activeTopTab === 'anomalies'"
      :title="`板块异动列表加载失败：${listError}`"
      type="error"
      show-icon
      closable
      class="sa-alert"
      @close="listError = ''"
    >
      <template #default>
        <el-button size="small" type="primary" @click="fetchAnomalies(true)">重试</el-button>
      </template>
    </el-alert>

    <!-- 主 Tab：板块异动工作台 -->
    <template v-if="activeTopTab === 'anomalies'">
      <section class="sa-workbench-top">
        <div class="sa-col-left">
          <SectorAnomalyList
            :items="anomalyItems"
            :total="anomalyTotal"
            :page="page"
            :page-size="pageSize"
            :counts="anomalyCounts"
            :loading="listLoading"
            :selected-code="selectedCode"
            :filter-type="filterType"
            :anomaly-type="anomalyType"
            :keyword="keyword"
            :sort-by="sortBy"
            @select="handleSelectSector"
            @update:filter-type="onFilterTypeChange"
            @update:anomaly-type="onAnomalyTypeChange"
            @update:keyword="onKeywordChange"
            @update:sort-by="onSortByChange"
            @update:page="onPageChange"
          />
        </div>

        <div class="sa-col-center">
          <el-alert
            v-if="detailError"
            :title="`板块详情加载失败：${detailError}`"
            type="error"
            show-icon
            :closable="false"
            class="sa-alert"
          >
            <template #default>
              <el-button size="small" type="primary" @click="fetchDetail(selectedCode)">重试</el-button>
            </template>
          </el-alert>

          <SectorQuoteChart
            :degraded="Boolean(detailData?.degraded)"
            :overview="detailData?.overview || null"
            :quotes="detailData?.quotes || { intraday: [], daily: [], weekly: [], fund_flow: [] }"
            :loading="detailLoading"
            :watchlist-loading="watchlistLoading"
            :range-days="rangeDays"
            @toggle-watchlist="handleToggleWatchlist"
            @update:range-days="onRangeDaysChange"
          />
        </div>

        <div class="sa-col-right">
          <SectorAnomalyAnalysis
            :analysis="detailData?.analysis || null"
            :loading="detailLoading"
          />
        </div>
      </section>

      <section class="sa-workbench-bottom">
        <div class="sa-bottom-card">
          <SectorConstituentsTable
            :constituents="detailData?.constituents || []"
            :sector-name="selectedName"
            :loading="detailLoading"
          />
        </div>

        <div class="sa-bottom-card">
          <SectorRelatedPanel
            :items="detailData?.related_sectors || []"
            :loading="detailLoading"
            @select-sector="handleSelectRelatedOrJump"
          />
        </div>

        <div class="sa-bottom-card">
          <SectorHistoryPanel
            :history="detailData?.history || {}"
            :sector-name="selectedName"
            :loading="detailLoading"
          />
        </div>

        <div class="sa-bottom-card">
          <SectorAiReviewPanel
            :review="aiReview"
            :sector-code="selectedCode"
            :sector-name="selectedName"
            :loading="reviewLoading"
            @generate="handleGenerateReview"
          />
        </div>
      </section>
    </template>

    <!-- 其余四个顶部 Tab -->
    <SectorSecondaryTabs
      v-else
      :active-tab="activeTopTab"
      :data="tabViewData"
      :loading="tabViewLoading"
      :error-msg="tabViewError"
      @select-sector="handleJumpFromTab"
      @retry="fetchTabView(activeTopTab)"
    />
  </div>
</template>

<script setup>
import { computed, onActivated, onDeactivated, onMounted, onUnmounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import {
  addSectorWatchlist,
  generateSectorAiReview,
  getSectorAnomalies,
  getSectorDetail,
  getSectorTabView,
  removeSectorWatchlist,
} from '@/api/sectorAnomaly'
import SectorAnomalyList from '@/components/sector-anomaly/SectorAnomalyList.vue'
import SectorQuoteChart from '@/components/sector-anomaly/SectorQuoteChart.vue'
import SectorAnomalyAnalysis from '@/components/sector-anomaly/SectorAnomalyAnalysis.vue'
import SectorConstituentsTable from '@/components/sector-anomaly/SectorConstituentsTable.vue'
import SectorRelatedPanel from '@/components/sector-anomaly/SectorRelatedPanel.vue'
import SectorHistoryPanel from '@/components/sector-anomaly/SectorHistoryPanel.vue'
import SectorAiReviewPanel from '@/components/sector-anomaly/SectorAiReviewPanel.vue'
import SectorSecondaryTabs from '@/components/sector-anomaly/SectorSecondaryTabs.vue'

const topTabs = [
  { key: 'anomalies', label: '板块异动' },
  { key: 'rotation', label: '热点轮动' },
  { key: 'fund_flow', label: '资金流向' },
  { key: 'ranking', label: '板块排行' },
  { key: 'events', label: '板块事件' },
]

const activeTopTab = ref('anomalies')

// 列表查询参数与状态
const filterType = ref('realtime')
const anomalyType = ref('all')
const keyword = ref('')
const sortBy = ref('anomaly_score')
const page = ref(1)
const pageSize = 30

const anomalyItems = ref([])
const anomalyTotal = ref(0)
const anomalyCounts = ref({})
const listLoading = ref(false)
const listError = ref('')
const degraded = ref(false)
const sourceLabel = ref('')
const updatedAt = ref('')
const marketStatus = ref('')

// 当前选中板块与详情状态
const selectedCode = ref('')
const selectedName = computed(
  () => detailData.value?.overview?.sector_name || anomalyItems.value.find((x) => x.sector_code === selectedCode.value)?.sector_name || ''
)
const rangeDays = ref(60)
const detailData = ref(null)
const detailLoading = ref(false)
const detailError = ref('')
const watchlistLoading = ref(false)

// AI 复盘状态
const aiReview = ref(null)
const reviewLoading = ref(false)

// 二级 Tab 状态
const tabViewData = ref(null)
const tabViewLoading = ref(false)
const tabViewError = ref('')

// 自动刷新状态
const autoRefresh = ref(false)
const refreshIntervalSec = ref(10)
const manualRefreshing = ref(false)
let refreshTimer = null
let keywordDebounceTimer = null

let viewActive = true
let timerVersion = 0
const requests = new Map()

function cancelRequest(key) {
  requests.get(key)?.abort()
  requests.delete(key)
}

function beginRequest(key) {
  cancelRequest(key)
  const controller = new AbortController()
  requests.set(key, controller)
  return controller
}

function isCurrent(key, controller) {
  return viewActive && requests.get(key) === controller && !controller.signal.aborted
}

function finishRequest(key, controller, loading) {
  if (isCurrent(key, controller)) {
    requests.delete(key)
    loading.value = false
  }
}

function errorMessage(error, fallback) {
  return error?.response?.data?.message || error?.message || fallback
}

async function fetchAnomalies(selectFirst = false) {
  const controller = beginRequest('list')
  listLoading.value = true
  listError.value = ''
  try {
    const res = await getSectorAnomalies({
      filter_type: filterType.value,
      anomaly_type: anomalyType.value === 'all' ? undefined : anomalyType.value,
      keyword: keyword.value.trim() || undefined,
      sort_by: sortBy.value,
      page: page.value,
      page_size: pageSize,
    }, controller.signal)
    if (!isCurrent('list', controller)) return
    anomalyItems.value = res.items || []
    anomalyTotal.value = res.total || 0
    anomalyCounts.value = res.counts || {}
    degraded.value = Boolean(res.degraded)
    sourceLabel.value = res.source || ''
    marketStatus.value = res.market_status || ''
    updatedAt.value = res.updated_at || ''

    if (!selectedCode.value || selectFirst) {
      const target = res.items?.find((row) => row.sector_code === selectedCode.value) || res.items?.[0]
      if (target?.sector_code !== selectedCode.value) await selectSector(target?.sector_code || '')
    }
  } catch (err) {
    if (isCurrent('list', controller)) listError.value = errorMessage(err, '网络请求失败')
  } finally {
    finishRequest('list', controller, listLoading)
  }
}

async function fetchDetail(code) {
  if (!code) return
  const controller = beginRequest('detail')
  detailLoading.value = true
  detailError.value = ''
  try {
    const res = await getSectorDetail(code, { range_days: rangeDays.value }, controller.signal)
    if (!isCurrent('detail', controller) || selectedCode.value !== code) return
    detailData.value = res
  } catch (err) {
    if (isCurrent('detail', controller)) detailError.value = errorMessage(err, '获取板块详情失败')
  } finally {
    finishRequest('detail', controller, detailLoading)
  }
}

async function fetchTabView(tab) {
  if (tab === 'anomalies') return
  const controller = beginRequest('tab')
  tabViewLoading.value = true
  tabViewError.value = ''
  try {
    const res = await getSectorTabView(tab, controller.signal)
    if (!isCurrent('tab', controller) || activeTopTab.value !== tab) return
    tabViewData.value = res
    degraded.value = Boolean(res?.degraded)
    if (res?.market_status) marketStatus.value = res.market_status
    if (res?.updated_at) updatedAt.value = res.updated_at
  } catch (err) {
    if (isCurrent('tab', controller)) tabViewError.value = errorMessage(err, '加载失败')
  } finally {
    finishRequest('tab', controller, tabViewLoading)
  }
}

function clearReview() {
  cancelRequest('review')
  aiReview.value = null
  reviewLoading.value = false
}

async function selectSector(code) {
  if (selectedCode.value === code) return
  cancelRequest('detail')
  clearReview()
  detailData.value = null
  detailError.value = ''
  detailLoading.value = false
  selectedCode.value = code
  if (code) await fetchDetail(code)
}

const handleSelectSector = (item) => {
  if (item?.sector_code) selectSector(item.sector_code)
}

const handleSelectRelatedOrJump = (item) => {
  const code = item?.sector_code || anomalyItems.value.find((row) => row.sector_name === item?.sector_name)?.sector_code
  if (code) selectSector(code)
}

const handleJumpFromTab = (item) => {
  switchTopTab('anomalies', false)
  const code = item?.sector_code || anomalyItems.value.find((row) => row.sector_name === item?.sector_name)?.sector_code
  if (code) {
    if (code === selectedCode.value && !detailData.value) fetchDetail(code)
    else selectSector(code)
  } else if (item?.sector_name) {
    keyword.value = item.sector_name
    page.value = 1
    fetchAnomalies(true)
  }
}

function switchTopTab(tab, load = true) {
  if (activeTopTab.value === tab) return
  clearTimeout(keywordDebounceTimer)
  for (const key of ['tab', 'list', 'detail']) cancelRequest(key)
  listLoading.value = detailLoading.value = tabViewLoading.value = false
  activeTopTab.value = tab
  if (tab === 'anomalies') {
    if (!load) return
    fetchAnomalies(!selectedCode.value)
    if (selectedCode.value && !detailData.value) fetchDetail(selectedCode.value)
  } else {
    clearReview()
    tabViewData.value = null
    fetchTabView(tab)
  }
}

const updateList = () => {
  clearTimeout(keywordDebounceTimer)
  page.value = 1
  fetchAnomalies(true)
}

const onFilterTypeChange = (val) => { filterType.value = val; updateList() }
const onAnomalyTypeChange = (val) => { anomalyType.value = val; updateList() }
const onSortByChange = (val) => { sortBy.value = val; updateList() }

const onPageChange = (val) => {
  page.value = val
  fetchAnomalies(true)
}

const onKeywordChange = (val) => {
  keyword.value = val
  clearTimeout(keywordDebounceTimer)
  keywordDebounceTimer = setTimeout(updateList, 260)
}

const onRangeDaysChange = (val) => {
  rangeDays.value = val
  if (selectedCode.value) fetchDetail(selectedCode.value)
}

const handleToggleWatchlist = async () => {
  const overview = detailData.value?.overview
  if (!overview?.sector_code || overview.is_watchlisted == null || watchlistLoading.value) return
  const wasWatchlisted = overview.is_watchlisted
  watchlistLoading.value = true
  try {
    if (wasWatchlisted) await removeSectorWatchlist(overview.sector_code)
    else await addSectorWatchlist(overview.sector_code, overview.sector_name)
    const current = detailData.value?.overview
    if (current?.sector_code === overview.sector_code) {
      cancelRequest('detail')
      detailLoading.value = false
      current.is_watchlisted = !wasWatchlisted
    }
    ElMessage.success(wasWatchlisted ? '已取消板块自选' : '已加入板块自选')
  } catch (err) {
    ElMessage.error(errorMessage(err, '自选操作失败'))
  } finally {
    watchlistLoading.value = false
  }
}

const handleGenerateReview = async (force = false) => {
  if (!selectedCode.value || reviewLoading.value) return
  const code = selectedCode.value
  const controller = beginRequest('review')
  reviewLoading.value = true
  try {
    const res = await generateSectorAiReview(code, force, controller.signal)
    if (isCurrent('review', controller) && code === selectedCode.value) aiReview.value = res
  } catch (err) {
    if (isCurrent('review', controller)) ElMessage.error(errorMessage(err, '生成复盘报告失败'))
  } finally {
    finishRequest('review', controller, reviewLoading)
  }
}

const refreshActive = async () => {
  if (activeTopTab.value !== 'anomalies') return fetchTabView(activeTopTab.value)
  await Promise.all([
    fetchAnomalies(false),
    selectedCode.value ? fetchDetail(selectedCode.value) : Promise.resolve(),
  ])
}

const handleManualRefresh = async () => {
  if (manualRefreshing.value) return
  manualRefreshing.value = true
  try {
    await refreshActive()
  } finally {
    manualRefreshing.value = false
  }
}

function stopAutoRefreshTimer() {
  clearTimeout(refreshTimer)
  timerVersion++
}

function syncAutoRefreshTimer() {
  stopAutoRefreshTimer()
  if (!autoRefresh.value || !viewActive || document.hidden) return
  const version = timerVersion
  const schedule = () => {
    if (version !== timerVersion) return
    refreshTimer = setTimeout(async () => {
      try {
        if (!listLoading.value && !detailLoading.value && !tabViewLoading.value && !manualRefreshing.value && !watchlistLoading.value) {
          await refreshActive()
        }
      } finally {
        schedule()
      }
    }, refreshIntervalSec.value * 1000)
  }
  schedule()
}

function pausePage() {
  viewActive = false
  stopAutoRefreshTimer()
  clearTimeout(keywordDebounceTimer)
  for (const key of requests.keys()) cancelRequest(key)
  listLoading.value = detailLoading.value = tabViewLoading.value = reviewLoading.value = false
}

watch([autoRefresh, refreshIntervalSec], syncAutoRefreshTimer)

onMounted(() => {
  document.addEventListener('visibilitychange', syncAutoRefreshTimer)
  fetchAnomalies(true)
  syncAutoRefreshTimer()
})
onActivated(() => {
  const resumed = !viewActive
  viewActive = true
  if (resumed) refreshActive()
  syncAutoRefreshTimer()
})
onDeactivated(pausePage)
onUnmounted(() => {
  document.removeEventListener('visibilitychange', syncAutoRefreshTimer)
  pausePage()
})
</script>

<style scoped>
.sa-page {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 14px 16px 24px;
  min-height: 100%;
  background: var(--dash-bg, var(--el-bg-color-page));
  color: var(--dash-text-primary, var(--el-text-color-primary));
  box-sizing: border-box;
}

.sa-topbar {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  background: var(--dash-card-bg, var(--el-bg-color));
  border: 1px solid var(--dash-border, var(--el-border-color-light));
  border-radius: 10px;
  padding: 12px 16px 0;
}

.sa-topbar-left {
  min-width: 0;
  max-width: 100%;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.sa-title-row {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 12px;
}

.sa-page-title {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--dash-text-primary, var(--el-text-color-primary));
}

.sa-page-desc {
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sa-top-tabs {
  display: flex;
  gap: 4px;
  overflow-x: auto;
}

.sa-top-tab {
  border: none;
  background: transparent;
  padding: 8px 14px;
  font-size: 14px;
  font-weight: 500;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
  cursor: pointer;
  border-bottom: 2px solid transparent;
  transition: color 0.2s, border-color 0.2s;
  white-space: nowrap;
}

.sa-top-tab:hover {
  color: var(--el-color-primary);
}

.sa-top-tab.is-active {
  color: var(--el-color-primary);
  font-weight: 600;
  border-bottom-color: var(--el-color-primary);
}

.sa-topbar-right {
  min-width: 0;
  max-width: 100%;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  padding-bottom: 10px;
}

.sa-status-meta {
  min-width: 0;
  flex-wrap: wrap;
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sa-source-tag {
  padding: 2px 6px;
  border-radius: 4px;
  background: var(--dash-surface-subtle, var(--el-fill-color-light));
}

.sa-update-time {
  font-variant-numeric: tabular-nums;
}

.sa-refresh-controls {
  display: flex;
  align-items: center;
  gap: 8px;
}

.sa-interval-select {
  width: 78px;
}

.sa-alert {
  margin-bottom: 4px;
}

.sa-workbench-top {
  display: grid;
  grid-template-columns: 340px minmax(0, 1fr) 320px;
  gap: 14px;
  align-items: stretch;
}

.sa-col-left,
.sa-col-center,
.sa-col-right {
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.sa-workbench-bottom {
  display: grid;
  grid-template-columns: 1.2fr 0.9fr 1.15fr 1fr;
  gap: 14px;
  align-items: stretch;
}

.sa-bottom-card {
  min-width: 0;
  height: 380px;
}

@media (max-width: 1399px) {
  .sa-workbench-top {
    grid-template-columns: 310px minmax(0, 1fr) 290px;
  }

  .sa-workbench-bottom {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 1120px) {
  .sa-workbench-top {
    grid-template-columns: minmax(0, 1fr);
  }

  .sa-workbench-bottom {
    grid-template-columns: minmax(0, 1fr);
  }

  .sa-bottom-card {
    height: auto;
    min-height: 320px;
    max-height: 420px;
  }
}
</style>
