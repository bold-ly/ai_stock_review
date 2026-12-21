<template>
  <div class="news-container">
    <!-- 顶部统计看板 -->
    <div class="overview-panel">
      <div class="overview-header">
        <div class="overview-title-wrap">
          <div class="header-icon-badge">
            <el-icon class="header-icon" :size="20"><DataBoard /></el-icon>
          </div>
          <div class="title-group">
            <div class="title-row">
              <span class="overview-title">新闻情绪概览</span>
              <span class="live-tag">
                <span class="pulse-dot"></span>
                <span class="tag-txt">实时舆情</span>
              </span>
            </div>
            <span class="overview-sub">多源财经媒体情绪解析与高频热词聚类</span>
          </div>
        </div>
      </div>
      <div class="stat-grid-inner">
        <div class="grid-cell stat-cell total">
          <div class="stat-icon-wrap">
            <el-icon :size="24"><Document /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value">{{ overview.totalCount || 0 }}</div>
            <div class="stat-label">新闻总数</div>
          </div>
          <div class="stat-glow"></div>
        </div>
        <div class="grid-cell stat-cell positive">
          <div class="stat-icon-wrap">
            <el-icon :size="24"><TrendCharts /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value text-positive">{{ overview.positiveCount || 0 }}</div>
            <div class="stat-label">积极 ({{ overview.positivePct || 0 }}%)</div>
          </div>
          <div class="stat-glow"></div>
        </div>
        <div class="grid-cell stat-cell neutral">
          <div class="stat-icon-wrap">
            <el-icon :size="24"><Minus /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value text-neutral">{{ overview.neutralCount || 0 }}</div>
            <div class="stat-label">中性 ({{ overview.neutralPct || 0 }}%)</div>
          </div>
          <div class="stat-glow"></div>
        </div>
        <div class="grid-cell stat-cell negative">
          <div class="stat-icon-wrap">
            <el-icon :size="24"><Bottom /></el-icon>
          </div>
          <div class="stat-info">
            <div class="stat-value text-negative">{{ overview.negativeCount || 0 }}</div>
            <div class="stat-label">消极 ({{ overview.negativePct || 0 }}%)</div>
          </div>
          <div class="stat-glow"></div>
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
                <div class="panel-title-badge">
                  <span class="badge-bar"></span>
                  <span class="card-title">新闻热词云图</span>
                </div>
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
                  class="cyber-date-picker"
                  @change="onDateChange"
                />
                <el-input
                  v-model="keywordSearch"
                  placeholder="搜索热词"
                  size="default"
                  clearable
                  @input="filterKeywords"
                  class="cyber-search-input"
                  style="width: 140px"
                >
                  <template #prefix>
                    <el-icon><Search /></el-icon>
                  </template>
                </el-input>
                <el-select v-model="topN" size="default" class="cyber-select" style="width: 110px" @change="changeTopN">
                  <el-option label="TOP 50" :value="50" />
                  <el-option label="TOP 100" :value="100" />
                  <el-option label="TOP 150" :value="150" />
                  <el-option label="TOP 300" :value="300" />
                </el-select>
                <button
                  class="cyber-refresh-btn"
                  :class="{ 'is-loading': wordcloudLoading }"
                  :disabled="wordcloudLoading"
                  @click="refreshWordcloud"
                >
                  <el-icon :class="{ 'is-rotating': wordcloudLoading }"><Refresh /></el-icon>
                  <span>刷新</span>
                </button>
                <button
                  class="cyber-ai-btn"
                  :class="{ 'is-loading': aiRefining }"
                  :disabled="aiRefining"
                  @click="triggerAiRefine"
                >
                  <span class="ai-sparkle">✨</span>
                  <span>{{ aiRefining ? 'AI 重塑中...' : 'AI 深度语义重塑' }}</span>
                </button>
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
              <div class="ai-disclaimer-badge">注：以上内容由 AI 自动生成，仅供投研参考，不构成任何投资建议。</div>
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
                <div class="panel-title-badge">
                  <span class="badge-bar"></span>
                  <span class="card-title">情绪趋势（近7天）</span>
                </div>
              </div>
            </template>
            <div ref="trendRef" class="trend-chart"></div>
          </el-card>
        </div>
        <div class="right-sub-cell">
          <el-card class="panel-card negative-card" shadow="never">
            <template #header>
              <div class="card-header">
                <div class="panel-title-badge">
                  <span class="badge-bar bar-danger"></span>
                  <span class="card-title">消极情绪 TOP 新闻</span>
                </div>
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
                    <span class="sentiment-score-badge">
                      {{ item.sentimentScore }}
                    </span>
                  </div>
                  <div class="list-item-meta">
                    <span class="meta-source"><el-icon><Document /></el-icon> {{ item.source }}</span>
                    <span class="meta-time">{{ item.publishTime }}</span>
                  </div>
                </div>
              </div>
            </div>
            <div v-else class="empty-list-wrap">
              <el-empty description="暂无消极新闻数据" :image-size="70" />
            </div>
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
      class="cyber-news-dialog"
    >
      <el-table :data="pagedDialogNewsList" v-loading="dialogLoading" style="width: 100%" max-height="500px">
        <el-table-column label="标题" min-width="250" show-overflow-tooltip>
          <template #default="scope">
            <a v-if="scope.row.url" :href="scope.row.url" target="_blank" class="news-link">
              {{ scope.row.title }}
            </a>
            <span v-else>{{ scope.row.title }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="source" label="来源" width="130" show-overflow-tooltip />
        <el-table-column prop="publishTime" label="时间" width="170" />
        <el-table-column prop="content" label="摘要" min-width="300" show-overflow-tooltip>
          <template #default="scope">
            {{ scope.row.content && scope.row.content.length > 80 ? scope.row.content.substring(0, 80) + '...' : scope.row.content }}
          </template>
        </el-table-column>
      </el-table>
      <div class="dialog-pagination-wrap">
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
import { getNewsOverview, getNewsKeywords, getNewsList, getAiKeywordsRefine } from '@/api/news'
import { isRequestCanceled } from '@/utils/request'
import * as echarts from 'echarts'
import { APP_FONT_FAMILY } from '@/utils/echartsFont'
import 'echarts-wordcloud'
import { chartLegend, chartXAxis, chartYAxis, chartTooltip, onChartThemeChange } from '@/utils/chartTheme'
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

// 情绪颜色 - A股规范与现代科技配色
const sentimentColors = {
  positive: '#ff4d4f',
  neutral: '#00f0ff',
  negative: '#00e599'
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
    if (isRequestCanceled(err)) return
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
    sentiment: item.sentiment,
  }))

  const layout = getWordcloudConfig(data.length, topLimit)

  // 现代赛博极光高频词配色
  const cyberColors = [
    '#00f0ff', '#38bdf8', '#ff3366', '#ffd000', '#00e599', 
    '#a78bfa', '#f472b6', '#4ade80', '#22d3ee', '#fbbf24', 
    '#c084fc', '#60a5fa', '#f87171', '#34d399', '#818cf8'
  ]

  const option = {
    tooltip: {
      show: true,
      backgroundColor: 'rgba(10, 15, 30, 0.9)',
      borderColor: 'rgba(0, 240, 255, 0.4)',
      borderWidth: 1,
      padding: [8, 14],
      textStyle: {
        color: '#ffffff',
        fontSize: 13,
        fontWeight: 'bold',
      },
      extraCssText: 'backdrop-filter: blur(12px); box-shadow: 0 8px 30px rgba(0, 240, 255, 0.2); border-radius: 8px;',
      formatter: (params) => {
        let sentLabel = ''
        if (params.data?.sentiment === 'positive') sentLabel = ' <span style="color:#ff4d4f;">[看多]</span>'
        if (params.data?.sentiment === 'negative') sentLabel = ' <span style="color:#00e599;">[看空]</span>'
        if (params.data?.sentiment === 'neutral') sentLabel = ' <span style="color:#ffd000;">[观望]</span>'
        return `<span style="color: #00f0ff; font-weight: 700;">${params.name}</span>${sentLabel}<br/><span style="color: #94a3b8; font-size: 12px;">热度频次:</span> <span style="color: #ffd000; font-family: var(--font-family-sans); font-variant-numeric: tabular-nums; font-weight: 800;">${params.value}</span> 次`
      }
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
        fontFamily: APP_FONT_FAMILY,
        fontWeight: 700,
        color: function (params) {
          if (params?.data?.sentiment === 'positive') return '#ff4d4f'
          if (params?.data?.sentiment === 'negative') return '#00e599'
          if (params?.data?.sentiment === 'neutral') return '#ffd000'
          return cyberColors[Math.floor(Math.random() * cyberColors.length)]
        }
      },
      emphasis: {
        focus: 'self',
        textStyle: {
          shadowBlur: 14,
          shadowColor: 'rgba(0, 240, 255, 0.6)',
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
    tooltip: chartTooltip({
      trigger: 'axis',
      axisPointer: { type: 'cross', lineStyle: { color: 'rgba(0, 240, 255, 0.4)', type: 'dashed' } }
    }),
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
        formatter: (val) => (val && val.length >= 5 ? val.slice(5) : val),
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
        smooth: 0.35,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 2.5, color: sentimentColors.positive, shadowBlur: 10, shadowColor: 'rgba(255, 77, 79, 0.45)' },
        itemStyle: { color: sentimentColors.positive, borderColor: '#fff', borderWidth: 1.5 },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(255, 77, 79, 0.25)' },
            { offset: 1, color: 'rgba(255, 77, 79, 0.01)' },
          ]),
        },
        data: positiveData,
      },
      {
        name: '中性',
        type: 'line',
        smooth: 0.35,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 2.5, color: sentimentColors.neutral, shadowBlur: 10, shadowColor: 'rgba(0, 240, 255, 0.45)' },
        itemStyle: { color: sentimentColors.neutral, borderColor: '#fff', borderWidth: 1.5 },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(0, 240, 255, 0.2)' },
            { offset: 1, color: 'rgba(0, 240, 255, 0.01)' },
          ]),
        },
        data: neutralData,
      },
      {
        name: '消极',
        type: 'line',
        smooth: 0.35,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { width: 2.5, color: sentimentColors.negative, shadowBlur: 10, shadowColor: 'rgba(0, 229, 153, 0.45)' },
        itemStyle: { color: sentimentColors.negative, borderColor: '#fff', borderWidth: 1.5 },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(0, 229, 153, 0.25)' },
            { offset: 1, color: 'rgba(0, 229, 153, 0.01)' },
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
  padding: 20px 24px 36px;
  min-height: 100vh;
  background-color: var(--page-bg-color, #0a0e1a);
  color: var(--text-color-primary, #e2e8f0);
}

/* ========== 顶部概览看板 ========== */
.overview-panel {
  margin-bottom: 20px;
  border-radius: 12px;
  background: linear-gradient(180deg, rgba(16, 24, 48, 0.8) 0%, rgba(10, 15, 30, 0.95) 100%);
  border: 1px solid rgba(0, 240, 255, 0.16);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.25), inset 0 0 16px rgba(0, 240, 255, 0.03);
  backdrop-filter: blur(12px);
  overflow: hidden;
  position: relative;
}

.overview-panel::after {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 1px;
  background: linear-gradient(90deg, transparent 0%, rgba(0, 240, 255, 0.4) 30%, rgba(112, 0, 255, 0.4) 70%, transparent 100%);
}

.overview-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  border-bottom: 1px solid rgba(0, 240, 255, 0.12);
}

.overview-title-wrap {
  display: flex;
  align-items: center;
  gap: 12px;
}

.header-icon-badge {
  width: 36px;
  height: 36px;
  border-radius: 10px;
  background: linear-gradient(135deg, rgba(0, 240, 255, 0.15) 0%, rgba(112, 0, 255, 0.2) 100%);
  border: 1px solid rgba(0, 240, 255, 0.35);
  box-shadow: 0 0 12px rgba(0, 240, 255, 0.2);
  display: flex;
  align-items: center;
  justify-content: center;
  color: #00f0ff;
}

.title-group {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.title-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

.overview-title {
  font-size: 17px;
  font-weight: 800;
  letter-spacing: 0.02em;
  color: #f1f5f9;
}

.overview-sub {
  font-size: 12.5px;
  color: rgba(226, 232, 240, 0.6);
}

.live-tag {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 8px;
  border-radius: 20px;
  background: rgba(0, 240, 255, 0.08);
  border: 1px solid rgba(0, 240, 255, 0.3);
}

.pulse-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #00f0ff;
  box-shadow: 0 0 8px #00f0ff;
  animation: cyberPulse 2s infinite ease-in-out;
}

@keyframes cyberPulse {
  0%, 100% {
    transform: scale(1);
    opacity: 1;
  }
  50% {
    transform: scale(1.3);
    opacity: 0.6;
  }
}

.tag-txt {
  font-size: 11.5px;
  font-weight: 600;
  color: #00f0ff;
  letter-spacing: 0.05em;
}

.stat-grid-inner {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
}

.stat-cell {
  position: relative;
  display: flex;
  align-items: center;
  padding: 18px 24px;
  min-height: 96px;
  border-right: 1px solid rgba(0, 240, 255, 0.1);
  overflow: hidden;
  transition: all 0.3s ease;
}

.stat-cell:last-child {
  border-right: none;
}

.stat-cell:hover {
  background: rgba(0, 240, 255, 0.03);
}

.stat-icon-wrap {
  width: 46px;
  height: 46px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-right: 16px;
  flex-shrink: 0;
  transition: all 0.3s ease;
}

.stat-cell.total .stat-icon-wrap {
  background: rgba(0, 240, 255, 0.12);
  border: 1px solid rgba(0, 240, 255, 0.3);
  color: #00f0ff;
  box-shadow: 0 0 10px rgba(0, 240, 255, 0.2);
}

.stat-cell.positive .stat-icon-wrap {
  background: rgba(255, 77, 79, 0.12);
  border: 1px solid rgba(255, 77, 79, 0.3);
  color: #ff4d4f;
  box-shadow: 0 0 10px rgba(255, 77, 79, 0.2);
}

.stat-cell.neutral .stat-icon-wrap {
  background: rgba(0, 240, 255, 0.12);
  border: 1px solid rgba(0, 240, 255, 0.3);
  color: #00f0ff;
  box-shadow: 0 0 10px rgba(0, 240, 255, 0.2);
}

.stat-cell.negative .stat-icon-wrap {
  background: rgba(0, 229, 153, 0.12);
  border: 1px solid rgba(0, 229, 153, 0.3);
  color: #00e599;
  box-shadow: 0 0 10px rgba(0, 229, 153, 0.2);
}

.stat-info {
  display: flex;
  flex-direction: column;
}

.stat-value {
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  font-size: 28px;
  font-weight: 800;
  line-height: 1.1;
  color: #ffffff;
  letter-spacing: 0.02em;
}

.text-positive {
  color: #ff4d4f;
  text-shadow: 0 0 10px rgba(255, 77, 79, 0.3);
}

.text-neutral {
  color: #00f0ff;
  text-shadow: 0 0 10px rgba(0, 240, 255, 0.3);
}

.text-negative {
  color: #00e599;
  text-shadow: 0 0 10px rgba(0, 229, 153, 0.3);
}

.stat-label {
  font-size: 13px;
  color: rgba(226, 232, 240, 0.65);
  margin-top: 4px;
  font-weight: 500;
}

/* ========== 主内容网格 ========== */
.news-grid-panel {
  display: grid;
  grid-template-columns: 1.55fr 1fr;
  gap: 20px;
  min-height: 560px;
}

.panel-card {
  height: 100%;
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, rgba(16, 24, 48, 0.8) 0%, rgba(10, 15, 30, 0.95) 100%);
  border: 1px solid rgba(0, 240, 255, 0.16);
  border-radius: 12px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.25), inset 0 0 16px rgba(0, 240, 255, 0.03);
  backdrop-filter: blur(12px);
  transition: all 0.3s ease;
}

.panel-card:hover {
  border-color: rgba(0, 240, 255, 0.35);
  box-shadow: 0 8px 30px rgba(0, 240, 255, 0.12);
}

.panel-card :deep(.el-card__header) {
  border-bottom: 1px solid rgba(0, 240, 255, 0.12);
  padding: 14px 20px;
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

.modern-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}

.panel-title-badge {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.badge-bar {
  width: 3.5px;
  height: 15px;
  border-radius: 2px;
  background: linear-gradient(180deg, #00f0ff 0%, #7000ff 100%);
  box-shadow: 0 0 8px rgba(0, 240, 255, 0.6);
}

.badge-bar.bar-danger {
  background: linear-gradient(180deg, #ff4d4f 0%, #ff7875 100%);
  box-shadow: 0 0 8px rgba(255, 77, 79, 0.6);
}

.card-title {
  font-size: 16px;
  font-weight: 700;
  color: #f1f5f9;
  letter-spacing: 0.02em;
  white-space: nowrap;
}

.header-controls {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

/* 控制栏输入框 */
.cyber-date-picker,
.cyber-search-input,
.cyber-select {
  height: 32px !important;
  line-height: 32px !important;
  vertical-align: middle;
}

.cyber-date-picker {
  width: 135px !important;
  flex-shrink: 0;
}

.cyber-date-picker :deep(.el-input__wrapper),
.cyber-search-input :deep(.el-input__wrapper),
.cyber-select :deep(.el-input__wrapper) {
  background: rgba(2, 6, 23, 0.6) !important;
  border: 1px solid rgba(0, 240, 255, 0.2) !important;
  border-radius: 6px !important;
  box-shadow: none !important;
  transition: all 0.25s ease;
  height: 32px !important;
  min-height: 32px !important;
  max-height: 32px !important;
  padding: 0 8px !important;
  box-sizing: border-box !important;
}

.cyber-date-picker :deep(.el-input__wrapper:hover),
.cyber-search-input :deep(.el-input__wrapper:hover),
.cyber-select :deep(.el-input__wrapper:hover) {
  border-color: rgba(0, 240, 255, 0.45) !important;
  box-shadow: 0 0 10px rgba(0, 240, 255, 0.15) !important;
}

.cyber-date-picker :deep(.el-input__wrapper.is-focus),
.cyber-search-input :deep(.el-input__wrapper.is-focus),
.cyber-select :deep(.el-input__wrapper.is-focus),
.cyber-date-picker.is-active :deep(.el-input__wrapper) {
  border-color: #00f0ff !important;
  box-shadow: 0 0 12px rgba(0, 240, 255, 0.3) !important;
}

.cyber-date-picker :deep(.el-input__inner),
.cyber-search-input :deep(.el-input__inner),
.cyber-select :deep(.el-input__inner) {
  height: 30px !important;
  line-height: 30px !important;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  font-size: 12.5px;
  color: #e2e8f0;
  text-align: center;
}

.cyber-date-picker :deep(.el-input__prefix-inner),
.cyber-date-picker :deep(.el-input__prefix) {
  color: #00f0ff !important;
}

.cyber-refresh-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 32px;
  padding: 0 12px;
  border-radius: 6px;
  background: linear-gradient(135deg, rgba(0, 240, 255, 0.2) 0%, rgba(112, 0, 255, 0.25) 100%);
  border: 1px solid rgba(0, 240, 255, 0.4);
  color: #00f0ff;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  outline: none;
  transition: all 0.25s ease;
  box-shadow: 0 2px 8px rgba(0, 240, 255, 0.15);
}

.cyber-refresh-btn:hover:not(:disabled) {
  background: linear-gradient(135deg, rgba(0, 240, 255, 0.35) 0%, rgba(112, 0, 255, 0.4) 100%);
  border-color: #00f0ff;
  color: #ffffff;
  box-shadow: 0 0 14px rgba(0, 240, 255, 0.4);
  transform: translateY(-1px);
}

.cyber-refresh-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.cyber-ai-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 14px;
  border-radius: 6px;
  background: linear-gradient(135deg, #7000ff 0%, #ff007a 100%);
  border: 1px solid rgba(255, 0, 122, 0.5);
  color: #ffffff;
  font-size: 12.5px;
  font-weight: 700;
  cursor: pointer;
  outline: none;
  transition: all 0.25s ease;
  box-shadow: 0 2px 12px rgba(112, 0, 255, 0.3);
}

.cyber-ai-btn:hover:not(:disabled) {
  background: linear-gradient(135deg, #821aff 0%, #ff1a8c 100%);
  border-color: #ff3399;
  box-shadow: 0 0 18px rgba(255, 0, 122, 0.5);
  transform: translateY(-1px);
}

.cyber-ai-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.is-rotating {
  animation: rotating 1.2s linear infinite;
}

@keyframes rotating {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

/* 词云容器 */
.wordcloud-container {
  position: relative;
  width: 100%;
  height: 100%;
  min-height: 500px;
  display: flex;
  flex-direction: column;
}

.wordcloud-chart {
  flex: 1;
  width: 100%;
  min-height: 500px;
}

.chart-dimmed {
  opacity: 0.25;
  filter: blur(2px) grayscale(80%);
  transition: all 0.5s;
}

/* AI 动效层 */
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
  height: 3px;
  background: linear-gradient(90deg, transparent 0%, #00f0ff 30%, #ff007a 70%, transparent 100%);
  box-shadow: 0 0 16px #00f0ff, 0 0 30px #ff007a;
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
  background: rgba(10, 15, 30, 0.85);
  color: #00f0ff;
  padding: 12px 24px;
  border-radius: 30px;
  font-size: 14px;
  font-weight: bold;
  letter-spacing: 0.05em;
  display: flex;
  align-items: center;
  gap: 10px;
  backdrop-filter: blur(12px);
  border: 1px solid rgba(0, 240, 255, 0.4);
  box-shadow: 0 0 20px rgba(0, 240, 255, 0.3);
  animation: pulse 1.5s infinite;
}

@keyframes pulse {
  0%, 100% { transform: scale(1); opacity: 0.9; }
  50% { transform: scale(1.04); opacity: 1; }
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
  top: 14px;
  left: 50%;
  transform: translateX(-50%);
  background: linear-gradient(135deg, rgba(112, 0, 255, 0.9) 0%, rgba(255, 0, 122, 0.9) 100%);
  color: #ffffff;
  padding: 6px 20px;
  border-radius: 30px;
  font-size: 13px;
  font-weight: 700;
  display: flex;
  align-items: center;
  gap: 8px;
  box-shadow: 0 4px 16px rgba(112, 0, 255, 0.4);
  backdrop-filter: blur(10px);
  border: 1px solid rgba(255, 255, 255, 0.2);
  animation: slideDown 0.6s cubic-bezier(0.34, 1.56, 0.64, 1) forwards;
}

@keyframes slideDown {
  from { top: -30px; opacity: 0; transform: translate(-50%, -20px); }
  to { top: 14px; opacity: 1; transform: translate(-50%, 0); }
}

.ai-legend {
  position: absolute;
  bottom: 16px;
  right: 16px;
  background: rgba(10, 15, 30, 0.85);
  border: 1px solid rgba(0, 240, 255, 0.25);
  padding: 8px 16px;
  border-radius: 12px;
  display: flex;
  gap: 16px;
  box-shadow: 0 6px 20px rgba(0, 0, 0, 0.3);
  backdrop-filter: blur(10px);
}

.ai-disclaimer-badge {
  position: absolute;
  bottom: 16px;
  left: 16px;
  background: rgba(10, 15, 30, 0.78);
  border: 1px solid rgba(255, 255, 255, 0.14);
  padding: 6px 12px;
  border-radius: 10px;
  font-size: 11px;
  color: rgba(226, 232, 240, 0.85);
  backdrop-filter: blur(10px);
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #e2e8f0;
  font-weight: 600;
}

.color-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
}

.color-dot.pos { background-color: #ff4d4f; box-shadow: 0 0 6px #ff4d4f; }
.color-dot.neu { background-color: #ffd000; box-shadow: 0 0 6px #ffd000; }
.color-dot.neg { background-color: #00e599; box-shadow: 0 0 6px #00e599; }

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

/* 右侧栏上下布局 */
.right-stack {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.right-sub-cell {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 240px;
}

.trend-chart {
  width: 100%;
  flex: 1;
  min-height: 180px;
}

/* 消极新闻列表 */
.modern-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  flex: 1;
}

.modern-list-item {
  display: flex;
  align-items: flex-start;
  padding: 10px 14px;
  background: rgba(10, 15, 30, 0.6);
  border-radius: 10px;
  border: 1px solid rgba(0, 240, 255, 0.12);
  position: relative;
  overflow: hidden;
  transition: all 0.25s ease;
}

.modern-list-item::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 3.5px;
  background: #00e599;
  box-shadow: 0 0 6px #00e599;
}

.modern-list-item:hover {
  transform: translateY(-2px);
  background: rgba(15, 23, 42, 0.85);
  border-color: rgba(0, 229, 153, 0.35);
  box-shadow: 0 4px 16px rgba(0, 229, 153, 0.1);
}

.list-item-index {
  width: 22px;
  height: 22px;
  border-radius: 6px;
  background: rgba(0, 229, 153, 0.12);
  color: #00e599;
  display: flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  font-size: 12px;
  font-weight: 800;
  margin-right: 10px;
  flex-shrink: 0;
  margin-top: 1px;
}

.list-item-content {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.list-item-title-wrapper {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.list-item-title {
  font-size: 13.5px;
  font-weight: 600;
  color: #f1f5f9;
  line-height: 1.4;
  flex: 1;
  display: -webkit-box;
  -webkit-line-clamp: 1;
  -webkit-box-orient: vertical;
  overflow: hidden;
  text-overflow: ellipsis;
}

.sentiment-score-badge {
  flex-shrink: 0;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  font-size: 11.5px;
  font-weight: 700;
  color: #00e599;
  background: rgba(0, 229, 153, 0.1);
  border: 1px solid rgba(0, 229, 153, 0.25);
  border-radius: 12px;
  padding: 1px 7px;
}

.list-item-meta {
  display: flex;
  align-items: center;
  gap: 14px;
  font-size: 11.5px;
  color: rgba(226, 232, 240, 0.55);
}

.meta-source {
  display: flex;
  align-items: center;
  gap: 4px;
}

.empty-list-wrap {
  display: flex;
  align-items: center;
  justify-content: center;
  flex: 1;
  min-height: 160px;
}

/* 弹窗样式 */
.news-link {
  color: #00f0ff;
  text-decoration: none;
  font-weight: 600;
}

.news-link:hover {
  text-decoration: underline;
  color: #38bdf8;
}

.dialog-pagination-wrap {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

/* ========== 响应式与简约模式兼容 ========== */
@media (max-width: 1200px) {
  .news-grid-panel {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 768px) {
  .news-container {
    padding: 16px;
  }

  .stat-grid-inner {
    grid-template-columns: repeat(2, 1fr);
  }

  .stat-cell {
    border-bottom: 1px solid rgba(0, 240, 255, 0.1);
  }
}

/* 简约主题兼容 (Minimal Light) */
html[data-theme="minimal"] .news-container {
  background-color: #f8fafc;
  color: #1e293b;
}

html[data-theme="minimal"] .overview-panel,
html[data-theme="minimal"] .panel-card {
  background: #ffffff;
  border: 1px solid #e2e8f0;
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.04);
}

html[data-theme="minimal"] .overview-panel::after {
  display: none;
}

html[data-theme="minimal"] .overview-header,
html[data-theme="minimal"] .panel-card :deep(.el-card__header) {
  border-bottom: 1px solid #e2e8f0;
}

html[data-theme="minimal"] .header-icon-badge {
  background: rgba(37, 99, 235, 0.1);
  border-color: rgba(37, 99, 235, 0.3);
  box-shadow: none;
  color: #2563eb;
}

html[data-theme="minimal"] .overview-title,
html[data-theme="minimal"] .card-title {
  color: #0f172a;
}

html[data-theme="minimal"] .overview-sub {
  color: #64748b;
}

html[data-theme="minimal"] .live-tag {
  background: rgba(37, 99, 235, 0.08);
  border-color: rgba(37, 99, 235, 0.25);
}

html[data-theme="minimal"] .pulse-dot {
  background: #2563eb;
  box-shadow: 0 0 6px rgba(37, 99, 235, 0.5);
}

html[data-theme="minimal"] .tag-txt {
  color: #2563eb;
}

html[data-theme="minimal"] .stat-cell {
  border-right-color: #e2e8f0;
}

html[data-theme="minimal"] .stat-value {
  color: #0f172a;
}

html[data-theme="minimal"] .stat-label {
  color: #64748b;
}

html[data-theme="minimal"] .badge-bar {
  background: #2563eb;
  box-shadow: none;
}

html[data-theme="minimal"] .badge-bar.bar-danger {
  background: #ef4444;
  box-shadow: none;
}

html[data-theme="minimal"] .cyber-date-picker :deep(.el-input__wrapper),
html[data-theme="minimal"] .cyber-search-input :deep(.el-input__wrapper),
html[data-theme="minimal"] .cyber-select :deep(.el-input__wrapper) {
  background: #f8fafc !important;
  border-color: #cbd5e1 !important;
}

html[data-theme="minimal"] .cyber-date-picker :deep(.el-input__inner),
html[data-theme="minimal"] .cyber-search-input :deep(.el-input__inner),
html[data-theme="minimal"] .cyber-select :deep(.el-input__inner) {
  color: #1e293b;
}

html[data-theme="minimal"] .cyber-refresh-btn {
  background: #2563eb;
  border-color: #2563eb;
  color: #ffffff;
  box-shadow: 0 1px 3px rgba(37, 99, 235, 0.2);
}

html[data-theme="minimal"] .cyber-refresh-btn:hover:not(:disabled) {
  background: #1d4ed8;
  border-color: #1d4ed8;
  color: #ffffff;
}

html[data-theme="minimal"] .cyber-ai-btn {
  background: linear-gradient(135deg, #2563eb 0%, #7c3aed 100%);
  border: none;
}

html[data-theme="minimal"] .modern-list-item {
  background: #f8fafc;
  border-color: #e2e8f0;
}

html[data-theme="minimal"] .modern-list-item:hover {
  background: #f1f5f9;
  border-color: #cbd5e1;
}

html[data-theme="minimal"] .list-item-title {
  color: #1e293b;
}

html[data-theme="minimal"] .list-item-meta {
  color: #64748b;
}

html[data-theme="minimal"] .news-link {
  color: #2563eb;
}
</style>

