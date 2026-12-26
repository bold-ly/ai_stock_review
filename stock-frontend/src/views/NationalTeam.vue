<template>
  <div class="national-team-page">
    <!-- 顶部控制栏 -->
    <div class="header-bar">
      <div class="header-title">
        <h2>国家队持仓 · 宽基 ETF 申赎追踪</h2>
        <div class="sub-meta-row">
          <span class="sub-desc">
            口径：上交所/深交所每日 ETF 份额变动 × 单位净值
          </span>
          <span class="szse-notice-badge">
            深交所/创业板自 {{ overview?.szseStartDate || '2026-12-01' }} 起每日累积（此前无官方历史接口）
          </span>
        </div>
      </div>
      <div class="header-actions">
        <el-radio-group v-model="period" size="small" @change="loadAll">
          <el-radio-button label="all">全周期 (2022–至今)</el-radio-button>
          <el-radio-button label="round1">第一轮 (2022–2026-06)</el-radio-button>
          <el-radio-button label="round2">本轮 (2026-07 起)</el-radio-button>
        </el-radio-group>
        <el-button
          v-if="isAdmin"
          size="small"
          type="primary"
          plain
          :loading="syncLoading"
          @click="handleBackfill"
        >
          同步 / 回溯数据
        </el-button>
        <el-button size="small" :icon="Refresh" :loading="loading" @click="loadAll">
          刷新
        </el-button>
      </div>
    </div>

    <!-- 一、5 张核心 KPI 指标卡 -->
    <div class="kpi-grid" v-loading="loading">
      <el-card shadow="never" class="kpi-card">
        <div class="kpi-label">第一轮建仓峰值（可观测）</div>
        <div class="kpi-value">{{ overview.kpis.round1PeakWanYi }} 万亿</div>
        <div class="kpi-sub">峰值日期：{{ overview.kpis.round1PeakDate }}</div>
      </el-card>
      <el-card shadow="never" class="kpi-card">
        <div class="kpi-label">估算实际投入（第一轮）</div>
        <div class="kpi-value">{{ overview.kpis.round1EstimatedWanYi }} 万亿</div>
        <div class="kpi-sub">按1.2系数估算 · 成本约 {{ overview.kpis.round1CostIndex || '--' }} 点</div>
      </el-card>
      <el-card shadow="never" class="kpi-card">
        <div class="kpi-label">本轮可观测净流入</div>
        <div class="kpi-value" :class="overview.kpis.round2InflowYi >= 0 ? 'val-rise' : 'val-fall'">
          {{ Number(overview.kpis.round2InflowYi || 0).toLocaleString() }} 亿
        </div>
        <div class="kpi-sub">2026-07-01 起累计</div>
      </el-card>
      <el-card shadow="never" class="kpi-card">
        <div class="kpi-label">本轮加权建仓成本</div>
        <div class="kpi-value">{{ overview.kpis.round2CostIndex || '--' }} 点</div>
        <div class="kpi-sub">按日净流入金额加权上证收盘</div>
      </el-card>
      <el-card shadow="never" class="kpi-card">
        <div class="kpi-label">最新上证点位</div>
        <div class="kpi-value">{{ overview.kpis.latestShIndex || '--' }} 点</div>
        <div class="kpi-sub">更新至 {{ overview.kpis.latestDate }}</div>
      </el-card>
    </div>

    <!-- 二、中部双栏：左动态摘要 + 右双轴折线图 -->
    <div class="middle-grid">
      <el-card shadow="never" class="summary-card">
        <template #header>
          <div class="card-title">我们如何追踪“国家队”</div>
        </template>
        <p class="method-text">
          持续追踪国家队惯用的一篮子宽基 ETF（沪深300、创业板、科创50、中证1000/500/2000、上证50、上证综合等）每日份额净变化 × 单位净值。下跌日仍录得净流入，即反映承接资金已完全消化当日抛盘。
        </p>
        <div class="phase-box">
          <div class="phase-title">第一轮（2022–2026-06）</div>
          <div class="phase-desc">{{ overview.phaseSummary.round1 }}</div>
        </div>
        <div class="phase-box highlight">
          <div class="phase-title">本轮（2026-07 起）</div>
          <div class="phase-desc">{{ overview.phaseSummary.round2 }}</div>
        </div>
      </el-card>

      <el-card shadow="never" class="chart-card">
        <template #header>
          <div class="card-head-row">
            <span class="card-title">宽基 ETF 累计净流入 vs 上证综合指数</span>
            <span class="card-sub">左轴：累计净流入（万亿） ｜ 右轴：上证指数</span>
          </div>
        </template>
        <div ref="trendChartRef" class="chart-box" v-loading="loading"></div>
      </el-card>
    </div>

    <!-- 三、底部双栏：左分宽基结构柱状图 + 右底层 ETF 明细 -->
    <div class="bottom-grid">
      <el-card shadow="never" class="structure-card">
        <template #header>
          <div class="card-head-row">
            <span class="card-title">净流入结构（亿元）</span>
            <span class="card-sub">点击条形联动查看右侧底层 ETF</span>
          </div>
        </template>
        <div ref="barChartRef" class="bar-chart-box" v-loading="loading"></div>
      </el-card>

      <el-card shadow="never" class="detail-card">
        <template #header>
          <div class="card-head-row">
            <span class="card-title">底层 ETF 申赎明细 · {{ selectedCategory || '--' }}</span>
            <el-tag v-if="selectedCategoryObj" size="small" type="danger" effect="light">
              区间合计 {{ selectedCategoryObj.inflowYi >= 0 ? '+' : '' }}{{ selectedCategoryObj.inflowYi }} 亿
            </el-tag>
          </div>
        </template>
        <el-table
          :data="selectedCategoryObj?.etfs || []"
          size="small"
          border
          stripe
          max-height="310"
          empty-text="暂无 ETF 明细数据"
        >
          <el-table-column label="ETF 代码 / 名称" min-width="160">
            <template #default="{ row }">
              <div class="etf-name">{{ row.name }}</div>
              <div class="etf-code">{{ row.code }} ({{ row.exchange }})</div>
            </template>
          </el-table-column>
          <el-table-column prop="sharesYi" label="最新份额(亿份)" width="115" align="right" />
          <el-table-column prop="nav" label="单位净值" width="90" align="right" />
          <el-table-column label="最新日流入" width="105" align="right">
            <template #default="{ row }">
              <span :class="row.dayInflow >= 0 ? 'val-rise' : 'val-fall'">
                {{ row.dayInflow == null ? '—' : (row.dayInflow >= 0 ? '+' : '') + row.dayInflow + '亿' }}
              </span>
            </template>
          </el-table-column>
          <el-table-column label="区间累计" width="110" align="right">
            <template #default="{ row }">
              <span :class="row.periodInflow >= 0 ? 'val-rise' : 'val-fall'">
                {{ row.periodInflow == null ? '—' : (row.periodInflow >= 0 ? '+' : '') + row.periodInflow + '亿' }}
              </span>
            </template>
          </el-table-column>
        </el-table>
      </el-card>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount, nextTick, shallowRef } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getChartTheme, onChartThemeChange } from '@/utils/chartTheme'
import { useUserStore } from '@/stores/user'
import {
  getNationalTeamOverview,
  getNationalTeamTrend,
  getNationalTeamStructure,
  syncNationalTeamEtf,
} from '@/api/nationalTeam'

const userStore = useUserStore()
const isAdmin = computed(() => Boolean(userStore.userInfo?.is_admin || userStore.userInfo?.role === 'admin'))

const loading = ref(false)
const syncLoading = ref(false)
const period = ref('all')

const overview = ref({
  hasData: false,
  kpis: {
    round1PeakWanYi: 0,
    round1PeakDate: '--',
    round1EstimatedWanYi: 0,
    round1CostIndex: 0,
    round2InflowYi: 0,
    round2CostIndex: 0,
    latestShIndex: 0,
    latestDate: '--',
  },
  phaseSummary: { round1: '--', round2: '--' },
})
const trendData = ref({ dates: [], cumulativeInflow: [], shIndex: [] })
const categories = ref([])
const selectedCategory = ref('')

const selectedCategoryObj = computed(() => {
  return categories.value.find((c) => c.category === selectedCategory.value) || categories.value[0] || null
})

const trendChartRef = ref(null)
const barChartRef = ref(null)
const trendChart = shallowRef(null)
const barChart = shallowRef(null)
let removeThemeListener = null

function renderTrendChart() {
  if (!trendChartRef.value) return
  if (!trendChart.value) trendChart.value = echarts.init(trendChartRef.value)
  const theme = getChartTheme()
  trendChart.value.setOption({
    tooltip: { trigger: 'axis' },
    legend: { data: ['ETF累计净流入(万亿)', '上证指数'], textStyle: { color: theme.textColor } },
    grid: { left: 55, right: 55, top: 40, bottom: 55 },
    dataZoom: [{ type: 'inside' }, { type: 'slider', height: 18, bottom: 10 }],
    xAxis: {
      type: 'category',
      data: trendData.value.dates || [],
      axisLabel: { color: theme.textColor },
    },
    yAxis: [
      {
        type: 'value',
        name: '万亿',
        axisLabel: { color: '#38bdf8' },
        splitLine: { lineStyle: { color: theme.splitLineColor } },
      },
      {
        type: 'value',
        name: '点位',
        scale: true,
        axisLabel: { color: '#f59e0b' },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: 'ETF累计净流入(万亿)',
        type: 'line',
        yAxisIndex: 0,
        smooth: true,
        showSymbol: false,
        data: trendData.value.cumulativeInflow || [],
        lineStyle: { width: 2.5, color: '#0ea5e9' },
      },
      {
        name: '上证指数',
        type: 'line',
        yAxisIndex: 1,
        smooth: true,
        showSymbol: false,
        data: trendData.value.shIndex || [],
        lineStyle: { width: 2, color: '#f59e0b' },
      },
    ],
  }, true)
}

function renderBarChart() {
  if (!barChartRef.value) return
  if (!barChart.value) {
    barChart.value = echarts.init(barChartRef.value)
    barChart.value.on('click', (params) => {
      if (params?.name) selectedCategory.value = params.name
    })
  }
  const theme = getChartTheme()
  const reversed = [...categories.value].reverse()
  barChart.value.setOption({
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: 85, right: 45, top: 16, bottom: 24 },
    xAxis: {
      type: 'value',
      axisLabel: { color: theme.textColor },
      splitLine: { lineStyle: { color: theme.splitLineColor } },
    },
    yAxis: {
      type: 'category',
      data: reversed.map((c) => c.category),
      axisLabel: { color: theme.textColor },
    },
    series: [
      {
        name: '净流入(亿元)',
        type: 'bar',
        barWidth: 16,
        data: reversed.map((c) => ({
          value: c.inflowYi,
          itemStyle: { color: c.inflowYi >= 0 ? '#0ea5e9' : '#10b981', borderRadius: [0, 4, 4, 0] },
        })),
        label: { show: true, position: 'right', color: theme.textColor },
      },
    ],
  }, true)
}

async function loadAll() {
  loading.value = true
  try {
    const structPeriod = period.value === 'all' ? 'round2' : period.value
    const [ovRes, trRes, stRes] = await Promise.all([
      getNationalTeamOverview(period.value),
      getNationalTeamTrend(period.value),
      getNationalTeamStructure(structPeriod),
    ])
    if (ovRes?.success && ovRes.data) overview.value = ovRes.data
    if (trRes?.success && trRes.data) trendData.value = trRes.data
    if (stRes?.success && stRes.data) {
      categories.value = stRes.data.categories || []
      if (!selectedCategory.value && categories.value.length > 0) {
        selectedCategory.value = categories.value[0].category
      }
    }
    await nextTick()
    renderTrendChart()
    renderBarChart()
  } catch (e) {
    ElMessage.warning('加载国家队持仓数据失败')
  } finally {
    loading.value = false
  }
}

async function handleBackfill() {
  syncLoading.value = true
  try {
    const res = await syncNationalTeamEtf(true)
    if (res?.success) {
      ElMessage.success(res.message || '已触发后台回溯任务')
    }
  } finally {
    syncLoading.value = false
  }
}

function handleResize() {
  trendChart.value?.resize()
  barChart.value?.resize()
}

onMounted(() => {
  loadAll()
  window.addEventListener('resize', handleResize)
  removeThemeListener = onChartThemeChange(() => {
    renderTrendChart()
    renderBarChart()
  })
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  removeThemeListener?.()
  trendChart.value?.dispose()
  barChart.value?.dispose()
})
</script>

<style scoped>
.national-team-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
  padding: 0 24px;
  box-sizing: border-box;
}
.header-bar {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
}
.header-title h2 {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
}
.sub-meta-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 4px;
}
.sub-desc {
  font-size: 12px;
  color: var(--el-text-color-secondary, #909399);
}
.szse-notice-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 9px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 600;
  color: #d97706;
  background: rgba(245, 158, 11, 0.14);
  border: 1px solid rgba(245, 158, 11, 0.42);
}
.header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
  gap: 12px;
}
.kpi-card {
  border-radius: 10px;
}
.kpi-label {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.kpi-value {
  font-size: 22px;
  font-weight: 700;
  margin-top: 6px;
}
.kpi-sub {
  font-size: 12px;
  color: var(--el-text-color-secondary);
  margin-top: 4px;
}
.middle-grid,
.bottom-grid {
  display: grid;
  grid-template-columns: 1fr 1.6fr;
  gap: 14px;
}
.bottom-grid {
  grid-template-columns: 1fr 1.15fr;
}
@media (max-width: 1024px) {
  .middle-grid,
  .bottom-grid {
    grid-template-columns: 1fr;
  }
}
.summary-card,
.chart-card,
.structure-card,
.detail-card {
  border-radius: 10px;
}
.card-title {
  font-size: 14px;
  font-weight: 600;
}
.card-head-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.card-sub {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.method-text {
  font-size: 13px;
  line-height: 1.6;
  color: var(--el-text-color-regular);
  margin: 0 0 12px 0;
}
.phase-box {
  background: var(--el-fill-color-light);
  border-radius: 8px;
  padding: 10px 12px;
  margin-bottom: 10px;
}
.phase-box.highlight {
  border-left: 3px solid #ef4444;
}
.phase-title {
  font-size: 12px;
  font-weight: 600;
  margin-bottom: 4px;
}
.phase-desc {
  font-size: 12px;
  line-height: 1.55;
  color: var(--el-text-color-secondary);
}
.chart-box {
  height: 310px;
  width: 100%;
}
.bar-chart-box {
  height: 310px;
  width: 100%;
}
.etf-name {
  font-weight: 600;
}
.etf-code {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.val-rise {
  color: #ef4444;
  font-weight: 600;
}
.val-fall {
  color: #10b981;
  font-weight: 600;
}
</style>
