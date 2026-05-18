<template>
  <el-card class="volume-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon><Histogram /></el-icon>
          <span class="card-title">市场成交额</span>
        </div>
        <div class="header-right">
          <el-button
            :icon="Refresh"
            circle
            size="small"
            :loading="loading"
            @click="handleRefresh"
          />
          <el-button type="primary" link size="small" @click="viewDetails">
            资金流向详情
          </el-button>
        </div>
      </div>
    </template>

    <div v-loading="loading" class="card-content">
      <!-- 核心数据区 -->
      <div class="volume-stats">
        <div class="main-volume">
          <el-statistic
            :value="volumeData.totalVolume"
            :precision="2"
            suffix="亿"
            class="total-volume"
          >
            <template #title>
              <span class="volume-title">当日总成交额</span>
            </template>
          </el-statistic>
          
          <div class="volume-change" :class="volumeChangeClass">
            <span class="change-label">较昨日</span>
            <span class="change-value">{{ formatVolumeChange() }}</span>
          </div>
        </div>

        <!-- 辅助指标 -->
        <div class="fund-indicators">
          <el-tag
            :type="volumeData.northNet >= 0 ? 'danger' : 'success'"
            effect="light"
            size="large"
            class="fund-tag"
          >
            北向净流入: {{ formatFund(volumeData.northNet) }}亿
          </el-tag>
          <el-tag
            :type="volumeData.mainNet >= 0 ? 'danger' : 'success'"
            effect="light"
            size="large"
            class="fund-tag"
          >
            主力净流入: {{ formatFund(volumeData.mainNet) }}亿
          </el-tag>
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
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { Histogram, Refresh } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getVolumeData, getVolumeDataFromDB } from '@/api/volume'
import { useDataSource } from '@/components/common/DataSourceMixin.js'

// 使用数据源混入
const { dataSourceInfo, loading, getDataSourceType, fetchWithFallback } = useDataSource()

// 响应式数据
const chartRef = ref(null)
const chartInstance = ref(null)

const volumeData = ref({
  totalVolume: 0,
  volumeChange: 0,
  volumeChangePct: 0,
  northNet: 0,
  mainNet: 0,
  northTrend: [],
  trendData: []
})

// 计算属性
const volumeChangeClass = computed(() => {
  if (volumeData.value.volumeChange > 0) return 'positive'
  if (volumeData.value.volumeChange < 0) return 'negative'
  return 'neutral'
})

// 格式化函数
const formatVolumeChange = () => {
  const change = volumeData.value.volumeChange
  const pct = volumeData.value.volumeChangePct
  const changeStr = change > 0 ? `+${change.toFixed(2)}` : change.toFixed(2)
  const pctStr = pct > 0 ? `+${pct.toFixed(2)}%` : `${pct.toFixed(2)}%`
  return `${changeStr}亿 (${pctStr})`
}

const formatFund = (value) => {
  if (value > 0) return `+${value.toFixed(2)}`
  return value.toFixed(2)
}

// 初始化图表
const initChart = () => {
  if (!chartRef.value) return

  chartInstance.value = echarts.init(chartRef.value)
  
  const option = {
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(50, 50, 50, 0.9)',
      borderColor: 'transparent',
      textStyle: { color: '#fff', fontSize: 12 },
      axisPointer: {
        type: 'cross',
        crossStyle: {
          color: '#999'
        }
      },
      formatter: (params) => {
        if (!params || params.length === 0) return ''
        let result = `日期: ${params[0].axisValue}<br/>`
        params.forEach(param => {
          const unit = '亿'
          result += `${param.seriesName}: ${param.value}${unit}<br/>`
        })
        return result
      }
    },
    legend: {
      data: ['成交额', '北向净流入'],
      bottom: 0,
      textStyle: {
        color: '#606266'
      }
    },
    grid: {
      left: '3%',
      right: '8%',
      bottom: '15%',
      top: '5%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: [],
      axisLine: {
        lineStyle: { color: '#e4e7ed' }
      },
      axisTick: { show: false },
      axisLabel: {
        color: '#909399',
        fontSize: 10,
        interval: 0 ,
        rotate: 45
      }
    },
    yAxis: [
      {
        type: 'value',
        name: '成交额(亿)',
        position: 'left',
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: {
          color: '#909399',
          fontSize: 12
        },
        splitLine: {
          lineStyle: { color: '#f0f2f5' }
        }
      },
      {
        type: 'value',
        name: '北向资金(亿)',
        position: 'right',
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: {
          color: '#909399',
          fontSize: 12
        }
      }
    ],
    series: [
      {
        name: '成交额',
        type: 'bar',
        yAxisIndex: 0,
        data: [],
        itemStyle: {
          color: '#409eff'
        },
        barWidth: '60%'
      },
      {
        name: '北向净流入',
        type: 'line',
        yAxisIndex: 1,
        data: [],
        lineStyle: {
          color: '#f56c6c',
          width: 2
        },
        itemStyle: {
          color: '#f56c6c'
        },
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

  // 成交额趋势
  const dates = trendInfo.map(item => item.date)
  const volumes = trendInfo.map(item => item.totalVolume)

  // 北向资金趋势：优先使用 northTrend，否则从 trendInfo 中取
  let northDates = []
  let northFunds = []
  if (northTrendInfo && northTrendInfo.length > 0) {
    northDates = northTrendInfo.map(item => item.date)
    northFunds = northTrendInfo.map(item => item.northNet || 0)
  } else {
    northDates = dates
    northFunds = trendInfo.map(item => item.northNet || 0)
  }

  // 合并日期轴（成交额 + 北向资金的并集）
  const allDates = [...new Set([...dates, ...northDates])]
  allDates.sort()

  // 构造成交额数据（按日期对齐）
  const volumeMap = {}
  trendInfo.forEach(item => { volumeMap[item.date] = item.totalVolume })
  const alignedVolumes = allDates.map(d => volumeMap[d] ?? null)

  // 构造北向资金数据（按日期对齐）
  const northMap = {}
  if (northTrendInfo && northTrendInfo.length > 0) {
    northTrendInfo.forEach(item => { northMap[item.date] = item.northNet ?? null })
  } else {
    trendInfo.forEach(item => { northMap[item.date] = item.northNet ?? null })
  }
  const alignedNorth = allDates.map(d => northMap[d] ?? null)

  chartInstance.value.setOption({
    xAxis: { data: allDates },
    series: [
      { data: alignedVolumes },
      { data: alignedNorth }
    ]
  })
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
    () => getVolumeData(),
    () => getVolumeDataFromDB(),
    processVolumeData
  )
}

// 查看详情
const viewDetails = () => {
  console.log('查看资金流向详情')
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

// 生命周期
onMounted(async () => {
  await nextTick()
  initChart()
  // 不自动加载数据，等待父组件调用 refreshData()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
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
  min-height: 400px;
  height: auto;
  border-radius: 8px;
  transition: all 0.3s ease;
}

.volume-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 25px rgba(0, 0, 0, 0.1);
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
  gap: 8px;
}

.card-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.card-content {
  min-height: 320px;
  height: auto;
  display: flex;
  flex-direction: column;
}

.volume-stats {
  margin-bottom: 16px;
}

.main-volume {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  margin-bottom: 16px;
}

.total-volume :deep(.el-statistic__content) {
  font-size: 28px;
  font-weight: 600;
  color: #303133;
}

.volume-title {
  font-size: 14px;
  color: #606266;
  font-weight: 500;
}

.volume-change {
  text-align: right;
}

.change-label {
  display: block;
  font-size: 12px;
  color: #909399;
  margin-bottom: 4px;
}

.change-value {
  display: block;
  font-size: 14px;
  font-weight: 600;
}

.positive .change-value {
  color: #f56c6c;
}

.negative .change-value {
  color: #67c23a;
}

.neutral .change-value {
  color: #909399;
}

.fund-indicators {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.fund-tag {
  font-size: 13px;
  padding: 8px 12px;
  border-radius: 6px;
}

.chart-container {
  min-height: 250px;
  height: 300px;
}

.volume-chart {
  width: 100%;
  height: 100%;
}

/* 响应式适配 */
@media (max-width: 768px) {
  .main-volume {
    flex-direction: column;
    gap: 12px;
  }
  
  .fund-indicators {
    justify-content: center;
  }
  
  .total-volume :deep(.el-statistic__content) {
    font-size: 24px;
  }
}
</style>
