<template>
  <div class="news-analysis-page">
    <!-- 页面头部 -->
    <div class="page-header">
      <div class="page-header-inner">
      <div class="header-left">
        <h1 class="page-title">AI 新闻分析</h1>
        <span class="page-subtitle">市场复盘与智能投研平台</span>
        <el-tag
          v-if="aiData?.isFallback"
          type="warning"
          effect="light"
          size="small"
          class="fallback-badge"
        >
          展示上一次最新研报（{{ aiData.fallbackDate || (aiData.updateTime ? aiData.updateTime.slice(0, 10) : '') }} {{ (aiData.fallbackTime || aiData.updateTime || '').slice(11, 16) }}）
        </el-tag>
      </div>
      <div v-if="!isPreview" class="header-right">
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
        <span v-if="analysisStamp" class="analysis-stamp">{{ analysisStamp }}</span>
        <el-button
          size="small"
          type="primary"
          :icon="MagicStick"
          :loading="aiGenerating"
          :disabled="countdownSeconds > 0"
          @click="handleAiRegenerate"
          class="ai-generate-btn"
        >
          {{ countdownSeconds > 0 ? `重新生成 (${countdownSeconds}s)` : 'AI 重新生成' }}
        </el-button>
        <el-button
          :icon="Refresh"
          circle
          size="small"
          :loading="loading"
          @click="refreshAll"
          class="refresh-btn"
        />
      </div>
      <div v-else class="header-right">
        <el-tag type="info" effect="plain" size="small">示例研报预览 · 每日盘中/盘后定时更新</el-tag>
      </div>
      </div>
    </div>

    <!-- 主内容：统一面板 + 模块分隔 -->
    <div v-if="pageError" class="error-state-wrapper">
      <EmptyState type="no-data" message="暂无AI分析数据" />
    </div>
    <template v-else>
      <div class="modules-stack">
      <div class="module-block">
        <div class="module-header" @click="toggleModule('overview')">
          <div class="module-title">
            <span class="module-icon">&#128202;</span>
            <span class="module-name">市场数据概览</span>
            <span class="module-desc">新闻数量 · 情绪指数 · AI研判 · 风险提示</span>
          </div>
          <el-icon :class="{ rotated: !expandedModules.overview }" class="toggle-icon">
            <ArrowDown />
          </el-icon>
        </div>
        <div v-show="expandedModules.overview" class="module-body overview-module-body">
          <OverviewBar
            v-if="aiData"
            :market-profile="aiData.marketProfile"
            :sentiment-index="aiData.sentimentIndex"
          />
          <div v-else class="overview-empty">暂无概览数据</div>
        </div>
      </div>

      <div class="module-block">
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
        <div v-show="expandedModules.hotFocus" class="module-body">
          <HotFocus :data="aiData?.hotFocus" />
        </div>
      </div>

      <div class="module-block">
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
        <div v-show="expandedModules.eventChain" class="module-body">
          <EventChain :data="aiData?.eventChain" />
        </div>
      </div>

      <div class="module-block">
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
        <div v-show="expandedModules.cycleSentiment" class="module-body">
          <CycleSentiment :data="aiData?.cycleSentiment" />
        </div>
      </div>

      <div class="module-block">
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
        <div v-show="expandedModules.industryTrends" class="module-body">
          <IndustryTrends :data="aiData?.industryTrends" />
        </div>
      </div>

      <EmptyState v-if="!aiData && !loading" type="no-data" message="暂无AI分析数据，请点击刷新" />
    </div>
    </template>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onUnmounted } from 'vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})
import { Refresh, ArrowDown, Calendar, MagicStick } from '@element-plus/icons-vue'
import { getAiOverview, generateAiOverview } from '@/api/news'
import { ElMessage, ElMessageBox, ElLoading } from 'element-plus'
import OverviewBar from '@/components/news/OverviewBar.vue'
import HotFocus from '@/components/news/HotFocus.vue'
import EventChain from '@/components/news/EventChain.vue'
import CycleSentiment from '@/components/news/CycleSentiment.vue'
import IndustryTrends from '@/components/news/IndustryTrends.vue'
import EmptyState from '@/components/EmptyState.vue'

import { getLatestDate } from '@/utils/dateDefaults'

const loading = ref(false)
const aiGenerating = ref(false)
const countdownSeconds = ref(0)
let countdownTimer = null
const aiData = ref(null)
const pageError = ref(false)
const updateTime = ref('')
const selectedDate = ref(getLatestDate())

const startCountdown = (seconds = 60) => {
  countdownSeconds.value = seconds
  if (countdownTimer) clearInterval(countdownTimer)
  countdownTimer = setInterval(() => {
    if (countdownSeconds.value > 0) {
      countdownSeconds.value--
    } else {
      clearInterval(countdownTimer)
      countdownTimer = null
    }
  }, 1000)
}

const handleAiRegenerate = async () => {
  if (countdownSeconds.value > 0 || aiGenerating.value) return

  try {
    await ElMessageBox.confirm(
      '将调用大模型深度研判所选日期的核心资讯与逻辑推演，生成耗时约 30~50 秒。是否立即开始？',
      'AI 深度分析重新生成',
      {
        confirmButtonText: '立即生成',
        cancelButtonText: '取消',
        type: 'info'
      }
    )
  } catch {
    return
  }

  aiGenerating.value = true
  const loadingInstance = ElLoading.service({
    lock: true,
    text: '大模型正在深度解析市场资讯与事件链，请稍候（约需 30 秒）...',
    background: 'rgba(0, 0, 0, 0.7)'
  })

  try {
    const params = buildQueryParams()
    const res = await generateAiOverview(params)
    if (res && res.success) {
      const payload = res.data || {}
      const status = payload.status
      if (status === 'cooldown') {
        ElMessage.info(payload.message || '当前已是最新研报')
      } else if (status === 'in_progress') {
        ElMessage.warning(payload.message || 'AI 深度分析正在执行中，请稍候')
      } else if (status === 'generated') {
        ElMessage.success('✨ ' + (payload.message || 'AI 深度分析研报已更新！'))
      } else {
        ElMessage.warning(payload.message || '未获取到最新分析结果')
      }

      if (payload.data) {
        aiData.value = payload.data
        updateTime.value = payload.data.updateTime || fmtTime()
      }
      startCountdown(60)
    } else {
      ElMessage.error(res?.message || '生成失败，请重试')
    }
  } catch (err) {
    console.error('触发 AI 深度分析失败:', err)
    ElMessage.error('触发 AI 深度分析失败，请稍后重试')
  } finally {
    loadingInstance.close()
    aiGenerating.value = false
  }
}

const expandedModules = reactive({
  overview: true,
  hotFocus: true,
  eventChain: true,
  cycleSentiment: true,
  industryTrends: true,
})



const dateShortcut = computed(() => {
  if (selectedDate.value === getLatestDate()) return 'today'
  if (selectedDate.value === getRelativeDate(-1)) return 'yesterday'
  return 'custom'
})

const analysisStamp = computed(() => {
  const change = aiData.value?.marketProfile?.newsCountChange
  if (change == null) return ''
  if (change > 0) return `较昨日 +${change}篇`
  if (change < 0) return `较昨日减少${Math.abs(change)}篇`
  return '较昨日 持平'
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
    pageError.value = false
    if (res.success && res.data) {
      const newTime = res.data.updateTime || fmtTime()
      if (silent && updateTime.value && newTime !== updateTime.value) {
        ElMessage.success('✨ 发现最新的 AI 大盘研判报告，已为您自动更新！')
      }
      aiData.value = res.data
      updateTime.value = newTime
    }
  } catch (err) {
    console.error('获取AI分析数据失败:', err)
    if (!silent || !aiData.value) {
      pageError.value = true
    }
  } finally {
    if (!silent) loading.value = false
  }
}

async function refreshAll() {
  await loadAiData({ silent: false })
}

// 接入全局自动刷新调度器 (受顶栏心跳控制)
useAutoRefresh('NewsAnalysis', (silent = true) => loadAiData({ silent }))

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
  refreshAll()
  window.addEventListener('news-refresh', onNewsRefresh)
})

onUnmounted(() => {
  if (countdownTimer) {
    clearInterval(countdownTimer)
    countdownTimer = null
  }
  window.removeEventListener('news-refresh', onNewsRefresh)
})
</script>

<style scoped>
.news-analysis-page {
  padding: 24px;
  min-height: 100vh;
  background-color: var(--page-bg-color);
}

/* ====== 页面头部 ====== */
.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
  padding: 0;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  background: var(--card-bg-color);
  box-shadow: 0 2px 12px rgba(59, 113, 255, 0.08);
  overflow: hidden;
}

.page-header-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  padding: 16px 20px;
  flex-wrap: wrap;
  gap: 12px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.page-title {
  font-size: var(--dash-card-title);
  font-weight: 700;
  color: var(--text-color-primary);
  letter-spacing: 0.5px;
  margin: 0;
}

.page-subtitle {
  font-size: var(--dash-content);
  color: var(--dash-text-sub);
  padding-left: 12px;
  border-left: 2px solid var(--dash-grid-divider);
}

.fallback-badge {
  margin-left: 8px;
  font-weight: 500;
  border-radius: 4px;
}

.header-right {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
  flex-wrap: wrap;
}

.date-shortcuts :deep(.el-button) {
  min-width: 52px;
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

.analysis-date-picker {
  width: 168px;
}

.analysis-date-picker :deep(.el-input__wrapper) {
  background-color: var(--dash-box-bg);
  box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
}

.analysis-date-picker :deep(.el-input__inner),
.analysis-date-picker :deep(input) {
  color: var(--dash-text-label) !important;
  font-size: var(--dash-content);
  font-weight: 600;
}

.analysis-date-picker :deep(.el-input__prefix),
.analysis-date-picker :deep(.el-input__suffix) {
  color: var(--dash-link);
}

.analysis-stamp {
  display: inline-flex;
  align-items: center;
  height: 32px;
  padding: 0 12px;
  border-left: 2px solid var(--dash-grid-border);
  font-size: var(--dash-content-sm);
  color: var(--dash-text-sub);
  white-space: nowrap;
}

.ai-generate-btn {
  font-weight: 500;
  border-radius: 6px;
  background: linear-gradient(135deg, #409EFF 0%, #3a8ee6 100%);
  border: none;
}

.ai-generate-btn:hover {
  opacity: 0.9;
}

.refresh-btn {
  border: 1px solid var(--dash-grid-border);
  transition: transform 0.3s;
  color: var(--dash-text-label);
}

.refresh-btn:active {
  transform: rotate(180deg);
}

/* ====== 模块统一面板 ====== */
.modules-stack {
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow: 0 2px 12px rgba(59, 113, 255, 0.08);
}

.module-block {
  position: relative;
}

.module-block:not(:last-child)::after {
  content: '';
  position: absolute;
  left: 16px;
  right: 16px;
  bottom: 0;
  height: 3px;
  background: var(--dash-grid-h-line);
  border-radius: 2px;
  z-index: 2;
  pointer-events: none;
}

.module-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 20px;
  cursor: pointer;
  user-select: none;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.module-title {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.module-icon {
  font-size: 22px;
}

.module-name {
  font-size: var(--dash-card-title);
  font-weight: 600;
  color: var(--text-color-primary);
}

.module-desc {
  font-size: var(--dash-content);
  color: var(--dash-text-sub);
  padding-left: 10px;
  border-left: 2px solid var(--dash-grid-border);
}

.toggle-icon {
  font-size: 20px;
  color: var(--dash-link);
  transition: transform 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.toggle-icon.rotated {
  transform: rotate(-90deg);
}

.module-body {
  padding: 16px 20px 20px;
  animation: fadeSlideIn 0.35s cubic-bezier(0.4, 0, 0.2, 1);
}

.overview-module-body {
  padding: 0;
}

.overview-empty {
  padding: 24px 20px;
  text-align: center;
  font-size: var(--dash-content);
  color: var(--dash-text-sub);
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

/* ====== AI Thinking Overlay ====== */
.modules-stack {
  position: relative; /* Ensure overlay covers it */
}

.ai-thinking-overlay {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  z-index: 999;
  background: rgba(255, 255, 255, 0.7);
  backdrop-filter: blur(8px);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
}

[data-theme="dark"] .ai-thinking-overlay {
  background: rgba(18, 18, 18, 0.85);
}

.ai-brain-container {
  position: relative;
  width: 100px;
  height: 100px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 24px;
}

.ai-brain-ring {
  position: absolute;
  width: 100%;
  height: 100%;
  border-radius: 50%;
  border: 2px dashed #409EFF;
  animation: spin 6s linear infinite;
  opacity: 0.8;
}

.ai-brain-core {
  width: 40px;
  height: 40px;
  background: #764ba2;
  border-radius: 50%;
  box-shadow: 0 0 20px 10px rgba(118, 75, 162, 0.5), 0 0 40px 15px rgba(64, 158, 255, 0.4);
  animation: pulseCore 2s ease-in-out infinite;
}

.ai-generating-title {
  font-size: 20px;
  font-weight: bold;
  color: #409EFF;
  margin-bottom: 24px;
  letter-spacing: 2px;
  text-shadow: 0 0 8px rgba(64, 158, 255, 0.3);
}

.ai-steps {
  display: flex;
  flex-direction: column;
  gap: 16px;
  width: 320px;
}

.ai-step {
  display: flex;
  align-items: center;
  gap: 12px;
  font-size: 14px;
  color: var(--dash-text-sub);
  opacity: 0.4;
  transition: all 0.3s;
}

.ai-step.active {
  opacity: 1;
  color: var(--text-color-primary);
}

.step-icon {
  width: 24px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #409EFF;
  font-size: 18px;
}

.pending-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

@keyframes pulseCore {
  0% { transform: scale(0.9); opacity: 0.8; box-shadow: 0 0 10px rgba(118, 75, 162, 0.4); }
  50% { transform: scale(1.2); opacity: 1; box-shadow: 0 0 30px rgba(64, 158, 255, 0.8); }
  100% { transform: scale(0.9); opacity: 0.8; box-shadow: 0 0 10px rgba(118, 75, 162, 0.4); }
}

/* ====== Responsive ====== */
@media (max-width: 768px) {
  .news-analysis-page {
    padding: 16px;
  }
  .page-header-inner {
    flex-direction: column;
    align-items: flex-start;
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
  .module-desc {
    width: 100%;
    border-left: none;
    padding-left: 0;
    margin-top: 4px;
  }
}
</style>
