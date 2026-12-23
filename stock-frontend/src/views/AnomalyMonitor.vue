<template>
  <div class="anomaly-monitor anomaly-monitor-page">
    <header class="page-header">
      <div class="header-left-title">
        <h1 class="page-title">严重偏离监控</h1>
        <el-tag size="small" type="info" effect="plain">监管红线预警 · 监控池 · 10日雷达</el-tag>
      </div>
      <div class="header-right">
        <span class="update-time">更新于: {{ updateTime || '--' }}</span>
        <el-button
          class="refresh-btn"
          :icon="Refresh"
          circle
          :loading="loading"
          @click="refreshAll"
        />
      </div>
    </header>

    <!-- 顶部态势 KPI 汇总 -->
    <section class="kpi-strip">
      <div class="kpi-card">
        <span class="kpi-label">监控预警标的</span>
        <strong class="kpi-val">{{ cards.length }}</strong>
        <span class="kpi-sub">正偏离 {{ positiveCardCount }} · 负偏离 {{ negativeCardCount }}</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">已触发红线 / 临界</span>
        <strong class="kpi-val">
          <span class="value-rise">{{ triggeredCount }}</span>
          <span class="kpi-sep">/</span>
          <span class="value-blue">{{ warningCount }}</span>
        </strong>
        <span class="kpi-sub">10日偏离 +100% / -50% 红线</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">重点监控池</span>
        <strong class="kpi-val">{{ monitorPoolTotal }}</strong>
        <span class="kpi-sub">当前处于监管监控期证券</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">10日雷达上榜</span>
        <strong class="kpi-val">{{ radarRankList.length }}</strong>
        <span class="kpi-sub">最高 {{ maxRadarCount }} 次异动</span>
      </div>
    </section>

    <section class="data-panel">
      <div class="cards-section">
        <div class="section-header">
          <div class="section-title-row">
            <h2 class="section-title">监控概览</h2>
            <span class="section-count">显示 {{ visibleCards.length }} / {{ filteredCards.length }} 只</span>
          </div>

          <div class="section-toolbar">
            <div class="filter-pills">
              <button
                v-for="tab in CARD_FILTERS"
                :key="tab.key"
                type="button"
                class="filter-pill"
                :class="{ active: cardFilter === tab.key }"
                @click="cardFilter = tab.key"
              >
                {{ tab.label }}
              </button>
            </div>
            <el-input
              v-model="cardKeyword"
              size="small"
              clearable
              placeholder="搜索代码 / 名称"
              style="width: 170px"
            />
            <el-select v-model="cardSort" size="small" style="width: 140px">
              <el-option label="按偏离度排序" value="deviation" />
              <el-option label="按今日涨跌排序" value="today" />
            </el-select>
          </div>
        </div>

        <div v-if="loading && cards.length === 0" class="cards-grid">
          <div v-for="i in 8" :key="i" class="card-skeleton">
            <el-skeleton animated>
              <template #template>
                <div style="padding: 14px;">
                  <div style="display: flex; justify-content: space-between; margin-bottom: 12px;">
                    <el-skeleton-item variant="text" style="width: 40%;" />
                    <el-skeleton-item variant="text" style="width: 15%;" />
                  </div>
                  <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-bottom: 10px;">
                    <div v-for="j in 4" :key="j" style="text-align: center;">
                      <el-skeleton-item variant="text" style="width: 60%; margin: 0 auto 4px;" />
                      <el-skeleton-item variant="text" style="width: 80%; margin: 0 auto;" />
                    </div>
                  </div>
                  <el-skeleton-item variant="text" style="width: 50%;" />
                </div>
              </template>
            </el-skeleton>
          </div>
        </div>

        <template v-else-if="visibleCards.length > 0">
          <div class="cards-grid">
            <AnomalyCard
              v-for="card in visibleCards"
              :key="card.code"
              :card="card"
              @click="handleCardClick(card)"
            />
          </div>
          <div v-if="filteredCards.length > 8" class="expand-bar">
            <el-button link type="primary" @click="showAllCards = !showAllCards">
              {{ showAllCards ? '收起部分卡片' : `展开全部 (${filteredCards.length})` }}
            </el-button>
          </div>
        </template>

        <div v-else class="empty-state">
          <el-empty description="暂无符合条件的监控数据" />
        </div>
      </div>

      <!-- 10日偏离度与异动频次分布图 -->
      <div v-if="radarRankList.length > 0" class="radar-chart-section">
        <div class="chart-header">
          <h3 class="chart-title">
            <span class="title-bar" />
            10日最大偏离度与异动频次分布（Top 10，点击柱条查看个股详情）
          </h3>
        </div>
        <div ref="radarChartRef" class="radar-chart-canvas" />
      </div>

      <div class="tables-grid">
        <div class="table-col">
          <MonitorPoolTable
            :list="monitorPoolList"
            :total="monitorPoolTotal"
          />
        </div>
        <div class="table-col">
          <AbnormalRadarTable :list="radarRankList" />
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, inject, onMounted, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import AnomalyCard from '@/components/anomaly/AnomalyCard.vue'
import MonitorPoolTable from '@/components/anomaly/MonitorPoolTable.vue'
import AbnormalRadarTable from '@/components/anomaly/AbnormalRadarTable.vue'
import { getSevereMonitor, getMonitorPool, getRadarRank } from '@/api/anomaly'
import { normalizeStockCode } from '@/utils/stockUtils'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const CARD_FILTERS = [
  { key: 'all', label: '全部' },
  { key: 'triggered', label: '已触发' },
  { key: 'warning', label: '临界' },
  { key: 'positive', label: '正向偏离' },
  { key: 'negative', label: '负向偏离' },
]

const loading = ref(false)
const updateTime = ref('')
const cards = ref([])
const monitorPoolList = ref([])
const monitorPoolTotal = ref(0)
const radarRankList = ref([])

const cardFilter = ref('all')
const cardKeyword = ref('')
const cardSort = ref('deviation')
const showAllCards = ref(false)

const radarChartRef = ref(null)
let radarChart = null
let themeObserver = null

const positiveCardCount = computed(() => cards.value.filter((c) => (c.rangeDeviation ?? 0) >= 0).length)
const negativeCardCount = computed(() => cards.value.filter((c) => (c.rangeDeviation ?? 0) < 0).length)
const triggeredCount = computed(() => cards.value.filter((c) => c.status === '已触发').length)
const warningCount = computed(() => cards.value.filter((c) => c.status !== '已触发').length)
const maxRadarCount = computed(() =>
  radarRankList.value.reduce((max, item) => Math.max(max, Number(item.abnormalCount) || 0), 0)
)

const filteredCards = computed(() => {
  const kw = cardKeyword.value.trim().toLowerCase()
  let list = cards.value.filter((c) => {
    if (cardFilter.value === 'triggered' && c.status !== '已触发') return false
    if (cardFilter.value === 'warning' && c.status === '已触发') return false
    if (cardFilter.value === 'positive' && (c.rangeDeviation ?? 0) < 0) return false
    if (cardFilter.value === 'negative' && (c.rangeDeviation ?? 0) >= 0) return false
    if (kw) {
      return (
        String(c.code || '').toLowerCase().includes(kw) ||
        String(c.name || '').toLowerCase().includes(kw)
      )
    }
    return true
  })

  list = [...list].sort((a, b) => {
    if (cardSort.value === 'today') {
      return Math.abs(Number(b.todayChange) || 0) - Math.abs(Number(a.todayChange) || 0)
    }
    return Math.abs(Number(b.rangeDeviation) || 0) - Math.abs(Number(a.rangeDeviation) || 0)
  })
  return list
})

const visibleCards = computed(() =>
  showAllCards.value ? filteredCards.value : filteredCards.value.slice(0, 8)
)

useAutoRefresh('AnomalyMonitor', async (silent = true) => {
  await loadAllData(silent)
})

function formatNow() {
  const d = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
}

async function loadApiData() {
  const [cardsRes, poolRes, radarRes] = await Promise.all([
    getSevereMonitor(),
    getMonitorPool(),
    getRadarRank(),
  ])

  if (cardsRes.success) {
    cards.value = cardsRes.data.cards || []
    updateTime.value = cardsRes.data.updateTime || formatNow()
  }
  if (poolRes.success) {
    monitorPoolList.value = poolRes.data.list || []
    monitorPoolTotal.value = poolRes.data.total || monitorPoolList.value.length
  }
  if (radarRes.success) {
    radarRankList.value = radarRes.data.list || []
  }
  await nextTick()
  renderRadarChart()
}

function renderRadarChart() {
  if (!radarChartRef.value || radarRankList.value.length === 0) return
  if (!radarChart) {
    radarChart = echarts.init(radarChartRef.value)
    radarChart.on('click', (params) => {
      const item = topRadar.value[params.dataIndex]
      const code = normalizeStockCode(item?.code)
      if (code && typeof openStockDiagnosis === 'function') {
        openStockDiagnosis(code, item.name)
      }
    })
  }
  const top10 = radarRankList.value.slice(0, 10)
  const cs = getComputedStyle(document.documentElement)
  const isDark = document.documentElement.classList.contains('dark')
  const textSub = cs.getPropertyValue('--dash-text-sub').trim() || (isDark ? '#94a3b8' : '#4a5568')
  const textMain = cs.getPropertyValue('--dash-text-label').trim() || (isDark ? '#f1f5f9' : '#303133')
  const gridLine = cs.getPropertyValue('--dash-grid-border').trim() || (isDark ? 'rgba(56,189,248,0.16)' : '#e4e7ed')
  const tooltipBg = isDark ? 'rgba(13, 19, 36, 0.94)' : 'rgba(255, 255, 255, 0.96)'

  radarChart.setOption({
    animationDuration: 300,
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      backgroundColor: tooltipBg,
      borderColor: gridLine,
      textStyle: { color: textMain, fontSize: 12 },
    },
    legend: {
      top: 0,
      left: 'center',
      itemWidth: 16,
      itemHeight: 10,
      itemGap: 24,
      textStyle: { color: textSub, fontSize: 11.5 },
    },
    grid: { left: 48, right: 48, top: 44, bottom: 28 },
    xAxis: {
      type: 'category',
      data: top10.map((i) => i.name),
      axisLine: { lineStyle: { color: gridLine } },
      axisLabel: { color: textSub, fontSize: 11, interval: 0 },
    },
    yAxis: [
      {
        type: 'value',
        name: '10日最大偏离(%)',
        nameTextStyle: { color: textSub, fontSize: 11 },
        axisLabel: { color: textSub, fontSize: 11 },
        splitLine: { lineStyle: { color: gridLine, type: 'dashed' } },
      },
      {
        type: 'value',
        name: '异动次数',
        minInterval: 1,
        nameTextStyle: { color: textSub, fontSize: 11 },
        axisLabel: { color: textSub, fontSize: 11 },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: '10日最大偏离(%)',
        type: 'bar',
        barMaxWidth: 26,
        itemStyle: { color: '#f56c6c' },
        data: top10.map((i) => ({
          value: Number(i.maxDeviation) || 0,
          itemStyle: {
            color: (Number(i.maxDeviation) || 0) >= 0 ? '#f56c6c' : '#67c23a',
            borderRadius: (Number(i.maxDeviation) || 0) >= 0 ? [4, 4, 0, 0] : [0, 0, 4, 4],
          },
        })),
      },
      {
        name: '异动次数',
        type: 'line',
        yAxisIndex: 1,
        smooth: 0.2,
        symbolSize: 7,
        lineStyle: { width: 2, color: '#3b82f6' },
        itemStyle: { color: '#3b82f6' },
        data: top10.map((i) => Number(i.abnormalCount) || 0),
      },
    ],
  }, true)
}

const topRadar = computed(() => radarRankList.value.slice(0, 10))

async function loadAllData(silent = false) {
  if (!silent) loading.value = true
  try {
    await loadApiData()
  } catch (err) {
    console.error('加载严重异动监控数据失败:', err)
    if (!silent) ElMessage.warning('部分数据加载失败')
  } finally {
    if (!silent) loading.value = false
  }
}

async function refreshAll() {
  await loadAllData()
  ElMessage.success('数据已刷新')
}

function handleCardClick(card) {
  const code = normalizeStockCode(card?.code)
  if (code && typeof openStockDiagnosis === 'function') {
    openStockDiagnosis(code, card.name)
  }
}

function handleResize() {
  radarChart?.resize()
}

onMounted(() => {
  loadAllData()
  window.addEventListener('resize', handleResize)
  themeObserver = new MutationObserver(() => renderRadarChart())
  themeObserver.observe(document.documentElement, {
    attributes: true,
    attributeFilter: ['data-theme', 'class'],
  })
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  themeObserver?.disconnect()
  radarChart?.dispose()
  radarChart = null
})
</script>

<style scoped lang="scss">
.anomaly-monitor-page {
  width: 100%;
  max-width: 100%;
  min-width: 0;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 18px;
  background-color: var(--page-bg-color);
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  padding: 14px 18px;
  border: 2px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  background: var(--card-bg-color);
  box-shadow: var(--dash-panel-shadow);
}

.header-left-title {
  display: flex;
  align-items: center;
  gap: 10px;
}

.page-title {
  font-size: var(--dash-card-title);
  font-weight: 700;
  color: var(--text-color-primary);
  margin: 0;
}

.update-time {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
}

.refresh-btn {
  width: 38px;
  height: 38px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  color: var(--dash-link);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.kpi-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.kpi-card {
  padding: 12px 16px;
  border-radius: 8px;
  border: 1px solid var(--dash-panel-border-color);
  background: var(--card-bg-color);
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.kpi-label {
  font-size: 12px;
  color: var(--dash-text-sub);
  font-weight: 600;
}

.kpi-val {
  font-size: 22px;
  font-weight: 700;
  color: var(--dash-number);
  font-variant-numeric: tabular-nums;
}

.kpi-sep {
  margin: 0 4px;
  color: var(--dash-text-sub);
}

.kpi-sub {
  font-size: 11.5px;
  color: var(--dash-text-sub);
}

.value-rise { color: #f56c6c; }
.value-blue { color: var(--dash-link); }

.data-panel {
  min-width: 0;
  border: 2px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow: var(--dash-panel-shadow);
}

.cards-section {
  padding: 16px 18px 18px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.section-header {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
}

.section-title-row {
  display: flex;
  align-items: baseline;
  gap: 10px;
}

.section-title {
  margin: 0;
  font-size: calc(var(--dash-card-title) + 4px);
  font-weight: 700;
  color: var(--text-color-primary);
}

.section-count {
  font-size: 12px;
  color: var(--dash-text-sub);
}

.section-toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.filter-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.filter-pill {
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-tab-bg);
  color: var(--dash-text-label);
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 999px;
  cursor: pointer;

  &.active {
    background: var(--dash-link);
    border-color: var(--dash-link);
    color: #fff;
    font-weight: 600;
  }
}

.cards-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
}

.expand-bar {
  margin-top: 12px;
  text-align: center;
}

.card-skeleton {
  min-width: 0;
  background: var(--dash-box-bg);
  border: 2px solid var(--dash-grid-border);
  border-radius: 8px;
}

.empty-state {
  padding: 24px 0 8px;
}

.radar-chart-section {
  padding: 14px 18px 10px;
  border-bottom: 2px solid var(--dash-grid-border-accent);
}

.chart-header {
  margin-bottom: 8px;
}

.chart-title {
  margin: 0;
  font-size: 14px;
  font-weight: 700;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 8px;
}

.title-bar {
  display: inline-block;
  width: 4px;
  height: 18px;
  background: var(--dash-link);
  border-radius: 2px;
}

.radar-chart-canvas {
  width: 100%;
  height: 220px;
}

.tables-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  min-width: 0;
  align-items: stretch;
}

.table-col {
  min-width: 0;
}

.table-col:first-child {
  border-right: 1px dashed var(--dash-link);
}

@media (max-width: 1580px) {
  .cards-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .tables-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .table-col:first-child {
    border-right: none;
    border-bottom: 1px dashed var(--dash-link);
  }
}

@media (max-width: 1100px) {
  .kpi-strip,
  .cards-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 768px) {
  .anomaly-monitor-page {
    padding: 12px;
  }

  .kpi-strip,
  .cards-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .tables-grid {
    grid-template-columns: minmax(0, 1fr);
  }

  .table-col:first-child {
    border-right: none;
    border-bottom: 1px dashed var(--dash-link);
  }
}
</style>
