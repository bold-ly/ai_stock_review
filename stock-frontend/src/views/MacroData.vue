<template>
  <div class="macro-dashboard-container">
    <div class="page-header">
      <div class="title-wrap">
        <div class="page-icon-wrap">
          <el-icon class="page-icon"><Connection /></el-icon>
        </div>
        <h1 class="page-title">宏观数据看板</h1>
      </div>
      <div class="header-actions">
        <div class="header-toolbar">
          <span class="date-label">查看区间</span>
          <el-date-picker
            v-model="rangeStart"
            type="date"
            size="large"
            placeholder="开始日期"
            value-format="YYYY-MM-DD"
            :disabled-date="disableInvalidDate"
            :clearable="false"
            class="macro-date-picker"
            @change="onRangeStartChange"
          />
          <span class="range-separator">至</span>
          <el-date-picker
            v-model="rangeEnd"
            type="date"
            size="large"
            placeholder="结束日期"
            value-format="YYYY-MM-DD"
            :disabled-date="disableInvalidDate"
            :clearable="false"
            class="macro-date-picker"
            @change="onRangeEndChange"
          />
          <el-button size="large" class="macro-refresh-btn" @click="refreshData">
            <el-icon><Refresh /></el-icon>
            <span>刷新数据</span>
          </el-button>
        </div>
      </div>
    </div>

    <el-main class="dashboard-main">
      <!-- 演示数据，接入真实洞察后改为 true -->
      <el-row v-if="showMacroInsights" :gutter="20" class="macro-row">
        <el-col :span="24">
          <MacroInsightsCard @show-detail="handleShowDetail" />
        </el-col>
      </el-row>

      <CoreIndicatorsCard
        :charts="dashboard?.charts"
        :fx-chart="dashboard?.fxChart"
        :loading="loading"
        :sync-in-progress="dashboard?.syncInProgress"
      />

      <!-- 演示数据区块，接入真实数据后改为 true 即可恢复显示 -->
      <el-row v-if="showChinaStockIndices || showCommodities" :gutter="20" class="macro-row">
        <el-col :xs="24" :lg="12" class="col-flex">
          <ChinaStockIndicesCard v-if="showChinaStockIndices" @show-detail="handleShowDetail" />
          <CommoditiesCard v-if="showCommodities" @show-detail="handleShowDetail" />
        </el-col>
      </el-row>

    </el-main>

    <MacroPopup v-model:visible="popupVisible" :data="popupData" />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { Connection, Refresh } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

import MacroInsightsCard from '@/components/macro/MacroInsightsCard.vue'
import CoreIndicatorsCard from '@/components/macro/CoreIndicatorsCard.vue'
import ChinaStockIndicesCard from '@/components/macro/ChinaStockIndicesCard.vue'
import CommoditiesCard from '@/components/macro/CommoditiesCard.vue'
import MacroPopup from '@/components/macro/MacroPopup.vue'
import { getMacroP0Dashboard, syncMacroData } from '@/api/macro'

/** 演示数据区块开关（暂隐藏，不删代码） */
const showMacroInsights = false
const showChinaStockIndices = false
const showCommodities = false

const loading = ref(false)
const rawDashboard = ref(null)
const rangeStart = ref('')
const rangeEnd = ref('')
const dateRangeReady = ref(false)
const popupVisible = ref(false)
const popupData = ref({})

function formatDateStr(d) {
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

const HISTORY_START = '2015-01-01'

const disableInvalidDate = (date) => {
  const time = date.getTime()
  if (time > Date.now()) return true
  return time < new Date(2015, 0, 1).getTime()
}

const dateRange = computed(() => {
  if (!rangeStart.value || !rangeEnd.value) return null
  return rangeStart.value <= rangeEnd.value
    ? [rangeStart.value, rangeEnd.value]
    : [rangeEnd.value, rangeStart.value]
})

function onRangeStartChange(val) {
  if (val && rangeEnd.value && val > rangeEnd.value) {
    rangeEnd.value = val
  }
}

function onRangeEndChange(val) {
  if (val && rangeStart.value && val < rangeStart.value) {
    rangeStart.value = val
  }
}

function normalizeChartDate(d) {
  const s = String(d || '')
  if (/^\d{4}-\d{2}$/.test(s.slice(0, 7)) && s.length <= 7) {
    return `${s.slice(0, 7)}-01`
  }
  return s.slice(0, 10)
}

function buildDefaultDateRange() {
  const end = formatDateStr(new Date())
  const start = formatDateStr(new Date(Date.now() - 730 * 86400000))
  if (start < HISTORY_START) return [HISTORY_START, end]
  return [start, end]
}

function inDateRange(d, start, end) {
  const key = normalizeChartDate(d)
  return key >= start && key <= end
}

function filterChartByRange(chart, start, end) {
  if (!chart?.fullDates?.length) {
    return chart || { dates: [], fullDates: [], values: [] }
  }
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

function filterDashboardByRange(data, range) {
  if (!data || !range?.[0] || !range?.[1]) return null
  const [start, end] = range[0] <= range[1] ? range : [range[1], range[0]]
  const charts = {}
  Object.entries(data.charts || {}).forEach(([key, chart]) => {
    charts[key] = filterChartByRange(chart, start, end)
  })
  return {
    ...data,
    charts,
    fxChart: filterFxChartByRange(data.fxChart, start, end),
  }
}

const dashboard = computed(() =>
  filterDashboardByRange(rawDashboard.value, dateRange.value)
)

function initDateRangeIfNeeded() {
  if (dateRangeReady.value) return
  const [start, end] = buildDefaultDateRange()
  rangeStart.value = start
  rangeEnd.value = end
  dateRangeReady.value = true
}

const loadDashboard = async (showLoading = true) => {
  if (showLoading) loading.value = true
  try {
    const res = await getMacroP0Dashboard()
    if (res.success && res.data) {
      rawDashboard.value = res.data
      initDateRangeIfNeeded()
      return true
    }
    return false
  } catch (error) {
    console.error(error)
    ElMessage.error('宏观数据加载失败')
    return false
  } finally {
    if (showLoading) loading.value = false
  }
}

const handleShowDetail = (data) => {
  popupData.value = data || {}
  popupVisible.value = true
}

let syncPollTimer = null

const clearSyncPoll = () => {
  if (syncPollTimer) {
    clearInterval(syncPollTimer)
    syncPollTimer = null
  }
}

const startSyncPoll = () => {
  clearSyncPoll()
  let attempts = 0
  syncPollTimer = setInterval(async () => {
    attempts += 1
    await loadDashboard(false)
    const hasPmi = dashboard.value?.charts?.pmi_man?.values?.length
    const hasTrade = dashboard.value?.charts?.export_yoy?.values?.length
    const syncing = rawDashboard.value?.syncInProgress
    if (hasPmi || hasTrade || attempts >= 15 || (!syncing && attempts >= 3)) {
      clearSyncPoll()
      if (hasPmi || hasTrade) {
        ElMessage.success('宏观指标已更新')
      }
    }
  }, 8000)
}

const refreshData = async () => {
  loading.value = true
  try {
    // 1. 先读库展示（约 200ms），不等待外部同步
    await loadDashboard(false)

    // 2. 后台触发同步，避免阻塞连接池导致读库超时
    try {
      const syncRes = await syncMacroData(true, { background: true })
      if (syncRes?.data?.background) {
        if (syncRes.data.started === false) {
          ElMessage.info('同步任务已在后台运行，PMI 约 10 秒内入库，页面将自动刷新')
        } else {
          ElMessage.success('已加载库内数据，正在后台同步最新指标…')
        }
        startSyncPoll()
      }
    } catch (syncErr) {
      console.warn('后台同步触发失败:', syncErr)
      ElMessage.warning('无法启动后台同步，当前显示库内已有数据')
    }
  } catch (error) {
    console.error(error)
    await loadDashboard(false)
    ElMessage.error('数据刷新失败')
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadDashboard().then(() => {
    if (rawDashboard.value?.syncInProgress) startSyncPoll()
  })
})

onBeforeUnmount(() => {
  clearSyncPoll()
})
</script>

<style scoped>
.macro-dashboard-container {
  min-height: 100vh;
  background-color: var(--page-bg-color);
}

.page-header {
  padding: 28px 32px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  background-color: var(--macro-header-bg);
}

.page-icon-wrap {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: linear-gradient(135deg, #00e599 0%, #00c77d 100%);
  display: flex;
  justify-content: center;
  align-items: center;
  margin-right: 14px;
  color: #fff;
  box-shadow: 0 2px 8px rgba(0, 229, 153, 0.35);
}

.page-icon {
  font-size: 22px;
}

.page-title {
  margin: 0;
}

.header-actions {
  display: flex;
  align-items: center;
  flex-shrink: 0;
}

.header-toolbar {
  display: inline-flex;
  align-items: center;
  gap: 14px;
  min-height: 48px;
  padding: 6px 8px 6px 18px;
  border: 2px solid var(--dash-grid-border-accent, #409eff);
  border-radius: 10px;
  background: var(--dash-box-bg, rgba(64, 158, 255, 0.06));
  box-shadow: 0 0 0 1px rgba(64, 158, 255, 0.12);
}

.date-label {
  font-size: 22px;
  font-weight: 700;
  color: var(--dash-text-label, #e8eaed);
  white-space: nowrap;
  line-height: 1;
}

.macro-date-picker {
  width: 178px;
}

.range-separator {
  font-size: 18px;
  font-weight: 600;
  color: var(--dash-text-muted, #8b949e);
  white-space: nowrap;
  line-height: 1;
}

.macro-date-picker :deep(.el-input__wrapper) {
  min-height: 40px !important;
  height: 40px;
  padding: 0 12px !important;
  background: transparent !important;
  border: 1px solid var(--dash-grid-border-accent, #409eff) !important;
  border-radius: 8px !important;
  box-shadow: none !important;
}

.macro-date-picker :deep(.el-date-editor.el-input),
.macro-date-picker :deep(.el-date-editor.el-input:focus-within),
.macro-date-picker :deep(.el-date-editor.el-input.is-active) {
  width: 178px !important;
}

.macro-date-picker :deep(.el-date-editor:focus-within .el-input__wrapper),
.macro-date-picker :deep(.el-date-editor.is-active .el-input__wrapper) {
  min-height: 40px !important;
  height: 40px;
  padding: 0 12px !important;
}

.macro-date-picker :deep(.el-input__inner) {
  color: var(--dash-text-label, #e8eaed) !important;
  font-size: 22px !important;
  font-weight: 700 !important;
  -webkit-text-fill-color: var(--dash-text-label, #e8eaed);
  height: 38px;
  line-height: 38px;
}

.macro-date-picker :deep(.el-input__prefix),
.macro-date-picker :deep(.el-input__suffix) {
  color: var(--dash-link, #58a6ff) !important;
  font-size: 18px;
}

.macro-refresh-btn {
  height: 40px !important;
  padding: 0 20px !important;
  font-size: 22px !important;
  font-weight: 700 !important;
  border-radius: 8px !important;
  border: none !important;
  color: #fff !important;
  background: linear-gradient(135deg, #409eff 0%, #2e67f8 100%) !important;
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.35);
}

.macro-refresh-btn :deep(.el-icon) {
  font-size: 20px;
  color: #fff !important;
}

.macro-refresh-btn:hover,
.macro-refresh-btn:focus {
  color: #fff !important;
  background: linear-gradient(135deg, #53a8ff 0%, #409eff 100%) !important;
}

.dashboard-main {
  padding: 12px 24px 24px;
  background-color: var(--page-bg-color);
}

.macro-row {
  margin-bottom: 20px;
  display: flex;
  flex-wrap: wrap;
  align-items: stretch;
}
.macro-row:last-child {
  margin-bottom: 0;
}
.macro-row > .el-col {
  display: flex;
  flex-direction: column;
}
.macro-row > .el-col.col-flex {
  gap: 20px;
}
.macro-row > .el-col > * {
  flex: 1;
  height: 100%;
}
.macro-row > .el-col > .el-card.macro-card {
  display: flex;
  flex-direction: column;
}
.macro-row > .el-col > .el-card.macro-card > :deep(.el-card__body) {
  flex: 1;
  display: flex;
  flex-direction: column;
}

/* Add uniform hover effect to all cards */
.macro-dashboard-container :deep(.el-card) {
  transition: all 0.3s ease-in-out;
}

.macro-dashboard-container :deep(.el-card:hover) {
  box-shadow: var(--dash-panel-shadow) !important;
  transform: translateY(-2px);
}

.title-wrap {
  display: flex;
  align-items: center;
}
</style>
