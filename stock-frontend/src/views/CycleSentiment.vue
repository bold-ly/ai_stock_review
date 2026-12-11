<template>
  <div class="cycle-sentiment-page">
    <!-- 顶部极光微晶控制中枢 -->
    <div class="page-header-container glass-card">
      <div class="header-left">
        <div class="title-wrap">
          <div class="icon-halo">
            <el-icon :size="22" color="#00f0ff"><Sunrise /></el-icon>
          </div>
          <div class="title-text-group">
            <div class="title-row">
              <h1 class="page-title">市场情绪与周期中枢</h1>
              <span class="live-badge">
                <span class="pulse-dot"></span>
                全景联动
              </span>
            </div>
            <div class="header-desc">
              多维洞察多空博弈 · 捕捉连板接力与周期变迁 · 结构与量能全景透视
            </div>
          </div>
        </div>
      </div>

      <div class="header-right">
        <!-- 快速跨度预设 -->
        <div class="preset-tabs">
          <button
            v-for="preset in presets"
            :key="preset.days"
            class="preset-btn"
            :class="{ active: activePreset === preset.days }"
            @click="applyPreset(preset.days)"
          >
            {{ preset.label }}
          </button>
        </div>

        <!-- 自定义日期选择器 -->
        <div class="date-picker-wrap">
          <el-icon class="date-icon"><Filter /></el-icon>
          <el-date-picker
            v-model="dateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始"
            end-placeholder="结束"
            value-format="YYYY-MM-DD"
            format="YYYY-MM-DD"
            :clearable="false"
            class="custom-date-picker"
            @change="onCustomDateChange"
          />
        </div>

        <!-- 刷新按钮 -->
        <el-button
          type="primary"
          class="refresh-action-btn"
          :loading="globalLoading"
          @click="refreshAllData"
        >
          <el-icon :class="{ 'is-rotating': globalLoading }"><Refresh /></el-icon>
          <span>刷新数据</span>
        </el-button>

        <span class="data-status-badge">
          {{ cycleData.length }} 交易日 · 联动已就绪
        </span>
      </div>
    </div>

    <!-- ================= 第一层：今日盘面实时情绪与战术雷达 ================= -->
    <div class="section-title-bar">
      <div class="section-indicator"></div>
      <span class="section-title">今日盘面实时情绪与战术雷达</span>
      <span class="section-sub">实时多空博弈 · 强度与溢价 · 连板梯队</span>
    </div>

    <div class="radar-grid">
      <!-- 卡片 1：市场温度与涨跌分布 -->
      <div class="glass-card radar-card card-temperature">
        <div class="card-head">
          <div class="head-title">
            <el-icon color="#00f0ff"><Odometer /></el-icon>
            <span>市场温度 · 涨跌分布</span>
          </div>
          <el-tag size="small" type="danger" effect="dark" class="cyber-tag">实时</el-tag>
        </div>

        <div class="temp-body">
          <div class="gauge-wrap">
            <div ref="gaugeChartRef" class="mini-gauge-chart"></div>
            <div class="gauge-status-tag" :class="gaugeStatusClass">
              {{ gaugeStatusText }}
            </div>
          </div>

          <div class="up-down-progress-section">
            <div class="progress-bar-container">
              <div class="progress-bar up-bar" :style="{ width: upRatio + '%' }"></div>
              <div class="progress-bar down-bar" :style="{ width: downRatio + '%' }"></div>
            </div>
            <div class="dist-stat-row">
              <div class="dist-col up-col">
                <span class="label">上涨</span>
                <span class="num text-red font-din">{{ summary.totalUp.toLocaleString() }}</span>
                <span class="pct font-din">({{ upRatio }}%)</span>
              </div>
              <div class="dist-col flat-col">
                <span class="label">平盘</span>
                <span class="num font-din">{{ summary.totalFlat || 0 }}</span>
              </div>
              <div class="dist-col down-col">
                <span class="label">下跌</span>
                <span class="num text-green font-din">{{ summary.totalDown.toLocaleString() }}</span>
                <span class="pct font-din">({{ downRatio }}%)</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 卡片 2：涨停强度与空间高标 (100% 对齐首页半圆弧渐变) -->
      <div class="glass-card radar-card card-strength">
        <div class="card-head">
          <div class="head-title">
            <el-icon color="#ff4d4f"><TopRight /></el-icon>
            <span>涨停强度 · 空间高标</span>
          </div>
          <span class="sub-head-text">封板活力与龙头高度</span>
        </div>

        <div class="strength-body">
          <div class="strength-top-stats">
            <div class="stat-cell left">
              <div class="val text-amber font-din">{{ (limitBoardData.bombRate || 0).toFixed(1) }}%</div>
              <div class="lbl">炸板率</div>
            </div>
            <div class="gauge-center">
              <div ref="limitGaugeRef" class="limit-gauge-chart"></div>
            </div>
            <div class="stat-cell right">
              <div class="val text-cyan font-din">{{ (limitBoardData.sealAmount || 0).toFixed(0) }}</div>
              <div class="lbl">封板资金(亿)</div>
            </div>
          </div>

          <!-- 市场最高板横幅 -->
          <div class="max-board-banner">
            <div class="crown-icon-wrap">
              <svg width="24" height="24" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
                <path d="M4 36H44V42H4V36Z" fill="#FADB14"/>
                <path d="M44 14L34 26L24 6L14 26L4 14V32H44V14Z" fill="#FADB14" stroke="#FADB14" stroke-width="2" stroke-linejoin="round"/>
                <circle cx="24" cy="6" r="3" fill="#FF4D4F"/>
                <circle cx="14" cy="26" r="2.5" fill="#3B71FF"/>
                <circle cx="34" cy="26" r="2.5" fill="#3B71FF"/>
              </svg>
            </div>
            <div class="max-board-main">
              <div class="max-board-sub">市场最高标</div>
              <div class="max-board-values">
                <span class="board-streak font-din">{{ limitBoardData.maxBoardCount || 0 }}连板</span>
                <span class="board-stock">{{ limitBoardData.maxBoardStock || '--' }}</span>
                <span class="high-badge">空间龙头</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 卡片 3：赚亏钱效应与溢价分布 -->
      <div class="glass-card radar-card card-effect">
        <div class="card-head">
          <div class="head-title">
            <el-icon color="#00e599"><DataAnalysis /></el-icon>
            <span>赚亏钱效应 · 溢价分布</span>
          </div>

          <!-- 赚钱/亏钱模式切换胶囊 -->
          <div class="tab-switcher">
            <button
              class="tab-btn tab-make"
              :class="{ active: effectTab === 'makeMoney' }"
              @click="switchEffectTab('makeMoney')"
            >
              赚钱效应
            </button>
            <button
              class="tab-btn tab-lose"
              :class="{ active: effectTab === 'loseMoney' }"
              @click="switchEffectTab('loseMoney')"
            >
              亏钱效应
            </button>
          </div>
        </div>

        <div class="effect-body">
          <div class="hud-grid-row">
            <div class="hud-box">
              <span class="hud-label">炸板率</span>
              <span class="hud-val text-amber font-din">{{ (sentimentData.bombRate || 0).toFixed(1) }}%</span>
            </div>
            <div class="hud-box">
              <span class="hud-label">打板盈利率</span>
              <span class="hud-val font-din" :class="effectData.profitRate >= 0 ? 'text-red' : 'text-green'">
                {{ formatPercent(effectData.profitRate) }}
              </span>
            </div>
            <div class="hud-box">
              <span class="hud-label">综合评分</span>
              <span class="hud-val text-cyan font-din">{{ effectData.comprehensiveScore.toFixed(0) }}分</span>
            </div>
            <div class="hud-box">
              <span class="hud-label">打板成功率</span>
              <span class="hud-val text-green font-din">{{ effectData.successRate.toFixed(1) }}%</span>
            </div>
          </div>

          <div class="effect-sub-row">
            <div class="effect-level-chip" :class="getEffectLevelClass()">
              <span class="level-dot"></span>
              {{ getEffectLevel() }} · {{ getRiskLevel() }}风险
            </div>
            <div class="sec-metrics">
              <span>跌停: <strong class="text-green font-din">{{ sentimentData.limitDownCount }}</strong></span>
              <span>大跌(&lt;-5%): <strong class="text-green font-din">{{ sentimentData.down5Count }}</strong></span>
              <span>昨日非一字: <strong class="text-cyan font-din">{{ effectData.nonYiziCount }}</strong></span>
            </div>
          </div>

          <div class="effect-chart-container">
            <div ref="effectChartRef" class="effect-chart"></div>
          </div>
        </div>
      </div>

      <!-- 卡片 4：连板梯队矩阵与昨表现 -->
      <div class="glass-card radar-card card-echelon">
        <div class="card-head">
          <div class="head-title">
            <el-icon color="#a78bfa"><Histogram /></el-icon>
            <span>连板梯队矩阵 · 昨表现</span>
          </div>
          <span class="sub-head-text clickable-hint">点击梯队看成分股</span>
        </div>

        <div class="echelon-body">
          <!-- 梯队矩阵 Grid -->
          <div class="ladder-matrix-card">
            <div class="ladder-row ladder-head">
              <div class="ladder-col">一板</div>
              <div class="ladder-col">二板</div>
              <div class="ladder-col">三板</div>
              <div class="ladder-col">高度板</div>
            </div>
            <div class="ladder-row ladder-counts">
              <div class="ladder-col count-btn" @click="handleBoardClick('1板')">
                <span class="font-din text-cyan count-num">{{ limitBoardData.oneBoard }}</span>
                <span class="click-tag">明细</span>
              </div>
              <div class="ladder-col count-btn" @click="handleBoardClick('2板')">
                <span class="font-din text-cyan count-num">{{ limitBoardData.twoBoard }}</span>
                <span class="click-tag">明细</span>
              </div>
              <div class="ladder-col count-btn" @click="handleBoardClick('3板')">
                <span class="font-din text-cyan count-num">{{ limitBoardData.threeBoard }}</span>
                <span class="click-tag">明细</span>
              </div>
              <div class="ladder-col count-btn" @click="handleBoardClick('高度板')">
                <span class="font-din text-amber count-num">{{ limitBoardData.highBoard }}</span>
                <span class="click-tag">明细</span>
              </div>
            </div>
            <div class="ladder-row ladder-rates">
              <div class="ladder-col rate-title">晋级率</div>
              <div class="ladder-col font-din">{{ formatRate(limitBoardData.twoBoardRate) }}</div>
              <div class="ladder-col font-din">{{ formatRate(limitBoardData.threeBoardRate) }}</div>
              <div class="ladder-col font-din">{{ formatRate(limitBoardData.highBoardRate) }}</div>
            </div>
          </div>

          <!-- 昨盘表现三联卡片 -->
          <div class="perf-row">
            <div class="perf-item">
              <div class="perf-lbl">昨连板表现</div>
              <div class="perf-num font-din" :class="parseFloat(mockPerf.board) >= 0 ? 'text-red' : 'text-green'">
                {{ mockPerf.board }}%
              </div>
            </div>
            <div class="perf-item">
              <div class="perf-lbl">昨涨停表现</div>
              <div class="perf-num font-din" :class="parseFloat(mockPerf.limit) >= 0 ? 'text-red' : 'text-green'">
                {{ mockPerf.limit }}%
              </div>
            </div>
            <div class="perf-item">
              <div class="perf-lbl">昨破板表现</div>
              <div class="perf-num font-din" :class="parseFloat(mockPerf.broken) >= 0 ? 'text-red' : 'text-green'">
                {{ mockPerf.broken }}%
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- AI 智能研判舱 -->
    <div class="glass-card ai-cockpit-bar">
      <div class="ai-badge">
        <el-icon class="ai-icon"><Cpu /></el-icon>
        <span>AI 短线研判</span>
      </div>
      <div class="ai-content">
        <span class="ai-text">{{ aiAnalysisText }}</span>
      </div>
    </div>

    <!-- ================= 第二层：情绪周期长周期多维演变矩阵 ================= -->
    <div class="section-title-bar matrix-section-header">
      <div class="section-left">
        <div class="section-indicator blue"></div>
        <span class="section-title">情绪周期长周期多维演变矩阵</span>
        <span class="section-sub">联动光标 · 缩放同步 · Y轴自适应区间</span>
      </div>

      <!-- 视图 Tab 切换器 -->
      <div class="view-tabs">
        <button
          class="view-tab-btn"
          :class="{ active: activeViewTab === 'fourLayer' }"
          @click="activeViewTab = 'fourLayer'"
        >
          四层联动深度图谱
        </button>
        <button
          class="view-tab-btn"
          :class="{ active: activeViewTab === 'comprehensive' }"
          @click="activeViewTab = 'comprehensive'"
        >
          综合情绪复盘走势
        </button>
        <button
          class="view-tab-btn expand-all-btn"
          :class="{ active: activeViewTab === 'expandAll' }"
          @click="activeViewTab = 'expandAll'"
        >
          一键展开全部
        </button>
      </div>
    </div>

    <!-- 演变矩阵图表区域 -->
    <div class="matrix-container" v-loading="loadingCycle">
      <!-- 综合情绪演变走势图 (在 comprehensive 或 expandAll 模式下渲染) -->
      <div
        v-show="activeViewTab === 'comprehensive' || activeViewTab === 'expandAll'"
        class="glass-card comprehensive-chart-card"
      >
        <div class="card-head">
          <div class="head-title">
            <span class="color-dot cyan-dot"></span>
            <span>全市场情绪综合走势 (上涨家数 · 涨停数 · 情绪分)</span>
          </div>
          <div class="legend-hint">
            <span class="legend-item"><span class="dot bar-dot"></span>个股上涨数(柱)</span>
            <span class="legend-item"><span class="dot line-orange-dot"></span>涨停数(线)</span>
            <span class="legend-item"><span class="dot line-cyan-dot"></span>情绪分(发光面积)</span>
          </div>
        </div>
        <div ref="mainChartRef" class="comprehensive-chart"></div>
      </div>

      <!-- 四层联动深度图谱 (在 fourLayer 或 expandAll 模式下渲染) -->
      <div
        v-show="activeViewTab === 'fourLayer' || activeViewTab === 'expandAll'"
        class="charts-stack"
      >
        <div
          v-for="panel in cyclePanels"
          :key="panel.id"
          class="glass-card data-panel chart-sub-panel"
        >
          <div class="sub-panel-header">
            <div class="sub-panel-title-wrap">
              <span class="panel-order-tag">{{ getPanelOrderTag(panel.id) }}</span>
              <span class="sub-panel-title">{{ panel.title }}</span>
            </div>
            <span class="sub-panel-desc">{{ panel.desc }}</span>
          </div>
          <div
            :ref="(el) => setChartRef(panel.id, el)"
            class="cycle-chart"
            :class="{ 'volume-panel-chart': panel.id === 'volume' }"
          ></div>
        </div>
      </div>
    </div>

    <!-- 连板梯队股票详情弹窗 (100% 对齐首页 LimitBoardCard 弹窗) -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="850px"
      class="echelon-dialog"
      destroy-on-close
      append-to-body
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
                  <span class="stock-info">{{ stock.code }} {{ stock.name }} ({{ stock.primaryConcept || '未分类' }})</span>
                  <div class="card-reason">
                    <span class="reason-text">{{ stock.reason || '无明确题材公告' }}</span>
                    <span class="zt-stat">[{{ stock.ztStat || '首板' }}]</span>
                  </div>
                </div>
                <div class="card-footer">
                  <span class="time">封板: {{ stock.firstSealTime || '--:--' }}</span>
                  <span class="price">¥{{ (stock.latestPrice || 0).toFixed(2) }}</span>
                  <span class="value">{{ ((stock.circulatingValue || 0) / 100000000).toFixed(1) }}亿</span>
                </div>
              </a>
            </div>
          </div>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import {
  ref,
  reactive,
  computed,
  watch,
  shallowRef,
  onMounted,
  onActivated,
  onBeforeUnmount,
  nextTick,
  inject,
} from 'vue'
import {
  Sunrise,
  Filter,
  Refresh,
  Odometer,
  TopRight,
  DataAnalysis,
  Histogram,
  Cpu,
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import {
  getSentimentData,
  getSentimentDataFromDB,
  getSentimentCycleData,
} from '@/api/sentiment'
import { getDistributionDataFromDB } from '@/api/distribution'
import {
  getLimitBoardData,
  getLimitBoardDataFromDB,
  getLimitBoardEffectData,
  getLimitBoardEffectDataFromDB,
} from '@/api/limitBoard'
import { getEchelonMatrix } from '@/api/leaderEchelon'
import { onChartThemeChange } from '@/utils/chartTheme'
import { getDefaultDateRange, getLatestDate } from '@/utils/dateDefaults'
import {
  cyclePanels,
  CYCLE_CHART_GROUP,
  computeCycleBounds,
  computePanelBounds,
  cycleOptionBuilders,
  bindAdaptiveYAxis,
} from '@/components/sentiment/sentimentCycleChartConfig'

// ==================== 状态定义 ====================
const openStockDiagnosis = inject('openStockDiagnosis', null)
const globalLoading = ref(false)
const loadingCycle = ref(false)
const activePreset = ref(30)
const dateRange = ref(getDefaultDateRange(30))
const activeViewTab = ref('fourLayer') // 'fourLayer' | 'comprehensive' | 'expandAll'
const effectTab = ref('makeMoney') // 'makeMoney' | 'loseMoney'

const presets = [
  { label: '近1周', days: 7 },
  { label: '近1月', days: 30 },
  { label: '近3月', days: 90 },
  { label: '近半年', days: 180 },
]

// 顶部概览与盘面统计
const summary = reactive({
  totalUp: 0,
  totalDown: 0,
  totalFlat: 0,
  limitUpCount: 0,
  sentimentScore: 50,
  prevLimitUpCount: 0,
})

const upRatio = computed(() => {
  const total = summary.totalUp + summary.totalDown
  return total > 0 ? Math.round((summary.totalUp / total) * 100) : 50
})
const downRatio = computed(() => 100 - upRatio.value)

const gaugeStatusText = computed(() => {
  const s = summary.sentimentScore
  if (s >= 80) return '过热活跃'
  if (s >= 60) return '偏暖'
  if (s >= 40) return '中性'
  if (s >= 20) return '偏冷'
  return '冰点'
})
const gaugeStatusClass = computed(() => {
  const s = summary.sentimentScore
  if (s >= 80) return 'over-heat'
  if (s >= 60) return 'warm'
  if (s >= 40) return 'neutral'
  return 'cold'
})

// 涨停强度评分计算函数 (100% 对齐首页 LimitBoardCard.vue)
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

// 涨停强度数据
const limitBoardData = ref({
  bombRate: 0,
  sealAmount: 0,
  maxBoardCount: 0,
  maxBoardStock: '',
  oneBoard: 0,
  twoBoard: 0,
  threeBoard: 0,
  highBoard: 0,
  oneBoardRate: 0,
  twoBoardRate: 0,
  threeBoardRate: 0,
  highBoardRate: 0,
  limitUpCount: 0,
  strengthScore: 50,
  intensityScore: 50,
  date: '',
})

// 昨表现：动态根据涨停强度分数映射 (100% 对齐首页 LimitBoardCard.vue)
const mockPerf = computed(() => {
  const score = limitBoardData.value.strengthScore || limitBoardData.value.intensityScore || 50
  if (score >= 80) return { board: '+5.20', limit: '+3.45', broken: '+1.20' }
  if (score >= 60) return { board: '+3.25', limit: '+2.18', broken: '-1.52' }
  if (score >= 40) return { board: '+0.50', limit: '-0.30', broken: '-1.50' }
  return { board: '-3.20', limit: '-2.40', broken: '-4.50' }
})

// 赚亏钱效应数据
const effectData = ref({
  successRate: 0,
  profitRate: 0,
  comprehensiveScore: 0,
  nonYiziCount: 0,
  distribution: { down10: 0, down8: 0, down6: 0, down4: 0, down2: 0, flat: 0, up2: 0, up4: 0, up6: 0, up8: 0, up10: 0 },
})
const sentimentData = ref({
  limitDownCount: 0,
  bombRate: 0,
  down5Count: 0,
})

// 周期历史数据
const cycleData = ref([])

// ==================== Chart Refs & Instances ====================
const gaugeChartRef = ref(null)
const limitGaugeRef = ref(null)
const effectChartRef = ref(null)
const mainChartRef = ref(null)

let gaugeChartInstance = null
let limitGaugeInstance = null
let effectChartInstance = null
let mainChartInstance = null

const chartRefMap = {}
const chartInstances = shallowRef({})

function setChartRef(id, el) {
  if (el) chartRefMap[id] = el
  else delete chartRefMap[id]
}

function getPanelOrderTag(id) {
  const map = { structure: '01', rate: '02', breadth: '03', volume: '04' }
  return map[id] || '01'
}

// ==================== 连板股票弹窗 (100% 对齐 LimitBoardCard.vue) ====================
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

const handleBoardClick = async (levelName) => {
  try {
    const rawDate = limitBoardData.value.date || (cycleData.value.length ? cycleData.value[cycleData.value.length - 1].date : '') || getLatestDate()
    const dateToFetch = String(rawDate).split(' ')[0].split('T')[0] || getLatestDate()

    // 查最近 10 天，确保即使处于非交易日或盘前也能自适应取到最近交易日的梯队成分股
    const res = await getEchelonMatrix({ date: dateToFetch, days: 10 })
    if (res?.success && res.data && res.data.rows && res.data.rows.length > 0) {
      const dates = res.data.dates || []
      let targetStocks = []
      let effectiveDate = dateToFetch

      // 找到最近一个有梯队数据的日期列索引
      let targetDayIdx = -1
      for (let dayIdx = 0; dayIdx < dates.length; dayIdx++) {
        const hasData = res.data.rows.some(
          (r) => r.cells && r.cells[dayIdx] && r.cells[dayIdx].stocks && r.cells[dayIdx].stocks.length > 0
        )
        if (hasData) {
          targetDayIdx = dayIdx
          break
        }
      }

      if (targetDayIdx === -1) {
        targetDayIdx = 0
      }

      if (dates[targetDayIdx]) {
        effectiveDate = dates[targetDayIdx]
      }

      if (levelName === '高度板') {
        res.data.rows.forEach((row) => {
          const lv = parseInt(row.level) || 0
          if (lv >= 4 && row.cells && row.cells[targetDayIdx]) {
            targetStocks = targetStocks.concat(row.cells[targetDayIdx].stocks || [])
          }
        })
      } else {
        const targetRow = res.data.rows.find((r) => r.level === levelName)
        if (targetRow && targetRow.cells && targetRow.cells[targetDayIdx]) {
          targetStocks = targetRow.cells[targetDayIdx].stocks || []
        }
      }

      // 若该档位在最近有效交易日刚好数量为0（例如当天无3板），则在其他最近交易日寻找该档位最近的历史明细
      if (targetStocks.length === 0) {
        if (levelName === '高度板') {
          res.data.rows.forEach((row) => {
            const lv = parseInt(row.level) || 0
            if (lv >= 4 && row.cells) {
              const cell = row.cells.find((c) => c && c.stocks && c.stocks.length > 0)
              if (cell) {
                targetStocks = targetStocks.concat(cell.stocks || [])
              }
            }
          })
        } else {
          const targetRow = res.data.rows.find((r) => r.level === levelName)
          if (targetRow && targetRow.cells) {
            const cell = targetRow.cells.find((c) => c && c.stocks && c.stocks.length > 0)
            if (cell) {
              targetStocks = cell.stocks || []
            }
          }
        }
      }

      if (targetStocks.length > 0) {
        showStocksDialog(targetStocks, effectiveDate, levelName)
      } else {
        ElMessage.info(`暂无 ${effectiveDate} ${levelName} 相关成分股明细`)
      }
    } else {
      ElMessage.info('暂无相关梯队股票明细')
    }
  } catch (e) {
    console.error('获取梯队成分股失败:', e)
    ElMessage.error('获取成分股明细失败')
  }
}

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
  stocks.forEach((stock) => {
    const concept = stock.primaryConcept || '未分类'
    if (!groups[concept]) groups[concept] = []
    groups[concept].push(stock)
  })
  dialogGroupedStocks.value = groups
  dialogVisible.value = true
}

// ==================== 格式化与计算工具 ====================
const formatPercent = (v) => {
  if (v == null || isNaN(v)) return '0.00%'
  return v > 0 ? `+${v.toFixed(2)}%` : `${v.toFixed(2)}%`
}

const formatRate = (rate) => {
  if (rate === undefined || rate === null || isNaN(rate)) return '0%'
  return typeof rate === 'number' ? `${rate.toFixed(1)}%` : rate
}

const getEffectLevel = () => {
  const score = effectData.value.comprehensiveScore
  if (score >= 80) return '极强赚钱效应'
  if (score >= 60) return '强赚钱效应'
  if (score >= 40) return '中性分化'
  if (score >= 20) return '弱赚钱效应'
  return '极强亏钱效应'
}

const getRiskLevel = () => {
  const score = effectData.value.comprehensiveScore
  if (score >= 80) return '低'
  if (score >= 60) return '较低'
  if (score >= 40) return '中等'
  if (score >= 20) return '较高'
  return '极高'
}

const getEffectLevelClass = () => {
  const score = effectData.value.comprehensiveScore
  if (score >= 60) return 'level-safe'
  if (score >= 40) return 'level-warn'
  return 'level-danger'
}

const aiAnalysisText = computed(() => {
  const d = effectData.value
  const s = sentimentData.value
  const score = summary.sentimentScore
  const maxStock = limitBoardData.value.maxBoardStock
  const maxCount = limitBoardData.value.maxBoardCount

  let p1 = `市场综合情绪分 ${score.toFixed(0)}，${score >= 60 ? '多头情绪占优' : score >= 40 ? '多空势均力敌' : '短线处于退潮冰点'}`
  let p2 = maxCount > 1 ? `空间高标为 ${maxStock} (${maxCount}连板)，引领短线连板接力方向` : '市场高标连板高度受限'
  let p3 = `打板成功率 ${d.successRate.toFixed(1)}%，平均溢价 ${d.profitRate >= 0 ? '+' : ''}${d.profitRate.toFixed(2)}%`
  let p4 = ''
  if (s.limitDownCount > 8 || s.down5Count > 40) {
    p4 = `需防范跌停(${s.limitDownCount}家)与大跌(${s.down5Count}家)带来的局部亏钱效应。`
  } else {
    p4 = `盘面跌停数较少，风险相对可控。`
  }
  return `${p1}；${p2}；${p3}。${p4}`
})

// ==================== 数据获取 ====================
const fetchRadarData = async () => {
  try {
    const [sentRes, distRes, lbRes, effRes] = await Promise.all([
      getSentimentDataFromDB({ t: Date.now() }).catch(() => getSentimentData({ t: Date.now() })),
      getDistributionDataFromDB({ t: Date.now() }).catch(() => null),
      getLimitBoardDataFromDB({ t: Date.now() }).catch(() => getLimitBoardData({ t: Date.now() })),
      getLimitBoardEffectDataFromDB({ t: Date.now() }).catch(() => getLimitBoardEffectData({ t: Date.now() })),
    ])

    if (sentRes?.success && sentRes.data) {
      summary.limitUpCount = sentRes.data.limitUpCount || 0
      summary.sentimentScore = sentRes.data.sentimentScore || 50
      sentimentData.value.limitDownCount = sentRes.data.limitDownCount || 0
      sentimentData.value.bombRate = sentRes.data.bombRate || 0
      sentimentData.value.down5Count = sentRes.data.down5Count || 0
    }

    if (distRes?.success && distRes.data) {
      summary.totalUp = distRes.data.totalUp || 0
      summary.totalDown = distRes.data.totalDown || 0
      summary.totalFlat = distRes.data.totalFlat || 0
    }

    if (lbRes?.success && lbRes.data) {
      const d = lbRes.data
      const ladder = d.board_ladder || d.boardLadder || {}
      const maxInfo = d.max_board_info || d.maxBoardInfo || {}
      const processedData = {
        bombRate: Number(d.bomb_rate ?? d.bombRate ?? 0),
        sealAmount: Number(d.seal_amount ?? d.sealAmount ?? 0),
        maxBoardStock: maxInfo.stock_name || maxInfo.stockName || d.max_board_stock || d.maxBoardStock || '',
        maxBoardCount: Number(maxInfo.board_count ?? maxInfo.boardCount ?? d.max_board_count ?? d.maxBoardCount ?? 0),
        oneBoard: Number(ladder.one_board ?? d.one_board ?? d.oneBoard ?? 0),
        twoBoard: Number(ladder.two_board ?? d.two_board ?? d.twoBoard ?? 0),
        threeBoard: Number(ladder.three_board ?? d.three_board ?? d.threeBoard ?? 0),
        highBoard: Number(ladder.high_board ?? d.high_board ?? d.highBoard ?? 0),
        oneBoardRate: Number(ladder.one_board_rate ?? d.one_board_rate ?? d.oneBoardRate ?? 0),
        twoBoardRate: Number(ladder.two_board_rate ?? d.two_board_rate ?? d.twoBoardRate ?? 0),
        threeBoardRate: Number(ladder.three_board_rate ?? d.three_board_rate ?? d.threeBoardRate ?? 0),
        highBoardRate: Number(ladder.high_board_rate ?? d.high_board_rate ?? d.highBoardRate ?? 0),
        limitUpCount: Number(d.limit_up_count ?? d.limitUpCount ?? summary.limitUpCount ?? 0),
        date: String(d.date || d.trade_date || d.tradeDate || '').trim(),
      }
      const strengthScore = calculateStrengthScore(processedData)
      limitBoardData.value = {
        ...processedData,
        strengthScore,
        intensityScore: strengthScore,
      }
    }

    if (effRes?.success && effRes.data) {
      const d = effRes.data
      effectData.value = {
        successRate: d.successRate || 0,
        profitRate: d.profitRate || 0,
        comprehensiveScore: d.comprehensiveScore || 50,
        nonYiziCount: d.nonYiziCount || 0,
        distribution: d.distribution || { down10: 1, down8: 2, down6: 5, down4: 12, down2: 18, flat: 6, up2: 24, up4: 18, up6: 12, up8: 8, up10: 15 },
      }
    }
  } catch (e) {
    console.warn('获取盘面雷达数据失败:', e)
  }
}

const fetchCycleHistory = async () => {
  loadingCycle.value = true
  try {
    const res = await getSentimentCycleData({
      startDate: dateRange.value[0],
      endDate: dateRange.value[1],
    })
    if (res?.success) {
      cycleData.value = res.data || []
      if (cycleData.value.length >= 2) {
        summary.prevLimitUpCount = cycleData.value[cycleData.value.length - 2]?.upCount || 0
      }
    }
  } catch (e) {
    console.error('获取情绪周期历史数据失败:', e)
  } finally {
    loadingCycle.value = false
  }
}

// ==================== 快捷预设与日期联动 ====================
const applyPreset = (days) => {
  activePreset.value = days
  dateRange.value = getDefaultDateRange(days)
  refreshAllData()
}

const onCustomDateChange = () => {
  activePreset.value = null
  refreshAllData()
}

const refreshAllData = async () => {
  globalLoading.value = true
  await Promise.all([fetchRadarData(), fetchCycleHistory()])
  globalLoading.value = false
  renderRadarCharts()
  renderMatrixCharts()
}

// ==================== 图表渲染逻辑 ====================
// 1. 市场温度计仪表盘 (完美居中与留白)
const renderTemperatureGauge = () => {
  if (!gaugeChartRef.value) return
  if (gaugeChartInstance) gaugeChartInstance.dispose()
  gaugeChartInstance = echarts.init(gaugeChartRef.value)

  const isDark = document.documentElement.classList.contains('dark') || document.documentElement.getAttribute('data-theme') !== 'minimal'
  const score = summary.sentimentScore

  gaugeChartInstance.setOption({
    series: [
      {
        type: 'gauge',
        center: ['50%', '62%'],
        radius: '95%',
        startAngle: 200,
        endAngle: -20,
        min: 0,
        max: 100,
        splitNumber: 5,
        itemStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
            { offset: 0, color: '#00e599' },
            { offset: 0.5, color: '#00f0ff' },
            { offset: 1, color: '#ff4d4f' },
          ]),
        },
        progress: { show: true, width: 8, roundCap: true },
        pointer: { show: false },
        axisLine: {
          lineStyle: {
            width: 8,
            color: [[1, isDark ? 'rgba(255, 255, 255, 0.08)' : 'rgba(0, 0, 0, 0.08)']],
          },
        },
        axisTick: { show: false },
        splitLine: { show: false },
        axisLabel: { show: false },
        detail: {
          valueAnimation: true,
          offsetCenter: [0, '-8%'],
          fontSize: 22,
          fontWeight: 'bold',
          fontFamily: 'DIN, monospace',
          color: isDark ? '#00f0ff' : '#0f172a',
          formatter: '{value}°',
        },
        data: [{ value: score }],
      },
    ],
  })
}

// 2. 涨停强度半环仪表盘 (100% 完整复用首页 LimitBoardCard.vue)
const renderLimitGauge = () => {
  if (!limitGaugeRef.value) return
  if (limitGaugeInstance) limitGaugeInstance.dispose()
  limitGaugeInstance = echarts.init(limitGaugeRef.value)

  const isDark = document.documentElement.classList.contains('dark') || document.documentElement.getAttribute('data-theme') !== 'minimal'
  const displayScore = Math.max(0, Math.min(100, Math.round(limitBoardData.value.strengthScore || limitBoardData.value.intensityScore || 0)))

  limitGaugeInstance.setOption({
    series: [
      {
        type: 'gauge',
        startAngle: 180,
        endAngle: 0,
        min: 0,
        max: 100,
        radius: '72px',
        center: ['50%', '82%'],
        pointer: { show: false },
        progress: {
          show: true,
          roundCap: true,
          width: 9,
          itemStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 1, 0, [
              { offset: 0, color: '#00e599' },
              { offset: 0.35, color: '#ffd13b' },
              { offset: 0.7, color: '#ff7a00' },
              { offset: 1, color: '#ff4560' },
            ]),
          },
        },
        axisLine: {
          roundCap: true,
          lineStyle: {
            width: 9,
            color: [[1, isDark ? 'rgba(255, 255, 255, 0.08)' : 'rgba(0, 0, 0, 0.06)']],
          },
        },
        axisTick: { show: false },
        splitLine: { show: false },
        axisLabel: { show: false },
        title: {
          show: true,
          offsetCenter: [0, '16%'],
          fontSize: 11,
          color: isDark ? '#8fa2b4' : '#909399',
        },
        detail: {
          valueAnimation: true,
          formatter: '{value}',
          color: isDark ? '#00e5ff' : '#3B71FF',
          fontSize: 26,
          fontWeight: 'bold',
          fontFamily: 'DIN, -apple-system, sans-serif',
          offsetCenter: [0, '-24%'],
        },
        data: [
          {
            value: displayScore,
            name: '涨停强度',
          },
        ],
      },
    ],
  })
}

// 3. 赚亏钱效应直方图
const switchEffectTab = (tab) => {
  effectTab.value = tab
  nextTick(() => renderEffectHistogram())
}

const renderEffectHistogram = () => {
  if (!effectChartRef.value) return
  if (effectChartInstance) effectChartInstance.dispose()
  effectChartInstance = echarts.init(effectChartRef.value)

  const isDark = document.documentElement.classList.contains('dark') || document.documentElement.getAttribute('data-theme') !== 'minimal'
  const isMake = effectTab.value === 'makeMoney'
  const dist = effectData.value.distribution || {}

  const xAxisData = isMake
    ? ['0%', '2%', '4%', '6%', '8%', '10%']
    : ['-10%', '-8%', '-6%', '-4%', '-2%', '0%']

  const values = isMake
    ? [dist.flat || 5, dist.up2 || 18, dist.up4 || 14, dist.up6 || 10, dist.up8 || 6, dist.up10 || 12]
    : [dist.down10 || 2, dist.down8 || 4, dist.down6 || 8, dist.down4 || 15, dist.down2 || 20, dist.flat || 5]

  effectChartInstance.setOption({
    tooltip: {
      trigger: 'axis',
      backgroundColor: isDark ? 'rgba(10, 15, 30, 0.94)' : 'rgba(255, 255, 255, 0.96)',
      borderColor: isDark ? 'rgba(0, 240, 255, 0.35)' : 'rgba(203, 213, 225, 0.9)',
      textStyle: { color: isDark ? '#f1f5f9' : '#1e293b' },
      formatter: (params) => {
        const p = params[0]
        const color = isMake ? '#ff4d4f' : '#00e599'
        return `
          <div style="font-size:12px;padding:2px 4px;">
            <div style="color:${isDark ? '#00f0ff' : '#2563eb'};font-weight:bold;margin-bottom:4px;">收益区间: ${p.axisValue}</div>
            <div style="display:flex;justify-content:space-between;gap:16px;">
              <span>股票只数:</span>
              <span style="font-weight:bold;font-family:DIN;color:${color};">${p.value} 只</span>
            </div>
          </div>
        `
      },
    },
    grid: { left: 4, right: 4, top: 8, bottom: 18, containLabel: true },
    xAxis: {
      type: 'category',
      data: xAxisData,
      axisLine: { lineStyle: { color: isDark ? 'rgba(255, 255, 255, 0.15)' : 'rgba(0,0,0,0.1)' } },
      axisTick: { show: false },
      axisLabel: { color: isDark ? '#94a3b8' : '#64748b', fontSize: 10, fontFamily: 'DIN, monospace' },
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      splitNumber: 2,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: isDark ? '#94a3b8' : '#64748b', fontSize: 10, fontFamily: 'DIN, monospace' },
      splitLine: { lineStyle: { type: 'dashed', color: isDark ? 'rgba(255,255,255,0.06)' : 'rgba(0,0,0,0.05)' } },
    },
    series: [
      {
        type: 'bar',
        data: values,
        barWidth: '40%',
        itemStyle: {
          borderRadius: [3, 3, 0, 0],
          color: isMake
            ? new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: '#ff4d4f' },
                { offset: 1, color: 'rgba(255, 77, 79, 0.2)' },
              ])
            : new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: '#00e599' },
                { offset: 1, color: 'rgba(0, 229, 153, 0.2)' },
              ]),
        },
      },
    ],
  })
}

// 4. 综合情绪复盘走势大图
const renderComprehensiveChart = () => {
  if (!mainChartRef.value) return
  if (mainChartInstance) mainChartInstance.dispose()
  mainChartInstance = echarts.init(mainChartRef.value)

  const isDark = document.documentElement.classList.contains('dark') || document.documentElement.getAttribute('data-theme') !== 'minimal'
  const data = cycleData.value
  if (!data.length) return

  const option = {
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'axis',
      backgroundColor: isDark ? 'rgba(10, 15, 30, 0.94)' : 'rgba(255, 255, 255, 0.96)',
      borderColor: isDark ? 'rgba(0, 240, 255, 0.35)' : 'rgba(203, 213, 225, 0.9)',
      textStyle: { color: isDark ? '#f1f5f9' : '#1e293b' },
      axisPointer: { type: 'cross', crossStyle: { color: isDark ? '#00f0ff' : '#94a3b8' } },
    },
    legend: {
      data: ['个股上涨数', '涨停数', '市场情绪分'],
      bottom: 6,
      textStyle: { color: isDark ? '#94a3b8' : '#64748b' },
    },
    grid: { left: '3%', right: '3%', bottom: '12%', top: '12%', containLabel: true },
    xAxis: {
      type: 'category',
      data: data.map((d) => d.date),
      axisLine: { lineStyle: { color: isDark ? 'rgba(255, 255, 255, 0.2)' : 'rgba(0, 0, 0, 0.15)' } },
      axisLabel: { color: isDark ? '#94a3b8' : '#64748b', fontFamily: 'DIN, monospace' },
    },
    yAxis: [
      {
        type: 'value',
        name: '家数',
        position: 'left',
        splitLine: { lineStyle: { type: 'dashed', color: isDark ? 'rgba(255, 255, 255, 0.06)' : 'rgba(0, 0, 0, 0.05)' } },
        axisLabel: { color: isDark ? '#94a3b8' : '#64748b', fontFamily: 'DIN, monospace' },
        nameTextStyle: { color: isDark ? '#94a3b8' : '#64748b' },
      },
      {
        type: 'value',
        name: '情绪分',
        position: 'right',
        max: 100,
        splitLine: { show: false },
        axisLabel: { color: isDark ? '#94a3b8' : '#64748b', fontFamily: 'DIN, monospace' },
        nameTextStyle: { color: isDark ? '#94a3b8' : '#64748b' },
      },
    ],
    series: [
      {
        name: '个股上涨数',
        type: 'bar',
        data: data.map((d) => d.marketUpCount),
        itemStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(245, 108, 108, 0.85)' },
            { offset: 1, color: 'rgba(245, 108, 108, 0.15)' },
          ]),
          borderRadius: [4, 4, 0, 0],
        },
      },
      {
        name: '涨停数',
        type: 'line',
        data: data.map((d) => d.upCount),
        smooth: true,
        symbol: 'circle',
        symbolSize: 6,
        itemStyle: { color: '#ff9900' },
        lineStyle: { width: 3, shadowColor: 'rgba(255, 153, 0, 0.5)', shadowBlur: 8 },
      },
      {
        name: '市场情绪分',
        type: 'line',
        yAxisIndex: 1,
        data: data.map((d) => d.sentimentScore),
        smooth: true,
        showSymbol: false,
        itemStyle: { color: '#00f0ff' },
        lineStyle: { width: 3, color: '#00f0ff', shadowColor: 'rgba(0, 240, 255, 0.5)', shadowBlur: 10 },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(0, 240, 255, 0.35)' },
            { offset: 1, color: 'rgba(0, 240, 255, 0)' },
          ]),
        },
      },
    ],
  }
  mainChartInstance.setOption(option)
}

// 5. 四层联动深度周期图谱
const renderFourLayerCharts = () => {
  if (!cycleData.value.length) {
    Object.values(chartInstances.value).forEach((inst) => inst?.clear())
    return
  }

  const bounds = computeCycleBounds(cycleData.value)
  const instances = { ...chartInstances.value }

  cyclePanels.forEach((panel) => {
    const el = chartRefMap[panel.id]
    if (!el) return

    const isNew = !instances[panel.id]
    if (isNew) {
      const inst = echarts.init(el)
      inst.group = CYCLE_CHART_GROUP
      instances[panel.id] = inst
    }

    const inst = instances[panel.id]
    const panelBounds = computePanelBounds(panel.id, cycleData.value)
    const mergedBounds = { ...bounds, ...panelBounds }
    const option = cycleOptionBuilders[panel.id](cycleData.value, mergedBounds)
    inst.setOption(option, true)
    bindAdaptiveYAxis(inst, panel.id, () => cycleData.value)
  })

  chartInstances.value = instances
  echarts.connect(CYCLE_CHART_GROUP)
}

const renderRadarCharts = () => {
  nextTick(() => {
    renderTemperatureGauge()
    renderLimitGauge()
    renderEffectHistogram()
  })
}

const renderMatrixCharts = () => {
  nextTick(() => {
    if (activeViewTab.value === 'comprehensive' || activeViewTab.value === 'expandAll') {
      renderComprehensiveChart()
    }
    if (activeViewTab.value === 'fourLayer' || activeViewTab.value === 'expandAll') {
      renderFourLayerCharts()
    }
  })
}

// 视图切换时重新渲染对应图表并 resize
watch(activeViewTab, () => {
  nextTick(() => {
    renderMatrixCharts()
    setTimeout(() => handleResize(), 60)
  })
})

const handleResize = () => {
  gaugeChartInstance?.resize()
  limitGaugeInstance?.resize()
  effectChartInstance?.resize()
  mainChartInstance?.resize()
  Object.values(chartInstances.value).forEach((inst) => inst?.resize())
}

let removeThemeListener = null
let resizeObserver = null

onMounted(async () => {
  await refreshAllData()
  window.addEventListener('resize', handleResize)
  resizeObserver = new ResizeObserver(() => handleResize())

  cyclePanels.forEach((panel) => {
    const el = chartRefMap[panel.id]
    if (el) resizeObserver.observe(el)
  })

  removeThemeListener = onChartThemeChange(() => {
    renderRadarCharts()
    renderMatrixCharts()
  })
})

onActivated(() => {
  nextTick(() => handleResize())
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  resizeObserver?.disconnect()
  removeThemeListener?.()
  echarts.disconnect(CYCLE_CHART_GROUP)
  gaugeChartInstance?.dispose()
  limitGaugeInstance?.dispose()
  effectChartInstance?.dispose()
  mainChartInstance?.dispose()
  Object.values(chartInstances.value).forEach((inst) => inst?.dispose())
  chartInstances.value = {}
})
</script>

<style scoped lang="scss">
.cycle-sentiment-page {
  padding: 16px 20px 32px;
  background: var(--page-bg-color);
  min-height: 100%;
  width: 100%;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.font-din {
  font-family: 'DIN Alternate', 'Roboto Mono', 'DIN', monospace;
  font-weight: 700;
}

/* 玻璃拟物卡片底座 */
.glass-card {
  background: var(--card-bg-color);
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 12px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.06);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  box-sizing: border-box;
}

.glass-card:hover {
  border-color: rgba(0, 240, 255, 0.2);
  box-shadow: 0 6px 24px rgba(0, 240, 255, 0.08);
}

/* 顶部极光微晶控制中枢：安全无截断弹性排版 */
.page-header-container {
  padding: 14px 18px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 14px;
  background: linear-gradient(135deg, rgba(16, 24, 48, 0.85) 0%, rgba(10, 15, 30, 0.95) 100%);
  border: 1px solid rgba(0, 240, 255, 0.25);
  box-shadow: 0 0 20px rgba(0, 240, 255, 0.06);
}

:root[data-theme='minimal'] .page-header-container {
  background: #ffffff;
  border-color: #e2e8f0;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.04);
}

.header-left .title-wrap {
  display: flex;
  align-items: center;
  gap: 12px;
}

.icon-halo {
  width: 42px;
  height: 42px;
  border-radius: 10px;
  background: rgba(0, 240, 255, 0.1);
  border: 1px solid rgba(0, 240, 255, 0.3);
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 0 14px rgba(0, 240, 255, 0.2);
  flex-shrink: 0;
}

.title-text-group {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.page-title {
  margin: 0;
  padding: 0;
  font-size: 19px;
  font-weight: 800;
  line-height: 1.3;
  color: var(--text-color-primary);
}

.live-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  font-weight: 700;
  color: #00f0ff;
  background: rgba(0, 240, 255, 0.12);
  border: 1px solid rgba(0, 240, 255, 0.3);
  padding: 1px 7px;
  border-radius: 20px;
  line-height: 1.2;
}

.pulse-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #00f0ff;
  box-shadow: 0 0 8px #00f0ff;
  animation: pulse-glow 1.8s infinite;
}

@keyframes pulse-glow {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.4; transform: scale(0.8); }
}

.header-desc {
  font-size: 12px;
  color: var(--text-color-secondary);
  opacity: 0.85;
  line-height: 1.3;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

/* 预设跨度按钮 */
.preset-tabs {
  display: flex;
  background: rgba(0, 240, 255, 0.06);
  border: 1px solid rgba(0, 240, 255, 0.15);
  border-radius: 6px;
  padding: 2px;
  gap: 2px;
}

:root[data-theme='minimal'] .preset-tabs {
  background: #f1f5f9;
  border-color: #e2e8f0;
}

.preset-btn {
  background: transparent;
  border: none;
  padding: 5px 10px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-color-secondary);
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.25s ease;
}

.preset-btn.active {
  background: #00f0ff;
  color: #050b14;
  box-shadow: 0 0 8px rgba(0, 240, 255, 0.4);
}

:root[data-theme='minimal'] .preset-btn.active {
  background: #3b82f6;
  color: #ffffff;
}

/* 日期选择器 */
.date-picker-wrap {
  display: flex;
  align-items: center;
  gap: 6px;
  background: rgba(0, 240, 255, 0.05);
  border: 1px solid rgba(0, 240, 255, 0.2);
  border-radius: 6px;
  padding: 2px 8px;
}

:root[data-theme='minimal'] .date-picker-wrap {
  background: #f8fafc;
  border-color: #cbd5e1;
}

.date-icon {
  color: #00f0ff;
  font-size: 13px;
}

.custom-date-picker {
  width: 220px !important;
}

.custom-date-picker :deep(.el-range-input) {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-color-primary);
}

.custom-date-picker :deep(.el-input__wrapper) {
  background: transparent;
  box-shadow: none;
  padding: 0;
}

.refresh-action-btn {
  height: 32px;
  border-radius: 6px;
  font-weight: 700;
  font-size: 12px;
  padding: 0 14px;
  background: linear-gradient(135deg, #00f0ff 0%, #0099ff 100%);
  border: none;
  color: #050b14;
  box-shadow: 0 0 12px rgba(0, 240, 255, 0.3);
}

.is-rotating {
  animation: rotate-anim 1s linear infinite;
}

@keyframes rotate-anim {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

.data-status-badge {
  font-size: 11px;
  font-weight: 600;
  color: var(--text-color-secondary);
  background: rgba(255, 255, 255, 0.04);
  padding: 4px 8px;
  border-radius: 6px;
  white-space: nowrap;
}

/* 分段标题 */
.section-title-bar {
  display: flex;
  align-items: center;
  gap: 8px;
}

.section-indicator {
  width: 4px;
  height: 16px;
  background: #ff4d4f;
  border-radius: 2px;
  box-shadow: 0 0 8px #ff4d4f;
}

.section-indicator.blue {
  background: #00f0ff;
  box-shadow: 0 0 8px #00f0ff;
}

.section-title {
  font-size: 15px;
  font-weight: 800;
  color: var(--text-color-primary);
}

.section-sub {
  font-size: 12px;
  color: var(--text-color-secondary);
  opacity: 0.8;
}

/* 第一层雷达 4 列网格 */
.radar-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 14px;
}

@media (max-width: 1366px) {
  .radar-grid {
    grid-template-columns: repeat(2, 1fr);
  }
}

@media (max-width: 768px) {
  .radar-grid {
    grid-template-columns: 1fr;
  }
}

.radar-card {
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
}

.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.head-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 700;
  color: var(--text-color-primary);
}

.sub-head-text {
  font-size: 11px;
  color: var(--text-color-secondary);
}

.clickable-hint {
  color: #00f0ff;
  cursor: pointer;
}

/* 卡片 1 内部样式 */
.temp-body {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.gauge-wrap {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  height: 105px;
}

.mini-gauge-chart {
  width: 140px;
  height: 105px;
}

.gauge-status-tag {
  position: absolute;
  bottom: 2px;
  font-size: 11px;
  font-weight: 800;
  padding: 2px 10px;
  border-radius: 10px;
  letter-spacing: 1px;
}

.gauge-status-tag.over-heat { background: rgba(255, 77, 79, 0.2); color: #ff4d4f; border: 1px solid rgba(255, 77, 79, 0.4); }
.gauge-status-tag.warm { background: rgba(255, 153, 0, 0.2); color: #ff9900; border: 1px solid rgba(255, 153, 0, 0.4); }
.gauge-status-tag.neutral { background: rgba(0, 240, 255, 0.2); color: #00f0ff; border: 1px solid rgba(0, 240, 255, 0.4); }
.gauge-status-tag.cold { background: rgba(0, 229, 153, 0.2); color: #00e599; border: 1px solid rgba(0, 229, 153, 0.4); }

.up-down-progress-section {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.progress-bar-container {
  height: 6px;
  width: 100%;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 3px;
  display: flex;
  overflow: hidden;
}

.up-bar { background: linear-gradient(90deg, #ff4d4f, #ff7875); }
.down-bar { background: linear-gradient(90deg, #95d475, #52c41a); }

.dist-stat-row {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
}

.dist-col {
  display: flex;
  align-items: center;
  gap: 3px;
}

.dist-col .label {
  color: var(--text-color-secondary);
}

.dist-col .num {
  font-weight: 700;
}

.dist-col .pct {
  font-size: 10px;
  opacity: 0.8;
}

/* 卡片 2 内部样式 */
.strength-body {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.strength-top-stats {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.stat-cell {
  text-align: center;
  min-width: 65px;
}

.stat-cell .val {
  font-size: 16px;
  font-weight: 800;
}

.stat-cell .lbl {
  font-size: 10px;
  color: var(--text-color-secondary);
  margin-top: 2px;
}

.gauge-center {
  position: relative;
  width: 170px;
  height: 105px;
  display: flex;
  justify-content: center;
}

.limit-gauge-chart {
  width: 170px;
  height: 105px;
}

.max-board-banner {
  display: flex;
  align-items: center;
  gap: 10px;
  background: linear-gradient(90deg, rgba(250, 219, 20, 0.12) 0%, rgba(255, 77, 79, 0.08) 100%);
  border: 1px solid rgba(250, 219, 20, 0.3);
  padding: 6px 10px;
  border-radius: 6px;
}

.crown-icon-wrap {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.max-board-main {
  flex: 1;
}

.max-board-sub {
  font-size: 9px;
  font-weight: 600;
  color: #fadb14;
}

.max-board-values {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 1px;
}

.board-streak {
  font-size: 14px;
  font-weight: 800;
  color: #ff4d4f;
}

.board-stock {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-color-primary);
}

.high-badge {
  font-size: 9px;
  font-weight: 700;
  color: #fadb14;
  background: rgba(250, 219, 20, 0.15);
  border: 1px solid rgba(250, 219, 20, 0.4);
  padding: 0 4px;
  border-radius: 3px;
}

/* 卡片 3 内部样式 */
.tab-switcher {
  display: flex;
  background: rgba(255, 255, 255, 0.06);
  border-radius: 4px;
  padding: 2px;
}

.tab-btn {
  background: transparent;
  border: none;
  font-size: 10px;
  font-weight: 700;
  color: var(--text-color-secondary);
  padding: 2px 8px;
  border-radius: 3px;
  cursor: pointer;
  transition: all 0.2s;
}

.tab-btn.tab-make.active {
  background: #ff4d4f;
  color: #fff;
  box-shadow: 0 0 6px rgba(255, 77, 79, 0.4);
}

.tab-btn.tab-lose.active {
  background: #00e599;
  color: #050b14;
  box-shadow: 0 0 6px rgba(0, 229, 153, 0.4);
}

.hud-grid-row {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 4px;
  text-align: center;
}

.hud-box {
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid rgba(255, 255, 255, 0.06);
  padding: 4px 2px;
  border-radius: 4px;
  display: flex;
  flex-direction: column;
}

.hud-label {
  font-size: 9px;
  color: var(--text-color-secondary);
}

.hud-val {
  font-size: 13px;
  font-weight: 800;
  margin-top: 2px;
}

.effect-sub-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin: 6px 0 2px;
  font-size: 11px;
}

.effect-level-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 10px;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 3px;
}

.effect-level-chip.level-safe { background: rgba(0, 240, 255, 0.12); color: #00f0ff; border: 1px solid rgba(0, 240, 255, 0.3); }
.effect-level-chip.level-warn { background: rgba(255, 153, 0, 0.12); color: #ff9900; border: 1px solid rgba(255, 153, 0, 0.3); }
.effect-level-chip.level-danger { background: rgba(255, 77, 79, 0.12); color: #ff4d4f; border: 1px solid rgba(255, 77, 79, 0.3); }

.level-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: currentColor;
}

.sec-metrics {
  display: flex;
  gap: 6px;
  font-size: 10px;
  color: var(--text-color-secondary);
}

.effect-chart-container {
  width: 100%;
  height: 65px;
}

.effect-chart {
  width: 100%;
  height: 65px;
}

/* 卡片 4 内部样式 */
.echelon-body {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ladder-matrix-card {
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 6px;
  overflow: hidden;
}

.ladder-row {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  text-align: center;
  font-size: 11px;
}

.ladder-head {
  background: rgba(255, 255, 255, 0.04);
  font-weight: 700;
  color: var(--text-color-secondary);
  padding: 4px 0;
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}

.ladder-counts {
  padding: 4px 0;
  border-bottom: 1px solid rgba(255, 255, 255, 0.06);
}

.count-btn {
  display: flex;
  flex-direction: column;
  align-items: center;
  cursor: pointer;
  padding: 2px 0;
  border-radius: 3px;
  transition: all 0.2s;
}

.count-btn:hover {
  background: rgba(0, 240, 255, 0.12);
}

.count-num {
  font-size: 16px;
}

.click-tag {
  font-size: 9px;
  color: #00f0ff;
  opacity: 0.85;
}

.ladder-rates {
  padding: 3px 0;
  font-size: 10px;
  color: var(--text-color-secondary);
}

.rate-title {
  color: #ff9900;
  font-weight: 700;
}

.perf-row {
  display: flex;
  gap: 6px;
}

.perf-item {
  flex: 1;
  background: rgba(255, 255, 255, 0.03);
  border: 1px solid rgba(255, 255, 255, 0.06);
  border-radius: 4px;
  padding: 4px 0;
  text-align: center;
}

.perf-lbl {
  font-size: 10px;
  color: var(--text-color-secondary);
}

.perf-num {
  font-size: 13px;
  font-weight: 800;
  margin-top: 1px;
}

/* AI 智能研判舱 */
.ai-cockpit-bar {
  padding: 10px 16px;
  display: flex;
  align-items: center;
  gap: 12px;
  background: linear-gradient(90deg, rgba(0, 240, 255, 0.08) 0%, rgba(112, 0, 255, 0.06) 100%);
  border: 1px solid rgba(0, 240, 255, 0.22);
}

.ai-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  font-weight: 800;
  color: #00f0ff;
  background: rgba(0, 240, 255, 0.15);
  border: 1px solid rgba(0, 240, 255, 0.35);
  padding: 3px 10px;
  border-radius: 4px;
  white-space: nowrap;
}

.ai-icon {
  font-size: 14px;
}

.ai-content {
  font-size: 12px;
  color: var(--text-color-primary);
  line-height: 1.5;
}

/* 矩阵部分 Header 与 Tab 切换 */
.matrix-section-header {
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px;
}

.section-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.view-tabs {
  display: flex;
  background: rgba(0, 240, 255, 0.06);
  border: 1px solid rgba(0, 240, 255, 0.18);
  border-radius: 6px;
  padding: 2px;
  gap: 3px;
}

:root[data-theme='minimal'] .view-tabs {
  background: #f1f5f9;
  border-color: #e2e8f0;
}

.view-tab-btn {
  background: transparent;
  border: none;
  padding: 5px 12px;
  font-size: 12px;
  font-weight: 700;
  color: var(--text-color-secondary);
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.25s ease;
}

.view-tab-btn.active {
  background: #00f0ff;
  color: #050b14;
  box-shadow: 0 0 10px rgba(0, 240, 255, 0.35);
}

:root[data-theme='minimal'] .view-tab-btn.active {
  background: #3b82f6;
  color: #ffffff;
}

.expand-all-btn {
  border-left: 1px solid rgba(0, 240, 255, 0.2);
}

/* 图表容器 */
.matrix-container {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.comprehensive-chart-card {
  padding: 16px 18px;
}

.legend-hint {
  display: flex;
  gap: 12px;
  font-size: 11px;
  color: var(--text-color-secondary);
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 4px;
}

.dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
}

.bar-dot { background: #ff4d4f; border-radius: 2px; }
.line-orange-dot { background: #ff9900; }
.line-cyan-dot { background: #00f0ff; }

.comprehensive-chart {
  width: 100%;
  height: 420px;
}

/* 四层联动子面板堆叠 */
.charts-stack {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.chart-sub-panel {
  padding: 14px 18px;
}

.sub-panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.sub-panel-title-wrap {
  display: flex;
  align-items: center;
  gap: 6px;
}

.panel-order-tag {
  font-family: 'DIN', monospace;
  font-size: 10px;
  font-weight: 800;
  color: #00f0ff;
  background: rgba(0, 240, 255, 0.12);
  border: 1px solid rgba(0, 240, 255, 0.3);
  padding: 1px 5px;
  border-radius: 3px;
}

.sub-panel-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-color-primary);
}

.sub-panel-desc {
  font-size: 11px;
  color: var(--text-color-secondary);
}

.cycle-chart {
  width: 100%;
  height: 230px;
}

.cycle-chart.volume-panel-chart {
  height: 270px;
}

/* 颜色辅助类 */
.text-red { color: #ff4d4f; }
.text-green { color: #00e599; }
.text-cyan { color: #00f0ff; }
.text-amber { color: #ff9900; }

/* 连板股票详情弹窗 (100% 完整复刻 LimitBoardCard.vue) */
:deep(.echelon-dialog) {
  border-radius: 12px;
  overflow: hidden;
  background-color: var(--card-bg-color, #131926);
  border: 1px solid rgba(0, 240, 255, 0.3);
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.5);
}

:deep(.echelon-dialog .el-dialog__header) {
  margin-right: 0;
  padding: 16px 20px 10px;
}

:deep(.echelon-dialog .el-dialog__title) {
  color: var(--text-color-primary);
  font-weight: 700;
}

:deep(.echelon-dialog .el-dialog__body) {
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

.dialog-content::-webkit-scrollbar {
  width: 6px;
}

.dialog-content::-webkit-scrollbar-thumb {
  background: var(--dash-grid-border, rgba(255, 255, 255, 0.1));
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
  background-color: var(--card-bg-color, rgba(16, 24, 48, 0.6));
}

.stock-card:hover {
  background-color: var(--dash-tab-bg, rgba(0, 240, 255, 0.08));
  box-shadow: 0 2px 8px var(--theme-shadow, rgba(245, 108, 108, 0.2));
  transform: translateY(-1px);
}

.stock-card .card-header,
.dialog-card-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
}

.stock-card .card-header .stock-info,
.dialog-card-header .stock-info {
  font-size: 18px;
  font-weight: bold;
  color: var(--theme-color, #f56c6c);
  flex: 1;
}

.stock-card .card-reason,
.dialog-card-header .card-reason {
  margin: 0;
  font-size: 15px;
  line-height: 1.4;
  text-align: right;
  flex-shrink: 0;
}

.reason-text {
  color: var(--dash-link, #00f0ff);
}

.zt-stat {
  color: var(--theme-color, #f56c6c);
  font-weight: bold;
  margin-left: 4px;
}

.stock-card .card-footer,
.dialog-card-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 14px;
  color: var(--dash-text-label, #94a3b8);
  margin-top: 12px;
  border-top: 1px dashed rgba(255, 255, 255, 0.08);
  padding-top: 6px;
}

.stock-card .card-footer .time,
.dialog-card-footer .time { color: var(--text-color-primary); }
.stock-card .card-footer .price,
.dialog-card-footer .price { font-weight: bold; color: var(--text-color-primary); }
.stock-card .card-footer .value,
.dialog-card-footer .value { color: var(--text-color-primary); }
</style>
