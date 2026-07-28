<template>
  <el-card class="effect-card" shadow="hover" :body-style="{ padding: '20px' }">
    <template #header>
      <div class="card-header-modern">
        <div class="header-left">
          <el-icon color="#3B71FF" :size="18"><HelpFilled /></el-icon>
          <span class="card-title">赚亏钱效应</span>
        </div>
        <div class="header-right-wrapper">
          <div class="tab-switcher">
            <div 
              class="tab-item" 
              :class="{ active: activeTab === 'makeMoney' }" 
              @click="switchTab('makeMoney')"
            >
              赚钱效应
            </div>
            <div 
              class="tab-item" 
              :class="{ active: activeTab === 'loseMoney' }" 
              @click="switchTab('loseMoney')"
            >
              亏钱效应
            </div>
            <div class="tab-slider" :class="'slider-' + activeTab"></div>
          </div>
          <div class="header-right">
            <el-button
              :icon="Refresh"
              circle
              size="small"
              :loading="isRefreshing || loading"
              @click="handleRefresh"
              class="refresh-btn"
            />
          </div>
        </div>
      </div>
    </template>

    <div class="card-inner">
      <!-- 赚钱效应视图 -->
      <div v-if="activeTab === 'makeMoney'" class="card-content make-money-view" key="makeMoney">
        <div class="metrics-row">
          <div class="metric-box">
            <div class="m-val green">{{ effectData.successRate.toFixed(1) }}%</div>
            <div class="m-label">打板成功率</div>
            <div class="m-progress"><div class="m-fill bg-green" :style="{ width: effectData.successRate + '%' }"></div></div>
          </div>
          <div class="metric-box">
            <div class="m-val red">{{ formatPercent(effectData.profitRate) }}</div>
            <div class="m-label">打板盈利率</div>
            <div class="m-progress"><div class="m-fill" :class="effectData.profitRate >= 0 ? 'bg-red' : 'bg-green'" :style="{ width: Math.min(Math.abs(effectData.profitRate) * 10, 100) + '%' }"></div></div>
          </div>
          <div class="metric-box">
            <div class="m-val blue">{{ effectData.comprehensiveScore.toFixed(0) }}分</div>
            <div class="m-label">综合评分</div>
            <div class="m-progress"><div class="m-fill" :class="getScoreProgressClass()" :style="{ width: effectData.comprehensiveScore + '%' }"></div></div>
          </div>
          <div class="metric-box">
            <div class="m-val" style="color: #E6A23C">{{ (sentimentData.bombRate || 0).toFixed(1) }}%</div>
            <div class="m-label">炸板率</div>
            <div class="m-progress"><div class="m-fill bg-orange" :style="{ width: (sentimentData.bombRate || 0) + '%' }"></div></div>
          </div>
        </div>

        <div class="effect-level-row">
          <div class="level-tag" :class="getEffectLevelClass()">{{ getEffectLevel() }} · {{ getRiskLevel() }}风险</div>
          <div class="yizi-text">昨日非一字涨停: {{ effectData.nonYiziCount }}只</div>
        </div>

        <div class="chart-box" v-loading="chartLoading">
          <div class="chart-title">今日开盘涨幅分布</div>
          <div ref="chartRef" class="echart-container"></div>
        </div>

        <div class="ai-analysis-box">
          <el-icon class="ai-icon"><Opportunity /></el-icon>
          <span class="ai-text">{{ aiAnalysisText }}</span>
        </div>
      </div>

      <!-- 亏钱效应视图 (统一简约风格) -->
      <div v-if="activeTab === 'loseMoney'" class="card-content lose-money-view" key="loseMoney">
        <div class="metrics-row">
          <div class="metric-box">
            <div class="m-val green">{{ sentimentData.limitDownCount }}</div>
            <div class="m-label">全市场跌停家数</div>
          </div>
          <div class="metric-box">
            <div class="m-val green">{{ sentimentData.down5Count || 0 }}</div>
            <div class="m-label">大跌家数(>-5%)</div>
          </div>
          <div class="metric-box">
            <div class="m-val blue">{{ (sentimentData.bombRate || 0).toFixed(1) }}%</div>
            <div class="m-label">打板炸板率</div>
          </div>
        </div>

        <div class="chart-box" v-loading="chartLoading">
          <div class="chart-title">今日跌幅分布(0%及以下)</div>
          <div ref="loseChartRef" class="echart-container"></div>
        </div>
        
        <div class="ai-analysis-box">
          <el-icon class="ai-icon"><Opportunity /></el-icon>
          <span class="ai-text">💡 亏钱效应放大时，请注意规避高位连板个股，控制仓位。</span>
        </div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { Promotion, Refresh, Opportunity, HelpFilled } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getChartTheme, getChartFontSize, chartGrid, onChartThemeChange } from '@/utils/chartTheme'
import { getLimitBoardEffectData, getLimitBoardEffectDataFromDB } from '@/api/limitBoard'
import { getSentimentData, getSentimentDataFromDB } from '@/api/sentiment'
import { useDataSource } from '@/components/common/DataSourceMixin.js'

const { loading, fetchWithFallback } = useDataSource()
const isRefreshing = ref(false)
const chartLoading = ref(false)
const activeTab = ref('makeMoney')

// refs
const chartRef = ref(null)
const loseChartRef = ref(null)
let makeChartInstance = null
let loseChartInstance = null

// data
const effectData = ref({
  successRate: 0,
  profitRate: 0,
  comprehensiveScore: 0,
  nonYiziCount: 0,
  distribution: { down10: 0, down8: 0, down6: 0, down4: 0, down2: 0, flat: 0, up2: 0, up4: 0, up6: 0, up8: 0, up10: 0 }
})

const sentimentData = ref({
  limitDownCount: 0,
  bombRate: 0,
  down5Count: 0,
  timeseriesData: []
})

// === Make Money Logic ===
const getEffectLevel = () => {
  const score = effectData.value.comprehensiveScore
  if (score >= 80) return '极强效应'; if (score >= 60) return '强效应';
  if (score >= 40) return '中等效应'; if (score >= 20) return '弱效应'; return '极弱效应'
}
const getRiskLevel = () => {
  const score = effectData.value.comprehensiveScore
  if (score >= 80) return '低'; if (score >= 60) return '较低';
  if (score >= 40) return '中等'; if (score >= 20) return '较高'; return '高'
}
const getEffectLevelClass = () => {
  const score = effectData.value.comprehensiveScore
  if (score >= 60) return 'level-safe'; if (score >= 40) return 'level-warn'; return 'level-danger'
}
const getScoreProgressClass = () => {
  const score = effectData.value.comprehensiveScore
  if (score >= 60) return 'bg-red'; if (score >= 40) return 'bg-orange'; return 'bg-red'
}
const formatPercent = (v) => v > 0 ? `+${v.toFixed(2)}%` : `${v.toFixed(2)}%`

const aiAnalysisText = computed(() => {
  const d = effectData.value
  const p1 = d.comprehensiveScore >= 60 ? '赚钱效应较好' : '赚钱效应较弱'
  const p2 = d.successRate >= 50 ? '打板成功率较高' : '打板成功率偏低'
  const p3 = d.profitRate > 0 ? `平均盈利${d.profitRate.toFixed(2)}%` : `平均亏损${Math.abs(d.profitRate).toFixed(2)}%`
  const p4 = d.comprehensiveScore >= 60 ? '建议积极寻找接力机会。' : '接力风险较高，建议观望或控制仓位。'
  return `💡 市场${p1}，${p2}，打板${p3}，${p4}`
})

// === Charts ===
function initMakeChart() {
  if (!chartRef.value) return
  if (makeChartInstance) { makeChartInstance.dispose(); makeChartInstance = null; }
  makeChartInstance = echarts.init(chartRef.value)
  const t = getChartTheme()
  makeChartInstance.setOption({
    tooltip: { trigger: 'axis', backgroundColor: t.backgroundColor, borderColor: t.axisLineColor, textStyle: { color: t.textColor }, axisPointer: { type: 'shadow' } },
    grid: { ...chartGrid('category'), bottom: '28%' },
    xAxis: { type: 'category', data: ['-10%', '-8%', '-6%', '-4%', '-2%', '0%', '+2%', '+4%', '+6%', '+8%', '+10%'], axisLine: { lineStyle: { color: t.axisLineColor } }, axisTick: { show: false }, axisLabel: { color: t.textColor, interval: 0, rotate: 40 } },
    yAxis: { type: 'value', minInterval: 1, splitNumber: 2, axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: t.textColor }, splitLine: { lineStyle: { color: t.splitLineColor, type: 'dashed' } } },
    series: [{
      type: 'bar', data: [], barWidth: '40%',
      itemStyle: { borderRadius: [2, 2, 0, 0], color: (p) => ['#67C23A', '#85CE61', '#A4DA89', '#C2E7B0', '#DCDFE6', '#909399', '#FBC4C4', '#F56C6C', '#F56C6C', '#E6A23C', '#E11B1B'][p.dataIndex] || '#409eff' },
      label: { show: true, position: 'top', formatter: (p) => p.value > 0 ? p.value : '', color: t.textColor, fontWeight: 'bold' }
    }]
  })
}

function initLoseChart() {
  if (!loseChartRef.value) return
  if (loseChartInstance) { loseChartInstance.dispose(); loseChartInstance = null; }
  loseChartInstance = echarts.init(loseChartRef.value)
  const t = getChartTheme()
  loseChartInstance.setOption({
    tooltip: { trigger: 'axis', backgroundColor: t.backgroundColor, borderColor: t.axisLineColor, textStyle: { color: t.textColor }, axisPointer: { type: 'shadow' } },
    grid: { ...chartGrid('category'), bottom: '28%' },
    xAxis: { type: 'category', data: ['-10%', '-8%', '-6%', '-4%', '-2%', '0%'], axisLine: { lineStyle: { color: t.axisLineColor } }, axisTick: { show: false }, axisLabel: { color: t.textColor, interval: 0 } },
    yAxis: { type: 'value', minInterval: 1, splitNumber: 2, axisLine: { show: false }, axisTick: { show: false }, axisLabel: { color: t.textColor }, splitLine: { lineStyle: { color: t.splitLineColor, type: 'dashed' } } },
    series: [{
      type: 'bar', data: [], barWidth: '40%',
      itemStyle: { borderRadius: [2, 2, 0, 0], color: (p) => ['#67C23A', '#85CE61', '#A4DA89', '#C2E7B0', '#DCDFE6', '#909399'][p.dataIndex] || '#67C23A' },
      label: { show: true, position: 'top', formatter: (p) => p.value > 0 ? p.value : '', color: t.textColor, fontWeight: 'bold' }
    }]
  })
}

function updateCharts() {
  if (activeTab.value === 'makeMoney' && makeChartInstance) {
    const d = effectData.value.distribution
    makeChartInstance.setOption({ series: [{ data: [d.down10, d.down8, d.down6, d.down4, d.down2, d.flat, d.up2, d.up4, d.up6, d.up8, d.up10] }] })
  } else if (activeTab.value === 'loseMoney' && loseChartInstance) {
    const d = effectData.value.distribution
    loseChartInstance.setOption({ series: [{ data: [d.down10, d.down8, d.down6, d.down4, d.down2, d.flat] }] })
  }
}

async function fetchData() {
  chartLoading.value = true
  try {
    const p1 = fetchWithFallback(() => getLimitBoardEffectData({ t: Date.now() }), () => getLimitBoardEffectDataFromDB({ t: Date.now() }), (data) => {
      effectData.value = {
        successRate: data.successRate || 0, profitRate: data.profitRate || 0, comprehensiveScore: data.comprehensiveScore || 0, nonYiziCount: data.nonYiziCount || 0,
        distribution: {
          down10: data.distDown10||0, down8: data.distDown8||0, down6: data.distDown6||0, down4: data.distDown4||0, down2: data.distDown2||0,
          flat: data.distFlat||0, up2: data.distUp2||0, up4: data.distUp4||0, up6: data.distUp6||0, up8: data.distUp8||0, up10: data.distUp10||0
        }
      }
    })
    
    const p2 = fetchWithFallback(() => getSentimentData({ t: Date.now() }), () => getSentimentDataFromDB({ t: Date.now() }), (data) => {
      sentimentData.value = {
        limitDownCount: data.limitDownCount || 0,
        bombRate: data.bombRate || 0,
        down5Count: data.down5Count || 0,
        timeseriesData: data.timeseriesData || []
      }
    })

    await Promise.all([p1, p2])
    updateCharts()
  } finally {
    chartLoading.value = false
  }
}

async function handleRefresh() {
  if (isRefreshing.value || loading.value) return
  isRefreshing.value = true
  const st = Date.now()
  try { await fetchData() } finally {
    const el = Date.now() - st
    if (el < 500) setTimeout(() => { isRefreshing.value = false }, 500 - el)
    else isRefreshing.value = false
  }
}

function switchTab(tab) {
  if (activeTab.value === tab) return
  activeTab.value = tab
  // 移除 transition 后，DOM 切换会立即完成，因此 nextTick 即可拿到最新的 ref
  nextTick(() => {
    if (tab === 'makeMoney') {
      initMakeChart()
    } else {
      initLoseChart()
    }
    updateCharts()
  })
}

function handleResize() {
  makeChartInstance?.resize()
  loseChartInstance?.resize()
}

let removeThemeListener = null
onMounted(async () => {
  await nextTick()
  initMakeChart()
  removeThemeListener = onChartThemeChange(() => {
    if (activeTab.value === 'makeMoney') {
      if (makeChartInstance) { makeChartInstance.dispose(); makeChartInstance = null; initMakeChart() }
    } else {
      if (loseChartInstance) { loseChartInstance.dispose(); loseChartInstance = null; initLoseChart() }
    }
    updateCharts()
  })
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  removeThemeListener?.()
  makeChartInstance?.dispose()
  loseChartInstance?.dispose()
  window.removeEventListener('resize', handleResize)
})

defineExpose({ refreshData: fetchData })
</script>

<style scoped>
.effect-card { height: 100%; min-height: 0; border-radius: 8px; border: none; transition: all 0.3s ease; overflow: hidden; background: var(--dash-card-bg); }
.card-inner { display: flex; flex-direction: column; position: relative; }

/* Header & Tabs */
.card-header-modern { display: flex; justify-content: space-between; align-items: center; z-index: 10; position: relative; }
.header-left { display: flex; align-items: center; gap: 8px; }
.card-title { font-size: 16px; font-weight: bold; color: var(--text-color-primary); }

.header-right-wrapper { display: flex; align-items: center; gap: 16px; }
.tab-switcher { position: relative; display: flex; background: var(--dash-box-bg); border-radius: 20px; padding: 4px; gap: 8px; }
.tab-item { padding: 4px 16px; font-size: 14px; font-weight: 600; cursor: pointer; border-radius: 16px; transition: color 0.3s; z-index: 2; color: var(--dash-text-sub); }
.tab-item.active { color: var(--text-color-primary); }

.tab-slider { position: absolute; top: 4px; bottom: 4px; width: calc(50% - 8px); background: var(--dash-card-bg); border-radius: 16px; box-shadow: 0 2px 8px rgba(0,0,0,0.1); transition: transform 0.4s cubic-bezier(0.4, 0, 0.2, 1); z-index: 1; }
.slider-makeMoney { transform: translateX(0); }
.slider-loseMoney { transform: translateX(calc(100% + 8px)); }

.header-right { display: flex; align-items: center; }
.refresh-btn { border: none; background: transparent; color: var(--dash-text-sub); }

.card-content { flex: 1; display: flex; flex-direction: column; margin-top: 16px; position: relative; z-index: 2; }

/* Common Metrics Row */
.metrics-row { display: flex; gap: 16px; margin-bottom: 16px; }
.metric-box { flex: 1; background-color: var(--dash-box-bg); border-radius: 8px; padding: 24px 0 20px; display: flex; flex-direction: column; align-items: center; }
.m-val { font-size: var(--dash-number-metric); font-weight: bold; font-family: 'DIN', sans-serif; margin-bottom: 10px; }
.m-val.green { color: #67C23A; } .m-val.red { color: #F56C6C; } .m-val.blue { color: #3B71FF; }
.m-label { font-size: var(--dash-label); color: var(--dash-text-label); margin-bottom: 16px; }
.m-progress { width: 70%; height: 4px; background-color: var(--border-color-lighter); border-radius: 2px; overflow: hidden; }
.m-fill { height: 100%; border-radius: 2px; transition: width 0.8s; }
.bg-green { background-color: #67C23A; } .bg-red { background-color: #F56C6C; } .bg-orange { background-color: #E6A23C; }

/* Specific Rows */
.effect-level-row { background-color: var(--dash-box-bg); border-radius: 8px; padding: 16px 20px; display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px; }
.level-tag { font-size: var(--dash-content); padding: 6px 14px; border-radius: 4px; font-weight: 500; }
.level-danger { background-color: #FEF0F0; color: #F56C6C; border: 1px solid #FBC4C4; }
.level-warn { background-color: #FDF6EC; color: #E6A23C; border: 1px solid #F5DAB1; }
.level-safe { background-color: #F0F9EB; color: #67C23A; border: 1px solid #C2E7B0; }
.yizi-text { font-size: var(--dash-content); color: var(--dash-text-sub); }

/* Charts */
.chart-box { flex: 1; min-height: 200px; display: flex; flex-direction: column; }
.chart-title { font-size: var(--dash-label); color: var(--dash-text-label); font-weight: 600; text-align: center; margin-bottom: 8px; }
.echart-container { flex: 1; width: 100%; min-height: 180px; }

/* AI Analysis */
.ai-analysis-box { background-color: var(--dash-box-bg); border-radius: 8px; padding: 12px 16px; display: flex; align-items: flex-start; gap: 8px; margin-top: auto; border-top: 3px solid var(--dash-grid-divider); }
.ai-icon { margin-top: 2px; color: var(--text-color-primary); }
.ai-text { font-size: var(--dash-content); color: var(--dash-text-sub); line-height: 1.5; }
</style>
