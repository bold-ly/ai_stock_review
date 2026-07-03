<template>
  <div class="news-container">
    <!-- 日期筛选栏 -->
    <div class="date-filter-bar">
      <span class="filter-label">查询日期：</span>
      <el-date-picker
        v-model="selectedDate"
        type="date"
        placeholder="选择日期"
        format="YYYY-MM-DD"
        value-format="YYYY-MM-DD"
        size="default"
        :clearable="true"
        @change="onDateChange"
      />
      <el-button
        type="primary"
        size="default"
        @click="fetchData"
        :loading="isLoading"
        class="query-btn"
      >
        查询
      </el-button>
      <el-tag v-if="queryDate" type="info" effect="plain">
        当前查看：{{ queryDate }}
      </el-tag>
    </div>

    <!-- 顶部统计卡片 -->
    <el-row :gutter="16" class="stat-row">
      <el-col :xs="12" :sm="6">
        <el-card class="stat-card total" shadow="hover">
          <div class="stat-icon">
            <el-icon :size="28"><Document /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ overview.totalCount || 0 }}</div>
            <div class="stat-label">新闻总数</div>
          </div>
        </el-card>
      </el-col>
      <el-col :xs="12" :sm="6">
        <el-card class="stat-card positive" shadow="hover">
          <div class="stat-icon">
            <el-icon :size="28"><TrendCharts /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ overview.positiveCount || 0 }}</div>
            <div class="stat-label">积极 ({{ overview.positivePct || 0 }}%)</div>
          </div>
        </el-card>
      </el-col>
      <el-col :xs="12" :sm="6">
        <el-card class="stat-card neutral" shadow="hover">
          <div class="stat-icon">
            <el-icon :size="28"><Minus /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ overview.neutralCount || 0 }}</div>
            <div class="stat-label">中性 ({{ overview.neutralPct || 0 }}%)</div>
          </div>
        </el-card>
      </el-col>
      <el-col :xs="12" :sm="6">
        <el-card class="stat-card negative" shadow="hover">
          <div class="stat-icon">
            <el-icon :size="28"><Bottom /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ overview.negativeCount || 0 }}</div>
            <div class="stat-label">消极 ({{ overview.negativePct || 0 }}%)</div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 主内容区域 -->
    <el-row :gutter="16" class="main-row">
      <!-- 左侧：词云图 -->
      <el-col :xs="24" :lg="14">
        <el-card class="wordcloud-card" shadow="hover">
          <template #header>
            <div class="card-header">
              <div class="header-left">
                <span class="card-title">新闻热词云图</span>
                <el-tag size="small" type="info">{{ overview.updateTime }}</el-tag>
              </div>
              <div class="wordcloud-toolbar">
                <el-input
                  v-model="keywordSearch"
                  placeholder="搜索关键词"
                  size="small"
                  clearable
                  @input="filterKeywords"
                  class="search-input"
                >
                  <template #prefix>
                    <el-icon><Search /></el-icon>
                  </template>
                </el-input>
                <el-select v-model="topN" size="small" style="width: 85px" @change="changeTopN">
                  <el-option label="TOP 50" :value="50" />
                  <el-option label="TOP 100" :value="100" />
                  <el-option label="TOP 150" :value="150" />
                  <el-option label="TOP 300" :value="300" />
                </el-select>
                <el-button
                  type="primary"
                  size="small"
                  :icon="Refresh"
                  :loading="wordcloudLoading"
                  @click="refreshWordcloud"
                >
                  刷新词云
                </el-button>
              </div>
            </div>
          </template>
          <div ref="wordcloudRef" class="wordcloud-chart"></div>
        </el-card>
      </el-col>

      <!-- 右侧上：情绪趋势 -->
      <el-col :xs="24" :lg="10">
        <el-card class="trend-card" shadow="hover">
          <template #header>
            <div class="card-header">
              <span class="card-title">情绪趋势（近7天）</span>
            </div>
          </template>
          <div ref="trendRef" class="trend-chart"></div>
        </el-card>

        <!-- 右侧下：消极新闻列表（前4条） -->
        <el-card class="negative-card" shadow="hover">
          <template #header>
            <div class="card-header">
              <span class="card-title">消极情绪 TOP 新闻</span>
            </div>
          </template>
          <div class="negative-list" v-if="topNegative.length > 0">
            <div
              v-for="(item, index) in topNegative.slice(0, 4)"
              :key="index"
              class="negative-item"
            >
              <div class="negative-index">{{ index + 1 }}</div>
              <div class="negative-content">
                <div class="negative-title">
                  <el-tag type="danger" size="small" effect="dark" class="sentiment-tag">
                    消极
                  </el-tag>
                  <span class="negative-title-text">{{ item.title }}</span>
                </div>
                <div class="negative-meta">
                  <span class="meta-source">{{ item.source }}</span>
                  <span class="meta-time">{{ item.publishTime }}</span>
                  <span class="meta-score">情绪得分: {{ item.sentimentScore }}</span>
                </div>
              </div>
            </div>
          </div>
          <el-empty v-else description="暂无消极新闻数据" />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { Document, TrendCharts, Minus, Bottom, Refresh, Search } from '@element-plus/icons-vue'
import { getNewsOverview, getNewsKeywords } from '@/api/news'
import * as echarts from 'echarts'
import 'echarts-wordcloud'
import { getChartTheme, chartLegend, chartXAxis, chartYAxis, chartTooltip, onChartThemeChange } from '@/utils/chartTheme'

// 数据
const overview = ref({})
const topNegative = ref([])
const isLoading = ref(false)

// 日期筛选
const selectedDate = ref(null)
const queryDate = ref('')

// 词云图独立控制
const keywordSearch = ref('')
const topN = ref(150)
const wordcloudLoading = ref(false)
const allKeywords = ref([])    // 原始关键词列表（完整TOP 300）
const displayKeywords = ref([]) // 当前显示的关键词

// 图表实例
const wordcloudRef = ref(null)
const trendRef = ref(null)
let wordcloudChart = null
let trendChart = null

// 情绪颜色
const sentimentColors = {
  positive: '#67C23A',
  neutral: '#909399',
  negative: '#F56C6C'
}

// 日期选择变更
function onDateChange(val) {
  queryDate.value = val || ''
  if (val) {
    fetchData()
  }
}

// 获取数据
async function fetchData() {
  isLoading.value = true
  try {
    const params = {}
    const date = queryDate.value || ''
    if (date) {
      params.trade_date = date
    }
    const res = await getNewsOverview(params)
    if (res.success && res.data) {
      overview.value = res.data
      topNegative.value = res.data.topNegative || []
      // 保存完整关键词，供搜索过滤和TOP N切换
      allKeywords.value = res.data.keywords || []
      displayKeywords.value = allKeywords.value.slice(0, topN.value)
      await nextTick()
      renderWordcloud(displayKeywords.value)
      renderTrend(res.data.trend || [])
    } else {
      ElMessage.warning(res.message || '获取新闻数据失败')
    }
  } catch (err) {
    console.error('获取新闻数据失败:', err)
    ElMessage.error('获取新闻数据失败，请检查后端服务')
  } finally {
    isLoading.value = false
  }
}

// 渲染词云图
function renderWordcloud(keywords) {
  if (!wordcloudRef.value) return
  if (!wordcloudChart) {
    wordcloudChart = echarts.init(wordcloudRef.value)
  }

  const data = keywords.map(item => ({
    name: item.name,
    value: item.value,
  }))

  const option = {
    tooltip: {
      show: true,
      formatter: (params) => `${params.name}: ${params.value}次`
    },
    series: [{
      type: 'wordCloud',
      shape: 'circle',
      left: 'center',
      top: 'center',
      width: '90%',
      height: '90%',
      sizeRange: [16, 64],
      rotationRange: [-45, 45],
      rotationStep: 15,
      gridSize: 8,
      drawOutOfBound: false,
      layoutAnimation: true,
      textStyle: {
        fontFamily: 'sans-serif',
        fontWeight: 'bold',
        color: function () {
          const colors = [
            '#F56C6C', '#E6A23C', '#67C23A', '#409EFF', '#909399',
            '#e74c3c', '#f39c12', '#2ecc71', '#3498db', '#9b59b6',
            '#1abc9c', '#e67e22', '#2980b9', '#8e44ad', '#27ae60',
          ]
          return colors[Math.floor(Math.random() * colors.length)]
        }
      },
      emphasis: {
        focus: 'self',
        textStyle: {
          shadowBlur: 10,
          shadowColor: 'rgba(0,0,0,0.15)',
        }
      },
      data: data,
    }]
  }

  wordcloudChart.setOption(option)
}

// 独立刷新词云图
async function refreshWordcloud() {
  wordcloudLoading.value = true
  try {
    const res = await getNewsKeywords({ top_n: Math.max(topN.value, 300) })
    if (res.success && res.data) {
      allKeywords.value = res.data
      keywordSearch.value = ''
      applyWordcloudDisplay()
    } else {
      ElMessage.warning(res.message || '获取词云数据失败')
    }
  } catch (err) {
    console.error('刷新词云失败:', err)
    ElMessage.error('刷新词云失败')
  } finally {
    wordcloudLoading.value = false
  }
}

// 搜索过滤
function filterKeywords() {
  applyWordcloudDisplay()
}

// TOP N 切换
function changeTopN() {
  applyWordcloudDisplay()
}

// 应用显示：搜索过滤 + TOP N 截取
function applyWordcloudDisplay() {
  let list = allKeywords.value
  const search = keywordSearch.value.trim()
  if (search) {
    list = list.filter(item => item.name.includes(search))
  }
  displayKeywords.value = list.slice(0, topN.value)
  renderWordcloud(displayKeywords.value)
}

// 渲染情绪趋势图
function renderTrend(trend) {
  if (!trendRef.value) return
  if (!trendChart) {
    trendChart = echarts.init(trendRef.value)
  }

  const dates = trend.map(t => t.date)
  const positiveData = trend.map(t => t.positiveCount)
  const neutralData = trend.map(t => t.neutralCount)
  const negativeData = trend.map(t => t.negativeCount)

  const option = {
    tooltip: chartTooltip({ trigger: 'axis', axisPointer: { type: 'cross' } }),
    legend: chartLegend(['积极', '中性', '消极'], { top: 0 }),
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      top: '36px',
      containLabel: true,
    },
    xAxis: chartXAxis({
      type: 'category',
      data: dates,
      boundaryGap: false,
      axisLabel: {
        formatter: (val) => val.slice(5),
      },
    }),
    yAxis: chartYAxis({
      type: 'value',
      minInterval: 1,
    }),
    series: [
      {
        name: '积极',
        type: 'line',
        smooth: true,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 2, color: sentimentColors.positive },
        itemStyle: { color: sentimentColors.positive },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(103, 194, 58, 0.25)' },
            { offset: 1, color: 'rgba(103, 194, 58, 0.02)' },
          ]),
        },
        data: positiveData,
      },
      {
        name: '中性',
        type: 'line',
        smooth: true,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 2, color: sentimentColors.neutral },
        itemStyle: { color: sentimentColors.neutral },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(144, 147, 153, 0.2)' },
            { offset: 1, color: 'rgba(144, 147, 153, 0.02)' },
          ]),
        },
        data: neutralData,
      },
      {
        name: '消极',
        type: 'line',
        smooth: true,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 2, color: sentimentColors.negative },
        itemStyle: { color: sentimentColors.negative },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(245, 108, 108, 0.25)' },
            { offset: 1, color: 'rgba(245, 108, 108, 0.02)' },
          ]),
        },
        data: negativeData,
      },
    ],
  }

  trendChart.setOption(option)
}


// 窗口自适应
function handleResize() {
  wordcloudChart?.resize()
  trendChart?.resize()
}

function refreshTrendChart() {
  if (overview.value?.trend) {
    renderTrend(overview.value.trend)
  }
}

// 监听顶部栏刷新事件（全局刷新时清除日期筛选）
const onNewsRefresh = async (e) => {
  selectedDate.value = null
  queryDate.value = ''
  await fetchData()
  if (e.detail?.done) e.detail.done()
}

onMounted(() => {
  fetchData()
  window.addEventListener('resize', handleResize)
  window.addEventListener('news-refresh', onNewsRefresh)
  onChartThemeChange(refreshTrendChart)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  window.removeEventListener('news-refresh', onNewsRefresh)
  wordcloudChart?.dispose()
  trendChart?.dispose()
})
</script>

<style scoped>
.news-container {
  padding: 20px;
  min-height: 100vh;
  background-color: var(--page-bg-color);
}

/* 日期筛选栏 */
.date-filter-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
  padding: 12px 20px;
  background: var(--news-filter-bg);
  border-radius: 8px;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.06);
  border: 1px solid var(--border-color-lighter);
}

.filter-label {
  font-size: 16px;
  color: var(--text-color-regular);
  font-weight: 500;
  white-space: nowrap;
}

.query-btn {
  flex-shrink: 0;
}

.date-filter-bar :deep(.el-date-editor) {
  width: 160px;
}

/* 统计卡片 */
.stat-row {
  margin-bottom: 16px;
}

.stat-card {
  display: flex;
  align-items: center;
  padding: 16px 20px;
  border-radius: 8px;
  transition: transform 0.2s;
}

.stat-card:hover {
  transform: translateY(-2px);
}

.stat-card :deep(.el-card__body) {
  display: flex;
  align-items: center;
  padding: 0;
  width: 100%;
}

.stat-icon {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-right: 16px;
  flex-shrink: 0;
}

.stat-card.total .stat-icon {
  background: rgba(64, 158, 255, 0.1);
  color: #409EFF;
}

.stat-card.positive .stat-icon {
  background: rgba(103, 194, 58, 0.1);
  color: #67C23A;
}

.stat-card.neutral .stat-icon {
  background: rgba(144, 147, 153, 0.1);
  color: #909399;
}

.stat-card.negative .stat-icon {
  background: rgba(245, 108, 108, 0.1);
  color: #F56C6C;
}

.stat-info {
  flex: 1;
}

.stat-value {
  font-size: 32px;
  font-weight: 700;
  line-height: 1.2;
  color: var(--dash-number);
}

.stat-label {
  font-size: 15px;
  color: var(--text-color-secondary);
  margin-top: 4px;
}

/* 主内容区 — 左右等高 */
.main-row {
  margin-bottom: 16px;
  display: flex;
  align-items: stretch;
}

.main-row .el-col {
  display: flex;
  flex-direction: column;
}

.wordcloud-card,
.trend-card,
.negative-card {
  border-radius: 8px;
  margin-bottom: 16px;
}

.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.card-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-color-primary);
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.wordcloud-toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
}

.search-input {
  width: 180px;
}

/* 词云卡片撑满左侧高度 */
.wordcloud-card {
  flex: 1;
  display: flex;
  flex-direction: column;
}

.wordcloud-card :deep(.el-card__body) {
  flex: 1;
  display: flex;
  padding: 0;
  min-height: 0;
}

.wordcloud-chart {
  flex: 1;
  width: 100%;
  min-height: 400px;
}

.trend-chart {
  width: 100%;
  height: 220px;
}

/* 消极新闻列表卡片 */
.negative-card {
  display: flex;
  flex-direction: column;
  margin-bottom: 0 !important;
}

.negative-card :deep(.el-card__body) {
  flex: 1;
  display: flex;
  flex-direction: column;
  padding: 12px 16px;
}

/* 消极新闻列表 */
.negative-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.negative-item {
  display: flex;
  align-items: flex-start;
  padding: 8px 12px;
  background: var(--news-negative-bg);
  border-radius: 6px;
  border-left: 3px solid #F56C6C;
  transition: background 0.2s;
}

.negative-item:hover {
  background: var(--news-negative-hover);
}

.negative-index {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: #F56C6C;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 14px;
  font-weight: 700;
  margin-right: 12px;
  flex-shrink: 0;
  margin-top: 2px;
}

.negative-content {
  flex: 1;
  min-width: 0;
}

.negative-title {
  font-size: 16px;
  font-weight: 500;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 8px;
  line-height: 1.5;
}

.sentiment-tag {
  flex-shrink: 0;
}

.negative-title-text {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.negative-meta {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-top: 6px;
  font-size: 14px;
  color: var(--text-color-secondary);
}

.meta-source {
  color: #409EFF;
}

.meta-score {
  color: #F56C6C;
  font-weight: 500;
}
</style>
