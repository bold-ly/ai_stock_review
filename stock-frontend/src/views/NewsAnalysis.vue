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
        <el-button
          :icon="Refresh"
          circle
          size="default"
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
import { ref, reactive, onMounted, onUnmounted } from 'vue'
import { Refresh, ArrowDown } from '@element-plus/icons-vue'
import { getAiOverview } from '@/api/news'
import OverviewBar from '@/components/news/OverviewBar.vue'
import HotFocus from '@/components/news/HotFocus.vue'
import EventChain from '@/components/news/EventChain.vue'
import CycleSentiment from '@/components/news/CycleSentiment.vue'
import IndustryTrends from '@/components/news/IndustryTrends.vue'

const loading = ref(false)
const aiData = ref(null)
const updateTime = ref('')

const expandedModules = reactive({
  hotFocus: true,
  eventChain: true,
  cycleSentiment: true,
  industryTrends: true,
})

let silentTimer = null

function toggleModule(key) {
  expandedModules[key] = !expandedModules[key]
}

function fmtTime() {
  return new Date().toLocaleString('zh-CN', {
    hour: '2-digit', minute: '2-digit', second: '2-digit',
  })
}

async function refreshAll() {
  loading.value = true
  try {
    const res = await getAiOverview({ retry_count: 3 })
    if (res.success && res.data) {
      aiData.value = res.data
      updateTime.value = fmtTime()
    }
  } catch (err) {
    console.error('获取AI分析数据失败:', err)
  } finally {
    loading.value = false
  }
}

function silentRefresh() {
  getAiOverview().then(res => {
    if (res.success && res.data) {
      aiData.value = res.data
      updateTime.value = fmtTime()
    }
  }).catch(() => {})
}

const onNewsRefresh = async (e) => {
  await refreshAll()
  if (e.detail?.done) e.detail.done()
}

onMounted(() => {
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
  background-color: #f0f2f5;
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
  font-size: 22px;
  font-weight: 800;
  color: #1a1a2e;
  letter-spacing: 0.5px;
  margin: 0;
}

.page-subtitle {
  font-size: 13px;
  color: #909399;
  padding-left: 12px;
  border-left: 2px solid #e8eaed;
}

.header-time {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  color: #909399;
  background: #fff;
  padding: 3px 10px;
  border-radius: 10px;
  box-shadow: 0 1px 3px rgba(0,0,0,0.04);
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
  gap: 10px;
}

.refresh-btn {
  border: 1px solid #e8eaed;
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
  border: 1px solid #e8eaed;
  background: #fff;
  transition: box-shadow 0.3s;
}

.module-card:hover {
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.05);
}

.module-card :deep(.el-card__header) {
  padding: 14px 20px;
  border-bottom: 1px solid #f0f2f5;
  cursor: pointer;
  user-select: none;
}

.module-card :deep(.el-card__body) {
  padding: 16px 20px;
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
  font-size: 18px;
}

.module-name {
  font-size: 15px;
  font-weight: 700;
  color: #1a1a2e;
}

.module-desc {
  font-size: 12px;
  color: #c0c4cc;
  padding-left: 10px;
  border-left: 1px solid #e8eaed;
}

.toggle-icon {
  font-size: 16px;
  color: #909399;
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
  .header-left {
    flex-wrap: wrap;
  }
  .page-subtitle {
    border-left: none;
    padding-left: 0;
  }
}
</style>
