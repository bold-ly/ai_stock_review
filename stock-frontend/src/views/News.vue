<template>
  <div class="news-container">
    <!-- 顶部统计看板 -->
    <div class="overview-panel">
      <div class="overview-header">
        <el-icon class="overview-header-icon" :size="20"><DataBoard /></el-icon>
        <span class="overview-title">新闻情绪概览</span>
      </div>
      <div class="stat-grid-inner">
        <div class="grid-cell stat-cell total">
          <div class="stat-icon">
            <el-icon :size="28"><Document /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ overview.totalCount || 0 }}</div>
            <div class="stat-label">新闻总数</div>
          </div>
        </div>
        <div class="grid-cell stat-cell positive">
          <div class="stat-icon">
            <el-icon :size="28"><TrendCharts /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ overview.positiveCount || 0 }}</div>
            <div class="stat-label">积极 ({{ overview.positivePct || 0 }}%)</div>
          </div>
        </div>
        <div class="grid-cell stat-cell neutral">
          <div class="stat-icon">
            <el-icon :size="28"><Minus /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ overview.neutralCount || 0 }}</div>
            <div class="stat-label">中性 ({{ overview.neutralPct || 0 }}%)</div>
          </div>
        </div>
        <div class="grid-cell stat-cell negative">
          <div class="stat-icon">
            <el-icon :size="28"><Bottom /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ overview.negativeCount || 0 }}</div>
            <div class="stat-label">消极 ({{ overview.negativePct || 0 }}%)</div>
          </div>
        </div>
      </div>
    </div>

    <!-- 主内容：词云 | 情绪趋势 + 消极新闻 -->
    <div class="main-grid-panel news-grid-panel">
      <!-- 左侧：词云图 -->
      <div class="grid-cell">
        <el-card class="panel-card wordcloud-card" shadow="never">
          <template #header>
            <div class="card-header">
              <div class="header-main">
                <span class="card-title">新闻热词云图</span>
                <div class="date-query-group">
                  <span class="filter-label">查询日期</span>
                  <el-date-picker
                    v-model="selectedDate"
                    type="date"
                    placeholder="选择日期"
                    format="YYYY-MM-DD"
                    value-format="YYYY-MM-DD"
                    size="default"
                    :clearable="true"
                    class="news-date-picker"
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
                </div>
              </div>
              <div class="wordcloud-toolbar">
                <el-input
                  v-model="keywordSearch"
                  placeholder="搜索关键词"
                  size="default"
                  clearable
                  @input="filterKeywords"
                  class="search-input"
                >
                  <template #prefix>
                    <el-icon><Search /></el-icon>
                  </template>
                </el-input>
                <el-select v-model="topN" size="default" style="width: 100px" @change="changeTopN">
                  <el-option label="TOP 50" :value="50" />
                  <el-option label="TOP 100" :value="100" />
                  <el-option label="TOP 150" :value="150" />
                  <el-option label="TOP 300" :value="300" />
                </el-select>
                <el-button
                  type="primary"
                  size="default"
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
      </div>

      <!-- 右侧：情绪趋势 + 消极新闻 -->
      <div class="grid-cell right-stack">
        <div class="right-sub-cell">
          <el-card class="panel-card trend-card" shadow="never">
            <template #header>
              <div class="card-header">
                <span class="card-title">情绪趋势（近7天）</span>
              </div>
            </template>
            <div ref="trendRef" class="trend-chart"></div>
          </el-card>
        </div>
        <div class="right-sub-cell">
          <el-card class="panel-card negative-card" shadow="never">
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
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import { Document, TrendCharts, Minus, Bottom, Refresh, Search, DataBoard } from '@element-plus/icons-vue'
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
const allKeywords = ref([])
const displayKeywords = ref([])

// 图表实例
const wordcloudRef = ref(null)
const trendRef = ref(null)
let wordcloudChart = null
let trendChart = null

// 情绪颜色
const sentimentColors = {
  positive: '#67C23A',
  neutral: '#58a6ff',
  negative: '#F56C6C'
}

function getTodayStr() {
  const d = new Date()
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}

function ensureQueryDate() {
  if (!queryDate.value) {
    queryDate.value = getTodayStr()
  }
  selectedDate.value = queryDate.value
}

function onDateChange(val) {
  if (val) {
    queryDate.value = val
    fetchData()
  } else {
    queryDate.value = getTodayStr()
    selectedDate.value = queryDate.value
    fetchData()
  }
}

async function fetchData() {
  isLoading.value = true
  try {
    ensureQueryDate()
    const params = { trade_date: queryDate.value }
    const res = await getNewsOverview(params)
    if (res.success && res.data) {
      overview.value = res.data
      topNegative.value = res.data.topNegative || []
      allKeywords.value = res.data.keywords || []
      displayKeywords.value = allKeywords.value.slice(0, topN.value)
      await nextTick()
      renderWordcloud(displayKeywords.value, topN.value)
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

function getWordcloudConfig(keywordCount, topLimit) {
  const n = keywordCount || topLimit
  if (n <= 50) {
    return { sizeRange: [36, 112], gridSize: 3, width: '96%', height: '96%' }
  }
  if (n <= 100) {
    return { sizeRange: [28, 92], gridSize: 4, width: '95%', height: '95%' }
  }
  if (n <= 150) {
    return { sizeRange: [22, 76], gridSize: 5, width: '93%', height: '93%' }
  }
  return { sizeRange: [18, 60], gridSize: 7, width: '90%', height: '90%' }
}

function renderWordcloud(keywords, topLimit = topN.value) {
  if (!wordcloudRef.value) return
  if (!wordcloudChart) {
    wordcloudChart = echarts.init(wordcloudRef.value)
  }

  const data = keywords.map(item => ({
    name: item.name,
    value: item.value,
  }))

  const layout = getWordcloudConfig(data.length, topLimit)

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
      width: layout.width,
      height: layout.height,
      sizeRange: layout.sizeRange,
      rotationRange: [-45, 45],
      rotationStep: 15,
      gridSize: layout.gridSize,
      drawOutOfBound: false,
      layoutAnimation: true,
      textStyle: {
        fontFamily: 'sans-serif',
        fontWeight: 'bold',
        color: function () {
          const colors = [
            '#F56C6C', '#E6A23C', '#67C23A', '#409EFF', '#58a6ff',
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
  requestAnimationFrame(() => wordcloudChart?.resize())
}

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

function filterKeywords() {
  applyWordcloudDisplay()
}

function changeTopN() {
  applyWordcloudDisplay()
}

function applyWordcloudDisplay() {
  let list = allKeywords.value
  const search = keywordSearch.value.trim()
  if (search) {
    list = list.filter(item => item.name.includes(search))
  }
  displayKeywords.value = list.slice(0, topN.value)
  renderWordcloud(displayKeywords.value, topN.value)
}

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
      top: '40px',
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
            { offset: 0, color: 'rgba(88, 166, 255, 0.2)' },
            { offset: 1, color: 'rgba(88, 166, 255, 0.02)' },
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

function handleResize() {
  wordcloudChart?.resize()
  trendChart?.resize()
}

function refreshTrendChart() {
  if (overview.value?.trend) {
    renderTrend(overview.value.trend)
  }
}

const onNewsRefresh = async (e) => {
  queryDate.value = getTodayStr()
  selectedDate.value = queryDate.value
  await fetchData()
  if (e.detail?.done) e.detail.done()
}

onMounted(() => {
  queryDate.value = getTodayStr()
  selectedDate.value = queryDate.value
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
  padding: 24px;
  min-height: 100vh;
  background-color: var(--page-bg-color);
}

/* ========== 通用网格面板（与首页一致） ========== */
.news-grid-panel {
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow: 0 2px 12px rgba(59, 113, 255, 0.08);
}

.news-grid-panel .grid-cell {
  position: relative;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

/* 竖向渐变分隔线 */
.news-grid-panel .grid-cell:nth-child(odd)::after {
  content: '';
  position: absolute;
  top: 12px;
  right: 0;
  bottom: 12px;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  z-index: 2;
  pointer-events: none;
}

.news-grid-panel .grid-cell:nth-child(even)::after,
.news-grid-panel .grid-cell:last-child::after {
  display: none;
}

/* ========== 顶部概览看板 ========== */
.overview-panel {
  margin-bottom: 24px;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow: 0 2px 12px rgba(59, 113, 255, 0.08);
}

.overview-header {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 20px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.overview-header-icon {
  color: var(--dash-link);
}

.overview-title {
  font-size: var(--dash-card-title);
  font-weight: 600;
  color: var(--text-color-primary);
}

.stat-grid-inner {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
}

.stat-grid-inner .grid-cell {
  position: relative;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.stat-grid-inner .grid-cell:nth-child(odd)::after,
.stat-grid-inner .grid-cell:not(:last-child)::after {
  content: '';
  position: absolute;
  top: 12px;
  right: 0;
  bottom: 12px;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  z-index: 2;
  pointer-events: none;
}

.stat-grid-inner .grid-cell:last-child::after {
  display: none;
}

.stat-cell {
  display: flex;
  align-items: center;
  padding: 20px 24px;
  min-height: 100px;
}

.stat-icon {
  width: 52px;
  height: 52px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-right: 16px;
  flex-shrink: 0;
}

.stat-cell.total .stat-icon {
  background: rgba(64, 158, 255, 0.12);
  color: #409EFF;
}

.stat-cell.positive .stat-icon {
  background: rgba(103, 194, 58, 0.12);
  color: #67C23A;
}

.stat-cell.neutral .stat-icon {
  background: rgba(88, 166, 255, 0.12);
  color: #58a6ff;
}

.stat-cell.negative .stat-icon {
  background: rgba(245, 108, 108, 0.12);
  color: #F56C6C;
}

.stat-value {
  font-size: var(--dash-number-stat);
  font-weight: 700;
  line-height: 1.2;
  color: var(--dash-number);
}

.stat-label {
  font-size: var(--dash-label);
  color: var(--dash-text-label);
  margin-top: 6px;
  font-weight: 500;
}

/* ========== 主内容双栏 ========== */
.main-grid-panel {
  display: grid;
  grid-template-columns: 1.6fr 1fr;
  min-height: 560px;
}

.main-grid-panel > .grid-cell:first-child::after {
  display: block;
}

/* 右侧上下分栏 */
.right-stack {
  display: flex;
  flex-direction: column;
}

.right-stack::after {
  display: none !important;
}

.right-sub-cell {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  position: relative;
}

.right-sub-cell:first-child::before {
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

/* 面板内卡片 */
.panel-card {
  height: 100%;
  display: flex;
  flex-direction: column;
  border: none;
  border-radius: 0;
  box-shadow: none !important;
  background: transparent;
}

.panel-card :deep(.el-card__header) {
  border-bottom: 2px solid var(--dash-grid-border);
  padding: 16px 20px;
  flex-shrink: 0;
}

.panel-card :deep(.el-card__body) {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding: 16px 20px;
}

.wordcloud-card :deep(.el-card__body) {
  padding: 0;
}

/* ========== 标题与字号（对齐首页） ========== */
.card-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.card-title {
  font-size: var(--dash-card-title);
  font-weight: 600;
  color: var(--text-color-primary);
  white-space: nowrap;
}

.header-main {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px 16px;
  flex: 1;
  min-width: 0;
}

.date-query-group {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.filter-label {
  font-size: var(--dash-content);
  color: var(--dash-text-label);
  font-weight: 600;
  white-space: nowrap;
}

.date-query-group :deep(.el-date-editor) {
  width: 180px;
}

.date-query-group :deep(.news-date-picker .el-input__wrapper) {
  background-color: var(--dash-box-bg);
  box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
}

.date-query-group :deep(.news-date-picker .el-input__inner),
.date-query-group :deep(.news-date-picker input) {
  color: var(--dash-text-label) !important;
  font-size: var(--dash-content);
  font-weight: 600;
}

.date-query-group :deep(.news-date-picker .el-input__inner::placeholder),
.date-query-group :deep(.news-date-picker input::placeholder) {
  color: var(--dash-text-sub) !important;
  opacity: 1;
}

.date-query-group :deep(.news-date-picker .el-input__prefix),
.date-query-group :deep(.news-date-picker .el-input__suffix) {
  color: var(--dash-link);
}

.query-btn {
  flex-shrink: 0;
}

.wordcloud-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
  flex-wrap: wrap;
}

.search-input {
  width: 200px;
}

/* 词云图 */
.wordcloud-chart {
  flex: 1;
  width: 100%;
  min-height: 480px;
}

.trend-chart {
  width: 100%;
  flex: 1;
  min-height: 200px;
}

/* 消极新闻列表 */
.negative-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  flex: 1;
}

.negative-item {
  display: flex;
  align-items: flex-start;
  padding: 10px 12px;
  background: var(--news-negative-bg);
  border-radius: 6px;
  border-left: 4px solid #F56C6C;
  border-bottom: 2px solid var(--dash-grid-border);
  transition: background 0.2s;
}

.negative-item:last-child {
  border-bottom: none;
}

.negative-item:hover {
  background: var(--news-negative-hover);
}

.negative-index {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #F56C6C;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--dash-content-sm);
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
  font-size: var(--dash-content);
  font-weight: 600;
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
  flex-wrap: wrap;
  gap: 12px 16px;
  margin-top: 6px;
  font-size: var(--dash-content-sm);
  color: var(--dash-text-sub);
}

.meta-source {
  color: var(--dash-link);
  font-weight: 500;
}

.meta-time {
  color: var(--dash-text-sub);
}

.meta-score {
  color: #F56C6C;
  font-weight: 600;
}

/* ========== 响应式 ========== */
@media (max-width: 1200px) {
  .main-grid-panel {
    grid-template-columns: 1fr;
  }

  .main-grid-panel > .grid-cell:first-child::after {
    display: none;
  }

  .main-grid-panel > .grid-cell:first-child::before {
    content: '';
    position: absolute;
    left: 16px;
    right: 16px;
    bottom: 0;
    height: 3px;
    background: var(--dash-grid-h-line);
    border-radius: 2px;
    z-index: 2;
  }

  .right-sub-cell:first-child::before {
    left: 0;
    right: 0;
  }
}

@media (max-width: 768px) {
  .news-container {
    padding: 16px;
  }

  .stat-grid-inner {
    grid-template-columns: repeat(2, 1fr);
  }

  .stat-grid-inner .grid-cell:not(:last-child)::after {
    display: block;
  }

  .stat-grid-inner .grid-cell:nth-child(2n)::after {
    display: block;
  }

  .stat-grid-inner .grid-cell:nth-child(-n + 2)::before {
    content: '';
    position: absolute;
    left: 12px;
    right: 12px;
    bottom: 0;
    height: 3px;
    background: var(--dash-grid-h-line);
    border-radius: 2px;
    z-index: 2;
  }

  .stat-grid-inner .grid-cell:nth-child(n + 3)::before {
    display: none;
  }

  .card-header {
    flex-direction: column;
    align-items: stretch;
  }

  .wordcloud-toolbar {
    width: 100%;
  }

  .search-input {
    flex: 1;
    min-width: 140px;
  }
}
</style>
