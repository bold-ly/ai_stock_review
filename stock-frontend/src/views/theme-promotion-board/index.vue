<template>
  <div class="theme-promotion-board-page">
    <header class="page-header">
      <div class="header-left">
        <el-icon class="title-icon" color="#67C23A"><DataAnalysis /></el-icon>
        <h1 class="page-title">多题材连板晋级分析看板</h1>
        <span class="sub-label">参考数据，不建议投资</span>
        <span class="meta-date">交易日 {{ queryDate }} - 日快照 (15:10 落库, 含盘口/K线)</span>
      </div>
      <div class="header-actions">
        <el-date-picker
          v-model="queryDate"
          type="date"
          value-format="YYYY-MM-DD"
          format="YYYY-MM-DD"
          :clearable="false"
          :editable="false"
          class="date-picker"
        />
        <el-button round :loading="loading" @click="fetchData">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
        <span class="update-time">数据更新: {{ updateTime }}</span>
      </div>
    </header>

    <div class="board-content" v-loading="loading">
      <!-- 顶部区域 -->
      <div class="layout-row row-top">
        <div class="col-left-small flex-col-gap">
          <MarketSentiment :data="dashboard.marketSentiment" />
          <TodayHot :data="dashboard.todayHot" />
        </div>
        <div class="col-center">
          <ThemeRanking :data="dashboard.themeRanking" :active-theme="selectedTheme" @select="handleThemeSelect" />
        </div>
        <div class="col-right">
          <CurrentThemeHeader :data="dashboard.currentTheme" />
        </div>
      </div>

      <!-- 中部图表区域 -->
      <div class="layout-row row-mid">
        <div class="col-half">
          <ThemeDistribution :data="dashboard.distribution" />
        </div>
        <div class="col-half">
          <LimitUpTimeline :data="dashboard.timeline" />
        </div>
      </div>

      <!-- 底部明细区域上层 -->
      <div class="layout-row row-bottom">
        <LimitUpEchelon :data="dashboard.echelon" class="flex-1" />
        <PromotionRadar :data="dashboard.radar" class="flex-1" />
        <MarketKeyMetrics :data="dashboard.metrics" class="flex-1" />
      </div>

      <!-- 底部明细区域下层 -->
      <div class="layout-row row-bottom">
        <StockPromotionScore :data="dashboard.score" class="flex-1" />
        <ThemePromotionCompare :data="dashboard.comparison" class="flex-1" />
        <OperationSuggestion :data="dashboard.suggestion" class="flex-1" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { Refresh, DataAnalysis } from '@element-plus/icons-vue'
import { getThemePromotionDashboard } from '@/api/themePromotionBoard'
import { getLatestDate } from '@/utils/dateDefaults'

// 导入所有子组件
import MarketSentiment from './components/MarketSentiment.vue'
import TodayHot from './components/TodayHot.vue'
import ThemeRanking from './components/ThemeRanking.vue'
import CurrentThemeHeader from './components/CurrentThemeHeader.vue'
import ThemeDistribution from './components/ThemeDistribution.vue'
import LimitUpTimeline from './components/LimitUpTimeline.vue'
import LimitUpEchelon from './components/LimitUpEchelon.vue'
import PromotionRadar from './components/PromotionRadar.vue'
import MarketKeyMetrics from './components/MarketKeyMetrics.vue'
import StockPromotionScore from './components/StockPromotionScore.vue'
import ThemePromotionCompare from './components/ThemePromotionCompare.vue'
import OperationSuggestion from './components/OperationSuggestion.vue'

const queryDate = ref(getLatestDate())
const loading = ref(false)
const updateTime = ref('')
const dashboard = ref({
  marketSentiment: null,
  todayHot: null,
  themeRanking: null,
  currentTheme: null,
  distribution: null,
  timeline: null,
  echelon: null,
  radar: null,
  metrics: null,
  score: null,
  comparison: null,
  suggestion: null
})

const selectedTheme = ref('航天')

async function fetchData() {
  loading.value = true
  try {
    const res = await getThemePromotionDashboard({ date: queryDate.value, themeName: selectedTheme.value })
    if (res.success && res.data) {
      dashboard.value = res.data
      updateTime.value = `${queryDate.value} 15:11:37` // 假数据时间
    }
  } catch (e) {
    console.error(e)
  } finally {
    loading.value = false
  }
}

function handleThemeSelect(theme) {
  if (selectedTheme.value !== theme.name) {
    selectedTheme.value = theme.name
    fetchData()
  }
}

onMounted(() => {
  fetchData()
})
</script>

<style scoped lang="scss">
.theme-promotion-board-page {
  padding: 16px 20px 24px;
  min-height: 100%;
  background-color: var(--el-bg-color-page, #f5f7fa);
  color: var(--el-text-color-primary, #303133);
}

/* Header */
.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 16px;
  background: var(--el-bg-color, #fff);
  padding: 12px 20px;
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0,0,0,0.05);

  .header-left {
    display: flex;
    align-items: center;
    gap: 12px;

    .title-icon {
      font-size: 24px;
    }

    .page-title {
      margin: 0;
      font-size: 22px;
      font-weight: bold;
    }

    .sub-label {
      font-size: 13px;
      color: #909399;
      background: #f4f4f5;
      padding: 2px 8px;
      border-radius: 4px;
    }

    .meta-date {
      font-size: 13px;
      color: #909399;
    }
  }

  .header-actions {
    display: flex;
    align-items: center;
    gap: 12px;

    .date-picker {
      width: 140px;
    }

    .update-time {
      font-size: 13px;
      color: #909399;
      margin-left: 8px;
    }
  }
}

/* 布局工具 */
.board-content {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.layout-row {
  display: flex;
  gap: 16px;
  width: 100%;
}

.flex-col-gap {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.flex-1 {
  flex: 1;
  min-width: 0;
}

/* 第一行：左小，中大，右偏大 */
.row-top {
  align-items: stretch;
  .col-left-small {
    flex: 0 0 24%;
  }
  .col-center {
    flex: 0 0 38%;
  }
  .col-right {
    flex: 0 0 38%;
  }
}

/* 第二行：对半开 */
.row-mid {
  .col-half {
    flex: 0 0 calc(50% - 8px);
    width: calc(50% - 8px);
  }
}

/* 底部结构 */
.row-bottom {
  align-items: stretch;
}

/* 通用面板卡片样式预设，供子组件调用 */
:deep(.panel-card) {
  background: var(--el-bg-color, #fff);
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0,0,0,0.05);
  padding: 16px;
  height: 100%;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;

  .panel-header {
    display: flex;
    align-items: center;
    margin-bottom: 12px;
    font-size: 16px;
    font-weight: bold;
    color: var(--el-text-color-primary, #303133);
    
    .panel-icon {
      margin-right: 8px;
    }
  }
}
</style>
