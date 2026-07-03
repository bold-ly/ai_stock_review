<template>
  <div class="news-analysis-page">
    <!-- 页面头部 -->
    <div class="page-header">
      <div class="header-left">
        <h1 class="page-title">AI 新闻分析</h1>
        <span class="page-subtitle">市场复盘与智能投研平台</span>
        <span v-if="updateTime" class="header-time">
          <span class="pulse-dot"></span>{{ updateTime }}
        </span>
      </div>
      <div class="header-right">
        <el-button-group class="date-shortcuts">
          <el-button
            size="small"
            :type="dateShortcut === 'today' ? 'primary' : 'default'"
            @click="selectShortcut('today')"
          >
            今日
          </el-button>
          <el-button
            size="small"
            :type="dateShortcut === 'yesterday' ? 'primary' : 'default'"
            @click="selectShortcut('yesterday')"
          >
            昨日
          </el-button>
        </el-button-group>
        <el-date-picker
          v-model="selectedDate"
          type="date"
          value-format="YYYY-MM-DD"
          format="YYYY-MM-DD"
          size="small"
          :clearable="false"
          :disabled-date="disableFutureDate"
          :prefix-icon="Calendar"
          class="analysis-date-picker"
          @change="handleDateChange"
        />
        <span v-if="analysisStamp" class="analysis-stamp">
          <el-icon><Clock /></el-icon>{{ analysisStamp }}
        </span>
        <el-button
          :icon="Refresh"
          circle
          size="small"
          :loading="loading"
          @click="refreshAll"
          class="refresh-btn"
        />
      </div>
    </div>

    <!-- 数据总览栏（始终显示） -->
    <OverviewBar
      v-if="aiData"
      :market-profile="aiData.marketProfile"
      :sentiment-index="aiData.sentimentIndex"
    />

    <!-- 主内容区域：纵向模块化布局 -->
    <div v-loading="loading" class="modules-container">
      <!-- 模块1：热点聚焦 -->
      <el-card class="module-card" shadow="never">
        <template #header>
          <div class="module-header" @click="toggleModule('hotFocus')">
            <div class="module-title">
              <span class="module-icon">&#128293;</span>
              <span class="module-name">热点聚焦</span>
              <span class="module-desc">行业热度 · 概念主题 · 风格板块</span>
            </div>
            <el-icon :class="{ rotated: !expandedModules.hotFocus }" class="toggle-icon">
              <ArrowDown />
            </el-icon>
          </div>
        </template>
        <div v-show="expandedModules.hotFocus" class="module-body">
          <HotFocus :data="aiData?.hotFocus" />
        </div>
      </el-card>

      <!-- 模块2：核心事件与逻辑推演 -->
      <el-card class="module-card" shadow="never">
        <template #header>
          <div class="module-header" @click="toggleModule('eventChain')">
            <div class="module-title">
              <span class="module-icon">⚡</span>
              <span class="module-name">核心事件与逻辑推演</span>
              <span class="module-desc">宏观事件 · 产业链传导 · 资产定价</span>
            </div>
            <el-icon :class="{ rotated: !expandedModules.eventChain }" class="toggle-icon">
              <ArrowDown />
            </el-icon>
          </div>
        </template>
        <div v-show="expandedModules.eventChain" class="module-body">
          <EventChain :data="aiData?.eventChain" />
        </div>
      </el-card>

      <!-- 模块3：周期定位与情绪监控 -->
      <el-card class="module-card" shadow="never">
        <template #header>
          <div class="module-header" @click="toggleModule('cycleSentiment')">
            <div class="module-title">
              <span class="module-icon">&#128200;</span>
              <span class="module-name">周期定位与情绪监控</span>
              <span class="module-desc">经济周期 · 情绪雷达图 · 行为特征</span>
            </div>
            <el-icon :class="{ rotated: !expandedModules.cycleSentiment }" class="toggle-icon">
              <ArrowDown />
            </el-icon>
          </div>
        </template>
        <div v-show="expandedModules.cycleSentiment" class="module-body">
          <CycleSentiment :data="aiData?.cycleSentiment" />
        </div>
      </el-card>

      <!-- 模块4：产业趋势 -->
      <el-card class="module-card" shadow="never">
        <template #header>
          <div class="module-header" @click="toggleModule('industryTrends')">
            <div class="module-title">
              <span class="module-icon">&#127891;</span>
              <span class="module-name">产业趋势</span>
              <span class="module-desc">行业主题 · 生命周期 · 核心洞察</span>
            </div>
            <el-icon :class="{ rotated: !expandedModules.industryTrends }" class="toggle-icon">
              <ArrowDown />
            </el-icon>
          </div>
        </template>
        <div v-show="expandedModules.industryTrends" class="module-body">
          <IndustryTrends :data="aiData?.industryTrends" />
        </div>
      </el-card>

      <!-- 空状态 -->
      <el-empty v-if="!aiData && !loading" description="暂无AI分析数据，请点击刷新" :image-size="80" />
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onUnmounted } from 'vue'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})
import { Refresh, ArrowDown, Calendar, Clock } from '@element-plus/icons-vue'
import { getAiOverview } from '@/api/news'
import OverviewBar from '@/components/news/OverviewBar.vue'
import HotFocus from '@/components/news/HotFocus.vue'
import EventChain from '@/components/news/EventChain.vue'
import CycleSentiment from '@/components/news/CycleSentiment.vue'
import IndustryTrends from '@/components/news/IndustryTrends.vue'

const loading = ref(false)
const aiData = ref(null)
const updateTime = ref('')
const selectedDate = ref(formatDate(new Date()))

const expandedModules = reactive({
  hotFocus: true,
  eventChain: true,
  cycleSentiment: true,
  industryTrends: true,
})

let silentTimer = null

const dateShortcut = computed(() => {
  if (selectedDate.value === formatDate(new Date())) return 'today'
  if (selectedDate.value === getRelativeDate(-1)) return 'yesterday'
  return 'custom'
})

const analysisStamp = computed(() => {
  const stamp = formatDateTime(aiData.value?.updateTime || updateTime.value)
  if (!stamp) return ''

  const change = aiData.value?.marketProfile?.newsCountChange
  if (change == null) return stamp
  if (change > 0) return `${stamp}(${change}篇新增)`
  if (change < 0) return `${stamp}(较昨日减少${Math.abs(change)}篇)`
  return `${stamp}(较昨日持平)`
})

function toggleModule(key) {
  expandedModules[key] = !expandedModules[key]
}

function formatDate(date) {
  const year = date.getFullYear()
  const month = String(date.getMonth() + 1).padStart(2, '0')
  const day = String(date.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

function getRelativeDate(offset) {
  const date = new Date()
  date.setDate(date.getDate() + offset)
  return formatDate(date)
}

function fmtTime() {
  return new Date().toLocaleString('zh-CN', {
    hour: '2-digit', minute: '2-digit', second: '2-digit',
  })
}

function formatDateTime(value) {
  if (!value) return ''
  const normalized = String(value).replace('T', ' ').replace(/-/g, '/')
  const date = new Date(normalized)
  if (Number.isNaN(date.getTime())) return String(value)
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: 'numeric',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  })
}

function disableFutureDate(date) {
  const today = new Date()
  today.setHours(23, 59, 59, 999)
  return date.getTime() > today.getTime()
}

function buildQueryParams() {
  const params = { retry_count: 3 }
  if (selectedDate.value && selectedDate.value !== formatDate(new Date())) {
    params.trade_date = selectedDate.value
  }
  return params
}

async function loadAiData({ silent = false } = {}) {
  if (!silent) loading.value = true
  try {
    const res = await getAiOverview(buildQueryParams())
    if (res.success && res.data) {
      aiData.value = res.data
      updateTime.value = res.data.updateTime || fmtTime()
    }
  } catch (err) {
    console.error('获取AI分析数据失败:', err)
  } finally {
    if (!silent) loading.value = false
  }
}

async function refreshAll() {
  await loadAiData()
}

function silentRefresh() {
  loadAiData({ silent: true })
}

function selectShortcut(type) {
  selectedDate.value = type === 'yesterday' ? getRelativeDate(-1) : formatDate(new Date())
  refreshAll()
}

function handleDateChange(value) {
  selectedDate.value = value || formatDate(new Date())
  refreshAll()
}

const onNewsRefresh = async (e) => {
  await refreshAll()
  if (e.detail?.done) e.detail.done()
}

onMounted(() => {
  if (props.isPreview) return
  refreshAll()
  silentTimer = setInterval(silentRefresh, 300000)
  window.addEventListener('news-refresh', onNewsRefresh)
})

onUnmounted(() => {
  if (silentTimer) clearInterval(silentTimer)
  window.removeEventListener('news-refresh', onNewsRefresh)
})
</script>

<style scoped>
.news-analysis-page {
  padding: 20px 24px;
  min-height: 100vh;
  background-color: var(--page-bg-color);
}

/* ====== 页面头部 ====== */
.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 14px;
}

.page-title {
  font-size: 24px;
  font-weight: 800;
  color: var(--text-color-primary);
  letter-spacing: 0.5px;
  margin: 0;
}

.page-subtitle {
  font-size: 15px;
  color: var(--text-color-secondary);
  padding-left: 12px;
  border-left: 2px solid var(--border-color-light);
}

.header-time {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 13px;
  color: var(--text-color-secondary);
  background: var(--card-bg-color);
  padding: 3px 10px;
  border-radius: 10px;
  box-shadow: 0 1px 3px rgba(0,0,0,0.04);
  border: 1px solid var(--border-color-lighter);
}

.pulse-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #67C23A;
  animation: dotPulse 2s infinite;
}

@keyframes dotPulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.4; transform: scale(1.4); }
}

.header-right {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  flex-wrap: wrap;
}

.date-shortcuts :deep(.el-button) {
  min-width: 48px;
  font-weight: 600;
}

.analysis-date-picker {
  width: 148px;
}

.analysis-stamp {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 30px;
  padding: 0 10px;
  border-left: 1px solid var(--border-color-light);
  font-size: 14px;
  color: var(--text-color-regular);
  white-space: nowrap;
}

.analysis-stamp :deep(.el-icon) {
  color: #909399;
}

.refresh-btn {
  border: 1px solid var(--border-color-light);
  transition: transform 0.3s;
}

.refresh-btn:active {
  transform: rotate(180deg);
}

/* ====== 模块容器 ====== */
.modules-container {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

/* ====== 模块卡片 ====== */
.module-card {
  border-radius: 10px;
  border: 1px solid var(--border-color-light);
  background: var(--card-bg-color);
  transition: box-shadow 0.3s;
}

.module-card:hover {
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.05);
}

.module-card :deep(.el-card__header) {
  padding: 14px 20px;
  border-bottom: 1px solid var(--border-color-lighter);
  cursor: pointer;
  user-select: none;
  color: var(--text-color-primary);
}

.module-card :deep(.el-card__body) {
  padding: 16px 20px;
  color: var(--text-color-primary);
}

.module-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.module-title {
  display: flex;
  align-items: center;
  gap: 10px;
}

.module-icon {
  font-size: 20px;
}

.module-name {
  font-size: 17px;
  font-weight: 700;
  color: var(--text-color-primary);
}

.module-desc {
  font-size: 14px;
  color: var(--text-color-placeholder);
  padding-left: 10px;
  border-left: 1px solid var(--border-color-light);
}

.toggle-icon {
  font-size: 18px;
  color: var(--text-color-secondary);
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.toggle-icon.rotated {
  transform: rotate(-90deg);
}

.module-body {
  animation: fadeSlideIn 0.35s cubic-bezier(0.4, 0, 0.2, 1);
}

@keyframes fadeSlideIn {
  from {
    opacity: 0;
    transform: translateY(-8px);
  }
  to {
    opacity: 1;
    transform: translateY(0);
  }
}

/* ====== Responsive ====== */
@media (max-width: 768px) {
  .news-analysis-page {
    padding: 12px;
  }
  .page-header {
    flex-direction: column;
    align-items: flex-start;
    gap: 10px;
  }
  .header-right {
    width: 100%;
    justify-content: flex-start;
  }
  .header-left {
    flex-wrap: wrap;
  }
  .analysis-stamp {
    width: 100%;
    border-left: none;
    padding-left: 0;
  }
  .page-subtitle {
    border-left: none;
    padding-left: 0;
  }
}
</style>
