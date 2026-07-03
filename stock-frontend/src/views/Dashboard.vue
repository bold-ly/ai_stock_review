<template>
  <div class="dashboard-container">
    <!-- 主要内容区域 -->
    <el-main class="dashboard-main">
      <el-row :gutter="20" class="main-grid">
        <!-- 左上：大盘指数 -->
        <el-col :xs="24" :lg="12" class="grid-item">
          <IndexCard ref="indexCardRef" />
        </el-col>

        <!-- 右上：市场成交额与资金流向 -->
        <el-col :xs="24" :lg="12" class="grid-item">
          <VolumeCard ref="volumeCardRef" />
        </el-col>

        <!-- 左下：市场涨跌分布 -->
        <el-col :xs="24" :lg="12" class="grid-item">
          <DistributionCard ref="distributionCardRef" />
        </el-col>

        <!-- 右下：市场情绪 -->
        <el-col :xs="24" :lg="12" class="grid-item">
          <SentimentCard ref="sentimentCardRef" />
        </el-col>
      </el-row>

      <!-- 扩展模块（可折叠） -->
      <el-collapse v-model="expandedPanels" class="expand-section">
        <el-collapse-item title="涨停强度分析" name="limit-board">
          <el-row :gutter="20">
            <el-col :xs="24" :lg="12">
              <LimitBoardCard ref="limitBoardCardRef" />
            </el-col>
            <el-col :xs="24" :lg="12">
              <LimitBoardEffectCard ref="limitBoardEffectCardRef" />
            </el-col>
          </el-row>
        </el-collapse-item>
        <el-collapse-item title="热点题材看板" name="hot-sectors">
          <el-row :gutter="20">
            <el-col :xs="24" :lg="12">
              <HotSectorsCard ref="hotSectorsCardRef" />
            </el-col>
            <el-col :xs="24" :lg="12">
              <CoreLeaderCard ref="coreLeaderCardRef" />
            </el-col>
          </el-row>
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

.main-grid {
  margin-bottom: 24px;
}

.grid-item {
  margin-bottom: 20px;
  min-height: auto;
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
  background: transparent;
}

.expand-section :deep(.el-collapse-item__header) {
  background-color: var(--card-bg-color);
  border-radius: 8px 8px 0 0;
  padding: 0 16px;
  font-weight: 500;
  border-bottom: 1px solid var(--border-color-light);
  color: var(--text-color-primary);
}

.expand-section :deep(.el-collapse-item__wrap) {
  border: none;
}

.expand-section :deep(.el-collapse-item__content) {
  background-color: var(--card-bg-color);
  border-radius: 0 0 8px 8px;
  padding: 20px;
  color: var(--text-color-primary);
}

/* 响应式适配 */
@media (max-width: 768px) {
  .dashboard-main {
    padding: 16px;
  }
  
  .main-grid {
    margin-bottom: 16px;
  }
}
</style>