<template>
  <div class="sa-page">
    <!-- 顶部标题与全局控制栏 -->
    <header class="sa-topbar">
      <div class="sa-topbar-left">
        <div class="sa-title-row">
          <h1 class="sa-page-title">板块异动监控</h1>
        </div>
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
          <el-radio-group v-model="viewMode" size="small" @change="onViewModeChange">
            <el-radio-button label="workbench">联动工作台</el-radio-button>
            <el-radio-button label="panorama">全景详表</el-radio-button>
          </el-radio-group>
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
      v-if="listError"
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

    <!-- 全景详表视图（东财同款宽表 + 过滤宽泛池 + 多空比） -->
    <SectorPanoramaTable
      v-if="viewMode === 'panorama'"
      :items="anomalyItems"
      :total="anomalyTotal"
      :page="page"
      :page-size="pageSize"
      :counts="anomalyCounts"
      :loading="listLoading"
      :filter-type="filterType"
      :keyword="keyword"
      :sort-by="sortBy"
      :exclude-broad="excludeBroad"
      @select-sector="handleSelectFromPanorama"
      @update:filter-type="onFilterTypeChange"
      @update:keyword="onKeywordChange"
      @update:sort-by="onSortByChange"
      @update:exclude-broad="onExcludeBroadChange"
      @update:page="onPageChange"
    />

    <!-- 板块异动工作台 -->
    <template v-else>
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
            :coverage="detailData?.constituent_coverage"
            :anomaly-feed="detailData?.constituent_anomaly_feed"
            :constituents="detailData?.constituents || []"
            :sector-name="selectedName"
            :loading="detailLoading"
            @retry-anomaly-feed="refreshConstituentAnomalies"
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
  </div>
</template>

<script setup>
import { computed, onActivated, onDeactivated, onMounted, onUnmounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import {
  addSectorWatchlist,
  generateSectorAiReview,
  getSectorAnomalies,
  getSectorDetail,
  removeSectorWatchlist,
} from '@/api/sectorAnomaly'
import SectorAnomalyList from '@/components/sector-anomaly/SectorAnomalyList.vue'
import SectorQuoteChart from '@/components/sector-anomaly/SectorQuoteChart.vue'
import SectorAnomalyAnalysis from '@/components/sector-anomaly/SectorAnomalyAnalysis.vue'
import SectorConstituentsTable from '@/components/sector-anomaly/SectorConstituentsTable.vue'
import SectorRelatedPanel from '@/components/sector-anomaly/SectorRelatedPanel.vue'
import SectorHistoryPanel from '@/components/sector-anomaly/SectorHistoryPanel.vue'
import SectorAiReviewPanel from '@/components/sector-anomaly/SectorAiReviewPanel.vue'
import SectorPanoramaTable from '@/components/sector-anomaly/SectorPanoramaTable.vue'

// 列表查询参数与状态
const viewMode = ref('workbench')
const workbenchSortBy = ref('anomaly_score')
const filterType = ref('realtime')
const anomalyType = ref('all')
const keyword = ref('')
const excludeBroad = ref(false)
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

// 刷新状态
const manualRefreshing = ref(false)
let keywordDebounceTimer = null

let viewActive = true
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

async function fetchAnomalies(selectFirst = false, { silent = false } = {}) {
  const controller = beginRequest('list')
  if (!silent) {
    listLoading.value = true
    listError.value = ''
  }
  try {
    const res = await getSectorAnomalies({
      filter_type: filterType.value,
      anomaly_type: anomalyType.value === 'all' ? undefined : anomalyType.value,
      keyword: keyword.value.trim() || undefined,
      exclude_broad: excludeBroad.value,
      sort_by: sortBy.value,
      page: page.value,
      page_size: pageSize,
    }, controller.signal, { silent })
    if (!isCurrent('list', controller)) return
    listError.value = ''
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
    if (isCurrent('list', controller) && !silent) listError.value = errorMessage(err, '网络请求失败')
  } finally {
    finishRequest('list', controller, listLoading)
  }
}

function refreshConstituentAnomalies() {
  if (viewActive && !document.hidden && !requests.has('detail') && selectedCode.value) {
    return fetchDetail(selectedCode.value, { silent: true })
  }
}

async function fetchDetail(code, { silent = false } = {}) {
  if (!code) return
  const controller = beginRequest('detail')
  if (!silent) {
    detailLoading.value = true
    detailError.value = ''
  }
  try {
    const res = await getSectorDetail(code, { range_days: rangeDays.value }, controller.signal, { silent })
    if (!isCurrent('detail', controller) || selectedCode.value !== code) return
    detailError.value = ''
    detailData.value = res
  } catch (err) {
    if (isCurrent('detail', controller) && !silent) detailError.value = errorMessage(err, '获取板块详情失败')
  } finally {
    finishRequest('detail', controller, detailLoading)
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

const updateList = () => {
  clearTimeout(keywordDebounceTimer)
  page.value = 1
  fetchAnomalies(true)
}

const onFilterTypeChange = (val) => { filterType.value = val; updateList() }
const onAnomalyTypeChange = (val) => { anomalyType.value = val; updateList() }
const onExcludeBroadChange = (val) => { excludeBroad.value = Boolean(val); updateList() }
const onSortByChange = (val) => {
  sortBy.value = val
  if (viewMode.value === 'workbench') workbenchSortBy.value = val
  updateList()
}

const onViewModeChange = (mode) => {
  if (mode === 'panorama') {
    sortBy.value = 'total_changes'
    excludeBroad.value = false
  } else {
    sortBy.value = workbenchSortBy.value || 'anomaly_score'
    excludeBroad.value = false
  }
  page.value = 1
  fetchAnomalies(mode === 'workbench')
}

const handleSelectFromPanorama = async (item) => {
  if (!item?.sector_code) return
  viewMode.value = 'workbench'
  sortBy.value = workbenchSortBy.value || 'anomaly_score'
  excludeBroad.value = false
  await selectSector(item.sector_code)
  fetchAnomalies(false, { silent: true })
}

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

const refreshActive = async (silent = false) => {
  await Promise.all([
    fetchAnomalies(false, { silent }),
    selectedCode.value ? fetchDetail(selectedCode.value, { silent }) : Promise.resolve(),
  ])
}

const handleManualRefresh = async () => {
  if (manualRefreshing.value) return
  manualRefreshing.value = true
  try {
    await refreshActive(false)
  } finally {
    manualRefreshing.value = false
  }
}

function pausePage() {
  viewActive = false
  clearTimeout(keywordDebounceTimer)
  for (const key of requests.keys()) cancelRequest(key)
  listLoading.value = detailLoading.value = reviewLoading.value = false
}

useAutoRefresh('SectorAnomalyMonitor', async (silent = true) => {
  if (!viewActive || document.hidden || manualRefreshing.value || watchlistLoading.value) return
  await refreshActive(silent)
})

function cancelHiddenReads() {
  if (!document.hidden || !viewActive) return
  clearTimeout(keywordDebounceTimer)
  for (const key of ['list', 'detail']) cancelRequest(key)
  listLoading.value = detailLoading.value = false
}

onMounted(() => {
  document.addEventListener('visibilitychange', cancelHiddenReads)
  fetchAnomalies(true)
})
onActivated(() => {
  const resumed = !viewActive
  viewActive = true
  if (resumed) refreshActive(true)
})
onDeactivated(pausePage)
onUnmounted(() => {
  document.removeEventListener('visibilitychange', cancelHiddenReads)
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
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  background: var(--dash-card-bg, var(--el-bg-color));
  border: 1px solid var(--dash-border, var(--el-border-color-light));
  border-radius: 10px;
  padding: 12px 16px;
}

.sa-topbar-left {
  min-width: 0;
  max-width: 100%;
  display: flex;
  flex-direction: column;
  gap: 6px;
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


.sa-topbar-right {
  min-width: 0;
  max-width: 100%;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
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

.sa-alert {
  margin-bottom: 4px;
}

.sa-workbench-top {
  display: grid;
  grid-template-columns: minmax(420px, 450px) minmax(380px, 1fr) minmax(270px, 300px);
  gap: 12px;
  align-items: stretch;
}

.sa-col-left,
.sa-col-center,
.sa-col-right {
  min-width: 0;
  height: 432px;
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

@media (max-width: 1460px) {
  .sa-workbench-top {
    grid-template-columns: minmax(400px, 430px) minmax(340px, 1fr) minmax(250px, 280px);
  }
}

@media (max-width: 1260px) {
  .sa-workbench-top {
    grid-template-columns: 420px minmax(0, 1fr);
  }

  .sa-col-right {
    grid-column: 1 / -1;
    height: auto;
    max-height: 360px;
  }

  .sa-workbench-bottom {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 960px) {
  .sa-workbench-top {
    grid-template-columns: minmax(0, 1fr);
  }

  .sa-col-left,
  .sa-col-center,
  .sa-col-right {
    height: auto;
    max-height: none;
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
