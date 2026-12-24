<template>
  <div class="anomaly-monitor anomaly-monitor-page">
    <header class="page-header">
      <div class="header-left-title">
        <h1 class="page-title">严重异动监控</h1>
        <span class="header-sub">监管红线预警 · 监控池 · 10日雷达</span>
      </div>
      <div class="header-right">
        <div class="meta-block">
          <span class="update-time num">更新于 {{ updateTime || '--' }}</span>
          <span v-if="radarDate" class="archive-flag num">
            雷达榜数据日 {{ radarDate }}{{ isRadarArchive ? ' · 非当日归档' : '' }}
          </span>
        </div>
        <el-button
          class="refresh-btn"
          :icon="Refresh"
          :loading="loading"
          @click="refreshAll"
        >
          刷新
        </el-button>
      </div>
    </header>

    <!-- 顶部态势 KPI 汇总 -->
    <section class="kpi-strip">
      <div class="kpi-card kpi-primary">
        <span class="kpi-label"><i class="kpi-dot" />已触发红线 / 临界</span>
        <strong class="kpi-val num">
          <span class="value-rise">{{ triggeredCount }}</span>
          <span class="kpi-sep">/</span>
          <span>{{ warningCount }}</span>
        </strong>
        <span class="kpi-sub">预警线：红线 80%（+80% / -40%）</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">监控预警标的</span>
        <strong class="kpi-val num">{{ cards.length }}</strong>
        <span class="kpi-sub">正偏离 {{ positiveCardCount }} · 负偏离 {{ negativeCardCount }}</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">重点监控池</span>
        <strong class="kpi-val num">{{ monitorPoolTotal }}</strong>
        <span class="kpi-sub">当前处于监管监控期证券</span>
      </div>
      <div class="kpi-card">
        <span class="kpi-label">10日雷达上榜</span>
        <strong class="kpi-val num">{{ radarRankList.length }}</strong>
        <span class="kpi-sub">最高 {{ maxRadarCount }} 次异动</span>
      </div>
    </section>

    <section class="overview-panel">
      <div class="section-head">
        <div class="section-title-group">
          <h2 class="section-title">监控概览</h2>
          <span class="section-count num">显示 {{ visibleCards.length }} / {{ filteredCards.length }} 只</span>
        </div>

        <div class="section-toolbar">
          <div class="segmented" role="group" aria-label="状态筛选">
            <button
              v-for="tab in STATUS_FILTERS"
              :key="tab.key"
              type="button"
              :class="{ active: cardFilter === tab.key }"
              @click="cardFilter = tab.key"
            >
              {{ tab.label }}
            </button>
          </div>
          <el-select v-model="devFilter" size="small" style="width: 124px" aria-label="偏离方向">
            <el-option label="正向 / 负向" value="all" />
            <el-option label="正向偏离" value="positive" />
            <el-option label="负向偏离" value="negative" />
          </el-select>
          <el-select v-model="cardSort" size="small" style="width: 132px" aria-label="排序方式">
            <el-option label="按偏离度" value="deviation" />
            <el-option label="按今日涨跌" value="today" />
            <el-option label="按距红线" value="redline" />
          </el-select>
          <el-input
            v-model="cardKeyword"
            size="small"
            clearable
            placeholder="搜索代码 / 名称"
            style="width: 168px"
          />
        </div>
      </div>

      <div class="cards-body">
        <div v-if="loading && cards.length === 0" class="cards-grid">
          <div v-for="i in 8" :key="i" class="card-skeleton">
            <el-skeleton animated>
              <template #template>
                <div style="padding: 24px;">
                  <div style="display: flex; justify-content: space-between; margin-bottom: 16px;">
                    <el-skeleton-item variant="text" style="width: 40%;" />
                    <el-skeleton-item variant="text" style="width: 16%;" />
                  </div>
                  <el-skeleton-item variant="text" style="width: 60%; margin-bottom: 16px;" />
                  <el-skeleton-item variant="text" style="width: 100%; margin-bottom: 16px;" />
                  <el-skeleton-item variant="text" style="width: 80%;" />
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
    </section>

    <!-- 异动频次与偏离分布（Top 10） -->
    <section v-if="topRadar.length > 0" class="radar-chart-section">
      <div class="section-head">
        <div class="section-title-group">
          <h2 class="section-title">异动频次与偏离分布</h2>
          <span class="section-count num">Top {{ topRadar.length }} · 数据日 {{ radarDate || '--' }} · 点击行查看个股详情</span>
        </div>
        <div class="chart-legend">
          <span><i class="legend-swatch value-rise" />正向偏离</span>
          <span><i class="legend-swatch value-fall" />负向偏离</span>
        </div>
      </div>
      <div class="chart-body">
        <div
          v-for="(item, idx) in topRadar"
          :key="item.code"
          class="chart-row"
          tabindex="0"
          @click="handleRadarRowClick(item)"
          @keydown.enter="handleRadarRowClick(item)"
        >
          <span class="chart-rank num">{{ idx + 1 }}</span>
          <span class="chart-name" :title="`${item.name} ${item.code}`">
            {{ item.name }}<small class="num">{{ item.code }}</small>
          </span>
          <span class="bar-area">
            <span class="bar-zero" />
            <span class="bar" :class="barTone(item.maxDeviation)" :style="barStyle(item.maxDeviation)" />
          </span>
          <span class="chart-num num">偏离 <b :class="barTone(item.maxDeviation)">{{ formatPercent(item.maxDeviation) }}</b></span>
          <span class="chart-num num">异动 {{ item.abnormalCount ?? '--' }} 次</span>
        </div>
      </div>
    </section>

    <section class="tables-grid">
      <div class="panel table-card">
        <MonitorPoolTable
          :list="monitorPoolList"
          :total="monitorPoolTotal"
        />
      </div>
      <div class="panel table-card">
        <AbnormalRadarTable :list="radarRankList" />
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, inject, onMounted } from 'vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import AnomalyCard from '@/components/anomaly/AnomalyCard.vue'
import MonitorPoolTable from '@/components/anomaly/MonitorPoolTable.vue'
import AbnormalRadarTable from '@/components/anomaly/AbnormalRadarTable.vue'
import { getSevereMonitor, getMonitorPool, getRadarRank } from '@/api/anomaly'
import { normalizeStockCode } from '@/utils/stockUtils'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const STATUS_FILTERS = [
  { key: 'all', label: '全部' },
  { key: 'triggered', label: '已触发' },
  { key: 'warning', label: '临界' },
]

const loading = ref(false)
const updateTime = ref('')
const cards = ref([])
const monitorPoolList = ref([])
const monitorPoolTotal = ref(0)
const radarRankList = ref([])

const cardFilter = ref('all')
const devFilter = ref('all')
const cardKeyword = ref('')
const cardSort = ref('deviation')
const showAllCards = ref(false)

const positiveCardCount = computed(() => cards.value.filter((c) => (c.rangeDeviation ?? 0) >= 0).length)
const negativeCardCount = computed(() => cards.value.filter((c) => (c.rangeDeviation ?? 0) < 0).length)
const triggeredCount = computed(() => cards.value.filter((c) => c.status === '已触发').length)
const warningCount = computed(() => cards.value.length - triggeredCount.value)
const maxRadarCount = computed(() =>
  radarRankList.value.reduce((max, item) => Math.max(max, Number(item.abnormalCount) || 0), 0)
)

const radarDate = computed(() => {
  const raw = radarRankList.value[0]?.tradeDate
  if (!raw) return ''
  const s = String(raw)
  return s.length === 8 ? `${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6, 8)}` : s
})

const isRadarArchive = computed(() => {
  const raw = radarRankList.value[0]?.tradeDate
  if (!raw) return false
  const d = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  const today = `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}`
  return String(raw) !== today
})

const topRadar = computed(() => radarRankList.value.slice(0, 10))
const maxAbsDeviation = computed(() =>
  Math.max(1, ...topRadar.value.map((item) => Math.abs(Number(item.maxDeviation) || 0)))
)

const filteredCards = computed(() => {
  const kw = cardKeyword.value.trim().toLowerCase()
  const list = cards.value.filter((c) => {
    if (cardFilter.value === 'triggered' && c.status !== '已触发') return false
    if (cardFilter.value === 'warning' && c.status === '已触发') return false
    if (devFilter.value === 'positive' && (c.rangeDeviation ?? 0) < 0) return false
    if (devFilter.value === 'negative' && (c.rangeDeviation ?? 0) >= 0) return false
    if (kw) {
      return (
        String(c.code || '').toLowerCase().includes(kw) ||
        String(c.name || '').toLowerCase().includes(kw)
      )
    }
    return true
  })

  return [...list].sort((a, b) => {
    if (cardSort.value === 'today') {
      return Math.abs(Number(b.todayChange) || 0) - Math.abs(Number(a.todayChange) || 0)
    }
    if (cardSort.value === 'redline') {
      return (Number(a.distanceToRedline) || 0) - (Number(b.distanceToRedline) || 0)
    }
    return Math.abs(Number(b.rangeDeviation) || 0) - Math.abs(Number(a.rangeDeviation) || 0)
  })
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

function formatPercent(val) {
  if (typeof val !== 'number' || Number.isNaN(val)) return '--'
  const fixed = val.toFixed(2)
  return val > 0 ? `+${fixed}%` : `${fixed}%`
}

function barTone(val) {
  return (Number(val) || 0) >= 0 ? 'value-rise' : 'value-fall'
}

function barStyle(val) {
  const width = Math.min(46, (Math.abs(Number(val) || 0) / maxAbsDeviation.value) * 46)
  return (Number(val) || 0) >= 0
    ? { left: '50%', width: `${width.toFixed(1)}%` }
    : { right: '50%', width: `${width.toFixed(1)}%` }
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
  return [Boolean(cardsRes.success), Boolean(poolRes.success), Boolean(radarRes.success)]
}

async function loadAllData(silent = false) {
  if (!silent) loading.value = true
  try {
    const results = await loadApiData()
    return results.every(Boolean)
  } catch (err) {
    console.error('加载严重异动监控数据失败:', err)
    return false
  } finally {
    if (!silent) loading.value = false
  }
}

async function refreshAll() {
  const allOk = await loadAllData()
  if (allOk) {
    ElMessage.success('数据已刷新')
  } else {
    ElMessage.warning('部分数据加载失败，已保留上次成功结果')
  }
}

function handleCardClick(card) {
  const code = normalizeStockCode(card?.code)
  if (code && typeof openStockDiagnosis === 'function') {
    openStockDiagnosis(code, card.name)
  }
}

function handleRadarRowClick(item) {
  const code = normalizeStockCode(item?.code)
  if (code && typeof openStockDiagnosis === 'function') {
    openStockDiagnosis(code, item.name)
  }
}

onMounted(() => {
  loadAllData()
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
  gap: 16px;
  padding: 24px;
  background-color: var(--page-bg-color);
  font-family: var(--font-family-sans);
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 16px;
  padding: 16px 24px;
  border: 1px solid var(--dash-panel-border-color);
  border-radius: 8px;
  background: var(--card-bg-color);
  box-shadow: var(--dash-panel-shadow);
}

.header-left-title {
  display: flex;
  align-items: baseline;
  gap: 12px;
  flex-wrap: wrap;
}

.page-title {
  font-size: 20px;
  font-weight: 600;
  line-height: 1.4;
  color: var(--text-color-primary);
  margin: 0;
}

.header-sub {
  font-size: 12px;
  color: var(--dash-text-sub);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.meta-block {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 4px;
}

.update-time {
  font-size: 12px;
  color: var(--dash-text-sub);
}

.archive-flag {
  font-size: 12px;
  line-height: 1.4;
  padding: 0 8px;
  border-radius: 2px;
  border: 1px solid var(--anomaly-warn);
  color: var(--anomaly-warn);
  background: var(--anomaly-warn-bg);
}

.refresh-btn {
  height: 32px;
  padding: 0 16px;
}

.kpi-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.kpi-card {
  padding: 16px 24px;
  border-radius: 8px;
  border: 1px solid var(--dash-panel-border-color);
  background: var(--card-bg-color);
  box-shadow: var(--dash-panel-shadow);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.kpi-primary {
  border-left: 3px solid var(--color-rise);
}

.kpi-label {
  font-size: 12px;
  color: var(--dash-text-sub);
  display: flex;
  align-items: center;
  gap: 8px;
}

.kpi-dot {
  display: inline-block;
  width: 6px;
  height: 6px;
  border-radius: 2px;
  background: var(--color-rise);
}

.kpi-val {
  font-size: 16px;
  font-weight: 600;
  line-height: 1.5;
  color: var(--dash-number);
}

.kpi-primary .kpi-val {
  font-size: 24px;
  line-height: 1.3;
}

.kpi-sep {
  margin: 0 4px;
  color: var(--dash-text-sub);
  font-weight: 400;
}

.kpi-sub {
  font-size: 12px;
  color: var(--dash-text-sub);
}

.value-rise { color: var(--color-rise); }
.value-fall { color: var(--color-fall); }

.overview-panel,
.radar-chart-section,
.table-card {
  min-width: 0;
  border: 1px solid var(--dash-panel-border-color);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow: var(--dash-panel-shadow);
}

.section-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  padding: 16px 24px;
  border-bottom: 1px solid var(--dash-panel-border-color);
}

.section-title-group {
  display: flex;
  align-items: baseline;
  gap: 12px;
  min-width: 0;
}

.section-title {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  line-height: 1.5;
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

.segmented {
  display: inline-flex;
  border: 1px solid var(--dash-panel-border-color);
  border-radius: 6px;
  overflow: hidden;

  button {
    height: 30px;
    padding: 0 12px;
    border: none;
    border-right: 1px solid var(--dash-panel-border-color);
    background: var(--card-bg-color);
    color: var(--dash-text-sub);
    font-size: 12px;

    &:last-child { border-right: none; }
    &:hover { background: var(--dash-box-hover); }
    &.active {
      color: var(--dash-link);
      background: var(--dash-tab-bg);
      font-weight: 600;
    }
  }
}

.cards-body {
  padding: 24px;
}

.cards-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.card-skeleton {
  min-width: 0;
  border-radius: 8px;
  border: 1px solid var(--dash-panel-border-color);
  background: var(--card-bg-color);
}

.expand-bar {
  margin-top: 16px;
  text-align: center;
}

.empty-state {
  padding: 32px 0 16px;
}

.chart-legend {
  display: flex;
  align-items: center;
  gap: 16px;
  font-size: 12px;
  color: var(--dash-text-sub);
}

.legend-swatch {
  display: inline-block;
  width: 8px;
  height: 8px;
  border-radius: 2px;
  margin-right: 4px;
  background: var(--color-rise);

  &.value-fall { background: var(--color-fall); }
}

.chart-body {
  padding: 16px 24px;
}

.chart-row {
  display: grid;
  grid-template-columns: 24px 160px minmax(0, 1fr) 116px 96px;
  align-items: center;
  gap: 16px;
  padding: 8px 0;
  border-bottom: 1px solid var(--dash-grid-border);
  cursor: pointer;

  &:last-child { border-bottom: none; }
  &:hover,
  &:focus-visible {
    background: var(--dash-row-hover);
    outline: none;
  }
}

.chart-rank {
  font-size: 12px;
  color: var(--dash-text-sub);
  text-align: center;
}

.chart-name {
  font-size: 12px;
  font-weight: 600;
  color: var(--dash-number);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;

  small {
    margin-left: 8px;
    font-weight: 400;
    color: var(--dash-text-sub);
  }
}

.bar-area {
  position: relative;
  height: 16px;
  background: var(--anomaly-sub-bg);
  border-radius: 2px;
}

.bar-zero {
  position: absolute;
  left: 50%;
  top: 0;
  bottom: 0;
  width: 1px;
  background: var(--dash-grid-border-accent);
}

.bar {
  position: absolute;
  top: 4px;
  bottom: 4px;
  border-radius: 2px;

  &.value-rise { background: var(--color-rise); }
  &.value-fall { background: var(--color-fall); }
}

.chart-num {
  font-size: 12px;
  color: var(--dash-text-label);
  text-align: right;
  white-space: nowrap;
}

.tables-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  min-width: 0;
  gap: 16px;
  align-items: stretch;
}

@media (max-width: 1580px) {
  .cards-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .tables-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 1100px) {
  .kpi-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .chart-row {
    grid-template-columns: 24px 120px minmax(0, 1fr) 116px;

    .chart-num:last-child { display: none; }
  }
}

@media (max-width: 768px) {
  .anomaly-monitor-page {
    padding: 16px;
  }

  .kpi-strip,
  .cards-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
