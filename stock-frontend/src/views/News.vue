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
            <div class="card-header modern-header">
              <div class="header-title">
                <span class="card-title">新闻热词云图</span>
              </div>
              <div class="header-controls">
                <el-date-picker
                  v-model="selectedDate"
                  type="date"
                  placeholder="选择日期"
                  format="YYYY-MM-DD"
                  value-format="YYYY-MM-DD"
                  size="default"
                  :clearable="true"
                  class="modern-input"
                  style="min-width: 160px; flex-shrink: 0"
                  @change="onDateChange"
                />
                <el-input
                  v-model="keywordSearch"
                  placeholder="搜索热词"
                  size="default"
                  clearable
                  @input="filterKeywords"
                  class="modern-input"
                  style="width: 150px"
                >
                  <template #prefix>
                    <el-icon><Search /></el-icon>
                  </template>
                </el-input>
                <el-select v-model="topN" size="default" class="modern-input" style="width: 100px" @change="changeTopN">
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
                  class="modern-btn"
                >
                  刷新
                </el-button>
                <el-button
                  type="warning"
                  size="default"
                  :loading="aiRefining"
                  @click="triggerAiRefine"
                  class="modern-btn ai-btn"
                  style="background: linear-gradient(90deg, #ff9a9e 0%, #fecfef 99%, #fecfef 100%); border: none; color: #333; font-weight: bold; margin-left: 10px;"
                >
                  ✨ AI 深度语义重塑
                </el-button>
              </div>
            </div>
          </template>
          <div class="wordcloud-container">
            <div ref="wordcloudRef" class="wordcloud-chart" :class="{'chart-dimmed': aiScanning}"></div>
            
            <!-- AI 扫描动效层 -->
            <div v-if="aiScanning" class="ai-scanner-overlay">
              <div class="scanner-line"></div>
              <div class="scanner-text">
                <el-icon class="is-loading"><Loading /></el-icon>
                AI 正在深度语义解析全量热词...
              </div>
            </div>

            <!-- AI 研判结果图例与简报 -->
            <div v-if="isAiMode && !aiScanning" class="ai-result-overlay">
              <div class="ai-summary-bar">
                <span class="ai-icon">✨</span>
                <span class="typewriter-text">{{ aiSummary }}</span>
              </div>
              <div class="ai-legend">
                <span class="legend-item"><span class="color-dot pos"></span>积极 (看多)</span>
                <span class="legend-item"><span class="color-dot neu"></span>中性 (观望)</span>
                <span class="legend-item"><span class="color-dot neg"></span>消极 (看空)</span>
              </div>
            </div>
          </div>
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
            <div class="negative-list modern-list" v-if="topNegative.length > 0">
              <div
                v-for="(item, index) in topNegative.slice(0, 4)"
                :key="index"
                class="modern-list-item"
              >
                <div class="list-item-index">{{ index + 1 }}</div>
                <div class="list-item-content">
                  <div class="list-item-title-wrapper">
                    <span class="list-item-title" :title="item.title">{{ item.title }}</span>
                    <el-tag type="danger" size="small" effect="light" class="sentiment-tag" round>
                      {{ item.sentimentScore }}
                    </el-tag>
                  </div>
                  <div class="list-item-meta">
                    <span class="meta-source"><el-icon><Document /></el-icon> {{ item.source }}</span>
                    <span class="meta-time">{{ item.publishTime }}</span>
                  </div>
                </div>
              </div>
            </div>
            <el-empty v-else description="暂无消极新闻数据" />
          </el-card>
        </div>
      </div>
    </div>
    <!-- 词云点击新闻关联弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="`「${clickedKeyword}」关联新闻 - ${queryDate || selectedDate}`"
      width="80%"
      destroy-on-close
    >
      <el-table :data="pagedDialogNewsList" v-loading="dialogLoading" style="width: 100%" max-height="500px">
        <el-table-column label="标题" min-width="250" show-overflow-tooltip>
          <template #default="scope">
            <a v-if="scope.row.url" :href="scope.row.url" target="_blank" style="color: var(--el-color-primary); text-decoration: none;">
              {{ scope.row.title }}
            </a>
            <span v-else>{{ scope.row.title }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="source" label="来源" width="120" show-overflow-tooltip />
        <el-table-column prop="publishTime" label="时间" width="160" />
        <el-table-column prop="content" label="摘要" min-width="300" show-overflow-tooltip>
          <template #default="scope">
            {{ scope.row.content && scope.row.content.length > 80 ? scope.row.content.substring(0, 80) + '...' : scope.row.content }}
          </template>
        </el-table-column>
      </el-table>
      <div style="display: flex; justify-content: flex-end; margin-top: 15px;">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50]"
          layout="total, sizes, prev, pager, next, jumper"
          :total="total"
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
        />
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { Document, TrendCharts, Minus, Bottom, Search, Refresh, DataBoard, Loading } from '@element-plus/icons-vue'
import { getNewsOverview, getNewsKeywords, getNewsList } from '@/api/news'
import * as echarts from 'echarts'
import 'echarts-wordcloud'
import { getChartTheme, chartLegend, chartXAxis, chartYAxis, chartTooltip, onChartThemeChange } from '@/utils/chartTheme'

import { getLatestDate } from '@/utils/dateDefaults'

// 数据
const overview = ref({})
const topNegative = ref([])
const isLoading = ref(false)

// 日期筛选
const selectedDate = ref(getLatestDate())
const queryDate = ref(getLatestDate())

// 词云图独立控制
const keywordSearch = ref('')
const topN = ref(150)
const wordcloudLoading = ref(false)
const aiRefining = ref(false)
const isAiMode = ref(false)
const aiScanning = ref(false)
const aiSummary = ref('')
const allKeywords = ref([])
const displayKeywords = ref([])

// 词云弹窗状态
const dialogVisible = ref(false)
const clickedKeyword = ref('')
const dialogNewsList = ref([])
const dialogLoading = ref(false)
const currentPage = ref(1)
const pageSize = ref(10)
const total = ref(0)

const pagedDialogNewsList = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  const end = start + pageSize.value
  return dialogNewsList.value.slice(start, end)
})

let lastPageSize = pageSize.value
const handleSizeChange = (val) => {
  if (val === lastPageSize) return
  lastPageSize = val
  pageSize.value = val
  currentPage.value = 1
}

const handleCurrentChange = (val) => {
  currentPage.value = val
}

const handleWordClick = async (params) => {
  if (!params.name) return
  clickedKeyword.value = params.name
  dialogVisible.value = true
  dialogLoading.value = true
  currentPage.value = 1
  dialogNewsList.value = []
  total.value = 0
  
  try {
    const res = await getNewsList({ 
      trade_date: queryDate.value,
      keyword: params.name
    })
    if (res.success && res.data) {
      dialogNewsList.value = res.data
      total.value = res.data.length
    } else {
      ElMessage.warning(res.message || '获取关联新闻失败')
    }
  } catch (error) {
    ElMessage.warning('获取关联新闻失败')
  } finally {
    dialogLoading.value = false
  }
}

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

function ensureQueryDate() {
  if (!queryDate.value) {
    queryDate.value = getLatestDate()
  }
  selectedDate.value = queryDate.value
}

function onDateChange(val) {
  if (val) {
    queryDate.value = val
    fetchData()
  } else {
    queryDate.value = getLatestDate()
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
    if (res.success) {
      if (res.data) {
        overview.value = res.data
        topNegative.value = res.data.topNegative || []
        allKeywords.value = res.data.keywords || []
        displayKeywords.value = allKeywords.value.slice(0, topN.value)
        await nextTick()
        renderWordcloud(displayKeywords.value, topN.value)
        renderTrend(res.data.trend || [])
      } else {
        // 无数据，清空展示
        overview.value = { totalCount: 0, positiveCount: 0, neutralCount: 0, negativeCount: 0 }
        topNegative.value = []
        allKeywords.value = []
        displayKeywords.value = []
        await nextTick()
        renderWordcloud([], topN.value)
        renderTrend([])
        ElMessage.info(res.message || '该日期无新闻数据')
      }
    } else {
      ElMessage.warning(res.message || '获取新闻数据失败')
    }
  } catch (err) {
    console.error('获取新闻数据失败:', err)
    ElMessage.warning('获取新闻数据失败')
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
        color: function (params) {
          // 如果大模型返回了情感极性
          if (params?.data?.sentiment === 'positive') return '#F56C6C'
          if (params?.data?.sentiment === 'negative') return '#67C23A'
          if (params?.data?.sentiment === 'neutral') return '#E6A23C'
          
          // 兜底：随机色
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
  wordcloudChart.off('click')
  wordcloudChart.on('click', handleWordClick)
  requestAnimationFrame(() => wordcloudChart?.resize())
}

async function refreshWordcloud() {
  wordcloudLoading.value = true
  try {
    const res = await getNewsKeywords({ top_n: Math.max(topN.value, 300), trade_date: queryDate.value })
    if (res.success && res.data) {
      allKeywords.value = res.data
      keywordSearch.value = ''
      applyWordcloudDisplay()
    } else {
      ElMessage.warning(res.message || '获取词云数据失败')
    }
  } catch (err) {
    console.error('刷新词云失败:', err)
    ElMessage.warning('刷新词云失败')
  } finally {
    wordcloudLoading.value = false
  }
}

import { getAiKeywordsRefine } from '@/api/news'

async function triggerAiRefine() {
  if (displayKeywords.value.length === 0) {
    ElMessage.warning('当前没有热词可以分析')
    return
  }
  aiRefining.value = true
  aiScanning.value = true
  isAiMode.value = false
  aiSummary.value = ''
  
  try {
    // 强制至少展示 2.5 秒的扫描动画，提升 AI 感知
    const [res] = await Promise.all([
      getAiKeywordsRefine({ trade_date: selectedDate.value }),
      new Promise(resolve => setTimeout(resolve, 2500))
    ])
    
    if (res.success && res.data) {
      const aiMap = res.data
      let posCount = 0
      let negCount = 0
      
      allKeywords.value.forEach(kw => {
        if (aiMap[kw.name]) {
          kw.sentiment = aiMap[kw.name]
          if (kw.sentiment === 'positive') posCount++
          if (kw.sentiment === 'negative') negCount++
        }
      })
      
      aiSummary.value = `AI 研判完成：发现强烈看涨热词 ${posCount} 个，潜在看空风险 ${negCount} 个`
      isAiMode.value = true
      ElMessage.success('✨ AI 深度情感分析完成！词云已重绘')
      applyWordcloudDisplay()
    } else {
      ElMessage.warning(res.message || 'AI 分析失败')
      isAiMode.value = false
    }
  } catch (err) {
    console.error('AI 解析失败:', err)
    ElMessage.error('AI 解析超时或失败，请稍后重试')
    isAiMode.value = false
  } finally {
    aiRefining.value = false
    aiScanning.value = false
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
  queryDate.value = getLatestDate()
  selectedDate.value = queryDate.value
  await fetchData()
  if (e.detail?.done) e.detail.done()
}

onMounted(() => {
  queryDate.value = getLatestDate()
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
  border-radius: 12px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.04);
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
  border-radius: 12px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.04);
}

.overview-header {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 16px 24px;
  border-bottom: 1px solid var(--dash-grid-border);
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
  border-radius: 12px;
  box-shadow: none !important;
  background: transparent;
}

.panel-card :deep(.el-card__header) {
  border-bottom: 1px solid var(--dash-grid-border);
  padding: 18px 24px;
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

/* ========== 标题与现代样式 ========== */
.modern-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}

.header-title {
  display: flex;
  align-items: center;
}

.card-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-color-primary);
  white-space: nowrap;
}

.header-controls {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.modern-input :deep(.el-input__wrapper) {
  background-color: var(--page-bg-color);
  box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
  border-radius: 8px;
  transition: box-shadow 0.2s;
}

.modern-input :deep(.el-input__wrapper:hover),
.modern-input :deep(.el-input__wrapper.is-focus) {
  box-shadow: 0 0 0 1px var(--dash-link) inset;
}

.modern-btn {
  border-radius: 8px;
  font-weight: 500;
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

/* 消极新闻列表 - 现代化重构 */
.modern-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  flex: 1;
}

.modern-list-item {
  display: flex;
  align-items: flex-start;
  padding: 12px 16px;
  background: var(--card-bg-color);
  border-radius: 12px;
  border: 1px solid var(--dash-grid-border);
  position: relative;
  overflow: hidden;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  box-shadow: 0 2px 8px rgba(0,0,0,0.02);
}

.modern-list-item::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 4px;
  background: var(--news-negative-color, #F56C6C);
  opacity: 0.8;
}

.modern-list-item:hover {
  transform: translateY(-2px);
  box-shadow: 0 6px 16px rgba(245, 108, 108, 0.1);
  border-color: rgba(245, 108, 108, 0.3);
}

.list-item-index {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  background: rgba(245, 108, 108, 0.1);
  color: #F56C6C;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 700;
  margin-right: 12px;
  flex-shrink: 0;
  margin-top: 2px;
}

.list-item-content {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.list-item-title-wrapper {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.list-item-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-color-primary);
  line-height: 1.5;
  flex: 1;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sentiment-tag {
  flex-shrink: 0;
  font-weight: 600;
  border-radius: 12px;
  padding: 0 8px;
}

.list-item-meta {
  display: flex;
  align-items: center;
  gap: 16px;
  font-size: 12px;
  color: var(--dash-text-sub);
}

.meta-source {
  display: flex;
  align-items: center;
  gap: 4px;
}

/* ========== AI 词云图深度解析动效 ========== */
.wordcloud-container {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 480px;
  display: flex;
  flex-direction: column;
}

.chart-dimmed {
  opacity: 0.3;
  filter: grayscale(80%);
  transition: all 0.5s;
}

.ai-scanner-overlay {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 10;
  overflow: hidden;
  display: flex;
  align-items: center;
  justify-content: center;
}

.scanner-line {
  position: absolute;
  width: 100%;
  height: 4px;
  background: linear-gradient(90deg, transparent, #ff9a9e, #fecfef, transparent);
  box-shadow: 0 0 15px #fecfef, 0 0 30px #ff9a9e;
  animation: scan 2.5s ease-in-out infinite;
}

@keyframes scan {
  0% { top: 5%; opacity: 0; }
  10% { opacity: 1; }
  90% { opacity: 1; }
  100% { top: 95%; opacity: 0; }
}

.scanner-text {
  position: relative;
  background: rgba(0, 0, 0, 0.75);
  color: #fff;
  padding: 12px 24px;
  border-radius: 30px;
  font-size: 15px;
  font-weight: bold;
  letter-spacing: 1px;
  display: flex;
  align-items: center;
  gap: 10px;
  backdrop-filter: blur(8px);
  border: 1px solid rgba(255, 255, 255, 0.2);
  animation: pulse 1.5s infinite;
}

@keyframes pulse {
  0%, 100% { transform: scale(1); opacity: 0.85; }
  50% { transform: scale(1.05); opacity: 1; }
}

.ai-result-overlay {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 5;
}

.ai-summary-bar {
  position: absolute;
  top: -10px;
  left: 50%;
  transform: translateX(-50%);
  background: linear-gradient(90deg, #ff9a9e, #fecfef);
  color: #333;
  padding: 8px 24px;
  border-radius: 30px;
  font-size: 14px;
  font-weight: bold;
  display: flex;
  align-items: center;
  gap: 8px;
  box-shadow: 0 6px 16px rgba(255, 154, 158, 0.3);
  animation: slideDown 0.6s cubic-bezier(0.34, 1.56, 0.64, 1) forwards;
}

@keyframes slideDown {
  from { top: -30px; opacity: 0; transform: translate(-50%, -20px); }
  to { top: 15px; opacity: 1; transform: translate(-50%, 0); }
}

.ai-legend {
  position: absolute;
  bottom: 20px;
  right: 20px;
  background: var(--card-bg-color);
  border: 1px solid var(--dash-grid-border);
  padding: 12px 20px;
  border-radius: 16px;
  display: flex;
  gap: 20px;
  box-shadow: 0 8px 24px rgba(0,0,0,0.12);
  animation: fadeInLegend 0.8s ease-out;
  backdrop-filter: blur(10px);
}

@keyframes fadeInLegend {
  from { opacity: 0; transform: translateY(10px); }
  to { opacity: 1; transform: translateY(0); }
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--text-color-primary);
  font-weight: 600;
}

.color-dot {
  width: 12px;
  height: 12px;
  border-radius: 50%;
}

.color-dot.pos { background-color: #F56C6C; box-shadow: 0 0 6px rgba(245, 108, 108, 0.6); }
.color-dot.neu { background-color: #E6A23C; box-shadow: 0 0 6px rgba(230, 162, 60, 0.6); }
.color-dot.neg { background-color: #67C23A; box-shadow: 0 0 6px rgba(103, 194, 58, 0.6); }

.typewriter-text {
  overflow: hidden;
  white-space: nowrap;
  display: inline-block;
  animation: typing 2s steps(50, end);
}

@keyframes typing {
  from { max-width: 0; }
  to { max-width: 100%; }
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
