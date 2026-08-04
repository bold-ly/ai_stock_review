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

    <!-- 错误/空状态 -->
    <EmptyState
      v-if="pageError"
      type="error"
      message="看板数据加载失败"
      :show-refresh="true"
      @refresh="fetchData"
    />
    <EmptyState
      v-else-if="!loading && !dashboard.themeRanking.length"
      type="no-data"
      message="暂无题材晋级数据"
      sub-message="请确认所选日期为交易日且已收盘"
    />

    <div v-else class="board-content" v-loading="loading">
      <!-- 顶部区域 -->
      <div class="layout-row row-top">
        <div class="panel-card col-left-small flex-col-container">
          <MarketSentiment :data="dashboard.marketSentiment" />
          <div class="section-divider"></div>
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
          <LimitUpTimeline :data="dashboard.timeline" :theme-name="selectedTheme" />
        </div>
      </div>

      <!-- 底部明细区域上层 -->
      <div class="layout-row row-bottom">
        <LimitUpEchelon :data="dashboard.echelon" :theme-name="selectedTheme" class="flex-1" @stock-select="selectStock" />
        <PromotionRadar :data="dashboard.radar" class="flex-1" />
        <MarketKeyMetrics :data="dashboard.metrics" :stock-name="selectedStock?.name || dashboard.currentTheme?.leaderInfo?.name" class="flex-1" />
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

import EmptyState from '@/components/EmptyState.vue'

const queryDate = ref(getLatestDate())
const loading = ref(false)
const updateTime = ref('')
const pageError = ref(false)
const selectedStock = ref(null)

const dashboard = ref({
  marketSentiment: null, todayHot: [], themeRanking: [],
  currentTheme: null, distribution: [], timeline: [],
  echelon: [], radar: null, metrics: [], score: null,
  comparison: [], suggestion: null,
  _rankingsRaw: [],   // 后端原始 rankings 数组，供主题切换
})

const selectedTheme = ref('')

// ── 工具函数 ──────────────────────────────────────────────

function buildCurrentTheme(ranking) {
  const roles = ranking.roles || []
  const leader = roles.find(r => r.role === '龙头') || roles[0]
  const mainForce = roles.find(r => r.role === '中军')
  const core = roles.find(r => r.role === '核心')

  function card(r, type) {
    if (!r) return null
    const c = {
      name: r.name, role: type, code: r.code,
      height: r.boardLabel || '—', time: r.firstSealTime || '—',
      seal: r.sealAmountYi ? `${r.sealAmountYi.toFixed(2)}亿` : '—',
      turnover: `${(r.turnoverRate || 0).toFixed(1)}%`,
    }
    if (type === '龙头') {
      c.bigOrder = '—'  // 资金流向从 echelon 侧读取
    } else if (type === '中军') {
      c.change = r.changePct != null ? `${r.changePct >= 0 ? '+' : ''}${r.changePct.toFixed(1)}%` : '—'
      c.flow = '—'
    } else if (type === '核心') {
      c.d5 = '—'; c.d10 = '—'; c.d20 = '—'
      c.limitUpStr = r.ztStat || '—'
    }
    return c
  }

  return {
    name: ranking.themeName,
    limitUpCount: ranking.limitUpCount,
    leaderHeight: `${ranking.leaderBoards}板`,
    leaderSeal: ranking.leaderSealAmountYi ? `${ranking.leaderSealAmountYi.toFixed(2)}亿` : '—',
    sectorChange: ranking.sectorChangePct != null ? `${ranking.sectorChangePct >= 0 ? '+' : ''}${ranking.sectorChangePct.toFixed(1)}%` : '—',
    leaderInfo: card(leader, '龙头'),
    mainInfo: card(mainForce, '中军'),
    coreInfo: card(core, '核心'),
  }
}

function buildEchelonFromStocks(stocks) {
  return (stocks || []).map(s => ({
    code: s.code || '', name: s.name || '',
    height: `${s.boardCount || 0}板`,
    time: s.firstSealTime || '—',
    breakCount: String(s.boardCount || '—'),
    role: s.role || s._role || '后排',
    seal: s.sealAmount ? `${(s.sealAmount / 1e8).toFixed(2)}亿` : '—',
    turnover: `${(s.turnoverRate || 0).toFixed(1)}%`,
    bigOrder: s._bigOrder || '—',
    auc: String(s.volumeRatio || s['量比'] || '—'),
    score: s._score || null,
    metrics: s._metrics || [],
    radarData: s._radarData || [],
  }))
}

function selectStock(stock) {
  if (!stock) return
  selectedStock.value = stock

  // 雷达：选中股 vs 龙头
  const echelon = dashboard.value.echelon || []
  const leader = echelon.find(e => e.role === '龙头') || echelon[0]
  if (stock.radarData && stock.radarData.length) {
    const stockName = stock.name || ''
    const leaderName = leader?.name || '龙头'
    dashboard.value.radar = {
      indicator: [
        { name: '情绪环境', max: 25 }, { name: '题材强度', max: 25 },
        { name: '个股强度', max: 30 }, { name: '技术位置', max: 20 },
        { name: '竞价质量', max: 15 }, { name: '封单健康度', max: 15 },
      ],
      selectedData: stock.radarData,
      leaderData: leader?.radarData || stock.radarData,
      selectedName: stockName,
      leaderName: leaderName,
    }
  }
  // 指标和评分
  dashboard.value.metrics = stock.metrics || []
  dashboard.value.score = stock.score || null
}

// ── 数据加载 ──────────────────────────────────────────────

async function fetchData() {
  loading.value = true
  pageError.value = false
  try {
    const res = await getThemePromotionDashboard({ date: queryDate.value, days: 10 })
    if (res && res.success && res.data) {
      dashboard.value = {
        marketSentiment: res.data.marketSentiment || null,
        todayHot: res.data.todayHot || [],
        themeRanking: res.data.themeRanking || [],
        currentTheme: res.data.currentTheme || null,
        distribution: res.data.distribution || [],
        timeline: res.data.timeline || [],
        echelon: res.data.echelon || [],
        radar: res.data.radar || null,
        metrics: res.data.metrics || [],
        score: res.data.score || null,
        comparison: res.data.comparison || [],
        suggestion: res.data.suggestion || null,
        _rankingsRaw: res.data.rankingsRaw || [],
      }
      updateTime.value = res.data.updatedAt || ''
      if (!selectedTheme.value && res.data.themeRanking?.length > 0) {
        selectedTheme.value = res.data.themeRanking[0].name
      }
      // 默认选中龙头
      const leader = (res.data.echelon || []).find(e => e.role === '龙头') || res.data.echelon?.[0]
      if (leader) selectStock(leader)
    } else {
      pageError.value = true
    }
  } catch (e) {
    console.error(e)
    pageError.value = true
  } finally {
    loading.value = false
  }
}

function handleThemeSelect(theme) {
  if (!theme || !theme.name) return
  selectedTheme.value = theme.name

  const ranking = dashboard.value._rankingsRaw?.find(r => r.themeName === theme.name)
  if (!ranking) return

  // 重建 currentTheme
  dashboard.value.currentTheme = buildCurrentTheme(ranking)

  // 重建 timeline
  dashboard.value.timeline = ranking.sealTimeline || []

  // 重建 echelon
  dashboard.value.echelon = buildEchelonFromStocks(ranking.stocks)

  // 重置选中个股为龙头
  const leader = dashboard.value.echelon.find(e => e.role === '龙头') || dashboard.value.echelon[0]
  if (leader) selectStock(leader)
}

onMounted(() => { fetchData() })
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

.flex-col-container {
  display: flex;
  flex-direction: column;
  padding: 16px;
  box-sizing: border-box;
  height: 100%;
  overflow: hidden;
}

.section-divider {
  height: 1px;
  border-bottom: 1px dashed #ebeef5;
  margin: 16px 0;
  flex-shrink: 0;
}

.flex-1 {
  flex: 1;
  min-width: 0;
}

/* 第一行：左小，中大，右偏大 */
.row-top {
  align-items: stretch;
  height: 680px;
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
  align-items: stretch;
  height: 380px;
  .col-half {
    flex: 0 0 calc(50% - 8px);
    width: calc(50% - 8px);
  }
}

/* 底部结构 */
.row-bottom {
  align-items: stretch;
  height: 380px;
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
