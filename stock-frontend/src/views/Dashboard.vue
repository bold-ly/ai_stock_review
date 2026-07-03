<template>
  <div class="dashboard-container">
    <!-- 主要内容区域 -->
    <el-main class="dashboard-main">
      <div class="main-grid-panel dashboard-grid-panel">
        <div class="grid-cell">
          <IndexCard ref="indexCardRef" />
        </div>
        <div class="grid-cell">
          <VolumeCard ref="volumeCardRef" />
        </div>
        <div class="grid-cell">
          <DistributionCard ref="distributionCardRef" />
        </div>
        <div class="grid-cell">
          <SentimentCard ref="sentimentCardRef" />
        </div>
      </div>

      <!-- 扩展模块（可折叠） -->
      <el-collapse v-model="expandedPanels" class="expand-section">
        <el-collapse-item title="涨停强度分析" name="limit-board">
          <div class="expand-grid-panel dashboard-grid-panel">
            <div class="grid-cell">
              <LimitBoardCard ref="limitBoardCardRef" />
            </div>
            <div class="grid-cell">
              <LimitBoardEffectCard ref="limitBoardEffectCardRef" />
            </div>
          </div>
        </el-collapse-item>
        <el-collapse-item title="热点题材看板" name="hot-sectors">
          <div class="expand-grid-panel dashboard-grid-panel">
            <div class="grid-cell">
              <HotSectorsCard ref="hotSectorsCardRef" />
            </div>
            <div class="grid-cell">
              <CoreLeaderCard ref="coreLeaderCardRef" />
            </div>
          </div>
        </el-collapse-item>
      </el-collapse>
    </el-main>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})
import { ElMessage } from 'element-plus'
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
const expandedPanels = ref(['limit-board', 'hot-sectors'])

// 组件引用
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

// 刷新所有数据（并行加载）
const refreshAllData = async () => {
  try {
    const components = [
      { ref: indexCardRef, name: '指数数据' },
      { ref: volumeCardRef, name: '成交额数据' },
      { ref: distributionCardRef, name: '分布数据' },
      { ref: sentimentCardRef, name: '情绪数据' },
      { ref: limitBoardCardRef, name: '涨停板数据' },
      { ref: limitBoardEffectCardRef, name: '打板效应数据' },
      { ref: hotSectorsCardRef, name: '热点板块数据' },
      { ref: coreLeaderCardRef, name: '核心龙头数据' }
    ]

    // 并行发起所有请求，互不阻塞
    const promises = components.map(component =>
      component.ref.value?.refreshData
        ? component.ref.value.refreshData()
            .then(() => ({ name: component.name, status: 'fulfilled' }))
            .catch(err => ({ name: component.name, status: 'rejected', error: err }))
        : Promise.resolve({ name: component.name, status: 'skipped' })
    )

    const results = await Promise.allSettled(promises)
    const settled = results.map(r => r.status === 'fulfilled' ? r.value : { name: 'unknown', status: 'rejected' })

    const successCount = settled.filter(r => r.status === 'fulfilled').length
    const failCount = settled.filter(r => r.status === 'rejected').length

    if (successCount > 0) {
      updateCurrentTime()
      if (failCount > 0) {
        ElMessage.warning(`部分数据刷新成功 (${successCount}/${components.length})`)
      } else {
        ElMessage.success('数据刷新成功')
      }
    } else if (failCount > 0) {
      ElMessage.error('数据刷新失败，请检查后端服务')
    }
  } catch (error) {
    ElMessage.error('数据刷新异常，请稍后重试')
  }
}

// 初始化加载数据
const initializeData = async () => {
  updateCurrentTime()
  await refreshAllData()
}

// 监听来自 App.vue 的刷新事件
const onRefreshRequest = async (e) => {
  await refreshAllData()
  if (e.detail?.done) e.detail.done()
}

// 生命周期
onMounted(() => {
  if (props.isPreview) return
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
  padding: 24px;
  background-color: var(--page-bg-color);
}

/* 通用网格面板：彩色渐变横竖分隔线 */
.dashboard-grid-panel {
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow: 0 2px 12px rgba(59, 113, 255, 0.08);
}

.main-grid-panel {
  display: grid;
  grid-template-columns: 1fr 1fr;
  grid-template-rows: auto auto;
  margin-bottom: 24px;
}

.expand-grid-panel {
  display: grid;
  grid-template-columns: 1fr 1fr;
  grid-template-rows: auto;
}

.expand-grid-panel .grid-cell {
  min-height: 520px;
}

.dashboard-grid-panel .grid-cell {
  display: flex;
  flex-direction: column;
  position: relative;
  border: none;
  min-height: 480px;
}

/* 竖向渐变分隔线（左列右侧） */
.dashboard-grid-panel .grid-cell:nth-child(odd)::after {
  content: '';
  position: absolute;
  top: 16px;
  right: 0;
  bottom: 16px;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  z-index: 2;
  pointer-events: none;
}

.dashboard-grid-panel .grid-cell:nth-child(even)::after {
  display: none;
}

/* 横向渐变分隔线（首行底部） */
.main-grid-panel .grid-cell:nth-child(-n + 2)::before {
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

/* 卡片填满格子 */
.dashboard-grid-panel .grid-cell :deep(.el-card) {
  height: 100%;
  display: flex;
  flex-direction: column;
  border: none;
  border-radius: 0;
  box-shadow: none !important;
  transform: none !important;
  min-height: 0;
}

.dashboard-grid-panel .grid-cell :deep(.el-card:hover) {
  transform: none !important;
  box-shadow: none !important;
}

.dashboard-grid-panel .grid-cell :deep(.el-card__header) {
  border-bottom: 2px solid var(--dash-grid-border);
  flex-shrink: 0;
}

.dashboard-grid-panel .grid-cell :deep(.el-card__body) {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  overflow: visible;
}

.dashboard-grid-panel .grid-cell :deep(.card-content) {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.main-grid-panel .grid-cell {
  min-height: 500px;
}

.main-grid-panel .grid-cell :deep(.chart-container) {
  flex: 1;
  min-height: 260px;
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

.expand-section {
  margin-top: 24px;
  background: transparent;
  border: none;
}

.expand-section :deep(.el-collapse) {
  border: none;
}

.expand-section :deep(.el-collapse-item) {
  margin-bottom: 20px;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow: 0 2px 12px rgba(59, 113, 255, 0.08);
}

.expand-section :deep(.el-collapse-item:last-child) {
  margin-bottom: 0;
}

.expand-section :deep(.el-collapse-item__header) {
  background-color: var(--card-bg-color);
  border-radius: 0;
  padding: 0 20px;
  height: 52px;
  line-height: 52px;
  font-weight: 600;
  font-size: var(--dash-card-title);
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
  color: var(--text-color-primary);
}

.expand-section :deep(.el-collapse-item__wrap) {
  border: none;
}

.expand-section :deep(.el-collapse-item__content) {
  background-color: var(--card-bg-color);
  border-radius: 0;
  padding: 0;
  color: var(--text-color-primary);
}

/* 响应式适配 */
@media (max-width: 768px) {
  .dashboard-main {
    padding: 16px;
  }

  .main-grid-panel,
  .expand-grid-panel {
    grid-template-columns: 1fr;
    margin-bottom: 16px;
  }

  .dashboard-grid-panel .grid-cell {
    min-height: auto;
  }

  .dashboard-grid-panel .grid-cell::after {
    display: none !important;
  }

  .main-grid-panel .grid-cell::before {
    left: 0;
    right: 0;
    height: 3px;
    background: var(--dash-grid-h-line);
  }

  .main-grid-panel .grid-cell:last-child::before,
  .expand-grid-panel .grid-cell::before {
    display: none;
  }

  .expand-grid-panel .grid-cell:not(:last-child) {
    border-bottom: 3px solid transparent;
    border-image: var(--dash-grid-h-line) 1;
  }
}
</style>