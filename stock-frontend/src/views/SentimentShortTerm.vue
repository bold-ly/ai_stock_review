<template>
  <div class="sentiment-short-term-page">
    <!-- 顶部控制栏 -->
    <div class="page-header control-bar">
      <div class="control-left">
        <div class="control-pill date-pill">
          <el-icon class="pill-icon"><Filter /></el-icon>
          <span class="pill-label">选择日期</span>
          <el-date-picker
            v-model="currentDate"
            type="date"
            placeholder="选择日期"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            class="custom-date-picker"
            :clearable="false"
          />
          <el-icon class="pill-icon"><Calendar /></el-icon>
          <span class="pill-label">天数</span>
          <el-input-number
            v-model="days"
            :min="3"
            :max="180"
            :step="1"
            class="days-input dash-days-input"
            controls-position="right"
          />
        </div>

        <el-switch
          v-model="isAutoRefresh"
          class="auto-refresh-switch"
          inline-prompt
          active-text="自动刷新"
          inactive-text="自动刷新"
          @change="handleAutoRefreshChange"
          v-show="false"
        />
        <el-button type="primary" round :loading="loading" class="action-btn" @click="handleRefresh">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
      </div>
    </div>

    <!-- 短线交易情绪分析 -->
    <div class="data-panel chart-panel">
      <div class="panel-header card-header">
        <div class="title-wrapper">
          <span class="panel-title">短线交易情绪分析</span>
          <span class="panel-subtitle">
            <span class="subtitle-accent">· 午间休市</span>
            <span class="subtitle-desc">三线指标综合反映短线市场情绪变化，黄线反映人气高低，红线反映资金接力意愿，蓝线反映整体活跃度。建议结合三线走势和风险指数判断市场短线机会与风险点。</span>
          </span>
        </div>
        <div class="legend-hint">悬停查看数值 · 点击图例可切换显示</div>
      </div>

      <div v-loading="loading" class="chart-wrapper chart-box">
        <ShortTermSentimentChart :data="sentimentData" />
      </div>
    </div>

    <!-- 板数晋级率分析 -->
    <div class="data-panel chart-panel">
      <div class="panel-header card-header">
        <div class="title-wrapper">
          <span class="panel-title">板数晋级率分析</span>
          <span class="panel-subtitle muted-inline">(平均晋级率: {{ latestAvgPromotionRate }})</span>
        </div>
        <div class="legend-hint">悬停查看数值 · 点击图例可切换显示</div>
      </div>

      <div class="chart-inner-title">连板晋级率趋势图</div>
      <div v-loading="loading" class="chart-wrapper chart-box">
        <PromotionRateChart :data="promotionData" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { Filter, Refresh, Calendar } from '@element-plus/icons-vue'
import ShortTermSentimentChart from '@/components/sentiment/ShortTermSentimentChart.vue'
import PromotionRateChart from '@/components/sentiment/PromotionRateChart.vue'
import { getShortTermSentimentData, getPromotionRateData } from '@/api/sentimentShortTerm'
import { getLatestDate, DEFAULT_QUERY_DAYS } from '@/utils/dateDefaults'

const currentDate = ref(getLatestDate())
const days = ref(DEFAULT_QUERY_DAYS)

const loading = ref(false)
const isAutoRefresh = ref(true)

const sentimentData = ref([])
const promotionData = ref([])

const latestAvgPromotionRate = computed(() => {
  const last = promotionData.value[promotionData.value.length - 1]
  const rate = last?.rates?.avgRate
  return rate != null ? `${Number(rate).toFixed(2)}%` : '--'
})

const fetchData = async () => {
  loading.value = true
  try {
    const params = {
      days: days.value,
      end_date: currentDate.value
    }
    const [sentimentRes, promotionRes] = await Promise.all([
      getShortTermSentimentData(params),
      getPromotionRateData(params)
    ])

    if (sentimentRes.success) {
      sentimentData.value = sentimentRes.data
    }
    if (promotionRes.success) {
      promotionData.value = promotionRes.data
    }
  } catch (err) {
    console.error('获取短线交易情绪数据失败:', err)
  } finally {
    loading.value = false
  }
}

const handleRefresh = () => {
  fetchData()
}

const handleAutoRefreshChange = (val) => {
  if (val) {
    fetchData()
  }
}

watch([currentDate, days], () => {
  fetchData()
})

onMounted(() => {
  fetchData()
})
</script>

<style scoped lang="scss">
.sentiment-short-term-page {
  padding: 20px 20px 32px;
  background: var(--page-bg-color);
  flex: 1 0 auto;
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.page-header.control-bar {
  display: flex;
  align-items: center;
  background: var(--card-bg-color);
  border: 3px solid var(--dash-grid-border-accent);
  padding: 16px 22px;
  border-radius: 10px;
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 12px rgba(59, 113, 255, 0.08);
}

.control-left {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}

.control-pill {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 44px;
  padding: 0 18px;
  border-radius: 22px;
  background: var(--dash-box-bg);
  border: 2px solid var(--dash-grid-border);
}

.pill-icon {
  color: var(--dash-link);
  font-size: 18px;
}

.pill-label {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 600;
  white-space: nowrap;
}

.custom-date-picker {
  width: 148px !important;
}

.custom-date-picker :deep(.el-input__inner),
.custom-date-picker :deep(.el-range-input) {
  font-weight: 700;
  color: var(--text-color-primary);
  font-size: var(--dash-content);
}

.custom-date-picker :deep(.el-input__wrapper) {
  background: transparent;
  box-shadow: none;
  padding: 0;
}

.days-input {
  width: 112px;
  margin-left: 4px;
}

.days-input :deep(.el-input__wrapper) {
  background: transparent;
  box-shadow: none;
  padding: 0;
}

.days-input :deep(.el-input__inner) {
  font-weight: 700;
  color: var(--text-color-primary);
  font-size: var(--dash-content);
  text-align: center;
}

.action-btn {
  height: 42px;
  border-radius: 21px;
  font-weight: 700;
  font-size: var(--dash-content);
  padding: 0 24px;
}

.auto-refresh-switch {
  height: 42px;
}

.auto-refresh-switch :deep(.el-switch__core) {
  height: 42px;
  border-radius: 21px;
  min-width: 112px;
}

.auto-refresh-switch :deep(.el-switch__inner) {
  font-weight: 700;
  font-size: var(--dash-content-sm);
}

.auto-refresh-switch :deep(.el-switch__action) {
  width: 28px;
  height: 28px;
}

.data-panel.chart-panel {
  background: var(--card-bg-color);
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 10px;
  padding: 0;
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 12px rgba(59, 113, 255, 0.08);
  overflow: visible;
  flex-shrink: 0;
}

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  padding: 18px 22px 14px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
  flex-wrap: wrap;
}

.title-wrapper {
  display: flex;
  align-items: baseline;
  gap: 12px;
  flex-wrap: wrap;
  flex: 1;
  min-width: 0;
}

.panel-title {
  font-size: calc(var(--dash-card-title) + 2px);
  font-weight: 700;
  color: var(--text-color-primary);
  white-space: nowrap;
}

.panel-subtitle {
  font-size: var(--dash-content-sm);
  font-weight: 600;
  color: var(--dash-text-label);
  line-height: 1.6;
}

.subtitle-accent {
  color: #e6a23c;
  font-weight: 700;
}

.subtitle-desc {
  margin-left: 6px;
  color: var(--dash-text-sub);
}

.muted-inline {
  color: var(--dash-text-label);
}

.legend-hint {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}

.chart-inner-title {
  text-align: center;
  font-size: var(--dash-content);
  font-weight: 700;
  color: var(--dash-text-label);
  padding: 12px 22px 0;
}

.chart-box {
  padding: 8px 12px 20px;
  overflow: visible;
}

.chart-wrapper {
  width: 100%;
  overflow: visible;
}
</style>
