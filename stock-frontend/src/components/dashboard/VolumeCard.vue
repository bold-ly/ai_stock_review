<template>
  <el-card class="volume-card" shadow="hover" :body-style="{ padding: '20px' }">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon color="#3B71FF" :size="18"><Histogram /></el-icon>
          <span class="card-title">市场成交额</span>
        </div>
        <div class="header-right">
          <el-button
            :icon="Refresh"
            circle
            size="small"
            :loading="loading"
            @click="handleRefresh"
            class="refresh-btn"
          />
          <el-button type="primary" link size="small" @click="viewDetails" class="detail-link">
            资金流向 >
          </el-button>
        </div>
      </div>
    </template>

    <div v-loading="loading" class="card-content">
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

        <!-- 右侧：资金流入 -->
        <div class="volume-right">
          <div class="fund-box">
            <div class="fund-label">北向净流入</div>
            <div class="fund-val" :class="Number(volumeData.northNet) >= 0 ? 'positive' : 'negative'">
              {{ formattedNorthNet }}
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
import { Histogram, Refresh } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { chartTooltip, chartXAxis, chartYAxis, chartLegend, getChartTheme, getChartFontSize, chartGrid, onChartThemeChange } from '@/utils/chartTheme'
import { getVolumeData, getVolumeDataFromDB } from '@/api/volume'
import { useDataSource } from '@/components/common/DataSourceMixin.js'

// 使用数据源混入
const { dataSourceInfo, loading, getDataSourceType, fetchWithFallback } = useDataSource()

// 响应式数据
const chartRef = ref(null)
const chartInstance = shallowRef(null)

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

// 初始化图表
const initChart = () => {
  if (!chartRef.value) return

  if (chartInstance.value) {
    chartInstance.value.dispose()
    chartInstance.value = null
  }
  chartInstance.value = echarts.init(chartRef.value)

  const option = {
    tooltip: {
      ...chartTooltip({ axisPointer: { type: 'shadow' } }),
      formatter: (params) => {
        if (!params || params.length === 0) return ''
        let result = `<div style="font-weight:bold;margin-bottom:4px;">${params[0].axisValue}</div>`
        params.forEach(param => {
          const unit = '亿'
          const marker = param.marker
          const val = param.value !== undefined && param.value !== null ? param.value : '-'
          result += `<div>${marker} ${param.seriesName}: <span style="font-weight:bold;">${val}</span> ${unit}</div>`
        })
        return result
      }
    },
    legend: chartLegend(['成交额', '北向净流入'], { top: 4, itemGap: 24, icon: 'roundRect' }),
    grid: chartGrid('legend'),
    xAxis: {
      ...chartXAxis(),
      data: [],
      axisLabel: {
        color: getChartTheme().textColor,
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
    yAxis: [
      {
        type: 'value',
        name: '成交额 (亿)',
        position: 'left',
        nameTextStyle: { color: getChartTheme().textColor, fontSize: getChartFontSize('axis'), padding: [0, 25, 0, 0] },
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: getChartTheme().textColor, fontSize: getChartFontSize('axis') },
        splitLine: { lineStyle: { color: getChartTheme().splitLineColor } }
      },
      {
        type: 'value',
        name: '北向资金 (亿)',
        position: 'right',
        nameTextStyle: { color: getChartTheme().textColor, fontSize: getChartFontSize('axis'), padding: [0, 0, 0, 25] },
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: getChartTheme().textColor, fontSize: getChartFontSize('axis') },
        splitLine: { show: false }
      }
    ],
    series: [
      {
        name: '成交额',
        type: 'bar',
        yAxisIndex: 0,
        data: [],
        itemStyle: {
          color: '#3B71FF',
          borderRadius: [4, 4, 0, 0]
        },
        barWidth: '35%'
      },
      {
        name: '北向净流入',
        type: 'line',
        yAxisIndex: 1,
        data: [],
        lineStyle: { color: '#FF4D4F', width: 2 },
        itemStyle: { color: '#FF4D4F' },
        symbol: 'circle',
        symbolSize: 6
      }
    ]
  }

  chartInstance.value.setOption(option)
}

// 更新图表数据
const updateChart = (trendInfo, northTrendInfo) => {
  if (!chartInstance.value) return

  // 过滤掉非工作日或无成交量的数据（剔除周末或节假日停盘造成的脏数据）
  const isValidDate = (dateStr) => {
    const day = new Date(dateStr).getDay()
    return day !== 0 && day !== 6 // 排除周日(0)和周六(6)
  }
  
  const validTrend = trendInfo.filter(item => isValidDate(item.date) && item.totalVolume > 0)
  const validNorthTrend = (northTrendInfo || []).filter(item => isValidDate(item.date))

  // 成交额趋势
  const dates = validTrend.map(item => item.date)
  
  // 北向资金趋势：优先使用 northTrend，否则从 trendInfo 中取
  let northDates = []
  if (validNorthTrend && validNorthTrend.length > 0) {
    northDates = validNorthTrend.map(item => item.date)
  } else {
    northDates = dates
  }

  // 合并日期轴（成交额 + 北向资金的并集）
  const allDates = [...new Set([...dates, ...northDates])]
  allDates.sort()

  // 构造成交额数据（按日期对齐）
  const volumeMap = {}
  validTrend.forEach(item => { volumeMap[item.date] = item.totalVolume })
  const alignedVolumes = allDates.map(d => volumeMap[d] ?? null)

  // 构造北向资金数据（按日期对齐）
  const northMap = {}
  if (validNorthTrend && validNorthTrend.length > 0) {
    validNorthTrend.forEach(item => { northMap[item.date] = item.northNet ?? null })
  } else {
    validTrend.forEach(item => { northMap[item.date] = item.northNet ?? null })
  }
  const alignedNorth = allDates.map(d => northMap[d] ?? null)

  chartInstance.value.setOption({
    xAxis: { data: allDates },
    series: [
      { data: alignedVolumes },
      { data: alignedNorth }
    ]
  })
  requestAnimationFrame(() => chartInstance.value?.resize())
}

// 获取数据
const fetchData = async () => {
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

    volumeData.value = {
      totalVolume: volumeInfo.totalVolume || volumeInfo.total_volume || 0,
      volumeChange: volumeInfo.volumeChange || volumeInfo.volume_change || 0,
      volumeChangePct: volumeInfo.volumeChangePct || volumeInfo.volume_change_pct || 0,
      northNet: fundsInfo.northNet || fundsInfo.north_net || 0,
      mainNet: fundsInfo.mainNet || fundsInfo.main_net || 0,
      northTrend: northTrendInfo,
      trendData: trendInfo
    }

    console.log('处理后的成交额数据:', volumeData.value)
    updateChart(trendInfo, northTrendInfo)

    return volumeData.value
  }

  return await fetchWithFallback(
    // primaryFetch: 实时API（DB无数据时兜底 + 后台静默刷新）
    () => getVolumeData(),
    // fallbackFetch: DB 直读（优先使用，调度器每3分钟写入）
    () => getVolumeDataFromDB(),
    processVolumeData
  )
}

// 查看详情
const viewDetails = () => {
  window.open('https://data.eastmoney.com/zjlx/', '_blank')
}

const handleRefresh = async () => {
  if (loading.value) return
  await fetchData()
}

// 刷新数据（供父组件调用）
const refreshData = async () => {
  await fetchData()
}

// 响应式处理
const handleResize = () => {
  if (chartInstance.value) {
    chartInstance.value.resize()
  }
}

const handleThemeChange = () => {
  initChart()
  if (volumeData.value.trendData?.length) {
    updateChart(volumeData.value.trendData, volumeData.value.northTrend)
  }
}

let removeThemeListener = null

// 生命周期
onMounted(async () => {
  await nextTick()
  initChart()
  window.addEventListener('resize', handleResize)
  removeThemeListener = onChartThemeChange(handleThemeChange)
})

onUnmounted(() => {
  removeThemeListener?.()
  if (chartInstance.value) {
    chartInstance.value.dispose()
  }
  window.removeEventListener('resize', handleResize)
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
  margin-bottom: 20px;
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

/* 右侧：资金指标 */
.volume-right {
  display: flex;
  gap: 16px;
}

.fund-box {
  background-color: var(--dash-box-bg);
  border-radius: 4px;
  padding: 10px 16px;
  min-width: 100px;
  text-align: center;
  display: flex;
  flex-direction: column;
  gap: 4px;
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
  min-height: 260px;
  width: 100%;
  overflow: visible;
}

.volume-chart {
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
