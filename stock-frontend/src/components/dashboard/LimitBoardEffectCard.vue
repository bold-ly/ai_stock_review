<template>
  <el-card class="effect-card" shadow="hover" :body-style="{ padding: '20px' }">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon color="#3B71FF" :size="18"><Promotion /></el-icon>
          <span class="card-title">赚钱效应</span>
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
          <el-button type="primary" link size="small" @click="viewDetails" class="detail-link">
            效应分析
          </el-button>
        </div>
      </div>
    </template>

    <div v-loading="loading" class="card-content">
      <!-- 核心指标 -->
      <div class="metrics-row">
        <!-- 成功率 -->
        <div class="metric-box">
          <div class="m-val green">{{ effectData.successRate.toFixed(1) }}%</div>
          <div class="m-label">打板成功率</div>
          <div class="m-progress">
            <div class="m-fill bg-green" :style="{ width: effectData.successRate + '%' }"></div>
          </div>
        </div>
        <!-- 盈利率 -->
        <div class="metric-box">
          <div class="m-val red">{{ formatPercent(effectData.profitRate) }}</div>
          <div class="m-label">打板盈利率</div>
          <div class="m-progress">
            <div class="m-fill" :class="effectData.profitRate >= 0 ? 'bg-red' : 'bg-green'" :style="{ width: Math.min(Math.abs(effectData.profitRate) * 10, 100) + '%' }"></div>
          </div>
        </div>
        <!-- 综合评分 -->
        <div class="metric-box">
          <div class="m-val blue">{{ effectData.comprehensiveScore.toFixed(0) }}分</div>
          <div class="m-label">综合评分</div>
          <div class="m-progress">
            <div class="m-fill" :class="getScoreProgressClass()" :style="{ width: effectData.comprehensiveScore + '%' }"></div>
          </div>
        </div>
      </div>

      <!-- 效应评级与昨日数据 -->
      <div class="effect-level-row">
        <div class="level-tag" :class="getEffectLevelClass()">
          {{ getEffectLevel() }} · {{ getRiskLevel() }}风险
        </div>
        <div class="yizi-text">
          昨日非一字涨停: {{ effectData.nonYiziCount }}只
        </div>
      </div>

      <!-- 收益分布图 -->
      <div class="chart-box">
        <div class="chart-title">今日开盘涨幅分布</div>
        <div ref="chartRef" class="echart-container"></div>
      </div>

      <!-- AI 分析 -->
      <div class="ai-analysis-box">
        <el-icon class="ai-icon"><Opportunity /></el-icon>
        <span class="ai-text">{{ aiAnalysisText }}</span>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { Promotion, Refresh, Opportunity } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getChartTheme, getChartFontSize, chartGrid } from '@/utils/chartTheme'
import { getLimitBoardEffectData, getLimitBoardEffectDataFromDB } from '@/api/limitBoard'
import { useDataSource } from '@/components/common/DataSourceMixin.js'

const { dataSourceInfo, loading, getDataSourceType, fetchWithFallback } = useDataSource()
const isRefreshing = ref(false)

const chartRef = ref(null)
let chartInstance = null

const effectData = ref({
  successRate: 0,
  profitRate: 0,
  comprehensiveScore: 0,
  nonYiziCount: 0,
  distribution: {
    down10: 0, down8: 0, down6: 0, down4: 0, down2: 0,
    flat: 0,
    up2: 0, up4: 0, up6: 0, up8: 0, up10: 0
  }
})

// 计算属性
const getEffectLevel = () => {
  const score = effectData.value.comprehensiveScore
  if (score >= 80) return '极强效应'
  if (score >= 60) return '强效应'
  if (score >= 40) return '中等效应'
  if (score >= 20) return '弱效应'
  return '极弱效应'
}

const getRiskLevel = () => {
  const score = effectData.value.comprehensiveScore
  if (score >= 80) return '低'
  if (score >= 60) return '较低'
  if (score >= 40) return '中等'
  if (score >= 20) return '较高'
  return '高'
}

const getEffectLevelClass = () => {
  const score = effectData.value.comprehensiveScore
  if (score >= 60) return 'level-safe'
  if (score >= 40) return 'level-warn'
  return 'level-danger'
}

const getScoreProgressClass = () => {
  const score = effectData.value.comprehensiveScore
  if (score >= 60) return 'bg-red'
  if (score >= 40) return 'bg-orange'
  return 'bg-red' // 参考原型图，较差分数也用红色进度条标示警告
}

const formatPercent = (value) => {
  if (value > 0) return `+${value.toFixed(2)}%`
  return `${value.toFixed(2)}%`
}

const aiAnalysisText = computed(() => {
  const data = effectData.value
  const score = data.comprehensiveScore
  const success = data.successRate
  const profit = data.profitRate
  
  let part1 = score >= 60 ? '赚钱效应较好' : '赚钱效应较弱'
  let part2 = success >= 50 ? '打板成功率较高' : '打板成功率偏低'
  let part3 = profit > 0 ? `平均盈利${profit.toFixed(2)}%` : `平均亏损${Math.abs(profit).toFixed(2)}%`
  let part4 = score >= 60 ? '建议积极寻找接力机会。' : '接力风险较高，建议观望或控制仓位。'
  
  return `💡 市场${part1}，${part2}，打板${part3}，${part4}`
})

// 图表
function initChart() {
  if (!chartRef.value) return
  chartInstance = echarts.init(chartRef.value)

  const t = getChartTheme()
  const option = {
    tooltip: {
      trigger: 'axis',
      backgroundColor: t.backgroundColor,
      borderColor: t.axisLineColor,
      textStyle: { color: t.textColor, fontSize: getChartFontSize('tooltip') },
      axisPointer: { type: 'shadow' },
      formatter: (params) => {
        if (!params || !params.length) return ''
        return `${params[0].axisValue}: <span style="font-weight:bold;color:#E11B1B">${params[0].value}</span> 只`
      }
    },
    grid: { ...chartGrid('category'), bottom: '28%' },
    xAxis: {
      type: 'category',
      data: ['-10%', '-8%', '-6%', '-4%', '-2%', '0%', '+2%', '+4%', '+6%', '+8%', '+10%'],
      axisLine: { lineStyle: { color: t.axisLineColor } },
      axisTick: { show: false },
      axisLabel: { color: t.textColor, fontSize: getChartFontSize('axis'), interval: 0, rotate: 40 }
    },
    yAxis: {
      type: 'value',
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: t.textColor, fontSize: getChartFontSize('axis') },
      splitLine: { lineStyle: { color: t.splitLineColor, type: 'dashed' } }
    },
    series: [{
      type: 'bar',
      data: [],
      barWidth: '40%',
      itemStyle: {
        borderRadius: [2, 2, 0, 0],
        color: (params) => {
          const colors = [
            '#67C23A', '#85CE61', '#A4DA89', '#C2E7B0', '#DCDFE6',
            '#909399',
            '#FBC4C4', '#F56C6C', '#F56C6C', '#E6A23C', '#E11B1B'
          ]
          return colors[params.dataIndex] || '#409eff'
        }
      },
      label: {
        show: true,
        position: 'top',
        formatter: (params) => params.value > 0 ? params.value : '',
        fontSize: getChartFontSize('label'),
        color: t.textColor,
        fontWeight: 'bold',
        distance: 5
      }
    }]
  }

  chartInstance.setOption(option)
}

function updateChart(distribution) {
  if (!chartInstance) return
  const chartData = [
    distribution.down10 || 0, distribution.down8 || 0, distribution.down6 || 0, distribution.down4 || 0, distribution.down2 || 0,
    distribution.flat || 0,
    distribution.up2 || 0, distribution.up4 || 0, distribution.up6 || 0, distribution.up8 || 0, distribution.up10 || 0
  ]
  chartInstance.setOption({ series: [{ data: chartData }] })
  requestAnimationFrame(() => chartInstance?.resize())
}

async function fetchData() {
  const processEffectData = (data) => {
    effectData.value = {
      successRate: data.successRate || data.success_rate || 0,
      profitRate: data.profitRate || data.profit_rate || 0,
      comprehensiveScore: data.comprehensiveScore || data.comprehensive_score || 0,
      nonYiziCount: data.nonYiziCount || data.non_yizi_count || 0,
      distribution: {
        down10: data.distDown10 || data.dist_down_10 || 0,
        down8: data.distDown8 || data.dist_down_8 || 0,
        down6: data.distDown6 || data.dist_down_6 || 0,
        down4: data.distDown4 || data.dist_down_4 || 0,
        down2: data.distDown2 || data.dist_down_2 || 0,
        flat: data.distFlat || data.dist_flat || 0,
        up2: data.distUp2 || data.dist_up_2 || 0,
        up4: data.distUp4 || data.dist_up_4 || 0,
        up6: data.distUp6 || data.dist_up_6 || 0,
        up8: data.distUp8 || data.dist_up_8 || 0,
        up10: data.distUp10 || data.dist_up_10 || 0
      }
    }
    updateChart(effectData.value.distribution)
    return effectData.value
  }
  
  return await fetchWithFallback(
    () => getLimitBoardEffectData({ t: Date.now() }),
    () => getLimitBoardEffectDataFromDB({ t: Date.now() }),
    processEffectData
  )
}

async function handleRefresh() {
  if (isRefreshing.value || loading.value) return
  isRefreshing.value = true
  const startTime = Date.now()
  try {
    await fetchData()
  } finally {
    const elapsed = Date.now() - startTime
    if (elapsed < 500) {
      setTimeout(() => { isRefreshing.value = false }, 500 - elapsed)
    } else {
      isRefreshing.value = false
    }
  }
}

function viewDetails() {
  window.open('https://data.eastmoney.com/zdt/', '_blank')
}

function handleResize() {
  chartInstance?.resize()
}

onMounted(async () => {
  await nextTick()
  initChart()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  chartInstance?.dispose()
  window.removeEventListener('resize', handleResize)
})

defineExpose({ refreshData: fetchData })
</script>

<style scoped>
.effect-card {
  height: 100%;
  min-height: 0;
  border-radius: 8px;
  border: none;
  box-shadow: none;
  transition: none;
}

.effect-card:hover {
  transform: none;
  box-shadow: none;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.card-title {
  font-size: var(--dash-card-title);
  font-weight: 600;
  color: var(--text-color-primary);
}

.data-source-tag {
  background-color: #FFF2E8;
  color: #FA8C16;
  border-color: #FFD591;
  border-radius: 4px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.refresh-btn {
  border: none;
  color: #909399;
}
.refresh-btn:hover {
  background-color: transparent;
  color: #3B71FF;
}

.detail-link {
  font-size: var(--dash-content);
  color: #3B71FF;
}

.card-content {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

/* ============ 顶部：三大指标卡片 ============ */
.metrics-row {
  display: flex;
  gap: 16px;
  margin-bottom: 16px;
}

.metric-box {
  flex: 1;
  background-color: var(--dash-box-bg);
  border-radius: 8px;
  padding: 24px 0 20px;
  display: flex;
  flex-direction: column;
  align-items: center;
  transition: all 0.25s ease;
}
.metric-box:hover {
  background-color: var(--dash-box-hover);
}

.m-val {
  font-size: var(--dash-number-metric);
  font-weight: bold;
  font-family: 'DIN', sans-serif;
  margin-bottom: 10px;
}
.m-val.green { color: #67C23A; }
.m-val.red { color: #F56C6C; }
.m-val.blue { color: #3B71FF; }

.m-label {
  font-size: var(--dash-label);
  color: var(--dash-text-label);
  margin-bottom: 16px;
}

.m-progress {
  width: 70%;
  height: 4px;
  background-color: var(--border-color-lighter);
  border-radius: 2px;
  overflow: hidden;
}

.m-fill {
  height: 100%;
  border-radius: 2px;
  transition: width 0.8s cubic-bezier(0.4, 0, 0.2, 1);
}
.bg-green { background-color: #67C23A; }
.bg-red { background-color: #F56C6C; }
.bg-orange { background-color: #E6A23C; }

/* ============ 中部：效应评级与昨日数据 ============ */
.effect-level-row {
  background-color: var(--dash-box-bg);
  border-radius: 8px;
  padding: 16px 20px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.level-tag {
  font-size: var(--dash-content);
  padding: 6px 14px;
  border-radius: 4px;
  font-weight: 500;
}

.level-danger {
  background-color: #FEF0F0;
  color: #F56C6C;
  border: 1px solid #FBC4C4;
}
.level-warn {
  background-color: #FDF6EC;
  color: #E6A23C;
  border: 1px solid #F5DAB1;
}
.level-safe {
  background-color: #F0F9EB;
  color: #67C23A;
  border: 1px solid #C2E7B0;
}

.yizi-text {
  font-size: var(--dash-content);
  color: var(--dash-text-sub);
}

/* ============ 下部：柱状图 ============ */
.chart-box {
  flex: 1;
  min-height: 200px;
  width: 100%;
  margin-bottom: 12px;
  overflow: visible;
  display: flex;
  flex-direction: column;
}

.chart-title {
  font-size: var(--dash-label);
  color: var(--dash-text-label);
  font-weight: 600;
  text-align: center;
  margin-bottom: 8px;
}

.echart-container {
  flex: 1;
  width: 100%;
  min-height: 180px;
}

/* ============ 底部：AI 分析 ============ */
.ai-analysis-box {
  background-color: var(--dash-box-bg);
  border-radius: 8px;
  padding: 12px 16px;
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-top: auto;
  flex-shrink: 0;
  border-top: 3px solid var(--dash-grid-divider);
}

.ai-icon {
  margin-top: 2px;
  font-size: var(--dash-number-unit);
  color: var(--text-color-primary);
}

.ai-text {
  font-size: var(--dash-content);
  color: var(--dash-text-sub);
  line-height: 1.5;
}

/* 响应式适配 */
@media (max-width: 768px) {
  .metrics-row {
    flex-wrap: wrap;
  }
  .metric-box {
    flex: 100%;
  }
  .effect-level-row {
    flex-direction: column;
    gap: 12px;
  }
}
</style>
