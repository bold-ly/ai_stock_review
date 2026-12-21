<template>
  <div class="macro-dashboard-container">
    <div class="page-header">
      <div class="title-wrap">
        <div class="page-icon-badge">
          <span class="icon-inner">
            <el-icon class="page-icon"><Connection /></el-icon>
          </span>
        </div>
        <div class="title-text-group">
          <div class="title-row">
            <h1 class="page-title">宏观数据看板</h1>
            <span class="live-tag">
              <span class="pulse-dot"></span>
              <span class="tag-txt">宏观全景</span>
            </span>
          </div>
          <p class="page-subtitle">全球宏观流动性 · 汇率利率 · 经济景气高频监测看板</p>
        </div>
      </div>
      <div class="header-actions">
        <div class="cyber-toolbar">
          <div class="toolbar-label-chip">
            <span class="chip-dot"></span>
            <span class="date-label">查看区间</span>
          </div>
          <el-date-picker
            v-model="rangeStart"
            type="date"
            size="default"
            placeholder="开始日期"
            value-format="YYYY-MM-DD"
            :disabled-date="disableInvalidDate"
            :clearable="false"
            class="cyber-date-picker"
            @change="onRangeStartChange"
          />
          <span class="range-separator">至</span>
          <el-date-picker
            v-model="rangeEnd"
            type="date"
            size="default"
            placeholder="结束日期"
            value-format="YYYY-MM-DD"
            :disabled-date="disableInvalidDate"
            :clearable="false"
            class="cyber-date-picker"
            @change="onRangeEndChange"
          />
          <button class="cyber-refresh-btn" :class="{ 'is-loading': loading }" :disabled="loading" @click="refreshData">
            <el-icon :class="{ 'is-rotating': loading }"><Refresh /></el-icon>
            <span>{{ loading ? '同步中...' : '刷新数据' }}</span>
          </button>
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

      <el-row :gutter="20" class="macro-row">
        <el-col :span="24" class="col-flex">
          <ChinaStockIndicesCard
            :charts="dashboard?.charts"
            :loading="loading"
          />
        </el-col>
      </el-row>

      <el-row :gutter="20" class="macro-row">
        <el-col :span="24" class="col-flex">
          <CommoditiesCard
            :charts="dashboard?.charts"
            :loading="loading"
          />
        </el-col>
      </el-row>

      <el-row :gutter="20" class="macro-row">
        <el-col :span="24" class="col-flex">
          <FundPositionCard
            :charts="dashboard?.charts"
            :loading="loading"
          />
        </el-col>
      </el-row>

    </el-main>

    <MacroPopup v-model:visible="popupVisible" :data="popupData" />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import { Connection, Refresh } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

import MacroInsightsCard from '@/components/macro/MacroInsightsCard.vue'
import CoreIndicatorsCard from '@/components/macro/CoreIndicatorsCard.vue'
import ChinaStockIndicesCard from '@/components/macro/ChinaStockIndicesCard.vue'
import CommoditiesCard from '@/components/macro/CommoditiesCard.vue'
import FundPositionCard from '@/components/macro/FundPositionCard.vue'
import MacroPopup from '@/components/macro/MacroPopup.vue'
import { getMacroP0Dashboard, syncMacroData } from '@/api/macro'

/** 演示数据区块开关（暂隐藏，不删代码） */
const showMacroInsights = false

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
    if (showLoading) ElMessage.warning('宏观数据加载失败')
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
    ElMessage.warning('数据刷新失败')
  } finally {
    loading.value = false
  }
}

// 接入全局自动刷新调度器 (受顶栏统一控制，切走页面自动注销)
useAutoRefresh('MacroData', async (silent = true) => {
  await loadDashboard(!silent)
})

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
  background-color: var(--page-bg-color, #0a0e1a);
  color: var(--text-color-primary, #e2e8f0);
}

.page-header {
  padding: 22px 32px 20px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 16px;
  background: linear-gradient(180deg, rgba(16, 24, 48, 0.85) 0%, rgba(10, 15, 30, 0.95) 100%);
  border-bottom: 1px solid rgba(0, 240, 255, 0.15);
  backdrop-filter: blur(12px);
  position: relative;
}

.page-header::after {
  content: '';
  position: absolute;
  bottom: -1px;
  left: 0;
  width: 100%;
  height: 1px;
  background: linear-gradient(90deg, transparent 0%, rgba(0, 240, 255, 0.4) 30%, rgba(112, 0, 255, 0.4) 70%, transparent 100%);
}

.title-wrap {
  display: flex;
  align-items: center;
  gap: 16px;
}

.page-icon-badge {
  width: 44px;
  height: 44px;
  border-radius: 12px;
  background: linear-gradient(135deg, rgba(0, 240, 255, 0.15) 0%, rgba(112, 0, 255, 0.2) 100%);
  border: 1px solid rgba(0, 240, 255, 0.35);
  box-shadow: 0 0 16px rgba(0, 240, 255, 0.2), inset 0 0 10px rgba(0, 240, 255, 0.1);
  display: flex;
  justify-content: center;
  align-items: center;
  flex-shrink: 0;
}

.icon-inner {
  display: flex;
  align-items: center;
  justify-content: center;
  color: #00f0ff;
  filter: drop-shadow(0 0 6px rgba(0, 240, 255, 0.6));
}

.page-icon {
  font-size: 24px;
}

.title-text-group {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.title-row {
  display: flex;
  align-items: center;
  gap: 12px;
}

.page-title {
  margin: 0;
  font-size: 22px;
  font-weight: 800;
  letter-spacing: 0.04em;
  background: linear-gradient(135deg, #ffffff 0%, #d4e5ff 60%, #8ec5fc 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}

.live-tag {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 10px;
  border-radius: 20px;
  background: rgba(0, 240, 255, 0.08);
  border: 1px solid rgba(0, 240, 255, 0.3);
  box-shadow: 0 0 10px rgba(0, 240, 255, 0.15);
}

.pulse-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #00f0ff;
  box-shadow: 0 0 8px #00f0ff;
  animation: cyberPulse 2s infinite ease-in-out;
}

@keyframes cyberPulse {
  0%, 100% {
    transform: scale(1);
    opacity: 1;
    box-shadow: 0 0 8px #00f0ff;
  }
  50% {
    transform: scale(1.3);
    opacity: 0.6;
    box-shadow: 0 0 16px #00f0ff;
  }
}

.tag-txt {
  font-size: 12px;
  font-weight: 600;
  color: #00f0ff;
  letter-spacing: 0.05em;
  text-transform: uppercase;
}

.page-subtitle {
  margin: 0;
  font-size: 13px;
  color: rgba(226, 232, 240, 0.6);
  font-weight: 400;
}

.header-actions {
  display: flex;
  align-items: center;
  flex-shrink: 0;
}

.cyber-toolbar {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  padding: 6px 10px 6px 14px;
  background: rgba(15, 23, 42, 0.7);
  border: 1px solid rgba(0, 240, 255, 0.25);
  border-radius: 10px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.3), inset 0 0 12px rgba(0, 240, 255, 0.05);
  backdrop-filter: blur(10px);
}

.toolbar-label-chip {
  display: flex;
  align-items: center;
  gap: 6px;
}

.chip-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #00f0ff;
}

.date-label {
  font-size: 13px;
  font-weight: 600;
  color: #94a3b8;
  white-space: nowrap;
}

.cyber-date-picker {
  width: 136px;
}

.cyber-date-picker :deep(.el-input__wrapper) {
  height: 32px !important;
  min-height: 32px !important;
  padding: 0 10px !important;
  background: rgba(2, 6, 23, 0.6) !important;
  border: 1px solid rgba(0, 240, 255, 0.2) !important;
  border-radius: 6px !important;
  box-shadow: none !important;
  transition: all 0.25s ease;
}

.cyber-date-picker :deep(.el-input__wrapper:hover) {
  border-color: rgba(0, 240, 255, 0.5) !important;
  box-shadow: 0 0 10px rgba(0, 240, 255, 0.2) !important;
}

.cyber-date-picker :deep(.el-input__wrapper.is-focus) {
  border-color: #00f0ff !important;
  box-shadow: 0 0 14px rgba(0, 240, 255, 0.35) !important;
}

.cyber-date-picker :deep(.el-input__inner) {
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  font-size: 12.5px;
  font-weight: 600;
  color: #e2e8f0;
  text-align: center;
}

.cyber-date-picker :deep(.el-input__prefix-inner) {
  color: #00f0ff;
}

.range-separator {
  font-size: 13px;
  font-weight: 600;
  color: #64748b;
  white-space: nowrap;
}

.cyber-refresh-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 14px;
  border-radius: 6px;
  background: linear-gradient(135deg, rgba(0, 240, 255, 0.2) 0%, rgba(112, 0, 255, 0.25) 100%);
  border: 1px solid rgba(0, 240, 255, 0.4);
  color: #00f0ff;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  outline: none;
  transition: all 0.25s ease;
  box-shadow: 0 2px 8px rgba(0, 240, 255, 0.15);
}

.cyber-refresh-btn:hover:not(:disabled) {
  background: linear-gradient(135deg, rgba(0, 240, 255, 0.35) 0%, rgba(112, 0, 255, 0.4) 100%);
  border-color: #00f0ff;
  color: #ffffff;
  box-shadow: 0 0 16px rgba(0, 240, 255, 0.4);
  transform: translateY(-1px);
}

.cyber-refresh-btn:active:not(:disabled) {
  transform: translateY(0);
}

.cyber-refresh-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.is-rotating {
  animation: rotating 1.2s linear infinite;
}

@keyframes rotating {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

.dashboard-main {
  padding: 20px 24px 36px;
  background-color: var(--page-bg-color, #0a0e1a);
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

/* 简约模式兼容（Minimal Light Theme） */
html[data-theme="minimal"] .macro-dashboard-container {
  background-color: #f8fafc;
  color: #1e293b;
}

html[data-theme="minimal"] .page-header {
  background: #ffffff;
  border-bottom: 1px solid #e2e8f0;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.03);
}

html[data-theme="minimal"] .page-header::after {
  display: none;
}

html[data-theme="minimal"] .page-icon-badge {
  background: rgba(37, 99, 235, 0.1);
  border-color: rgba(37, 99, 235, 0.3);
  box-shadow: none;
}

html[data-theme="minimal"] .icon-inner {
  color: #2563eb;
  filter: none;
}

html[data-theme="minimal"] .page-title {
  background: none;
  -webkit-background-clip: initial;
  -webkit-text-fill-color: #0f172a;
  color: #0f172a;
}

html[data-theme="minimal"] .live-tag {
  background: rgba(37, 99, 235, 0.08);
  border-color: rgba(37, 99, 235, 0.25);
  box-shadow: none;
}

html[data-theme="minimal"] .pulse-dot {
  background: #2563eb;
  box-shadow: 0 0 6px rgba(37, 99, 235, 0.5);
}

html[data-theme="minimal"] .tag-txt {
  color: #2563eb;
}

html[data-theme="minimal"] .page-subtitle {
  color: #64748b;
}

html[data-theme="minimal"] .cyber-toolbar {
  background: #ffffff;
  border: 1px solid #cbd5e1;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.05);
}

html[data-theme="minimal"] .chip-dot {
  background: #2563eb;
}

html[data-theme="minimal"] .date-label {
  color: #475569;
}

html[data-theme="minimal"] .cyber-date-picker :deep(.el-input__wrapper) {
  background: #f8fafc !important;
  border-color: #cbd5e1 !important;
}

html[data-theme="minimal"] .cyber-date-picker :deep(.el-input__wrapper:hover) {
  border-color: #94a3b8 !important;
  box-shadow: none !important;
}

html[data-theme="minimal"] .cyber-date-picker :deep(.el-input__wrapper.is-focus) {
  border-color: #2563eb !important;
  box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.15) !important;
}

html[data-theme="minimal"] .cyber-date-picker :deep(.el-input__inner) {
  color: #1e293b;
}

html[data-theme="minimal"] .cyber-date-picker :deep(.el-input__prefix-inner) {
  color: #2563eb;
}

html[data-theme="minimal"] .range-separator {
  color: #94a3b8;
}

html[data-theme="minimal"] .cyber-refresh-btn {
  background: #2563eb;
  border-color: #2563eb;
  color: #ffffff;
  box-shadow: 0 1px 3px rgba(37, 99, 235, 0.2);
}

html[data-theme="minimal"] .cyber-refresh-btn:hover:not(:disabled) {
  background: #1d4ed8;
  border-color: #1d4ed8;
  color: #ffffff;
  box-shadow: 0 2px 6px rgba(37, 99, 235, 0.3);
}

html[data-theme="minimal"] .dashboard-main {
  background-color: #f8fafc;
}
</style>

