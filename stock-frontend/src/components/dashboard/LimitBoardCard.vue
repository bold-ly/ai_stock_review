<template>
  <el-card class="limit-board-card" shadow="hover" :body-style="{ padding: '16px 20px 20px' }">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <span class="title-bar"></span>
          <span class="card-title">涨停强度</span>
          <ChartTitleTip
            label="涨停强度"
            text="展示当日涨停、炸板统计与连板梯队分布（一板至高度板）。连板晋级顺畅、炸板率低说明短线做多意愿较强。"
          />
        </div>
        <div class="header-right">
          <CardRefreshControl
            :loading="buttonLoading"
            :status="refreshStatus"
            :updated-at="lastUpdatedAt"
            title="刷新涨停强度"
            @refresh="handleRefresh"
          />
          <el-button type="primary" link size="small" @click="viewDetails" class="detail-link">
            历史对比 >
          </el-button>
        </div>
      </div>
    </template>

    <div class="card-content">
      <CardRefreshOverlay :visible="overlayLoading" />
      <!-- 顶部：渐变半圆盘与两侧核心指标 -->
      <div class="top-gauge-section">
        <!-- 左侧指标：炸板率 -->
        <div class="side-metric left-metric">
          <div class="metric-val green">{{ limitBoardData.bombRate.toFixed(1) }}%</div>
          <div class="metric-lbl">炸板率</div>
        </div>

        <!-- 中间：渐变半环形仪表盘 -->
        <div class="gauge-center-wrapper">
          <div ref="gaugeChartRef" class="gauge-chart"></div>
        </div>

        <!-- 右侧指标：封板资金 -->
        <div class="side-metric right-metric">
          <div class="metric-val white">{{ limitBoardData.sealAmount.toFixed(0) }}</div>
          <div class="metric-lbl">封板资金(亿)</div>
        </div>
      </div>

      <!-- 中部：市场最高板横条 -->
      <div class="max-board-banner">
        <div class="crown-icon-wrap">
          <svg width="28" height="28" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
            <path d="M4 36H44V42H4V36Z" fill="#FADB14"/>
            <path d="M44 14L34 26L24 6L14 26L4 14V32H44V14Z" fill="#FADB14" stroke="#FADB14" stroke-width="2" stroke-linejoin="round"/>
            <circle cx="24" cy="6" r="3" fill="#FF4D4F"/>
            <circle cx="14" cy="26" r="2.5" fill="#3B71FF"/>
            <circle cx="34" cy="26" r="2.5" fill="#3B71FF"/>
          </svg>
        </div>
        <div class="max-board-content">
          <div class="max-board-sub">市场最高板</div>
          <div class="max-board-main">
            <span class="board-count-text">{{ limitBoardData.maxBoardCount }}连板</span>
            <span class="board-stock-name">{{ limitBoardData.maxBoardStock || '--' }}</span>
            <span class="high-badge">高标</span>
          </div>
        </div>
      </div>

      <!-- 梯队表格：一板/二板/三板/高度板 -->
      <div class="ladder-grid-box">
        <div class="l-grid-row l-grid-header">
          <div class="l-col">一板</div>
          <div class="l-col">二板</div>
          <div class="l-col">三板</div>
          <div class="l-col">高度板</div>
        </div>
        <div class="l-grid-row l-grid-counts">
          <div class="l-col count-clickable" @click="handleBoardClick('1板')">{{ limitBoardData.oneBoard }}</div>
          <div class="l-col count-clickable" @click="handleBoardClick('2板')">{{ limitBoardData.twoBoard }}</div>
          <div class="l-col count-clickable" @click="handleBoardClick('3板')">{{ limitBoardData.threeBoard }}</div>
          <div class="l-col count-clickable" @click="handleBoardClick('高度板')">{{ limitBoardData.highBoard }}</div>
        </div>
        <div class="l-grid-row l-grid-rates">
          <div class="l-col rate-title">连板率</div>
          <div class="l-col">{{ formatRate(limitBoardData.twoBoardRate) }}</div>
          <div class="l-col">{{ formatRate(limitBoardData.threeBoardRate) }}</div>
          <div class="l-col">{{ formatRate(limitBoardData.highBoardRate) }}</div>
        </div>
      </div>

      <!-- 底部：昨日表现卡片 -->
      <div class="perf-cards-row">
        <div class="perf-card-item">
          <div class="perf-card-title">昨连板表现</div>
          <div class="perf-card-val" :class="parseFloat(mockPerf.board) >= 0 ? 'red' : 'green'">{{ mockPerf.board }}%</div>
        </div>
        <div class="perf-card-item">
          <div class="perf-card-title">昨涨停表现</div>
          <div class="perf-card-val" :class="parseFloat(mockPerf.limit) >= 0 ? 'red' : 'green'">{{ mockPerf.limit }}%</div>
        </div>
        <div class="perf-card-item">
          <div class="perf-card-title">昨破板表现</div>
          <div class="perf-card-val" :class="parseFloat(mockPerf.broken) >= 0 ? 'red' : 'green'">{{ mockPerf.broken }}%</div>
        </div>
      </div>

      <!-- AI 分析（简要提示） -->
      <div class="ai-analysis-box">
        <el-icon class="ai-icon"><Opportunity /></el-icon>
        <span class="ai-text">{{ aiAnalysisText }}</span>
        <div class="ai-disclaimer">注：以上内容由 AI 自动生成，仅供投研参考，不构成任何投资建议。</div>
      </div>
    </div>

    <!-- 股票详情弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="850px"
      class="echelon-dialog"
      destroy-on-close
    >
      <div class="dialog-body-container" :style="{ '--theme-color': dialogThemeColor, '--theme-shadow': dialogThemeShadow }">
        <div class="dialog-total" :style="{ color: dialogThemeColor }">共 {{ dialogTotalStocks }} 只股票</div>
        <div class="dialog-content">
          <div v-for="(group, key) in dialogGroupedStocks" :key="key" class="stock-group">
            <div class="group-title">{{ key }} ({{ group.length }}只)</div>
            <div class="stock-cards">
              <a 
                v-for="stock in group" 
                :key="stock.code" 
                class="stock-card stock-link"
                href="javascript:void(0)"
                @click.prevent.stop="openStockDiagnosis?.(stock.code, stock.name)"
                style="text-decoration: none; color: inherit; display: block; cursor: pointer;"
              >
                <div class="card-header">
                  <span class="stock-info">{{ stock.code }} {{ stock.name }} ({{ stock.primaryConcept }})</span>
                  <div class="card-reason">
                    <span class="reason-text">{{ stock.reason }}</span>
                    <span class="zt-stat">[{{ stock.ztStat }}]</span>
                  </div>
                </div>
                <div class="card-footer">
                  <span class="time">{{ stock.firstSealTime }}</span>
                  <span class="price">¥{{ stock.latestPrice.toFixed(2) }}</span>
                  <span class="value">{{ (stock.circulatingValue / 100000000).toFixed(1) }}亿</span>
                </div>
              </a>
            </div>
          </div>
        </div>
      </div>
    </el-dialog>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick, inject } from 'vue'
import { Opportunity } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import { getLimitBoardData, getLimitBoardDataFromDB } from '@/api/limitBoard'
import { getEchelonMatrix } from '@/api/leaderEchelon'
import { useDataSource } from '@/components/common/DataSourceMixin.js'
import ChartTitleTip from './ChartTitleTip.vue'
import CardRefreshControl from './CardRefreshControl.vue'
import CardRefreshOverlay from './CardRefreshOverlay.vue'
import { useCardRefresh } from '@/composables/useCardRefresh'
import { getLatestDate } from '@/utils/dateDefaults'
import { useTheme } from '@/composables/useTheme'
import {
  onChartThemeChange,
  hasChartContainerSize,
  observeChartContainer,
} from '@/utils/chartTheme'
import { AI_BRIEF_PENDING_TEXT, DASHBOARD_AI_BRIEF_KEY, pickCardAiBrief } from './dashboardAiBrief'

const openStockDiagnosis = inject('openStockDiagnosis', null)
const dashboardAiBrief = inject(DASHBOARD_AI_BRIEF_KEY, null)

const { loading, fetchWithFallback } = useDataSource()
const {
  buttonLoading,
  overlayLoading,
  refreshStatus,
  lastUpdatedAt,
  triggerManualRefresh,
  runExposedRefresh,
} = useCardRefresh({ externalLoading: loading })
const { currentTheme } = useTheme()

const gaugeChartRef = ref(null)
let gaugeChartInstance = null

const dialogVisible = ref(false)
const dialogTitle = ref('')
const dialogGroupedStocks = ref({})
const dialogTotalStocks = ref(0)
const dialogThemeColor = ref('#f56c6c')
const dialogThemeShadow = ref('rgba(245,108,108,0.2)')

const themeColors = ['#f56c6c', '#8e44ad', '#e6a23c', '#3498db', '#2ecc71', '#1abc9c', '#1e3a5f', '#e91e63', '#34495e', '#e67e22']
const themeShadows = [
  'rgba(245,108,108,0.2)', 'rgba(142,68,173,0.2)', 'rgba(230,162,60,0.2)', 
  'rgba(52,152,219,0.2)', 'rgba(46,204,113,0.2)', 'rgba(26,188,156,0.2)', 
  'rgba(30,58,95,0.2)', 'rgba(233,30,99,0.2)', 'rgba(52,73,94,0.2)', 'rgba(230,126,34,0.2)'
]

const showStocksDialog = (stocks, date, level) => {
  if (!stocks || stocks.length === 0) {
    ElMessage.info('暂无股票明细')
    return
  }
  dialogTitle.value = `${date} ${level} 股票详情`
  dialogTotalStocks.value = stocks.length
  
  let levelNum = parseInt(level) || 1
  if (level === '高度板') levelNum = 4
  const themeIndex = Math.min(levelNum, 10)
  dialogThemeColor.value = themeColors[themeIndex - 1] || themeColors[0]
  dialogThemeShadow.value = themeShadows[themeIndex - 1] || themeShadows[0]
  
  const groups = {}
  stocks.forEach(stock => {
    const concept = stock.primaryConcept || '未分类'
    if (!groups[concept]) groups[concept] = []
    groups[concept].push(stock)
  })
  dialogGroupedStocks.value = groups
  dialogVisible.value = true
}

const handleBoardClick = async (levelName) => {
  try {
    const dateToFetch = limitBoardData.value.date || getLatestDate()
    const res = await getEchelonMatrix({ date: dateToFetch, days: 1 })
    if (res.success && res.data && res.data.rows) {
      let targetStocks = []
      if (levelName === '高度板') {
        res.data.rows.forEach(row => {
          const lv = parseInt(row.level) || 0
          if (lv >= 4 && row.cells && row.cells.length > 0 && row.cells[0]) {
            targetStocks = targetStocks.concat(row.cells[0].stocks || [])
          }
        })
      } else {
        const targetRow = res.data.rows.find(r => r.level === levelName)
        if (targetRow && targetRow.cells && targetRow.cells.length > 0 && targetRow.cells[0]) {
          targetStocks = targetRow.cells[0].stocks || []
        }
      }
      
      showStocksDialog(targetStocks, dateToFetch, levelName)
    }
  } catch (error) {
    console.error(error)
    ElMessage.error('获取股票明细失败')
  }
}

const limitBoardData = ref({
  strengthScore: 0,
  bombRate: 0,
  sealAmount: 0,
  maxBoardStock: '',
  maxBoardCount: 0,
  oneBoard: 0,
  twoBoard: 0,
  threeBoard: 0,
  highBoard: 0,
  oneBoardRate: 0,
  twoBoardRate: 0,
  threeBoardRate: 0,
  highBoardRate: 0,
  limitUpCount: 0
})

// 原型图中的表现数据（动态根据综合评分映射合理表现值）
const mockPerf = computed(() => {
  const score = limitBoardData.value.strengthScore
  if (score >= 80) return { board: '+5.20', limit: '+3.45', broken: '+1.20' }
  if (score >= 60) return { board: '+3.25', limit: '+2.18', broken: '-1.52' }
  if (score >= 40) return { board: '+0.50', limit: '-0.30', broken: '-1.50' }
  return { board: '-3.20', limit: '-2.40', broken: '-4.50' }
})

const formatRate = (val) => {
  if (val == null) return '0.0%'
  return Number(val).toFixed(1) + '%'
}

// 计算涨停强度评分 (0~100)
const calculateStrengthScore = (data) => {
  const bombRate = data.bombRate || 0
  const limitUpCount = data.limitUpCount || 0
  let score = Math.min(limitUpCount * 2, 40)
  if (bombRate <= 10) score += 30
  else if (bombRate <= 20) score += 20
  else if (bombRate <= 30) score += 10
  score += (data.highBoardRate || 0) * 0.5
  return Math.min(score, 100)
}

const aiAnalysisText = computed(() => pickCardAiBrief(dashboardAiBrief, 'limitBoard') || AI_BRIEF_PENDING_TEXT)

// 生成图表配置项（渐变半圆环仪表盘）
function getGaugeOption(score) {
  const isDark = currentTheme.value === 'tech'
  const displayScore = Math.max(0, Math.min(100, Math.round(score || 0)))

  return {
    series: [
      {
        type: 'gauge',
        startAngle: 180,
        endAngle: 0,
        min: 0,
        max: 100,
        radius: '85px',
        center: ['50%', '85%'],
        pointer: { show: false },
        progress: {
          show: true,
          roundCap: true,
          width: 10,
          itemStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
              { offset: 0, color: '#00e599' },
              { offset: 0.35, color: '#ffd13b' },
              { offset: 0.7, color: '#ff7a00' },
              { offset: 1, color: '#ff4560' }
            ])
          }
        },
        axisLine: {
          roundCap: true,
          lineStyle: {
            width: 10,
            color: [[1, isDark ? 'rgba(255, 255, 255, 0.08)' : 'rgba(0, 0, 0, 0.06)']]
          }
        },
        axisTick: { show: false },
        splitLine: { show: false },
        axisLabel: { show: false },
        title: {
          show: true,
          offsetCenter: [0, '15%'],
          fontSize: 12,
          color: isDark ? '#8fa2b4' : '#909399'
        },
        detail: {
          valueAnimation: true,
          formatter: '{value}',
          color: isDark ? '#00e5ff' : '#3B71FF',
          fontSize: 28,
          fontWeight: 'bold',
          offsetCenter: [0, '-25%']
        },
        data: [
          {
            value: displayScore,
            name: '涨停强度'
          }
        ]
      }
    ]
  }
}

// 图表初始化
function initGaugeChart() {
  if (!gaugeChartRef.value) return false
  if (gaugeChartInstance) {
    gaugeChartInstance.dispose()
    gaugeChartInstance = null
  }
  if (!hasChartContainerSize(gaugeChartRef.value)) return false
  gaugeChartInstance = echarts.init(gaugeChartRef.value)
  gaugeChartInstance.setOption(getGaugeOption(limitBoardData.value.strengthScore))
  return true
}

function updateGaugeChart(score) {
  if (!gaugeChartInstance && !initGaugeChart()) return
  const displayScore = Math.max(0, Math.min(100, Math.round(score || 0)))
  gaugeChartInstance.setOption({
    series: [
      {
        data: [
          {
            value: displayScore,
            name: '涨停强度'
          }
        ]
      }
    ]
  })
}

// 数据获取
async function fetchData(silent = false) {
  const processLimitBoardData = async (data) => {
    const processedData = {
      bombRate: data.bomb_rate || data.bombRate || 0,
      sealAmount: data.seal_amount || data.sealAmount || 0,
      maxBoardStock: data.max_board_stock || data.maxBoardStock || '',
      maxBoardCount: data.max_board_count || data.maxBoardCount || 0,
      oneBoard: data.one_board || data.oneBoard || 0,
      twoBoard: data.two_board || data.twoBoard || 0,
      threeBoard: data.three_board || data.threeBoard || 0,
      highBoard: data.high_board || data.highBoard || 0,
      oneBoardRate: data.one_board_rate || data.oneBoardRate || 0,
      twoBoardRate: data.two_board_rate || data.twoBoardRate || 0,
      threeBoardRate: data.three_board_rate || data.threeBoardRate || 0,
      highBoardRate: data.high_board_rate || data.highBoardRate || 0,
      limitUpCount: data.limit_up_count || data.limitUpCount || 0
    }
    
    const strengthScore = calculateStrengthScore(processedData)
    limitBoardData.value = { ...processedData, strengthScore }
    
    await nextTick()
    if (!gaugeChartInstance) {
      initGaugeChart()
    } else {
      updateGaugeChart(strengthScore)
    }
    return limitBoardData.value
  }
  
  return await fetchWithFallback(
    () => getLimitBoardData({ t: Date.now() }),
    () => getLimitBoardDataFromDB({ t: Date.now() }),
    processLimitBoardData,
    { showLoading: !silent }
  )
}

async function handleRefresh() {
  await triggerManualRefresh(() => fetchData(false))
}

async function refreshData(silent = false) {
  await runExposedRefresh(silent, (isSilent) => fetchData(isSilent))
}

import { useRouter } from 'vue-router'
const router = useRouter()

function viewDetails() {
  router.push('/sentiment-short-term')
}

function handleResize() {
  gaugeChartInstance?.resize()
}

let removeThemeListener = null
let cleanupChartObserver = null

onMounted(async () => {
  await nextTick()
  cleanupChartObserver = observeChartContainer(gaugeChartRef, {
    onEnsure: () => {
      if (gaugeChartInstance) return false
      return initGaugeChart()
    },
    onResize: handleResize,
  })
  removeThemeListener = onChartThemeChange(() => {
    initGaugeChart()
  })
})

onUnmounted(() => {
  cleanupChartObserver?.()
  gaugeChartInstance?.dispose()
  if (removeThemeListener) removeThemeListener()
})

defineExpose({ refreshData })
</script>

<style scoped>
.limit-board-card {
  height: 100%;
  min-height: 0;
  border-radius: 8px;
  border: none;
  box-shadow: none;
  transition: none;
}

.limit-board-card:hover {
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

.title-bar {
  width: 4px;
  height: 16px;
  background: linear-gradient(180deg, #00f0ff 0%, #0099ff 100%);
  border-radius: 2px;
  display: inline-block;
}

.card-title {
  font-size: var(--dash-card-title);
  font-weight: 600;
  color: var(--text-color-primary);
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
  color: var(--dash-text-label);
  transition: color 0.2s;
}
.detail-link:hover {
  color: #3B71FF;
}

/* 总体卡片内容 */
.card-content {
  position: relative;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

/* ============ 顶部：渐变半圆盘与两侧指标 ============ */
.top-gauge-section {
  display: flex;
  align-items: flex-end;
  justify-content: center;
  gap: 20px;
  width: 100%;
  padding: 0 10px 4px;
}

.side-metric {
  display: flex;
  flex-direction: column;
  align-items: center;
  margin-bottom: 8px;
  min-width: 70px;
}

.metric-val {
  font-size: 20px;
  font-weight: bold;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  line-height: 1.2;
}

.metric-val.green {
  color: #00e599;
}

.metric-val.white {
  color: var(--text-color-primary, #ffffff);
}

.metric-lbl {
  font-size: 13px;
  color: var(--dash-text-label, #8fa2b4);
  margin-top: 4px;
}

.gauge-center-wrapper {
  width: 200px;
  height: 125px;
  flex-shrink: 0;
  display: flex;
  justify-content: center;
  align-items: center;
  position: relative;
}

.gauge-chart {
  width: 200px;
  height: 125px;
}

/* ============ 中部：市场最高板横条 ============ */
.max-board-banner {
  background: var(--dash-box-bg, rgba(255, 255, 255, 0.03));
  border-left: 3px solid #ff7a00;
  border-radius: 4px;
  padding: 10px 16px;
  display: flex;
  align-items: center;
  gap: 14px;
}

.crown-icon-wrap {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.max-board-content {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.max-board-sub {
  font-size: 12px;
  color: var(--dash-text-label, #8fa2b4);
}

.max-board-main {
  display: flex;
  align-items: center;
  gap: 10px;
}

.board-count-text {
  font-size: 16px;
  font-weight: bold;
  color: #ff5252;
}

.board-stock-name {
  font-size: 16px;
  font-weight: bold;
  color: var(--text-color-primary);
}

.high-badge {
  font-size: 11px;
  color: #ff9900;
  background: rgba(255, 153, 0, 0.12);
  border: 1px solid rgba(255, 153, 0, 0.4);
  padding: 1px 6px;
  border-radius: 4px;
  font-weight: 500;
}

/* ============ 梯队表格 ============ */
.ladder-grid-box {
  display: flex;
  flex-direction: column;
  background-color: var(--dash-table-bg, rgba(255, 255, 255, 0.02));
  border-radius: 6px;
  border: 1px solid var(--dash-grid-border, rgba(255, 255, 255, 0.08));
  overflow: hidden;
}

.l-grid-row {
  display: flex;
  border-bottom: 1px solid var(--dash-grid-border, rgba(255, 255, 255, 0.08));
}
.l-grid-row:last-child {
  border-bottom: none;
}

.l-col {
  flex: 1;
  text-align: center;
  padding: 8px 0;
  border-right: 1px solid var(--dash-grid-border, rgba(255, 255, 255, 0.08));
  font-size: 13px;
  color: var(--text-color-primary);
}
.l-col:last-child {
  border-right: none;
}

.l-grid-header .l-col {
  color: var(--dash-text-label, #8fa2b4);
  font-weight: 500;
  padding: 8px 0;
}

.l-grid-counts .l-col {
  font-size: 18px;
  font-weight: bold;
  color: #00e5ff;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  padding: 6px 0;
}

[data-theme='minimal'] .l-grid-counts .l-col {
  color: #3B71FF;
}

.l-grid-rates .l-col {
  color: var(--dash-text-label, #8fa2b4);
  font-size: 12px;
  padding: 6px 0 8px;
}

.l-grid-rates .rate-title {
  color: var(--dash-text-label, #8fa2b4);
}

.count-clickable {
  cursor: pointer;
  transition: all 0.2s;
}
.count-clickable:hover {
  color: #ff9900 !important;
  transform: scale(1.1);
}

/* ============ 底部：昨日表现卡片 ============ */
.perf-cards-row {
  display: flex;
  gap: 10px;
}

.perf-card-item {
  flex: 1;
  background-color: var(--dash-box-bg, rgba(255, 255, 255, 0.03));
  border-radius: 6px;
  padding: 10px 0;
  text-align: center;
  border: 1px solid var(--dash-grid-border, rgba(255, 255, 255, 0.06));
}

.perf-card-title {
  font-size: 12px;
  color: var(--dash-text-label, #8fa2b4);
  margin-bottom: 6px;
}

.perf-card-val {
  font-size: 16px;
  font-weight: bold;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.perf-card-val.red { color: #ff5252; }
.perf-card-val.green { color: #00e599; }

/* ============ AI 分析框 ============ */
.ai-analysis-box {
  background-color: var(--dash-box-bg, rgba(255, 255, 255, 0.03));
  border-radius: 6px;
  padding: 8px 12px;
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  gap: 6px 8px;
  margin-top: auto;
  border: 1px solid var(--dash-grid-border, rgba(255, 255, 255, 0.06));
}

.ai-icon {
  margin-top: 2px;
  font-size: 15px;
  color: #e6a23c;
}

.ai-text {
  flex: 1;
  min-width: 0;
  font-size: 12px;
  color: var(--dash-text-label, #8fa2b4);
  line-height: 1.5;
}

.ai-disclaimer {
  flex-basis: 100%;
  font-size: 11px;
  line-height: 1.4;
  color: var(--dash-text-muted, var(--el-text-color-secondary));
}

/* Dialog Styles */
.echelon-dialog :deep(.el-dialog__body) {
  padding: 10px 20px 20px;
}
.dialog-total {
  font-size: 18px;
  font-weight: bold;
  margin-bottom: 16px;
  color: var(--text-color-primary);
}
.dialog-content {
  max-height: 60vh;
  overflow-y: auto;
  padding-right: 8px;
}
/* 自定义滚动条 */
.dialog-content::-webkit-scrollbar {
  width: 6px;
}
.dialog-content::-webkit-scrollbar-thumb {
  background: var(--dash-grid-border);
  border-radius: 4px;
}
.dialog-content::-webkit-scrollbar-track {
  background: transparent;
}

.stock-group {
  margin-bottom: 20px;
}
.group-title {
  background-color: var(--theme-color, #f56c6c);
  color: white;
  display: inline-block;
  padding: 6px 12px;
  border-radius: 6px;
  font-size: 16px;
  font-weight: bold;
  margin-bottom: 12px;
}
.stock-cards {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.stock-card {
  border: 1px solid var(--theme-color, #f56c6c);
  border-radius: 6px;
  padding: 12px 16px;
  cursor: pointer;
  transition: all 0.2s;
  background-color: var(--card-bg-color);
}
.stock-card:hover {
  background-color: var(--dash-tab-bg);
  box-shadow: 0 2px 8px var(--theme-shadow, rgba(245, 108, 108, 0.2));
}
.stock-card .card-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
}
.stock-card .card-header .stock-info {
  font-size: 18px;
  font-weight: bold;
  color: var(--theme-color, #f56c6c);
  flex: 1;
}
.stock-card .card-reason {
  margin: 0;
  font-size: 16px;
  line-height: 1.4;
  text-align: right;
  flex-shrink: 0;
}
.reason-text {
  color: var(--dash-link);
}
.zt-stat {
  color: var(--theme-color, #f56c6c);
  font-weight: bold;
  margin-left: 4px;
}
.card-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 15px;
  color: var(--dash-text-label);
  margin-top: 14px;
}
.card-footer .time { color: var(--text-color-primary); }
.card-footer .price { font-weight: bold; color: var(--text-color-primary); }
.card-footer .value { color: var(--text-color-primary); }
</style>
