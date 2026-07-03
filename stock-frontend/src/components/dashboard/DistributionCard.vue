<template>
  <el-card class="distribution-card" shadow="hover" :body-style="{ padding: '20px' }">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <!-- 替换为原型图的上下箭头图标 -->
          <el-icon color="#3B71FF" :size="18"><Sort /></el-icon>
          <span class="card-title">市场涨跌</span>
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
            详情
          </el-button>
        </div>
      </div>
    </template>

    <div v-loading="loading" class="card-content">
      <!-- 分布柱状图 -->
      <div class="chart-container">
        <div ref="chartRef" class="distribution-chart"></div>
      </div>

      <!-- 汇总数据 -->
      <div class="summary-stats-container">
        <div class="stat-item">
          <div class="stat-label">上涨家数</div>
          <div class="stat-value positive">{{ formattedTotalUp }}</div>
          <div class="stat-percent">占比{{ distributionData.upRatio.toFixed(1) }}%</div>
        </div>
        <div class="stat-divider"></div>
        <div class="stat-item">
          <div class="stat-label">下跌家数</div>
          <div class="stat-value negative">{{ formattedTotalDown }}</div>
          <div class="stat-percent">占比{{ distributionData.downRatio.toFixed(1) }}%</div>
        </div>
        <div class="stat-divider"></div>
        <div class="stat-item">
          <div class="stat-label">平盘/停牌</div>
          <div class="stat-value neutral">{{ formattedTotalFlat }}</div>
          <div class="stat-percent">占比{{ distributionData.flatRatio.toFixed(1) }}%</div>
        </div>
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
import { ref, shallowRef, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { Sort, Opportunity, Refresh } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { chartTooltip, getChartTheme, getChartFontSize, chartGrid, onChartThemeChange } from '@/utils/chartTheme'
import { getDistributionData, getDistributionDataFromDB } from '@/api/distribution'
import { useDataSource } from '@/components/common/DataSourceMixin.js'

// 使用数据源混入
const { dataSourceInfo, loading, getDataSourceType, fetchWithFallback } = useDataSource()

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

const aiAnalysisText = computed(() => {
  const data = distributionData.value
  const breadth = Number(data.totalUp || 0) - Number(data.totalDown || 0)
  const breadthStr = breadth > 0 ? `+${breadth.toLocaleString()}` : breadth.toLocaleString()
  
  let sentiment = ''
  let advice = ''
  const upRatio = data.upRatio || 0
  
  if (upRatio >= 70) {
    sentiment = '处于强势区域，赚钱效应明显'
    advice = '短线可积极参与。'
  } else if (upRatio >= 50) {
    sentiment = '处于偏强区域，具有一定赚钱效应'
    advice = '短线可择机参与。'
  } else if (upRatio >= 30) {
    sentiment = '处于偏弱区域，亏钱效应显现'
    advice = '短线建议谨慎，控制仓位。'
  } else {
    sentiment = '处于弱势区域，市场情绪冰点'
    advice = '建议空仓观望，等待情绪反转。'
  }
  
  return `市场宽度 ${breadthStr}，${sentiment}，${advice}`
})

// 初始化图表
const initChart = () => {
  if (!chartRef.value) return

  if (chartInstance.value) {
    chartInstance.value.dispose()
    chartInstance.value = null
  }
  chartInstance.value = echarts.init(chartRef.value)
  
  const t = getChartTheme()
  const option = {
    tooltip: {
      ...chartTooltip({ axisPointer: { type: 'shadow' } }),
      formatter: (params) => {
        if (!params || params.length === 0) return ''
        const point = params[0]
        return `<div style="font-weight:bold;margin-bottom:4px;">${point.axisValue}</div>
                <div>数量: <span style="font-weight:bold;">${point.value}家</span></div>`
      }
    },
    grid: chartGrid('category'),
    xAxis: {
      type: 'category',
      data: ['涨停', '涨停-5%', '5%-1%', '1%-0%', '平盘', '0%-1%', '1%-5%', '5%-跌停', '跌停'],
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: {
        fontSize: getChartFontSize('axis'),
        interval: 0,
        formatter: (value, index) => {
          const style = index < 4 ? 'up' : (index === 4 ? 'flat' : 'down')
          return `{${style}|${value}}`
        },
        rich: {
          up: { borderTopColor: '#E11B1B', borderTopWidth: 2, padding: [4, 6, 2, 6], color: t.textColor, fontSize: getChartFontSize('axis') },
          flat: { borderTopColor: '#909399', borderTopWidth: 2, padding: [4, 6, 2, 6], color: t.textColor, fontSize: getChartFontSize('axis') },
          down: { borderTopColor: '#00805A', borderTopWidth: 2, padding: [4, 6, 2, 6], color: t.textColor, fontSize: getChartFontSize('axis') }
        }
      }
    },
    yAxis: {
      type: 'value',
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { show: false },
      splitLine: { show: false }
    },
    series: [{
      type: 'bar',
      data: [],
      barWidth: '55%',
      itemStyle: {
        color: (params) => {
          const index = params.dataIndex
          if (index < 4) return '#E11B1B' // 上涨区域红色
          if (index === 4) return '#909399' // 平盘区域灰色
          return '#00805A' // 下跌区域深绿色
        },
        borderRadius: [2, 2, 0, 0]
      },
      label: {
        show: true,
        position: 'top',
        formatter: (params) => params.value > 0 ? params.value : '',
        fontSize: getChartFontSize('label'),
        color: t.textColor
      }
    }]
  }

  chartInstance.value.setOption(option)
}

// 更新图表数据
const updateChart = (data) => {
  if (!chartInstance.value) return

  // 严格按照原型图顺序：涨停 -> 跌停，从左到右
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

// 刷新状态控制，确保至少转圈 500ms 让用户感知
const isRefreshing = ref(false)

// 获取数据
const fetchData = async () => {
  const processDistributionData = (data, isFromDatabase) => {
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
  
  // 带上时间戳参数，强制跳过浏览器 GET 缓存
  return await fetchWithFallback(
    () => getDistributionData({ t: Date.now() }),
    () => getDistributionDataFromDB({ t: Date.now() }),
    processDistributionData
  )
}

const viewDetails = () => {
  window.open('https://quote.eastmoney.com/center/gridlist.html#hs_a_board', '_blank')
}

const handleRefresh = async () => {
  if (isRefreshing.value || loading.value) return
  
  isRefreshing.value = true
  const startTime = Date.now()
  
  try {
    await fetchData()
  } finally {
    // 强制至少展示 500ms 的 Loading 状态，避免因接口响应过快（或数据没变化）导致用户认为没刷新
    const elapsed = Date.now() - startTime
    if (elapsed < 500) {
      setTimeout(() => {
        isRefreshing.value = false
      }, 500 - elapsed)
    } else {
      isRefreshing.value = false
    }
  }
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
  if (distributionData.value.totalStocks > 0) {
    updateChart(distributionData.value)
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
.distribution-card {
  height: 100%;
  min-height: 0;
  border-radius: 8px;
  transition: all 0.3s ease;
  border: none;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
}

.distribution-card:hover {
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

.card-title {
  font-size: var(--dash-card-title);
  font-weight: 600;
  color: var(--text-color-primary);
}

.data-source-tag {
  margin-left: 8px;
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
  color: var(--dash-link);
}

.detail-link {
  font-size: var(--dash-content);
  color: var(--dash-link);
}

.card-content {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

/* 图表区 */
.chart-container {
  flex: 1;
  min-height: 260px;
  width: 100%;
  margin-bottom: 20px;
  overflow: visible;
}

.distribution-chart {
  width: 100%;
  height: 100%;
}

/* 汇总数据区 */
.summary-stats-container {
  display: flex;
  justify-content: space-around;
  align-items: stretch;
  margin-bottom: 16px;
  flex-shrink: 0;
}

.stat-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  flex: 1;
  padding: 8px 0;
}

.stat-divider {
  width: 2px;
  align-self: stretch;
  background-color: var(--dash-grid-divider, var(--border-color-lighter));
}

.stat-label {
  font-size: var(--dash-label);
  color: var(--text-color-secondary);
  margin-bottom: 8px;
}

.stat-value {
  font-size: var(--dash-number-stat);
  font-weight: bold;
  line-height: 1.1;
  margin-bottom: 4px;
}

.stat-percent {
  font-size: var(--dash-content);
  color: var(--text-color-placeholder);
}

.positive {
  color: #E11B1B; /* 红色代表上涨 */
}

.negative {
  color: #00805A; /* 深绿色代表下跌 */
}

.neutral {
  color: #909399;
}

/* AI 分析框 */
.ai-analysis-box {
  background-color: var(--dash-ai-bg);
  border-radius: 8px;
  padding: 12px 16px;
  display: flex;
  align-items: flex-start;
  gap: 8px;
  border: 1px solid var(--border-color-lighter);
  margin-top: auto;
  flex-shrink: 0;
}

.ai-icon {
  margin-top: 2px;
  font-size: var(--dash-number-unit);
  color: var(--text-color-primary);
}

.ai-text {
  font-size: var(--dash-content);
  color: var(--dash-ai-text);
  line-height: 1.5;
}

/* 响应式适配 */
@media (max-width: 768px) {
  .summary-stats-container {
    flex-wrap: wrap;
    gap: 16px;
  }
  
  .stat-divider {
    display: none;
  }
  
  .stat-item {
    flex: 50%;
  }
}
</style>
