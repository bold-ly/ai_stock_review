<template>
  <div class="dashboard-container">
    <!-- 顶部导航栏 -->
    <el-header class="dashboard-header">
      <div class="header-left">
        <h1 class="system-title">股市复盘系统</h1>
        <el-tabs v-model="activeTab" class="nav-tabs">
          <el-tab-pane label="首页" name="home"></el-tab-pane>
          <el-tab-pane label="新闻词云图" name="news"></el-tab-pane>
          <el-tab-pane label="自定义模块" name="custom"></el-tab-pane>
        </el-tabs>
      </div>
      <div class="header-right">
        <el-button 
          type="primary" 
          :icon="Refresh" 
          :loading="isRefreshing"
          @click="handleRefresh"
        >
          {{ isRefreshing ? '刷新中...' : '刷新数据' }}
        </el-button>
        <el-button type="info" link size="small" @click="goToTest">
          字段测试
        </el-button>
        <el-button type="success" link size="small" @click="goToDistributionTest">
          分布测试
        </el-button>
        <span class="update-time">更新时间：{{ updateTime }}</span>
        <el-dropdown>
          <el-avatar :size="32" src="/avatar.png" />
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item>个人设置</el-dropdown-item>
              <el-dropdown-item>退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </el-header>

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
      </el-collapse>
    </el-main>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import IndexCard from '@/components/dashboard/IndexCard.vue'
import VolumeCard from '@/components/dashboard/VolumeCard.vue'
import DistributionCard from '@/components/dashboard/DistributionCard.vue'
import SentimentCard from '@/components/dashboard/SentimentCard.vue'
import LimitBoardCard from '@/components/dashboard/LimitBoardCard.vue'
import LimitBoardEffectCard from '@/components/dashboard/LimitBoardEffectCard.vue'

// 路由
const router = useRouter()

// 响应式数据
const activeTab = ref('home')
const updateTime = ref('')
const expandedPanels = ref([])
const isRefreshing = ref(false)

// 组件引用
const indexCardRef = ref(null)
const volumeCardRef = ref(null)
const distributionCardRef = ref(null)
const sentimentCardRef = ref(null)
const limitBoardCardRef = ref(null)
const limitBoardEffectCardRef = ref(null)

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

// 刷新所有数据
const refreshAllData = async () => {
  try {
    console.log('开始刷新数据...')
    const promises = []
    
    if (indexCardRef.value?.refreshData) {
      promises.push(indexCardRef.value.refreshData().catch(err => {
        console.error('指数数据刷新失败:', err)
        return null
      }))
    }
    if (volumeCardRef.value?.refreshData) {
      promises.push(volumeCardRef.value.refreshData().catch(err => {
        console.error('成交额数据刷新失败:', err)
        return null
      }))
    }
    if (distributionCardRef.value?.refreshData) {
      promises.push(distributionCardRef.value.refreshData().catch(err => {
        console.error('分布数据刷新失败:', err)
        return null
      }))
    }
    if (sentimentCardRef.value?.refreshData) {
      promises.push(sentimentCardRef.value.refreshData().catch(err => {
        console.error('情绪数据刷新失败:', err)
        return null
      }))
    }
    if (limitBoardCardRef.value?.refreshData) {
      promises.push(limitBoardCardRef.value.refreshData().catch(err => {
        console.error('涨停板数据刷新失败:', err)
        return null
      }))
    }
    if (limitBoardEffectCardRef.value?.refreshData) {
      promises.push(limitBoardEffectCardRef.value.refreshData().catch(err => {
        console.error('打板效应数据刷新失败:', err)
        return null
      }))
    }

    // 等待所有请求完成（包括失败的）
    const results = await Promise.allSettled(promises)
    
    // 统计成功和失败的数量
    const successCount = results.filter(result => result.status === 'fulfilled').length
    const failCount = results.filter(result => result.status === 'rejected').length
    
    console.log(`数据刷新完成: 成功 ${successCount}, 失败 ${failCount}`)
    
    if (successCount > 0) {
      updateCurrentTime()
      if (failCount > 0) {
        ElMessage.warning(`部分数据刷新成功 (${successCount}/${promises.length})`)
      } else {
        ElMessage.success('数据刷新成功')
      }
    } else if (failCount > 0) {
      ElMessage.error('数据刷新失败，请检查后端服务')
    }
  } catch (error) {
    console.error('数据刷新异常:', error)
    ElMessage.error('数据刷新异常，请稍后重试')
  }
}

// 手动刷新处理
const handleRefresh = async () => {
  if (isRefreshing.value) {
    return
  }
  
  isRefreshing.value = true
  try {
    await refreshAllData()
  } finally {
    isRefreshing.value = false
  }
}

// 初始化加载数据
const initializeData = async () => {
  updateCurrentTime()
  isRefreshing.value = true
  try {
    await refreshAllData()
  } finally {
    isRefreshing.value = false
  }
}

// 跳转到测试页面
const goToTest = () => {
  router.push('/test')
}

// 跳转到分布测试页面
const goToDistributionTest = () => {
  router.push('/test-distribution')
}

// 生命周期
onMounted(() => {
  initializeData()
})
</script>

<style scoped>
.dashboard-container {
  min-height: 100vh;
  background-color: #f5f7fa;
}

.dashboard-header {
  background: white;
  border-bottom: 1px solid #e4e7ed;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 24px;
  height: 64px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 32px;
}

.system-title {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  color: #303133;
}

.nav-tabs {
  margin-bottom: 0;
}

.nav-tabs :deep(.el-tabs__header) {
  margin: 0;
}

.nav-tabs :deep(.el-tabs__nav-wrap::after) {
  display: none;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.header-right .el-button {
  transition: all 0.3s ease;
}

.header-right .el-button:not(.is-link):hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.3);
}

.update-time {
  font-size: 14px;
  color: #909399;
}

.dashboard-main {
  padding: 24px;
}

.main-grid {
  margin-bottom: 24px;
}

.grid-item {
  margin-bottom: 20px;
}

.expand-section {
  margin-top: 24px;
}

.expand-section :deep(.el-collapse-item__header) {
  background-color: white;
  border-radius: 8px 8px 0 0;
  padding: 0 16px;
  font-weight: 500;
}

.expand-section :deep(.el-collapse-item__content) {
  background-color: white;
  border-radius: 0 0 8px 8px;
  padding: 20px;
}

/* 响应式适配 */
@media (max-width: 768px) {
  .header-left {
    gap: 16px;
  }
  
  .system-title {
    font-size: 18px;
  }
  
  .dashboard-main {
    padding: 16px;
  }
  
  .main-grid {
    margin-bottom: 16px;
  }
}
</style>