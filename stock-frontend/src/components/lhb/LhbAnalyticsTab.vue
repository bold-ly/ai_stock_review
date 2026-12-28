<template>
  <div class="lhb-analytics-tab">
    <div class="analytics-toolbar">
      <div class="toolbar-group">
        <span class="ctrl-label">统计周期</span>
        <el-radio-group v-model="days" size="small" @change="loadAll(false)">
          <el-radio-button :value="5">近5个交易日</el-radio-button>
          <el-radio-button :value="10">近10个交易日</el-radio-button>
          <el-radio-button :value="20">近20个交易日</el-radio-button>
          <el-radio-button :value="30">近30个交易日</el-radio-button>
        </el-radio-group>
        <span class="ctrl-label">截止日期</span>
        <el-date-picker
          v-model="endDate"
          type="date"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          placeholder="默认最新"
          clearable
          size="small"
          style="width: 168px"
          @change="loadAll(false)"
        />
      </div>
      <div class="toolbar-group">
        <el-button size="small" type="primary" :loading="loadingOverview" @click="loadAll(false)">
          刷新分析
        </el-button>
      </div>
    </div>

    <LhbStatusBanner
      :status="dataStatus"
      :source="overview?.source || '东方财富'"
      :date-text="dateRangeText"
      :updated-at="overview?.updatedAt || ''"
      :notice="errorMsg || coverageNotice"
      extra-note="禁止主观权重评分，所有指标均为客观汇总统计"
    />

    <el-alert v-if="errorMsg" type="error" :title="errorMsg" show-icon :closable="false">
      <template #default>
        <el-button size="small" type="primary" link @click="loadAll(false)">重试</el-button>
      </template>
    </el-alert>

    <!-- 1. 市场活跃度趋势 -->
    <section class="analytics-card">
      <div class="card-head">
        <div class="head-left">
          <h3 class="card-title">1. 市场活跃度趋势</h3>
          <span class="card-sub">每日上榜股票数 · 龙虎榜成交/净买额 · 活跃营业部数量</span>
        </div>
        <span v-if="loadingOverview" class="loading-pill">同步中...</span>
      </div>
      <div ref="marketChartRef" class="chart-box"></div>
    </section>

    <!-- 2. 高频上榜个股排行 + 6. 上榜后表现 -->
    <div class="two-col-grid">
      <section class="analytics-card">
        <div class="card-head">
          <div class="head-left">
            <h3 class="card-title">2. 高频上榜个股排行</h3>
            <span class="card-sub">区间上榜交易日数 · 连续上榜日数 · 累计净买额</span>
          </div>
          <el-input
            v-model="stockKeyword"
            size="small"
            clearable
            placeholder="筛选代码/名称"
            style="width: 145px"
          />
        </div>
        <el-table :data="filteredHighFreqStocks" size="small" max-height="360" empty-text="暂无高频上榜数据">
          <el-table-column prop="rank" label="#" width="44" align="center" />
          <el-table-column label="股票" min-width="115">
            <template #default="{ row }">
              <a href="javascript:void(0)" class="stock-link" @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)">
                {{ row.name }} <span class="code-muted">{{ row.code }}</span>
              </a>
            </template>
          </el-table-column>
          <el-table-column prop="listedDays" label="上榜日" width="96" align="center" sortable />
          <el-table-column prop="consecutiveDays" label="最大连榜" width="108" align="center" sortable />
          <el-table-column label="累计净买" width="114" align="right" sortable :sort-method="(a, b) => a.cumNetBuyAmount - b.cumNetBuyAmount">
            <template #default="{ row }">
              <span :class="getDirectionColorClass(row.cumNetBuyAmount)">
                {{ formatYuanAmount(row.cumNetBuyAmount, { showPlus: true }) }}
              </span>
            </template>
          </el-table-column>
          <el-table-column prop="latestTradeDate" label="最近上榜" width="98" />
        </el-table>
      </section>

      <section class="analytics-card">
        <div class="card-head">
          <div class="head-left">
            <h3 class="card-title">6. 上榜后表现 (1/2/3/5/10交易日)</h3>
            <span class="card-sub">{{ overview?.postPerformanceNote || '剔除未到期与停牌样本' }}</span>
          </div>
          <el-radio-group v-model="postScope" size="small">
            <el-radio-button value="all">全部上榜</el-radio-button>
            <el-radio-button value="netBuy">龙虎榜净买</el-radio-button>
            <el-radio-button value="instBuy">机构净买</el-radio-button>
          </el-radio-group>
        </div>
        <el-table :data="postPerfRows" size="small" empty-text="暂无后向收益样本">
          <el-table-column prop="label" label="观察窗口" width="100" />
          <el-table-column prop="validSamples" label="有效样本" width="92" align="right">
            <template #default="{ row }">{{ row.validSamples }} / {{ row.totalSamples }}</template>
          </el-table-column>
          <el-table-column label="平均涨幅" width="98" align="right">
            <template #default="{ row }">
              <span :class="getDirectionColorClass(row.avgReturn)">{{ formatPct(row.avgReturn) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="中位涨幅" width="98" align="right">
            <template #default="{ row }">
              <span :class="getDirectionColorClass(row.medianReturn)">{{ formatPct(row.medianReturn) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="上涨比例" min-width="95" align="right">
            <template #default="{ row }">
              <span :class="getProbColorClass(row.winRate)">
                {{ formatPct(row.winRate, { showPlus: false }) }}
              </span>
            </template>
          </el-table-column>
        </el-table>
      </section>
    </div>

    <!-- 3. 机构活跃度 + 5. 板块活跃度 -->
    <div class="two-col-grid">
      <section class="analytics-card">
        <div class="card-head">
          <div class="head-left">
            <h3 class="card-title">3. 机构活跃度</h3>
            <span class="card-sub">
              参与个股 {{ instSummary.distinctStockCount ?? 0 }} 只 ·
              净买 {{ formatYuanAmount(instSummary.totalNetBuyAmount, { showPlus: true }) }}
            </span>
          </div>
        </div>
        <div ref="instChartRef" class="chart-box chart-box--sm"></div>
      </section>

      <section class="analytics-card">
        <div class="card-head">
          <div class="head-left">
            <h3 class="card-title">5. 板块资金归因趋势 (Top 5 主概念)</h3>
            <span class="card-sub">{{ overview?.sectorActivity?.attributionRule }}</span>
          </div>
        </div>
        <div ref="sectorChartRef" class="chart-box chart-box--sm"></div>
      </section>
    </div>

    <!-- 板块活跃度明细表 + 4. 营业部活跃度 (VIP3) -->
    <div class="two-col-grid">
      <section class="analytics-card">
        <div class="card-head">
          <div class="head-left">
            <h3 class="card-title">板块活跃度排行（主概念唯一归因）</h3>
            <span class="card-sub">共 {{ overview?.sectorActivity?.totalSectors ?? 0 }} 个主概念板块 · 总额零重复</span>
          </div>
        </div>
        <el-table :data="overview?.sectorActivity?.ranking || []" size="small" max-height="340" empty-text="暂无板块数据">
          <el-table-column prop="rank" label="#" width="44" align="center" />
          <el-table-column prop="sector" label="板块/概念" min-width="120" show-overflow-tooltip />
          <el-table-column prop="distinctStockCount" label="涉及个股" width="108" align="right" sortable />
          <el-table-column prop="stockDaysCount" label="上榜家次" width="108" align="right" sortable />
          <el-table-column label="板块净买额" width="124" align="right" sortable :sort-method="(a, b) => a.netBuyAmount - b.netBuyAmount">
            <template #default="{ row }">
              <span :class="getDirectionColorClass(row.netBuyAmount)">
                {{ formatYuanAmount(row.netBuyAmount, { showPlus: true }) }}
              </span>
            </template>
          </el-table-column>
        </el-table>
      </section>

      <section class="analytics-card">
        <div class="card-head">
          <div class="head-left">
            <h3 class="card-title">4. 营业部活跃度排行 <span class="vip3-tag">VIP3</span></h3>
            <span class="card-sub">按稳定营业部代码聚合上榜频次、活跃交易日与累计买卖净额</span>
          </div>
        </div>

        <div v-if="yybRestricted" class="vip-lock-inner">
          营业部活跃度明细排行需 VIP3 会员权限解锁。
        </div>
        <el-table v-else :data="yybItems" size="small" max-height="340" empty-text="暂无营业部活跃数据">
          <el-table-column prop="rank" label="#" width="44" align="center" />
          <el-table-column prop="yybName" label="营业部名称" min-width="170" show-overflow-tooltip />
          <el-table-column prop="activeDaysCount" label="活跃日" width="96" align="center" sortable />
          <el-table-column prop="appearCount" label="上榜次" width="96" align="center" sortable />
          <el-table-column label="买/卖股次" width="90" align="center">
            <template #default="{ row }">{{ row.buyStockAppearances }} / {{ row.sellStockAppearances }}</template>
          </el-table-column>
          <el-table-column label="累计净额" width="116" align="right" sortable :sort-method="(a, b) => a.netAmount - b.netAmount">
            <template #default="{ row }">
              <span :class="getDirectionColorClass(row.netAmount)">
                {{ formatYuanAmount(row.netAmount, { showPlus: true }) }}
              </span>
            </template>
          </el-table-column>
        </el-table>
      </section>
    </div>
  </div>
</template>

<script setup>
import { computed, inject, nextTick, onMounted, onUnmounted, ref, shallowRef } from 'vue'
import * as echarts from 'echarts'
import { getLhbAnalyticsOverview, getLhbAnalyticsYyb } from '@/api/dragonTiger'
import { isRequestCanceled } from '@/utils/request'
import { formatPct, formatYuanAmount, getDirectionColorClass, getProbColorClass } from '@/utils/lhbFormatters'
import { createLatestRequestState } from '@/utils/lhbRequestState'
import { chartGrid, chartLegend, chartTooltip, chartXAxis, chartYAxis, getChartTheme, onChartThemeChange } from '@/utils/chartTheme'
import LhbStatusBanner from './LhbStatusBanner.vue'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const days = ref(20)
const endDate = ref('')
const stockKeyword = ref('')
const postScope = ref('all')

const loadingOverview = ref(false)
const errorMsg = ref('')
const dataStatus = ref('unreleased')
const overview = ref(null)

const yybRestricted = ref(false)
const yybItems = ref([])

const marketChartRef = ref(null)
const instChartRef = ref(null)
const sectorChartRef = ref(null)
const marketChart = shallowRef(null)
const instChart = shallowRef(null)
const sectorChart = shallowRef(null)

const reqState = createLatestRequestState((val) => { loadingOverview.value = val })
let unsubTheme = null

const dateRangeText = computed(() => {
  const dr = overview.value?.dateRange
  return dr?.length === 2 ? `${dr[0]} ~ ${dr[1]} (${days.value}个交易日)` : ''
})

const coverageNotice = computed(() => {
  const missing = overview.value?.missingDates
  if (!missing) return ''
  const groups = [['主榜', missing.main], ['机构', missing.institution], ['营业部', missing.department]]
  const pending = groups.filter(([, dates]) => dates?.length).map(([label, dates]) => `${label}缺 ${dates.length} 日`)
  return pending.length ? `覆盖未齐（${pending.join('，')}）` : ''
})

const instSummary = computed(() => overview.value?.institutionActivity?.summary || {})

const filteredHighFreqStocks = computed(() => {
  const list = overview.value?.highFreqStocks || []
  const kw = stockKeyword.value.trim().toLowerCase()
  if (!kw) return list
  return list.filter((x) => x.code.toLowerCase().includes(kw) || x.name.toLowerCase().includes(kw))
})

const postPerfRows = computed(() => {
  const map = overview.value?.postPerformance?.[postScope.value] || {}
  return [1, 2, 3, 5, 10].map((h) => ({
    label: `上榜后 ${h} 日`,
    ...(map[`${h}d`] || { validSamples: 0, totalSamples: 0, avgReturn: null, medianReturn: null, winRate: null }),
  }))
})

function renderAllCharts() {
  if (!overview.value) return
  const theme = getChartTheme()

  // 1. 市场活跃度趋势
  if (marketChartRef.value) {
    if (!marketChart.value) marketChart.value = echarts.init(marketChartRef.value)
    const trend = overview.value.marketTrend || []
    const dates = trend.map((x) => x.tradeDate)
    marketChart.value.setOption({
      backgroundColor: theme.backgroundColor,
      tooltip: chartTooltip({ trigger: 'axis' }),
      legend: chartLegend(['上榜股票数', '活跃营业部数', '龙虎榜成交额(亿)', '龙虎榜净买额(亿)']),
      grid: chartGrid({ top: 44, bottom: 38, left: 54, right: 58 }),
      xAxis: chartXAxis({ data: dates }),
      yAxis: [
        chartYAxis({ name: '家数' }),
        chartYAxis({ name: '亿元', position: 'right' }),
      ],
      series: [
        { name: '上榜股票数', type: 'bar', data: trend.map((x) => x.listedStockCount), barMaxWidth: 16 },
        { name: '活跃营业部数', type: 'line', data: trend.map((x) => x.activeYybCount) },
        { name: '龙虎榜成交额(亿)', type: 'line', yAxisIndex: 1, data: trend.map((x) => x.lhbTurnover != null ? Number((x.lhbTurnover / 1e8).toFixed(2)) : null) },
        { name: '龙虎榜净买额(亿)', type: 'bar', yAxisIndex: 1, barMaxWidth: 14, data: trend.map((x) => x.netBuyAmount != null ? Number((x.netBuyAmount / 1e8).toFixed(2)) : null) },
      ],
    }, true)
  }

  // 3. 机构活跃度
  if (instChartRef.value) {
    if (!instChart.value) instChart.value = echarts.init(instChartRef.value)
    const it = overview.value.institutionActivity?.trend || []
    instChart.value.setOption({
      backgroundColor: theme.backgroundColor,
      tooltip: chartTooltip({ trigger: 'axis' }),
      legend: chartLegend(['参与股票数', '机构净买额(亿)']),
      grid: chartGrid({ top: 42, bottom: 36, left: 50, right: 54 }),
      xAxis: chartXAxis({ data: it.map((x) => x.tradeDate) }),
      yAxis: [chartYAxis({ name: '只' }), chartYAxis({ name: '亿元', position: 'right' })],
      series: [
        { name: '参与股票数', type: 'line', data: it.map((x) => x.stockCount) },
        { name: '机构净买额(亿)', type: 'bar', yAxisIndex: 1, barMaxWidth: 18, data: it.map((x) => Number((x.netBuyAmount / 1e8).toFixed(2))) },
      ],
    }, true)
  }

  // 5. 板块活跃度 Top5 归因趋势
  if (sectorChartRef.value) {
    if (!sectorChart.value) sectorChart.value = echarts.init(sectorChartRef.value)
    const sec = overview.value.sectorActivity || {}
    const sSeries = (sec.trendSeries || []).map((item) => ({
      name: item.name,
      type: 'bar',
      stack: 'sector',
      barMaxWidth: 18,
      data: (item.data || []).map((v) => Number((v / 1e8).toFixed(2))),
    }))
    sectorChart.value.setOption({
      backgroundColor: theme.backgroundColor,
      tooltip: chartTooltip({ trigger: 'axis' }),
      legend: chartLegend((sec.trendSeries || []).map((x) => x.name)),
      grid: chartGrid({ top: 42, bottom: 36, left: 52, right: 20 }),
      xAxis: chartXAxis({ data: sec.trendDates || [] }),
      yAxis: chartYAxis({ name: '净买(亿)' }),
      series: sSeries,
    }, true)
  }
}

function handleResize() {
  marketChart.value?.resize()
  instChart.value?.resize()
  sectorChart.value?.resize()
}

async function loadAll(silent = false) {
  const req = reqState.begin({ silent })
  errorMsg.value = ''

  const params = { days: days.value, end_date: endDate.value || undefined }

  // 并发拉取 VIP1 总览 + VIP3 营业部活跃（403 互不阻塞）
  const ovPromise = getLhbAnalyticsOverview(params, req.signal, { silent })
  const yybPromise = getLhbAnalyticsYyb(params, req.signal, { silent: true })
    .then((res) => ({ ok: true, res }))
    .catch((err) => ({ ok: false, err }))

  try {
    const [ovRes, yybWrap] = await Promise.all([ovPromise, yybPromise])
    if (!reqState.isCurrent(req)) return

    if (ovRes?.code === 200 && ovRes.data) {
      overview.value = ovRes.data
      dataStatus.value = ovRes.data.status || 'ready'
      await nextTick()
      renderAllCharts()
    }

    if (yybWrap.ok && yybWrap.res?.success && yybWrap.res?.data) {
      yybRestricted.value = false
      yybItems.value = yybWrap.res.data.items || []
    } else if (!yybWrap.ok && yybWrap.err?.response?.status === 403) {
      yybRestricted.value = true
      yybItems.value = []
    }
  } catch (err) {
    if (isRequestCanceled(err) || !reqState.isCurrent(req)) return
    dataStatus.value = 'error'
    errorMsg.value = '加载活跃分析数据失败，请稍后重试'
  } finally {
    reqState.finish(req)
  }
}

onMounted(() => {
  window.addEventListener('resize', handleResize)
  unsubTheme = onChartThemeChange(() => renderAllCharts())
  loadAll(false)
})

onUnmounted(() => {
  reqState.abort()
  window.removeEventListener('resize', handleResize)
  if (typeof unsubTheme === 'function') unsubTheme()
  marketChart.value?.dispose()
  instChart.value?.dispose()
  sectorChart.value?.dispose()
})

defineExpose({
  refresh: (silent = true) => loadAll(silent),
  resize: handleResize,
})
</script>

<style scoped lang="scss">
.lhb-analytics-tab {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.analytics-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
  padding: 10px 14px;
  border-radius: 8px;
  background: var(--card-bg-color);
  border: 1px solid var(--dash-grid-border);
}

.toolbar-group {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.ctrl-label {
  font-size: 12px;
  color: var(--dash-text-label);
}

.analytics-card {
  border: 1px solid var(--dash-grid-border);
  border-radius: 8px;
  background: var(--card-bg-color);
  padding: 14px 16px;
}

.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 10px;
}

.head-left {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.card-title {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 6px;
}

.card-sub {
  font-size: 12px;
  color: var(--dash-text-sub);
}

.loading-pill {
  font-size: 12px;
  padding: 2px 10px;
  border-radius: 999px;
  background: var(--dash-box-bg);
  color: var(--dash-link);
}

.chart-box {
  width: 100%;
  height: 320px;
}

.chart-box--sm {
  height: 290px;
}

.two-col-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.stock-link {
  color: var(--dash-link);
  text-decoration: none;
  font-weight: 600;
}

.code-muted {
  color: var(--dash-text-sub);
  font-weight: 400;
  font-size: 12px;
}

.vip3-tag {
  font-size: 12px;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(230, 162, 60, 0.2);
  color: #e6a23c;
}

.vip-lock-inner {
  padding: 36px 16px;
  text-align: center;
  color: var(--dash-text-sub);
  font-size: 13px;
}

:deep(.text-rise) { color: var(--el-color-danger, #f56c6c); font-weight: 600; }
:deep(.text-fall) { color: var(--el-color-success, #67c23a); font-weight: 600; }
:deep(.prob-high) { color: #d97777; color: color-mix(in srgb, var(--el-color-danger, #f56c6c) 72%, var(--text-color-primary)); font-weight: 500; }
:deep(.prob-low) { color: #5eab48; color: color-mix(in srgb, var(--el-color-success, #67c23a) 72%, var(--text-color-primary)); font-weight: 500; }

:deep(.el-table) {
  --el-table-bg-color: var(--card-bg-color);
  --el-table-tr-bg-color: var(--card-bg-color);
  --el-table-header-bg-color: var(--dash-box-bg);
  --el-table-row-hover-bg-color: var(--dash-box-hover);
  --el-table-border-color: var(--border-color-lighter);
  --el-table-text-color: var(--text-color-primary);
  --el-table-header-text-color: var(--text-color-primary);
}

@media (max-width: 1100px) {
  .two-col-grid {
    grid-template-columns: 1fr;
  }
}
</style>
