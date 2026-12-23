<template>
  <div class="dashboard-container" :class="{ 'is-preview': isPreview }">
    <!-- 主要内容区域 -->
    <el-main class="dashboard-main">
      <!-- 顶部核心指标看板 -->
      <TopMetricsBanner ref="topMetricsBannerRef" />

      <!-- 今日 30 秒 AI 盘面总结 -->
      <MarketAiBriefCard
        ref="marketAiBriefCardRef"
        :is-preview="isPreview"
        @brief-updated="handleAiBriefUpdated"
      />

      <!-- 看盘速览（5 大核心模块导览与轻量摘要） -->
      <FocusGuideBar ref="focusGuideBarRef" :is-preview="isPreview" />

      <div class="main-grid-panel dashboard-grid-panel">
        <div class="grid-cell">
          <IndexCard ref="indexCardRef" />
        </div>
        <div class="grid-cell">
          <VolumeCard ref="volumeCardRef" />
        </div>
        <div class="grid-cell">
          <SentimentCard ref="sentimentCardRef" />
        </div>
        <div class="grid-cell">
          <LimitBoardEffectCard ref="limitBoardEffectCardRef" />
        </div>
      </div>

      <div class="expand-grid-panel dashboard-grid-panel" style="margin-bottom: 16px;">
        <div class="grid-cell">
          <LimitBoardCard ref="limitBoardCardRef" />
        </div>
        <div class="grid-cell">
          <DistributionCard ref="distributionCardRef" />
        </div>
      </div>

      <div class="expand-grid-panel dashboard-grid-panel">
        <div class="grid-cell">
          <HotSectorsCard ref="hotSectorsCardRef" />
        </div>
        <div class="grid-cell">
          <CoreLeaderCard ref="coreLeaderCardRef" />
        </div>
      </div>
    </el-main>
  </div>
</template>

<script setup>
import { ref, provide, onMounted, onUnmounted } from 'vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import { DASHBOARD_AI_BRIEF_KEY } from '@/components/dashboard/dashboardAiBrief'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})
import { ElMessage } from 'element-plus'
import TopMetricsBanner from '@/components/dashboard/TopMetricsBanner.vue'
import MarketAiBriefCard from '@/components/dashboard/MarketAiBriefCard.vue'
import FocusGuideBar from '@/components/dashboard/FocusGuideBar.vue'
import IndexCard from '@/components/dashboard/IndexCard.vue'
import VolumeCard from '@/components/dashboard/VolumeCard.vue'
import DistributionCard from '@/components/dashboard/DistributionCard.vue'
import SentimentCard from '@/components/dashboard/SentimentCard.vue'
import LimitBoardCard from '@/components/dashboard/LimitBoardCard.vue'
import LimitBoardEffectCard from '@/components/dashboard/LimitBoardEffectCard.vue'
import HotSectorsCard from '@/components/dashboard/HotSectorsCard.vue'
import CoreLeaderCard from '@/components/dashboard/CoreLeaderCard.vue'

// 响应式数据
const updateTime = ref('')
const dashboardAiBrief = ref(null)
provide(DASHBOARD_AI_BRIEF_KEY, dashboardAiBrief)

const handleAiBriefUpdated = (payload) => {
  dashboardAiBrief.value = payload || null
}

// 组件引用
const topMetricsBannerRef = ref(null)
const marketAiBriefCardRef = ref(null)
const focusGuideBarRef = ref(null)
const indexCardRef = ref(null)
const volumeCardRef = ref(null)
const distributionCardRef = ref(null)
const sentimentCardRef = ref(null)
const limitBoardCardRef = ref(null)
const limitBoardEffectCardRef = ref(null)
const hotSectorsCardRef = ref(null)
const coreLeaderCardRef = ref(null)

// 更新时间
const updateCurrentTime = () => {
  const now = new Date()
  updateTime.value = now.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit'
  })
}

// 注册首页自动刷新调度器 (接入全局主心跳 + 反压锁)
const { checkTTL, markFresh } = useAutoRefresh('Dashboard', async (silent = true) => {
  await refreshAllData(silent)
})

// 刷新所有数据（分级 TTL 节流 + 静默刷新保护）
const refreshAllData = async (silent = false) => {
  try {
    const componentDefs = [
      // L1: 10秒级高频快照
      { key: 'top_metrics', ref: topMetricsBannerRef, name: '顶部核心指标', ttl: 10 },
      { key: 'index', ref: indexCardRef, name: '指数数据', ttl: 10 },
      { key: 'volume', ref: volumeCardRef, name: '成交额数据', ttl: 10 },
      { key: 'distribution', ref: distributionCardRef, name: '分布数据', ttl: 10 },

      // L2: 30秒级中频事件与题材
      { key: 'ai_brief', ref: marketAiBriefCardRef, name: 'AI盘面总结', ttl: 60 },
      { key: 'focus_guide', ref: focusGuideBarRef, name: '高频投研导览', ttl: 30 },
      { key: 'sentiment', ref: sentimentCardRef, name: '情绪数据', ttl: 30 },
      { key: 'limit_board', ref: limitBoardCardRef, name: '涨停板数据', ttl: 30 },
      { key: 'limit_board_effect', ref: limitBoardEffectCardRef, name: '打板效应数据', ttl: 30 },
      { key: 'hot_sectors', ref: hotSectorsCardRef, name: '热点板块数据', ttl: 30 },
      { key: 'core_leader', ref: coreLeaderCardRef, name: '核心龙头数据', ttl: 30 }
    ]

    // 根据 silent 模式与 TTL 判定哪些组件需要刷新
    const componentsToRefresh = componentDefs.filter(comp => {
      if (!silent) return true // 手动刷新全部强制更新
      return checkTTL(comp.key, comp.ttl)
    })

    if (componentsToRefresh.length === 0) {
      return
    }

    const promises = componentsToRefresh.map(component =>
      component.ref.value?.refreshData
        ? component.ref.value.refreshData(silent)
            .then(() => {
              markFresh(component.key)
              return { name: component.name, status: 'fulfilled' }
            })
            .catch(err => ({ name: component.name, status: 'rejected', error: err }))
        : Promise.resolve({ name: component.name, status: 'skipped' })
    )
    const results = await Promise.allSettled(promises)
    const settled = results.map(r => r.status === 'fulfilled' ? r.value : { name: 'unknown', status: 'rejected' })

    const successCount = settled.filter(r => r.status === 'fulfilled').length
    const failCount = settled.filter(r => r.status === 'rejected').length

    if (successCount > 0) {
      updateCurrentTime()
      // 仅在已登录且非静默（用户主动手动刷新）模式下弹出提示
      if (!silent && localStorage.getItem('auth_token')) {
        if (failCount > 0) {
          ElMessage.warning(`部分数据刷新成功 (${successCount}/${componentsToRefresh.length})`)
        } else {
          ElMessage.success('数据刷新成功')
        }
      }
    } else if (failCount > 0 && !silent && localStorage.getItem('auth_token')) {
      ElMessage.warning('数据刷新失败，请检查后端服务')
    }
  } catch (error) {
    if (!silent && localStorage.getItem('auth_token')) {
      ElMessage.warning('数据刷新异常，请稍后重试')
    }
  }
}

// 初始化加载数据 (首次加载全量拉取)
const initializeData = async () => {
  updateCurrentTime()
  await refreshAllData(false)
}

// 监听来自其他组件的刷新请求
const onRefreshRequest = async (e) => {
  await refreshAllData(false)
  if (e.detail?.done) e.detail.done()
}

// 生命周期
onMounted(() => {
  initializeData()
  window.addEventListener('dashboard-refresh', onRefreshRequest)
})

onUnmounted(() => {
  window.removeEventListener('dashboard-refresh', onRefreshRequest)
})
</script>

<style scoped>
.dashboard-container {
  min-height: 100vh;
  background-color: var(--page-bg-color);
}

.dashboard-main {
  padding: 20px 24px 28px;
  background-color: var(--page-bg-color);
}

/* 独立卡片栅格容器：每张卡片保有独立边界与 16px 呼吸间距 */
.dashboard-grid-panel {
  border: none;
  border-radius: 0;
  overflow: visible;
  background: transparent;
  box-shadow: none;
}

.main-grid-panel {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 16px;
}

.expand-grid-panel {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.expand-grid-panel .grid-cell {
  min-height: 460px;
}

.dashboard-grid-panel .grid-cell {
  display: flex;
  flex-direction: column;
  position: relative;
  border: none;
  min-height: 450px;
  min-width: 0;
  overflow: visible;
}

.dashboard-grid-panel .grid-cell :deep(.el-card) {
  height: 100%;
  display: flex;
  flex-direction: column;
  border: 1px solid var(--dash-panel-border-color) !important;
  border-radius: 10px !important;
  background: var(--card-bg-color);
  box-shadow: var(--dash-panel-shadow) !important;
  transform: none !important;
  min-height: 0;
  min-width: 0;
  transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.dashboard-grid-panel .grid-cell :deep(.el-card:hover) {
  transform: none !important;
  border-color: var(--dash-grid-border-accent) !important;
  box-shadow: var(--card-shadow-hover) !important;
}

.dashboard-grid-panel .grid-cell :deep(.el-card__header) {
  border-bottom: 1px solid var(--dash-grid-divider);
  flex-shrink: 0;
  box-sizing: border-box;
  min-height: 52px;
  padding: 12px 18px;
  display: flex;
  align-items: center;
}

.dashboard-grid-panel .grid-cell :deep(.el-card__header > *) {
  width: 100%;
  box-sizing: border-box;
  border-bottom: none !important;
  border-image: none !important;
}

.dashboard-grid-panel .grid-cell :deep(.el-card__body) {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  min-width: 0;
  padding: 16px 18px 18px !important;
}

.dashboard-grid-panel .grid-cell :deep(.card-content) {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  min-width: 0;
}

.main-grid-panel .grid-cell {
  min-height: 450px;
}

.main-grid-panel .grid-cell :deep(.chart-container) {
  flex: 1;
  min-height: 260px;
  min-width: 0;
  height: auto !important;
  display: flex;
  align-items: center;
  justify-content: center;
}

.dashboard-grid-panel .grid-cell :deep(.ai-analysis-box),
.dashboard-grid-panel .grid-cell :deep(.summary-stats-container),
.dashboard-grid-panel .grid-cell :deep(.ai-summary),
.dashboard-grid-panel .grid-cell :deep(.review-section) {
  flex-shrink: 0;
}

.dashboard-grid-panel .grid-cell :deep(.ai-analysis-box),
.dashboard-grid-panel .grid-cell :deep(.ai-summary),
.dashboard-grid-panel .grid-cell :deep(.review-section) {
  margin-top: auto;
}



/* 1401px~1580px 中等桌面双列态：精简刷新时间戳与脉冲标签，确保宽头部卡片单行对齐 60px */
@media (min-width: 1401px) and (max-width: 1580px) {
  .dashboard-grid-panel .grid-cell :deep(.dash-refresh-status),
  .dashboard-grid-panel .grid-cell :deep(.live-tag),
  .dashboard-grid-panel .grid-cell :deep(.cycle-resonance-tag) {
    display: none;
  }
}

/* 响应式适配 */
@media (max-width: 1400px) {
  .dashboard-main {
    padding: 16px 18px 24px;
  }

  .main-grid-panel,
  .expand-grid-panel {
    grid-template-columns: 1fr;
    gap: 16px;
    margin-bottom: 16px;
  }

  .dashboard-grid-panel .grid-cell {
    min-height: auto;
  }
}

/* 预览弹窗模式：保持 2x2 双列独立卡片栅格 */
@media (min-width: 960px) {
  .dashboard-container.is-preview .dashboard-main {
    padding: 14px;
  }

  .dashboard-container.is-preview .main-grid-panel,
  .dashboard-container.is-preview .expand-grid-panel {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 14px;
    margin-bottom: 14px;
  }

  .dashboard-container.is-preview .main-grid-panel .grid-cell,
  .dashboard-container.is-preview .expand-grid-panel .grid-cell {
    min-height: 420px;
  }
}
</style>