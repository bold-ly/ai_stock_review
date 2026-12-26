<template>
  <el-card class="distribution-card" shadow="hover" :body-style="{ padding: '20px' }">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <div class="icon-halo">
            <el-icon style="color: var(--el-color-primary)" :size="18"><Histogram /></el-icon>
          </div>
          <span class="card-title">市场涨跌</span>
          <ChartTitleTip
            label="市场涨跌"
            text="统计全市场个股按涨跌幅分档的家数分布。红柱集中偏右侧代表普涨赚钱效应较好，绿柱集中偏左侧则偏弱势调整。"
          />
          <span class="live-tag">
            <span class="pulse-dot"></span>
            涨跌全景
          </span>
        </div>
        <div class="header-right">
          <CardRefreshControl
            :loading="buttonLoading"
            :status="refreshStatus"
            :updated-at="lastUpdatedAt"
            title="刷新市场涨跌"
            @refresh="handleRefresh"
          />
          <el-button type="primary" link size="small" @click="viewDetails" class="detail-link">
            市场分析 >
          </el-button>
        </div>
      </div>
    </template>

    <div class="card-content">
      <CardRefreshOverlay :visible="overlayLoading" />
      <!-- 汇总数据 HUD 与多空能量条 -->
      <div class="summary-hud-wrapper">
        <div class="summary-stats-container">
          <!-- 上涨 -->
          <div class="stat-item stat-up">
            <div class="stat-top">
              <span class="stat-label">上涨家数</span>
              <span class="trend-icon">▲</span>
            </div>
            <div class="stat-value positive">{{ formattedTotalUp }}</div>
            <div class="stat-badge positive-badge">
              占比 {{ distributionData.upRatio.toFixed(1) }}%
            </div>
          </div>

          <div class="stat-divider"></div>

          <!-- 平盘 -->
          <div class="stat-item stat-flat">
            <div class="stat-top">
              <span class="stat-label">平盘/停牌</span>
              <span class="trend-icon">■</span>
            </div>
            <div class="stat-value neutral">{{ formattedTotalFlat }}</div>
            <div class="stat-badge neutral-badge">
              占比 {{ distributionData.flatRatio.toFixed(1) }}%
            </div>
          </div>

          <div class="stat-divider"></div>

          <!-- 下跌 -->
          <div class="stat-item stat-down">
            <div class="stat-top">
              <span class="stat-label">下跌家数</span>
              <span class="trend-icon">▼</span>
            </div>
            <div class="stat-value negative">{{ formattedTotalDown }}</div>
            <div class="stat-badge negative-badge">
              占比 {{ distributionData.downRatio.toFixed(1) }}%
            </div>
          </div>
        </div>

        <!-- 市场多空激光能量条 (Laser Energy Bar) -->
        <div class="energy-bar-track">
          <div 
            class="energy-bar-fill fill-up" 
            :style="{ width: `${distributionData.upRatio}%` }"
            title="上涨占比"
          ></div>
          <div 
            class="energy-bar-fill fill-flat" 
            :style="{ width: `${distributionData.flatRatio}%` }"
            title="平盘占比"
          ></div>
          <div 
            class="energy-bar-fill fill-down" 
            :style="{ width: `${distributionData.downRatio}%` }"
            title="下跌占比"
          ></div>
        </div>
      </div>

      <!-- 九档极光分布柱状图 -->
      <div class="chart-container">
        <div ref="chartRef" class="distribution-chart"></div>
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
  </el-card>
</template>

<script setup>
import { ref, shallowRef, computed, onMounted, onUnmounted, nextTick, inject } from 'vue'
import { Histogram, Opportunity } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import * as echarts from 'echarts'
import {
  getChartFontSize,
  onChartThemeChange,
  hasChartContainerSize,
  observeChartContainer,
} from '@/utils/chartTheme'
import { getDistributionData, getDistributionDataFromDB } from '@/api/distribution'
import { useDataSource } from '@/components/common/DataSourceMixin.js'
import ChartTitleTip from './ChartTitleTip.vue'
import CardRefreshControl from './CardRefreshControl.vue'
import CardRefreshOverlay from './CardRefreshOverlay.vue'
import { useCardRefresh } from '@/composables/useCardRefresh'
import { useTabs } from '@/composables/useTabs'
import { AI_BRIEF_PENDING_TEXT, DASHBOARD_AI_BRIEF_KEY, pickCardAiBrief } from './dashboardAiBrief'

const dashboardAiBrief = inject(DASHBOARD_AI_BRIEF_KEY, null)

const router = useRouter()
const { addTab } = useTabs()

// 使用数据源混入
const { loading, fetchWithFallback } = useDataSource()
const {
  buttonLoading,
  overlayLoading,
  refreshStatus,
  lastUpdatedAt,
  triggerManualRefresh,
  runExposedRefresh,
} = useCardRefresh({ externalLoading: loading })

// 图表相关
const chartRef = ref(null)
const chartInstance = shallowRef(null)

const distributionData = ref({
  limitDown: 0,
  down5ToLimit: 0,
  down1To5: 0,
  down0To1: 0,
  flat: 0,
  up0To1: 0,
  up1To5: 0,
  up5ToLimit: 0,
  limitUp: 0,
  totalUp: 0,
  totalDown: 0,
  totalFlat: 0,
  upRatio: 0,
  downRatio: 0,
  flatRatio: 0,
  totalStocks: 0
})

const formattedTotalUp = computed(() => Number(distributionData.value.totalUp || 0).toLocaleString())
const formattedTotalDown = computed(() => Number(distributionData.value.totalDown || 0).toLocaleString())
const formattedTotalFlat = computed(() => Number(distributionData.value.totalFlat || 0).toLocaleString())

const aiAnalysisText = computed(() => pickCardAiBrief(dashboardAiBrief, 'distribution') || AI_BRIEF_PENDING_TEXT)

// 初始化图表
const initChart = () => {
  if (!chartRef.value) return false

  if (chartInstance.value) {
    chartInstance.value.dispose()
    chartInstance.value = null
  }
  if (!hasChartContainerSize(chartRef.value)) return false
  chartInstance.value = echarts.init(chartRef.value)
  
  const isDark = document.documentElement.getAttribute('data-theme') !== 'minimal'

  const option = {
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
        if (!params || params.length === 0) return ''
        const point = params[0]
        const total = Number(distributionData.value.totalStocks || 0)
        const val = Number(point.value || 0)
        const pct = total > 0 ? ((val / total) * 100).toFixed(1) : '0.0'
        const color = point.dataIndex < 4 ? '#FF4D4F' : (point.dataIndex === 4 ? '#94A3B8' : '#00E676')

        return `
          <div style="padding:2px 0;">
            <div style="font-weight:600;font-size:13px;margin-bottom:6px;color:${isDark ? '#00F0FF' : '#2563EB'};">
              ${point.axisValue}
            </div>
            <div style="display:flex;justify-content:space-between;gap:18px;margin-bottom:3px;">
              <span style="color:${isDark ? '#94A3B8' : '#64748B'};">股票数量:</span>
              <span style="font-weight:bold;font-family: var(--font-family-sans); font-variant-numeric: tabular-nums;color:${color};">${val} 家</span>
            </div>
            <div style="display:flex;justify-content:space-between;gap:18px;">
              <span style="color:${isDark ? '#94A3B8' : '#64748B'};">市场占比:</span>
              <span style="font-weight:bold;font-family: var(--font-family-sans); font-variant-numeric: tabular-nums;color:${isDark ? '#E2E8F0' : '#1F2937'};">${pct}%</span>
            </div>
          </div>`
      }
    },
    grid: {
      left: 8,
      right: 8,
      top: 24,
      bottom: 28,
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: ['涨停', '涨停-5%', '5%-1%', '1%-0%', '平盘', '0%-1%', '1%-5%', '5%-跌停', '跌停'],
      axisLine: {
        show: true,
        lineStyle: {
          color: isDark ? 'rgba(0, 240, 255, 0.15)' : 'rgba(0, 0, 0, 0.1)'
        }
      },
      axisTick: { show: false },
      axisLabel: {
        fontSize: getChartFontSize('axis') - 1,
        interval: 0,
        margin: 10,
        formatter: (value, index) => {
          const style = index < 4 ? 'up' : (index === 4 ? 'flat' : 'down')
          return `{${style}|${value}}`
        },
        rich: {
          up: {
            color: isDark ? '#FF7A45' : '#E11B1B',
            fontWeight: 600,
            fontSize: 12
          },
          flat: {
            color: isDark ? '#94A3B8' : '#6B7280',
            fontWeight: 600,
            fontSize: 12
          },
          down: {
            color: isDark ? '#00E676' : '#00805A',
            fontWeight: 600,
            fontSize: 12
          }
        }
      }
    },
    yAxis: {
      type: 'value',
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: {
        color: isDark ? 'rgba(255, 255, 255, 0.5)' : '#6B7280',
        fontSize: getChartFontSize('axis') - 2,
      },
      splitLine: {
        show: true,
        lineStyle: {
          color: isDark ? 'rgba(255, 255, 255, 0.05)' : 'rgba(0, 0, 0, 0.04)',
          type: 'dashed'
        }
      }
    },
    series: [{
      type: 'bar',
      data: [],
      barWidth: '42%',
      showBackground: true,
      backgroundStyle: {
        color: isDark ? 'rgba(255, 255, 255, 0.02)' : 'rgba(0, 0, 0, 0.02)',
        borderRadius: [4, 4, 0, 0]
      },
      itemStyle: {
        borderRadius: [4, 4, 0, 0],
        color: (params) => {
          const index = params.dataIndex
          // 9 阶极光发光渐变
          const gradientColors = [
            // 涨停 (烈焰极光红)
            new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: '#FF4D4F' }, { offset: 1, color: 'rgba(255, 77, 79, 0.25)' }]),
            // 涨停-5%
            new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: '#FF7A45' }, { offset: 1, color: 'rgba(255, 122, 69, 0.2)' }]),
            // 5%-1%
            new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(255, 120, 100, 0.9)' }, { offset: 1, color: 'rgba(255, 120, 100, 0.15)' }]),
            // 1%-0%
            new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(255, 140, 120, 0.75)' }, { offset: 1, color: 'rgba(255, 140, 120, 0.1)' }]),
            // 平盘 (赛博中性灰蓝)
            new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: '#94A3B8' }, { offset: 1, color: 'rgba(148, 163, 184, 0.15)' }]),
            // 0%-1% (薄荷浅绿)
            new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(0, 230, 118, 0.75)' }, { offset: 1, color: 'rgba(0, 230, 118, 0.1)' }]),
            // 1%-5%
            new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: 'rgba(0, 230, 118, 0.9)' }, { offset: 1, color: 'rgba(0, 230, 118, 0.15)' }]),
            // 5%-跌停
            new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: '#00A870' }, { offset: 1, color: 'rgba(0, 168, 112, 0.2)' }]),
            // 跌停 (极光翠绿)
            new echarts.graphic.LinearGradient(0, 0, 0, 1, [{ offset: 0, color: '#00E676' }, { offset: 1, color: 'rgba(0, 230, 118, 0.3)' }])
          ]
          return gradientColors[index] || gradientColors[4]
        }
      },
      label: {
        show: true,
        position: 'top',
        formatter: (params) => params.value > 0 ? params.value : '',
        fontSize: 12,
        fontWeight: 'bold',
        color: (params) => {
          const index = params.dataIndex
          if (index < 4) return '#FF4D4F'
          if (index === 4) return isDark ? '#94A3B8' : '#6B7280'
          return '#00E676'
        }
      }
    }]
  }

  chartInstance.value.setOption(option)
  return true
}

// 更新图表数据
const updateChart = (data) => {
  if (!chartInstance.value && !initChart()) return

  // 严格按照顺序：涨停 -> 跌停，从左到右
  const chartData = [
    data.limitUp || 0,        // 涨停
    data.up5ToLimit || 0,     // 涨停-5%
    data.up1To5 || 0,         // 5%-1%
    data.up0To1 || 0,         // 1%-0%
    data.flat || 0,           // 平盘
    data.down0To1 || 0,       // 0%-1%
    data.down1To5 || 0,       // 1%-5%
    data.down5ToLimit || 0,   // 5%-跌停
    data.limitDown || 0       // 跌停
  ]

  chartInstance.value.setOption({
    series: [{ data: chartData }]
  })
  requestAnimationFrame(() => chartInstance.value?.resize())
}

// 获取数据
const fetchData = async (silent = false) => {
  const processDistributionData = (data) => {
    distributionData.value = {
      limitDown: data.limitDown || data.limit_down || 0,
      down5ToLimit: data.down5ToLimit || data.down_5_to_limit || 0,
      down1To5: data.down1To5 || data.down_1_to_5 || 0,
      down0To1: data.down0To1 || data.down_0_to_1 || 0,
      flat: data.flat || 0,
      up0To1: data.up0To1 || data.up_0_to_1 || 0,
      up1To5: data.up1To5 || data.up_1_to_5 || 0,
      up5ToLimit: data.up5ToLimit || data.up_5_to_limit || 0,
      limitUp: data.limitUp || data.limit_up || 0,
      totalUp: data.totalUp || data.total_up || 0,
      totalDown: data.totalDown || data.total_down || 0,
      totalFlat: data.totalFlat || data.total_flat || 0,
      upRatio: data.upRatio || data.up_ratio || 0,
      downRatio: data.downRatio || data.down_ratio || 0,
      flatRatio: data.flatRatio || data.flat_ratio || 0,
      totalStocks: data.totalStocks || data.total_stocks || 0
    }
    
    updateChart(distributionData.value)
    return distributionData.value
  }
  
  return await fetchWithFallback(
    () => getDistributionData({ t: Date.now() }),
    () => getDistributionDataFromDB({ t: Date.now() }),
    processDistributionData,
    { showLoading: !silent }
  )
}

const viewDetails = () => {
  addTab({ path: '/market-analysis', meta: { title: '市场分析' } })
  router.push('/market-analysis')
}

const handleRefresh = async () => {
  await triggerManualRefresh(() => fetchData(false))
}

// 刷新数据（供父组件调用）
const refreshData = async (silent = false) => {
  await runExposedRefresh(silent, (isSilent) => fetchData(isSilent))
}

// 响应式处理
const handleResize = () => {
  if (chartInstance.value) {
    chartInstance.value.resize()
  }
}

const ensureAndReplayChart = () => {
  if (chartInstance.value) return false
  if (!initChart()) return false
  if (distributionData.value.totalStocks > 0) {
    updateChart(distributionData.value)
  }
  return true
}

const handleThemeChange = () => {
  if (!initChart()) return
  if (distributionData.value.totalStocks > 0) {
    updateChart(distributionData.value)
  }
}

let removeThemeListener = null
let cleanupChartObserver = null

// 生命周期
onMounted(async () => {
  await nextTick()
  cleanupChartObserver = observeChartContainer(chartRef, {
    onEnsure: ensureAndReplayChart,
    onResize: handleResize,
  })
  removeThemeListener = onChartThemeChange(handleThemeChange)
})

onUnmounted(() => {
  removeThemeListener?.()
  cleanupChartObserver?.()
  if (chartInstance.value) {
    chartInstance.value.dispose()
  }
})

// 暴露方法给父组件
defineExpose({
  refreshData
})
</script>

<style scoped>
.distribution-card {
  height: 100%;
  min-height: 0;
  border-radius: 8px;
  border: 1px solid var(--border-color-light);
  background: var(--card-bg, #ffffff);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

html.dark .distribution-card {
  border-color: rgba(0, 240, 255, 0.15);
  background: linear-gradient(180deg, rgba(15, 23, 42, 0.85) 0%, rgba(10, 15, 30, 0.95) 100%);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
}

.distribution-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 25px rgba(0, 0, 0, 0.08);
}

html.dark .distribution-card:hover {
  box-shadow: 0 8px 30px rgba(0, 240, 255, 0.12);
  border-color: rgba(0, 240, 255, 0.3);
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
  font-size: 12px;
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

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.refresh-btn {
  border: none;
  color: var(--text-color-secondary);
}
.refresh-btn:hover {
  background-color: transparent;
  color: var(--dash-link, #00F0FF);
}

.detail-link {
  font-size: var(--dash-content, 13px);
  color: var(--dash-link, #3B71FF);
}

.card-content {
  position: relative;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

/* ================= 汇总 HUD 与多空能量条 ================= */
.summary-hud-wrapper {
  background: var(--dash-box-bg, rgba(255, 255, 255, 0.03));
  border: 1px solid var(--border-color-lighter, rgba(255, 255, 255, 0.06));
  border-radius: 8px;
  padding: 12px 14px;
  margin-bottom: 14px;
  flex-shrink: 0;
}

.summary-stats-container {
  display: flex;
  justify-content: space-around;
  align-items: center;
  margin-bottom: 10px;
}

.stat-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  flex: 1;
}

.stat-top {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-bottom: 2px;
}

.stat-label {
  font-size: 12px;
  color: var(--text-color-secondary, #94A3B8);
}

.trend-icon {
  font-size: 12px;
}
.stat-up .trend-icon { color: #FF4D4F; }
.stat-flat .trend-icon { color: #94A3B8; }
.stat-down .trend-icon { color: #00E676; }

.stat-value {
  font-size: 24px;
  font-weight: 800;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  line-height: 1.1;
  margin-bottom: 4px;
}

.stat-value.positive {
  color: #FF4D4F;
  text-shadow: 0 0 10px rgba(255, 77, 79, 0.35);
}

.stat-value.negative {
  color: #00E676;
  text-shadow: 0 0 10px rgba(0, 230, 118, 0.35);
}

.stat-value.neutral {
  color: #94A3B8;
}

.stat-badge {
  font-size: 12px;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  font-weight: 600;
  padding: 1px 8px;
  border-radius: 10px;
}

.positive-badge {
  color: #FF4D4F;
  background: rgba(255, 77, 79, 0.12);
  border: 1px solid rgba(255, 77, 79, 0.25);
}

.negative-badge {
  color: #00E676;
  background: rgba(0, 230, 118, 0.12);
  border: 1px solid rgba(0, 230, 118, 0.25);
}

.neutral-badge {
  color: #94A3B8;
  background: rgba(148, 163, 184, 0.12);
  border: 1px solid rgba(148, 163, 184, 0.2);
}

.stat-divider {
  width: 1px;
  height: 38px;
  background: var(--border-color-lighter, rgba(255, 255, 255, 0.08));
}

/* 多空能量激光条 */
.energy-bar-track {
  display: flex;
  width: 100%;
  height: 6px;
  border-radius: 3px;
  background: rgba(0, 0, 0, 0.3);
  overflow: hidden;
  box-shadow: inset 0 1px 2px rgba(0, 0, 0, 0.4);
}

.energy-bar-fill {
  height: 100%;
  transition: width 0.8s cubic-bezier(0.4, 0, 0.2, 1);
}

.fill-up {
  background: linear-gradient(90deg, #FF7A45, #FF4D4F);
  box-shadow: 0 0 8px rgba(255, 77, 79, 0.6);
}

.fill-flat {
  background: #94A3B8;
}

.fill-down {
  background: linear-gradient(90deg, #00A870, #00E676);
  box-shadow: 0 0 8px rgba(0, 230, 118, 0.6);
}

/* ================= 图表区域 ================= */
.chart-container {
  flex: none;
  height: 245px;
  width: 100%;
  margin-bottom: 12px;
  overflow: hidden;
  position: relative;
}

.distribution-chart {
  width: 100%;
  height: 100%;
}

/* ================= AI 研判舱 ================= */
.ai-disclaimer {
  flex-basis: 100%;
  font-size: 12px;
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
  font-size: 12px;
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
  .summary-stats-container {
    flex-wrap: wrap;
    gap: 12px;
  }
  
  .stat-divider {
    display: none;
  }
  
  .stat-item {
    flex: 1 1 30%;
  }
}
</style>

