<template>
  <el-card class="effect-card" shadow="hover" :body-style="{ padding: '20px' }">
    <template #header>
      <div class="card-header-modern">
        <div class="header-left">
          <div class="icon-halo">
            <el-icon style="color: var(--el-color-primary)" :size="18"><DataAnalysis /></el-icon>
          </div>
          <span class="card-title">赚亏钱效应</span>
          <ChartTitleTip
            label="赚亏钱效应"
            text="统计昨日涨停、连板等短线资金今日的溢价与承接表现。赚钱效应占优时接力顺畅，亏钱效应扩大时需防范高位回撤。"
          />
          <span class="live-tag">
            <span class="pulse-dot"></span>
            胜率与溢价
          </span>
        </div>
        <div class="header-right-wrapper">
          <!-- 赚钱 / 亏钱效应 胶囊切换器 -->
          <div class="tab-switcher">
            <div class="tab-slider" :class="'slider-' + activeTab"></div>
            <div 
              class="tab-item tab-make" 
              :class="{ active: activeTab === 'makeMoney' }" 
              @click="switchTab('makeMoney')"
            >
              赚钱效应
            </div>
            <div 
              class="tab-item tab-lose" 
              :class="{ active: activeTab === 'loseMoney' }" 
              @click="switchTab('loseMoney')"
            >
              亏钱效应
            </div>
          </div>

          <div class="header-right">
            <CardRefreshControl
              :loading="buttonLoading"
              :status="refreshStatus"
              :updated-at="lastUpdatedAt"
              title="刷新赚亏钱效应"
              @refresh="handleRefresh"
            />
          </div>
        </div>
      </div>
    </template>

    <div class="card-inner">
      <CardRefreshOverlay :visible="overlayLoading" />
      <div class="card-content">
        <!-- 核心四联指标 HUD 卡片 -->
        <div class="metrics-row">
          <!-- 炸板率 -->
          <div class="metric-box">
            <div class="m-top">
              <span class="m-label">炸板率</span>
            </div>
            <div class="m-val text-amber">
              {{ (sentimentData.bombRate || 0).toFixed(1) }}<span class="m-unit">%</span>
            </div>
            <div class="m-progress">
              <div 
                class="m-fill bg-amber" 
                :style="{ width: Math.min(sentimentData.bombRate || 0, 100) + '%' }"
              ></div>
            </div>
          </div>

          <!-- 打板盈利率 -->
          <div class="metric-box">
            <div class="m-top">
              <span class="m-label">打板盈利率</span>
            </div>
            <div class="m-val" :class="effectData.profitRate >= 0 ? 'text-red' : 'text-green'">
              {{ formatPercent(effectData.profitRate) }}
            </div>
            <div class="m-progress">
              <div 
                class="m-fill" 
                :class="effectData.profitRate >= 0 ? 'bg-red' : 'bg-green'" 
                :style="{ width: Math.min(Math.abs(effectData.profitRate) * 10, 100) + '%' }"
              ></div>
            </div>
          </div>

          <!-- 综合评分 -->
          <div class="metric-box">
            <div class="m-top">
              <span class="m-label">综合评分</span>
            </div>
            <div class="m-val text-cyan">
              {{ effectData.comprehensiveScore.toFixed(0) }}<span class="m-unit">分</span>
            </div>
            <div class="m-progress">
              <div 
                class="m-fill bg-cyan" 
                :style="{ width: Math.min(effectData.comprehensiveScore, 100) + '%' }"
              ></div>
            </div>
          </div>

          <!-- 打板成功率 -->
          <div class="metric-box">
            <div class="m-top">
              <span class="m-label">打板成功率</span>
            </div>
            <div class="m-val text-green">
              {{ effectData.successRate.toFixed(1) }}<span class="m-unit">%</span>
            </div>
            <div class="m-progress">
              <div 
                class="m-fill bg-green" 
                :style="{ width: Math.min(effectData.successRate, 100) + '%' }"
              ></div>
            </div>
          </div>
        </div>

        <!-- 效应状态光带与盘口监控 -->
        <div class="effect-level-row">
          <div class="level-tag" :class="getEffectLevelClass()">
            <span class="level-indicator-dot"></span>
            {{ getEffectLevel() }} · {{ getRiskLevel() }}风险
          </div>
          <div class="secondary-metrics">
            <div class="sec-chip">
              <span class="s-label">跌停</span>
              <span class="s-val green">{{ sentimentData.limitDownCount }}</span>
            </div>
            <div class="sec-chip">
              <span class="s-label">大跌(&lt;-5%)</span>
              <span class="s-val green">{{ sentimentData.down5Count }}</span>
            </div>
            <div class="sec-chip">
              <span class="s-label">昨日非一字</span>
              <span class="s-val text-cyan">{{ effectData.nonYiziCount }}</span>
            </div>
          </div>
        </div>

        <!-- 收益/跌幅分布直方图 -->
        <div class="chart-box">
          <div class="chart-title-bar">
            <span class="chart-title">
              {{ activeTab === 'makeMoney' ? '今日涨停板收益分布 (0% 及以上)' : '今日跌幅分布 (0% 及以下)' }}
            </span>
          </div>
          <div ref="chartRef" class="echart-container"></div>
        </div>

        <!-- AI 智能研判舱 -->
        <div class="ai-analysis-box">
          <div class="ai-chip-badge">
            <el-icon class="ai-icon"><Opportunity /></el-icon>
            <span>AI 研判</span>
          </div>
          <span class="ai-text">{{ aiAnalysisText }}</span>
          <div class="ai-disclaimer">注：以上内容由 AI 自动生成，仅供投研参考，不构成任何投资建议。</div>
        </div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick, inject } from 'vue'
import { DataAnalysis, Opportunity } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import {
  getChartFontSize,
  onChartThemeChange,
  hasChartContainerSize,
  observeChartContainer,
} from '@/utils/chartTheme'
import { getLimitBoardEffectData, getLimitBoardEffectDataFromDB } from '@/api/limitBoard'
import { getSentimentData, getSentimentDataFromDB } from '@/api/sentiment'
import { useDataSource } from '@/components/common/DataSourceMixin.js'
import ChartTitleTip from './ChartTitleTip.vue'
import CardRefreshControl from './CardRefreshControl.vue'
import CardRefreshOverlay from './CardRefreshOverlay.vue'
import { useCardRefresh } from '@/composables/useCardRefresh'
import { AI_BRIEF_PENDING_TEXT, DASHBOARD_AI_BRIEF_KEY, pickCardAiBrief } from './dashboardAiBrief'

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
const chartLoading = ref(false)
const activeTab = ref('makeMoney')

// refs
const chartRef = ref(null)
let chartInstance = null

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

// === 状态与风险逻辑 ===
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

const formatPercent = (v) => {
  if (v == null || isNaN(v)) return '0.00%'
  return v > 0 ? `+${v.toFixed(2)}%` : `${v.toFixed(2)}%`
}

const aiAnalysisText = computed(() => pickCardAiBrief(dashboardAiBrief, 'limitBoardEffect') || AI_BRIEF_PENDING_TEXT)

// === ECharts 初始化与渲染 ===
function initChart() {
  if (!chartRef.value) return false
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = null
  }
  if (!hasChartContainerSize(chartRef.value)) return false
  chartInstance = echarts.init(chartRef.value)
  const isDark = document.documentElement.getAttribute('data-theme') !== 'minimal'
  
  const isMake = activeTab.value === 'makeMoney'
  const xAxisData = isMake 
    ? ['0%', '2%', '4%', '6%', '8%', '10%']
    : ['-10%', '-8%', '-6%', '-4%', '-2%', '0%']

  chartInstance.setOption({
    animation: true,
    animationDuration: 600,
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'shadow',
        shadowStyle: {
          color: isDark ? 'rgba(0, 240, 255, 0.08)' : 'rgba(0, 0, 0, 0.04)'
        }
      },
      backgroundColor: isDark ? 'rgba(10, 20, 38, 0.92)' : 'rgba(255, 255, 255, 0.96)',
      borderColor: isDark ? 'rgba(0, 240, 255, 0.35)' : 'rgba(0, 0, 0, 0.08)',
      borderWidth: 1,
      padding: [10, 14],
      textStyle: { color: isDark ? '#E2E8F0' : '#1F2937', fontSize: 12 },
      extraCssText: isDark
        ? 'box-shadow: 0 8px 24px rgba(0, 240, 255, 0.18); backdrop-filter: blur(10px); border-radius: 8px;'
        : 'box-shadow: 0 4px 16px rgba(0, 0, 0, 0.1); border-radius: 8px;',
      formatter: (params) => {
        if (!params || !params.length) return ''
        const p = params[0]
        const count = p.value !== undefined ? p.value : 0
        const color = isMake ? '#FF4D4F' : '#00E676'
        return `
          <div style="padding:2px 0;">
            <div style="font-weight:600;font-size:13px;margin-bottom:6px;color:${isDark ? '#00F0FF' : '#2563EB'};">
              收益区间: ${p.axisValue}
            </div>
            <div style="display:flex;justify-content:space-between;gap:18px;">
              <span style="color:${isDark ? '#94A3B8' : '#64748B'};">股票只数:</span>
              <span style="font-weight:bold;font-family: var(--font-family-sans); font-variant-numeric: tabular-nums;color:${color};">${count} 只</span>
            </div>
          </div>`
      }
    },
    grid: {
      left: 12,
      right: 12,
      top: 24,
      bottom: 24,
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: xAxisData,
      axisLine: {
        show: true,
        lineStyle: {
          color: isDark ? 'rgba(0, 240, 255, 0.2)' : 'rgba(0, 0, 0, 0.12)'
        }
      },
      axisTick: { show: false },
      axisLabel: {
        color: isDark ? 'rgba(255, 255, 255, 0.7)' : '#6B7280',
        fontSize: getChartFontSize('axis'),
        interval: 0
      }
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      splitNumber: 3,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: {
        color: isDark ? 'rgba(255, 255, 255, 0.55)' : '#6B7280',
        fontSize: getChartFontSize('axis'),
      },
      splitLine: {
        lineStyle: {
          color: isDark ? 'rgba(255, 255, 255, 0.06)' : 'rgba(0, 0, 0, 0.05)',
          type: 'dashed'
        }
      }
    },
    series: [
      {
        type: 'bar',
        data: [],
        barWidth: '38%',
        showBackground: true,
        backgroundStyle: {
          color: isDark ? 'rgba(255, 255, 255, 0.02)' : 'rgba(0, 0, 0, 0.02)',
          borderRadius: [4, 4, 0, 0]
        },
        itemStyle: {
          borderRadius: [4, 4, 0, 0],
          color: (p) => {
            if (isMake) {
              const makeGradients = [
                new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(255, 122, 69, 0.5)' }, { offset: 1, color: 'rgba(255, 122, 69, 0.1)' }]),
                new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(255, 100, 70, 0.7)' }, { offset: 1, color: 'rgba(255, 100, 70, 0.15)' }]),
                new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(255, 77, 79, 0.85)' }, { offset: 1, color: 'rgba(255, 77, 79, 0.2)' }]),
                new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: '#FF4D4F' }, { offset: 1, color: 'rgba(255, 77, 79, 0.25)' }]),
                new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: '#F5222D' }, { offset: 1, color: 'rgba(245, 34, 45, 0.3)' }]),
                new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: '#CF1322' }, { offset: 1, color: 'rgba(207, 19, 34, 0.35)' }])
              ]
              return makeGradients[p.dataIndex] || makeGradients[3]
            } else {
              const loseGradients = [
                new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: '#00805A' }, { offset: 1, color: 'rgba(0, 128, 90, 0.35)' }]),
                new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: '#00A870' }, { offset: 1, color: 'rgba(0, 168, 112, 0.3)' }]),
                new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: '#00E676' }, { offset: 1, color: 'rgba(0, 230, 118, 0.25)' }]),
                new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(0, 230, 118, 0.85)' }, { offset: 1, color: 'rgba(0, 230, 118, 0.2)' }]),
                new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(0, 230, 118, 0.65)' }, { offset: 1, color: 'rgba(0, 230, 118, 0.15)' }]),
                new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(0, 230, 118, 0.45)' }, { offset: 1, color: 'rgba(0, 230, 118, 0.1)' }])
              ]
              return loseGradients[p.dataIndex] || loseGradients[2]
            }
          }
        },
        label: {
          show: true,
          position: 'top',
          formatter: (p) => p.value > 0 ? p.value : '',
          color: isDark ? '#E2E8F0' : '#1F2937',
          fontWeight: 'bold',
          fontSize: 11
        }
      }
    ]
  })
  return true
}

function updateCharts() {
  if (!chartInstance && !initChart()) return
  const d = effectData.value.distribution
  const seriesData = activeTab.value === 'makeMoney'
    ? [d.flat, d.up2, d.up4, d.up6, d.up8, d.up10]
    : [d.down10, d.down8, d.down6, d.down4, d.down2, d.flat]
  chartInstance.setOption({ series: [{ data: seriesData }] })
}

async function fetchData(silent = false) {
  chartLoading.value = !silent
  try {
    const p1 = fetchWithFallback(
      () => getLimitBoardEffectData({ t: Date.now() }),
      () => getLimitBoardEffectDataFromDB({ t: Date.now() }),
      (data) => {
        effectData.value = {
          successRate: data.successRate || 0,
          profitRate: data.profitRate || 0,
          comprehensiveScore: data.comprehensiveScore || 0,
          nonYiziCount: data.nonYiziCount || 0,
          distribution: {
            down10: data.distDown10 || 0,
            down8: data.distDown8 || 0,
            down6: data.distDown6 || 0,
            down4: data.distDown4 || 0,
            down2: data.distDown2 || 0,
            flat: data.distFlat || 0,
            up2: data.distUp2 || 0,
            up4: data.distUp4 || 0,
            up6: data.distUp6 || 0,
            up8: data.distUp8 || 0,
            up10: data.distUp10 || 0
          }
        }
      },
      { showLoading: !silent }
    )
    
    const p2 = fetchWithFallback(
      () => getSentimentData({ t: Date.now() }),
      () => getSentimentDataFromDB({ t: Date.now() }),
      (data) => {
        sentimentData.value = {
          limitDownCount: data.limitDownCount || 0,
          bombRate: data.bombRate || 0,
          down5Count: data.down5Count || 0,
          timeseriesData: data.timeseriesData || []
        }
      },
      { showLoading: !silent }
    )

    await Promise.all([p1, p2])
    updateCharts()
  } finally {
    chartLoading.value = false
  }
}

async function handleRefresh() {
  await triggerManualRefresh(() => fetchData(false))
}

async function refreshData(silent = false) {
  await runExposedRefresh(silent, (isSilent) => fetchData(isSilent))
}

function switchTab(tab) {
  if (activeTab.value === tab) return
  activeTab.value = tab
  nextTick(() => {
    initChart()
    updateCharts()
  })
}

function handleResize() {
  chartInstance?.resize()
}

let removeThemeListener = null
let cleanupChartObserver = null
onMounted(async () => {
  await nextTick()
  cleanupChartObserver = observeChartContainer(chartRef, {
    onEnsure: () => {
      if (chartInstance) return false
      if (!initChart()) return false
      updateCharts()
      return true
    },
    onResize: handleResize,
  })
  removeThemeListener = onChartThemeChange(() => {
    if (initChart()) {
      updateCharts()
    }
  })
})

onUnmounted(() => {
  removeThemeListener?.()
  cleanupChartObserver?.()
  chartInstance?.dispose()
})

defineExpose({ refreshData })
</script>

<style scoped>
.effect-card {
  height: 100%;
  min-height: 0;
  border-radius: 8px;
  border: 1px solid var(--border-color-light);
  background: var(--card-bg, #ffffff);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  overflow: hidden;
}

html.dark .effect-card {
  border-color: rgba(0, 240, 255, 0.15);
  background: linear-gradient(180deg, rgba(15, 23, 42, 0.85) 0%, rgba(10, 15, 30, 0.95) 100%);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
}

.effect-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 25px rgba(0, 0, 0, 0.08);
}

html.dark .effect-card:hover {
  box-shadow: 0 8px 30px rgba(0, 240, 255, 0.12);
  border-color: rgba(0, 240, 255, 0.3);
}

.card-inner {
  display: flex;
  flex-direction: column;
  position: relative;
  flex: 1;
}

/* Header & Tabs */
.card-header-modern {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.icon-halo {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 6px;
  background: rgba(0, 240, 255, 0.1);
  border: 1px solid rgba(0, 240, 255, 0.25);
}

.card-title {
  font-size: var(--dash-card-title, 15px);
  font-weight: 600;
  color: var(--text-color-primary);
  letter-spacing: 0.5px;
}

.live-tag {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 10px;
  background: rgba(0, 240, 255, 0.08);
  color: #00F0FF;
  border: 1px solid rgba(0, 240, 255, 0.2);
}

html[data-theme="minimal"] .live-tag {
  background: rgba(59, 113, 255, 0.08);
  color: #2563EB;
  border-color: rgba(59, 113, 255, 0.2);
}

.pulse-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #00F0FF;
  box-shadow: 0 0 6px #00F0FF;
  animation: pulse-glow 1.8s infinite;
}

html[data-theme="minimal"] .pulse-dot {
  background: #2563EB;
  box-shadow: 0 0 6px #2563EB;
}

@keyframes pulse-glow {
  0% { transform: scale(0.9); opacity: 0.6; }
  50% { transform: scale(1.3); opacity: 1; box-shadow: 0 0 10px #00F0FF; }
  100% { transform: scale(0.9); opacity: 0.6; }
}

.header-right-wrapper {
  display: flex;
  align-items: center;
  gap: 12px;
}

/* 胶囊滑动切换器 */
.tab-switcher {
  position: relative;
  display: flex;
  background: var(--dash-box-bg, rgba(255, 255, 255, 0.05));
  border: 1px solid var(--border-color-lighter, rgba(255, 255, 255, 0.08));
  border-radius: 20px;
  padding: 3px;
  gap: 4px;
}

.tab-item {
  padding: 3px 12px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  border-radius: 16px;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  z-index: 2;
  color: var(--text-color-secondary, #94A3B8);
  user-select: none;
}

.tab-item.active {
  color: #FFFFFF;
}

html.dark .tab-item.active {
  color: #FFFFFF;
}

.tab-slider {
  position: absolute;
  top: 3px;
  bottom: 3px;
  width: calc(50% - 5px);
  border-radius: 16px;
  transition: transform 0.35s cubic-bezier(0.4, 0, 0.2, 1), background 0.35s ease;
  z-index: 1;
}

.slider-makeMoney {
  transform: translateX(0);
  background: linear-gradient(135deg, #FF4D4F 0%, #F5222D 100%);
  box-shadow: 0 0 10px rgba(255, 77, 79, 0.4);
}

.slider-loseMoney {
  transform: translateX(calc(100% + 4px));
  background: linear-gradient(135deg, #00E676 0%, #00A870 100%);
  box-shadow: 0 0 10px rgba(0, 230, 118, 0.4);
}

.header-right {
  display: flex;
  align-items: center;
}

.refresh-btn {
  border: none;
  background: transparent;
  color: var(--text-color-secondary);
}

.refresh-btn:hover {
  background-color: transparent;
  color: var(--dash-link, #00F0FF);
}

@media (min-width: 1401px) and (max-width: 1580px) {
  .card-header-modern {
    flex-wrap: nowrap;
    gap: 8px;
  }

  .header-left {
    gap: 6px;
    min-width: 0;
  }

  .card-title {
    white-space: nowrap;
  }

  .header-right-wrapper {
    gap: 8px;
    flex-shrink: 0;
  }

  .tab-item {
    padding: 3px 9px;
    white-space: nowrap;
  }
}

.card-content {
  flex: 1;
  display: flex;
  flex-direction: column;
}

/* ================= 核心四联指标 HUD ================= */
.metrics-row {
  display: flex;
  gap: 10px;
  margin-bottom: 12px;
}

.metric-box {
  flex: 1;
  background: var(--dash-metric-bg, rgba(255, 255, 255, 0.03));
  border: 1px solid var(--border-color-lighter, rgba(255, 255, 255, 0.06));
  border-radius: 8px;
  padding: 10px 12px;
  display: flex;
  flex-direction: column;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
}

html.dark .metric-box {
  background: linear-gradient(135deg, rgba(255, 255, 255, 0.04) 0%, rgba(255, 255, 255, 0.01) 100%);
}

.metric-box:hover {
  transform: translateY(-1px);
  border-color: rgba(0, 240, 255, 0.3);
}

.m-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 4px;
}

.m-label {
  font-size: 11px;
  color: var(--text-color-secondary, #94A3B8);
}

.m-val {
  font-size: 20px;
  font-weight: 800;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  line-height: 1;
  margin-bottom: 8px;
}

.m-unit {
  font-size: 12px;
  margin-left: 2px;
  font-weight: 600;
}

.text-amber { color: #FFB800; text-shadow: 0 0 8px rgba(255, 184, 0, 0.3); }
.text-red { color: #FF4D4F; text-shadow: 0 0 8px rgba(255, 77, 79, 0.3); }
.text-cyan { color: #00F0FF; text-shadow: 0 0 8px rgba(0, 240, 255, 0.3); }
.text-green { color: #00E676; text-shadow: 0 0 8px rgba(0, 230, 118, 0.3); }

.m-progress {
  width: 100%;
  height: 4px;
  background-color: rgba(255, 255, 255, 0.06);
  border-radius: 2px;
  overflow: hidden;
}

html[data-theme="minimal"] .m-progress {
  background-color: rgba(0, 0, 0, 0.06);
}

.m-fill {
  height: 100%;
  border-radius: 2px;
  transition: width 0.8s cubic-bezier(0.4, 0, 0.2, 1);
}

.bg-amber { background: linear-gradient(90deg, #FADB14, #FFB800); box-shadow: 0 0 6px #FFB800; }
.bg-red { background: linear-gradient(90deg, #FF7A45, #FF4D4F); box-shadow: 0 0 6px #FF4D4F; }
.bg-cyan { background: linear-gradient(90deg, #00F0FF, #3B82F6); box-shadow: 0 0 6px #00F0FF; }
.bg-green { background: linear-gradient(90deg, #00E676, #00A870); box-shadow: 0 0 6px #00E676; }

/* ================= 状态光带与盘口监控 ================= */
.effect-level-row {
  background-color: var(--dash-box-bg, rgba(255, 255, 255, 0.03));
  border: 1px solid var(--border-color-lighter, rgba(255, 255, 255, 0.06));
  border-radius: 8px;
  padding: 8px 14px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 14px;
  flex-wrap: wrap;
  gap: 8px;
}

.level-tag {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  padding: 3px 10px;
  border-radius: 6px;
  font-weight: 600;
}

.level-indicator-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
}

.level-danger {
  background-color: rgba(255, 77, 79, 0.12);
  color: #FF4D4F;
  border: 1px solid rgba(255, 77, 79, 0.3);
}
.level-danger .level-indicator-dot { background: #FF4D4F; box-shadow: 0 0 6px #FF4D4F; }

.level-warn {
  background-color: rgba(250, 219, 20, 0.12);
  color: #FADB14;
  border: 1px solid rgba(250, 219, 20, 0.3);
}
.level-warn .level-indicator-dot { background: #FADB14; box-shadow: 0 0 6px #FADB14; }

.level-safe {
  background-color: rgba(0, 230, 118, 0.12);
  color: #00E676;
  border: 1px solid rgba(0, 230, 118, 0.3);
}
.level-safe .level-indicator-dot { background: #00E676; box-shadow: 0 0 6px #00E676; }

.secondary-metrics {
  display: flex;
  align-items: center;
  gap: 8px;
}

.sec-chip {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  background: rgba(255, 255, 255, 0.04);
  padding: 2px 8px;
  border-radius: 4px;
  border: 1px solid rgba(255, 255, 255, 0.06);
}

html[data-theme="minimal"] .sec-chip {
  background: rgba(0, 0, 0, 0.03);
  border-color: rgba(0, 0, 0, 0.06);
}

.s-label {
  color: var(--text-color-secondary, #94A3B8);
}

.s-val {
  font-weight: 700;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.s-val.green { color: #00E676; }

/* ================= 图表区域 ================= */
.chart-box {
  flex: none;
  height: 256px;
  display: flex;
  flex-direction: column;
  margin-bottom: 12px;
  overflow: hidden;
}

.chart-title-bar {
  display: flex;
  justify-content: center;
  align-items: center;
  margin-bottom: 4px;
  flex-shrink: 0;
}

.chart-title {
  font-size: 12px;
  color: var(--text-color-secondary, #94A3B8);
  font-weight: 600;
  letter-spacing: 0.3px;
}

.echart-container {
  flex: 1;
  width: 100%;
  min-height: 0;
  overflow: hidden;
}

/* ================= AI 研判舱 ================= */
.ai-disclaimer {
  flex-basis: 100%;
  font-size: 11px;
  line-height: 1.4;
  color: var(--dash-text-muted, var(--el-text-color-secondary));
}
.ai-analysis-box {
  background: var(--dash-ai-bg, rgba(0, 240, 255, 0.03));
  border-radius: 8px;
  padding: 10px 14px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
  border: 1px solid var(--border-color-lighter, rgba(0, 240, 255, 0.15));
  margin-top: auto;
  flex-shrink: 0;
}

html.dark .ai-analysis-box {
  background: linear-gradient(90deg, rgba(0, 240, 255, 0.06) 0%, rgba(59, 130, 246, 0.02) 100%);
  border-color: rgba(0, 240, 255, 0.2);
}

.ai-chip-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 6px;
  background: rgba(0, 240, 255, 0.15);
  color: #00F0FF;
  border: 1px solid rgba(0, 240, 255, 0.3);
  white-space: nowrap;
}

html[data-theme="minimal"] .ai-chip-badge {
  background: rgba(59, 113, 255, 0.1);
  color: #2563EB;
  border-color: rgba(59, 113, 255, 0.25);
}

.ai-icon {
  font-size: 13px;
}

.ai-text {
  font-size: 12px;
  color: var(--text-color-primary, #E2E8F0);
  line-height: 1.4;
  letter-spacing: 0.2px;
}

/* 响应式适配 */
@media (max-width: 768px) {
  .metrics-row {
    flex-wrap: wrap;
  }
  
  .metric-box {
    flex: 1 1 calc(50% - 5px);
  }
  
  .effect-level-row {
    flex-direction: column;
    align-items: flex-start;
  }
  
  .secondary-metrics {
    width: 100%;
    justify-content: space-between;
  }
}
</style>

