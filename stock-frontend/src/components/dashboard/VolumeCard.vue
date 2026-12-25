<template>
  <el-card class="volume-card" shadow="hover" :body-style="{ padding: '20px' }">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon color="#3B71FF" :size="18"><Histogram /></el-icon>
          <span class="card-title">市场成交额</span>
          <ChartTitleTip
            label="市场成交额"
            text="展示沪深两市每日总成交金额、5日均量及主力净流入。成交额放大通常代表活跃度升温，缩量则偏向观望。"
          />
        </div>
        <div class="header-right">
          <CardRefreshControl
            :loading="buttonLoading"
            :status="refreshStatus"
            :updated-at="lastUpdatedAt"
            title="刷新市场成交额"
            @refresh="handleRefresh"
          />
          <el-button type="primary" link size="small" @click="viewDetails" class="detail-link">
            资金流向 >
          </el-button>
        </div>
      </div>
    </template>

    <div class="card-content">
      <CardRefreshOverlay :visible="overlayLoading" />
      <!-- 核心数据区 -->
      <div class="volume-stats-container">
        <!-- 左侧：总成交额与变动 -->
        <div class="volume-left">
          <div class="total-volume-block">
            <span class="total-number">{{ formattedTotalVolume }}</span>
            <span class="total-unit">亿</span>
          </div>
          <div class="volume-change-block" :class="volumeChangeClass">
            <span class="change-text">较昨日</span>
            <span class="change-arrow" v-if="Number(volumeData.volumeChange) > 0">↑</span>
            <span class="change-arrow" v-else-if="Number(volumeData.volumeChange) < 0">↓</span>
            <span class="change-val">{{ formattedVolumeChange }}</span>
          </div>
        </div>

        <!-- 右侧：5/10/20日切换与资金流入 -->
        <div class="volume-right">
          <div class="volume-tabs">
            <div 
              v-for="tab in dayTabs" 
              :key="tab.value"
              class="volume-tab-item"
              :class="{ active: selectedDays === tab.value }"
              @click="selectDays(tab.value)"
            >
              {{ tab.label }}
            </div>
          </div>

          <div class="fund-box">
            <div class="fund-label">主力净流入</div>
            <div class="fund-val" :class="Number(volumeData.mainNet) >= 0 ? 'positive' : 'negative'">
              {{ formattedMainNet }}
            </div>
          </div>
        </div>
      </div>

      <!-- 组合图表 -->
      <div class="chart-container">
        <div ref="chartRef" class="volume-chart"></div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, shallowRef, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { Histogram } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import * as echarts from 'echarts'
import {
  chartTooltip,
  chartXAxis,
  chartYAxis,
  chartLegend,
  getChartTheme,
  getChartFontSize,
  chartGrid,
  onChartThemeChange,
  hasChartContainerSize,
  observeChartContainer,
} from '@/utils/chartTheme'
import { getVolumeData, getVolumeDataFromDB } from '@/api/volume'
import { useDataSource } from '@/components/common/DataSourceMixin.js'
import ChartTitleTip from './ChartTitleTip.vue'
import CardRefreshControl from './CardRefreshControl.vue'
import CardRefreshOverlay from './CardRefreshOverlay.vue'
import { useCardRefresh } from '@/composables/useCardRefresh'
import { useTabs } from '@/composables/useTabs'

const router = useRouter()
const { addTab } = useTabs()

// 使用数据源混入
const { dataSourceInfo, loading, getDataSourceType, fetchWithFallback } = useDataSource()
const {
  buttonLoading,
  overlayLoading,
  refreshStatus,
  lastUpdatedAt,
  triggerManualRefresh,
  runExposedRefresh,
} = useCardRefresh({ externalLoading: loading })

// 响应式数据
const chartRef = ref(null)
const chartInstance = shallowRef(null)

const selectedDays = ref(10)
const dayTabs = [
  { label: '5日', value: 5 },
  { label: '10日', value: 10 },
  { label: '20日', value: 20 },
]

const selectDays = (days) => {
  if (selectedDays.value === days) return
  selectedDays.value = days
  updateChart(volumeData.value.trendData, days)
}

const volumeData = ref({
  totalVolume: 0,
  volumeChange: 0,
  volumeChangePct: 0,
  northNet: 0,
  mainNet: 0,
  northTrend: [],
  trendData: []
})

// 计算属性：安全格式化数据，防止后端返回null/undefined/string导致Vue渲染崩溃
const formattedTotalVolume = computed(() => {
  return Number(volumeData.value.totalVolume || 0).toLocaleString()
})

const volumeChangeClass = computed(() => {
  const change = Number(volumeData.value.volumeChange || 0)
  if (change > 0) return 'positive'
  if (change < 0) return 'negative'
  return 'neutral'
})

const formattedVolumeChange = computed(() => {
  const change = Number(volumeData.value.volumeChange || 0)
  const absChange = Math.abs(change).toFixed(0)
  const pct = Number(volumeData.value.volumeChangePct || 0)
  const sign = pct > 0 ? '+' : ''
  return `${absChange}亿 (${sign}${pct.toFixed(1)}%)`
})

const formattedNorthNet = computed(() => {
  let val = Number(volumeData.value.northNet || 0)
  if (Math.abs(val) > 100000) {
    val = val / 100000000
  }
  return `${val > 0 ? '+' : ''}${val.toFixed(1)}亿`
})

const formattedMainNet = computed(() => {
  let val = Number(volumeData.value.mainNet || 0)
  if (Math.abs(val) > 100000) {
    val = val / 100000000
  }
  return `${val > 0 ? '+' : ''}${val.toFixed(1)}亿`
})

// 计算移动平均线 (MA)
const calculateMA = (dayCount, dataList) => {
  const result = []
  for (let i = 0, len = dataList.length; i < len; i++) {
    if (i < dayCount - 1) {
      let sum = 0
      for (let j = 0; j <= i; j++) {
        sum += dataList[j]
      }
      result.push(Number((sum / (i + 1)).toFixed(2)))
      continue
    }
    let sum = 0
    for (let j = 0; j < dayCount; j++) {
      sum += dataList[i - j]
    }
    result.push(Number((sum / dayCount).toFixed(2)))
  }
  return result
}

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
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'shadow',
        shadowStyle: {
          color: isDark
            ? new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: 'rgba(0, 240, 255, 0.15)' },
                { offset: 1, color: 'rgba(0, 100, 255, 0.02)' }
              ])
            : 'rgba(0, 0, 0, 0.04)'
        }
      },
      backgroundColor: isDark ? 'rgba(10, 20, 38, 0.92)' : '#ffffff',
      borderColor: isDark ? 'rgba(0, 240, 255, 0.35)' : 'rgba(0, 0, 0, 0.08)',
      borderWidth: 1,
      padding: [10, 14],
      textStyle: {
        color: isDark ? '#E2E8F0' : '#1F2937',
        fontSize: 12
      },
      extraCssText: isDark
        ? 'box-shadow: 0 8px 24px rgba(0, 240, 255, 0.18); backdrop-filter: blur(8px); border-radius: 6px;'
        : 'box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08); border-radius: 6px;',
      formatter: (params) => {
        if (!params || params.length === 0) return ''
        const dateStr = params[0].axisValue
        let html = `<div style="font-weight:600;font-size:13px;margin-bottom:6px;color:${isDark ? '#00F0FF' : '#1E40AF'};">${dateStr}</div>`
        params.forEach(param => {
          if (param.seriesName === '柱顶光效') return
          const val = param.value !== undefined && param.value !== null ? Number(param.value).toLocaleString() : '-'
          const marker = param.marker
          html += `<div style="display:flex;justify-content:space-between;gap:16px;margin-top:3px;">
            <span>${marker} ${param.seriesName}</span>
            <span style="font-weight:600;font-family: var(--font-family-sans); font-variant-numeric: tabular-nums;">${val} 亿</span>
          </div>`
        })
        return html
      }
    },
    legend: {
      show: true,
      top: 0,
      right: 10,
      itemWidth: 12,
      itemHeight: 8,
      textStyle: {
        color: isDark ? 'rgba(255, 255, 255, 0.65)' : '#6B7280',
        fontSize: 11
      },
      data: ['成交额', '5日均量']
    },
    grid: {
      top: 38,
      right: 16,
      bottom: 24,
      left: 12,
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: [],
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
        formatter: (value) => {
          if (!value || typeof value !== 'string') return value || ''
          const parts = value.split('-')
          if (parts.length === 3) {
            return `${parseInt(parts[1], 10)}/${parseInt(parts[2], 10)}`
          }
          return value
        }
      }
    },
    yAxis: {
      type: 'value',
      name: '成交额 (亿)',
      position: 'left',
      nameTextStyle: {
        color: isDark ? 'rgba(255, 255, 255, 0.55)' : '#6B7280',
        fontSize: 11,
        align: 'left',
        padding: [0, 0, 8, -28]
      },
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: {
        color: isDark ? 'rgba(255, 255, 255, 0.55)' : '#6B7280',
        fontSize: getChartFontSize('axis'),
        formatter: (val) => {
          if (val >= 10000) return (val / 10000).toFixed(1) + '万'
          return val
        }
      },
      splitLine: {
        show: true,
        lineStyle: {
          type: 'dashed',
          color: isDark ? 'rgba(255, 255, 255, 0.06)' : 'rgba(0, 0, 0, 0.05)'
        }
      }
    },
    series: [
      // 1. 主成交额柱状图
      {
        name: '成交额',
        type: 'bar',
        data: [],
        barWidth: '38%',
        showBackground: true,
        backgroundStyle: {
          color: isDark ? 'rgba(0, 240, 255, 0.025)' : 'rgba(0, 0, 0, 0.02)',
          borderRadius: [4, 4, 0, 0],
          borderColor: isDark ? 'rgba(0, 240, 255, 0.05)' : 'transparent',
          borderWidth: 1
        },
        itemStyle: {
          color: isDark
            ? new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: '#00F0FF' },
                { offset: 0.25, color: '#0088FF' },
                { offset: 0.85, color: '#0044DD' },
                { offset: 1, color: 'rgba(0, 60, 200, 0.12)' }
              ])
            : new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: '#3B82F6' },
                { offset: 1, color: '#93C5FD' }
              ]),
          borderRadius: [4, 4, 0, 0],
          shadowColor: isDark ? 'rgba(0, 240, 255, 0.35)' : 'rgba(59, 130, 246, 0.15)',
          shadowBlur: isDark ? 8 : 4,
          shadowOffsetY: isDark ? -2 : 0
        },
        emphasis: {
          itemStyle: {
            color: isDark
              ? new echarts.graphic.LinearGradient(0, 0, 0, 1, [
                  { offset: 0, color: '#38FFFF' },
                  { offset: 0.3, color: '#26A0FF' },
                  { offset: 1, color: 'rgba(0, 100, 255, 0.2)' }
                ])
              : '#2563EB',
            shadowColor: isDark ? 'rgba(0, 240, 255, 0.6)' : 'rgba(37, 99, 235, 0.3)',
            shadowBlur: 12
          }
        }
      },
      // 2. 柱顶发光光条 (仅 Tech 模式)
      {
        name: '柱顶光效',
        type: 'pictorialBar',
        symbol: 'rect',
        symbolSize: ['100%', 2.5],
        symbolOffset: [0, -1],
        symbolPosition: 'end',
        z: 10,
        silent: true,
        data: [],
        itemStyle: {
          color: isDark ? '#FFFFFF' : 'transparent',
          shadowColor: '#00F0FF',
          shadowBlur: isDark ? 8 : 0
        }
      },
      // 3. 5日均量趋势线
      {
        name: '5日均量',
        type: 'line',
        smooth: true,
        showSymbol: false,
        symbol: 'circle',
        symbolSize: 5,
        z: 12,
        data: [],
        lineStyle: {
          color: isDark ? '#FFB800' : '#F59E0B',
          width: 2,
          shadowColor: isDark ? 'rgba(255, 184, 0, 0.5)' : 'transparent',
          shadowBlur: isDark ? 6 : 0
        },
        itemStyle: {
          color: isDark ? '#FFB800' : '#F59E0B',
          borderColor: isDark ? '#FFFFFF' : '#FEF3C7',
          borderWidth: 1.5
        }
      }
    ]
  }

  chartInstance.value.setOption(option)
  return true
}

// 更新图表数据
const updateChart = (trendInfo, days = selectedDays.value) => {
  if (!chartInstance.value && !initChart()) return

  const isDark = document.documentElement.getAttribute('data-theme') !== 'minimal'

  // 过滤掉非工作日或无成交量的数据（剔除周末或节假日停盘造成的脏数据）
  const isValidDate = (dateStr) => {
    const day = new Date(dateStr).getDay()
    return day !== 0 && day !== 6 // 排除周日(0)和周六(6)
  }
  
  const validTrend = (trendInfo || []).filter(item => isValidDate(item.date) && item.totalVolume > 0)
  const slicedTrend = validTrend.slice(-days)

  // 成交额趋势
  const dates = slicedTrend.map(item => item.date)
  const volumes = slicedTrend.map(item => item.totalVolume)
  const ma5 = calculateMA(5, volumes)

  chartInstance.value.setOption({
    xAxis: { data: dates },
    series: [
      { data: volumes },
      { data: isDark ? volumes : [] },
      { data: ma5 }
    ]
  })
  requestAnimationFrame(() => chartInstance.value?.resize())
}

// 获取数据
const fetchData = async (silent = false) => {
  const processVolumeData = (data, isFromDatabase) => {
    console.log('处理成交额数据:', data)

    // 统一处理数据格式（实时数据和数据库数据格式相同）
    const volumeInfo = data.volumeData || {
      totalVolume: data.total_volume || 0,
      volumeChange: data.volume_change || 0,
      volumeChangePct: data.volume_change_pct || 0
    }

    const fundsInfo = data.fundsData || {
      northNet: data.north_net || 0,
      mainNet: data.main_net || 0
    }

    const trendInfo = data.trendData || []
    const northTrendInfo = data.northTrend || []

    const total = Number(volumeInfo.totalVolume || volumeInfo.total_volume || 0)
    const main = Number(fundsInfo.mainNet || fundsInfo.main_net || 0)
    const north = Number(fundsInfo.northNet || fundsInfo.north_net || 0)

    // 防归零保护：在已有数据时，拦截异常零值覆盖
    if (total > 0 || !volumeData.value.totalVolume) {
      volumeData.value.totalVolume = total
      volumeData.value.volumeChange = volumeInfo.volumeChange || volumeInfo.volume_change || 0
      volumeData.value.volumeChangePct = volumeInfo.volumeChangePct || volumeInfo.volume_change_pct || 0
    }
    if (main !== 0 || !volumeData.value.mainNet) {
      volumeData.value.mainNet = main
      volumeData.value.northNet = north
    }
    if (northTrendInfo.length > 0 || !volumeData.value.northTrend?.length) {
      volumeData.value.northTrend = northTrendInfo
    }
    if (trendInfo.length > 0 || !volumeData.value.trendData?.length) {
      volumeData.value.trendData = trendInfo
      updateChart(volumeData.value.trendData)
    }

    console.log('处理后的成交额数据:', volumeData.value)

    return volumeData.value
  }

  return await fetchWithFallback(
    // primaryFetch: 实时API（DB无数据时兜底 + 后台静默刷新）
    () => getVolumeData(),
    // fallbackFetch: DB 直读（优先使用，调度器每3分钟写入）
    () => getVolumeDataFromDB(),
    processVolumeData,
    { showLoading: !silent }
  )
}

// 查看详情
const viewDetails = () => {
  addTab({ path: '/capital-sector-flow', meta: { title: '板块资金流向' } })
  router.push('/capital-sector-flow')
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
  if (volumeData.value.trendData?.length) {
    updateChart(volumeData.value.trendData, selectedDays.value)
  }
  return true
}

const handleThemeChange = () => {
  if (!initChart()) return
  if (volumeData.value.trendData?.length) {
    updateChart(volumeData.value.trendData, selectedDays.value)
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
.volume-card {
  height: 100%;
  min-height: 0;
  border-radius: 8px;
  transition: all 0.3s ease;
  border: none;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
}

.volume-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 25px rgba(0, 0, 0, 0.08);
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

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.card-title {
  font-size: var(--dash-card-title);
  font-weight: 600;
  color: var(--text-color-primary);
}

.detail-link {
  font-size: var(--dash-content);
  color: var(--dash-link);
}

.refresh-btn {
  border: none;
  color: var(--text-color-secondary);
}
.refresh-btn:hover {
  background-color: transparent;
  color: var(--dash-link);
}

.card-content {
  position: relative;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

/* 顶部数据区 */
.volume-stats-container {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 12px;
  flex-shrink: 0;
}

/* 左侧：总成交额 */
.volume-left {
  display: flex;
  flex-direction: column;
}

.total-volume-block {
  display: flex;
  align-items: baseline;
  gap: 4px;
  margin-bottom: 6px;
}

.total-number {
  font-size: var(--dash-number-hero);
  font-weight: bold;
  color: var(--dash-number);
  line-height: 1;
}

.total-unit {
  font-size: var(--dash-number-unit);
  color: var(--dash-number);
  font-weight: bold;
}

.volume-change-block {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: var(--dash-content);
}

.change-text {
  color: var(--text-color-secondary);
}

.change-val {
  font-weight: 500;
}

.positive .change-arrow,
.positive .change-val {
  color: #FF4D4F;
}

.negative .change-arrow,
.negative .change-val {
  color: #52C41A;
}

/* 右侧：资金指标与页签 */
.volume-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.volume-tabs {
  display: flex;
  gap: 4px;
  background-color: var(--dash-box-bg);
  padding: 4px;
  border-radius: 6px;
  border: 1px solid var(--border-color-lighter);
}

.volume-tab-item {
  padding: 6px 12px;
  font-size: var(--dash-label);
  border-radius: 4px;
  cursor: pointer;
  color: var(--text-color-secondary);
  transition: all 0.2s ease;
  font-weight: 500;
  user-select: none;
}

.volume-tab-item:hover {
  color: var(--text-color-primary);
}

.volume-tab-item.active {
  background-color: #3B71FF;
  color: white;
  font-weight: bold;
}

html.dark .volume-tab-item.active {
  background: linear-gradient(135deg, #00f0ff 0%, #3b82f6 100%);
  color: #070a13;
  box-shadow: 0 0 10px rgba(0, 240, 255, 0.4);
}

.fund-box {
  background-color: var(--dash-box-bg);
  border-radius: 4px;
  padding: 8px 14px;
  min-width: 90px;
  text-align: center;
  display: flex;
  flex-direction: column;
  gap: 3px;
  border: 1px solid var(--border-color-lighter);
}

.fund-label {
  font-size: var(--dash-label);
  color: var(--text-color-secondary);
}

.fund-val {
  font-size: var(--dash-number-unit);
  font-weight: bold;
}

.positive {
  color: #FF4D4F;
}

.negative {
  color: #52C41A;
}

/* 图表区 */
.chart-container {
  flex: 1;
  min-height: 256px;
  width: 100%;
  overflow: hidden;
  position: relative;
}

.volume-chart {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}

/* 响应式适配 */
@media (max-width: 768px) {
  .volume-stats-container {
    flex-direction: column;
    gap: 16px;
  }

  .volume-right {
    width: 100%;
    justify-content: flex-start;
  }
  
  .fund-box {
    flex: 1;
  }
}
</style>
