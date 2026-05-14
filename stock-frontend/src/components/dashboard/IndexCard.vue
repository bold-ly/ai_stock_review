<template>
  <el-card class="index-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon><TrendCharts /></el-icon>
          <span class="card-title">大盘指数</span>
          <el-tag v-if="dataSourceInfo" :type="getDataSourceType()" size="small" class="data-source-tag">
            {{ dataSourceInfo }}
          </el-tag>
        </div>
        <div class="header-right">
          <el-select v-model="selectedIndex" @change="onIndexChange" size="small">
            <el-option
              v-for="index in indexOptions"
              :key="index.code"
              :label="index.name"
              :value="index.code"
            />
          </el-select>
          <el-button
            :icon="Refresh"
            circle
            size="small"
            :loading="loading"
            @click="handleRefresh"
          />
          <el-button type="primary" link size="small" @click="viewDetails">
            查看详情
          </el-button>
        </div>
      </div>
    </template>

    <div v-loading="loading" class="card-content">
      <!-- 核心数据区 -->
      <div class="index-stats">
        <div class="main-stats">
          <el-statistic
            :value="indexData.current"
            :precision="2"
            class="index-value"
          >
            <template #title>
              <span class="index-name">{{ currentIndexName }}</span>
            </template>
          </el-statistic>
          
          <div class="change-stats">
            <div class="change-item" :class="changeClass">
              <span class="change-label">涨跌额</span>
              <span class="change-value">{{ formatChange(indexData.change) }}</span>
            </div>
            <div class="change-item" :class="changeClass">
              <span class="change-label">涨跌幅</span>
              <span class="change-value">{{ formatPercent(indexData.changePercent) }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- 分时图 -->
      <div class="chart-container">
        <div ref="chartRef" class="intraday-chart"></div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { TrendCharts, Refresh } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getIntradayData, getIntradayDataFromDB } from '@/api/intraday'
import { useDataSource } from '@/components/common/DataSourceMixin.js'

// 使用数据源混入
const { dataSourceInfo, loading, getDataSourceType, fetchWithFallback } = useDataSource()
const selectedIndex = ref('000001')
const chartRef = ref(null)
const chartInstance = ref(null)

const indexData = ref({
  current: 0,
  change: 0,
  changePercent: 0,
  intradayData: []
})

// 指数选项
const indexOptions = [
  { code: '000001', name: '上证指数' },
  { code: '399001', name: '深证成指' },
  { code: '399006', name: '创业板指' },
  { code: '000688', name: '科创综指' }
]

// 计算属性
const currentIndexName = computed(() => {
  const index = indexOptions.find(item => item.code === selectedIndex.value)
  return index ? index.name : '上证指数'
})

const changeClass = computed(() => {
  if (indexData.value.change > 0) return 'positive'
  if (indexData.value.change < 0) return 'negative'
  return 'neutral'
})

// 格式化函数
const formatChange = (value) => {
  if (value > 0) return `+${value.toFixed(2)}`
  return value.toFixed(2)
}

const formatPercent = (value) => {
  if (value > 0) return `+${value.toFixed(2)}%`
  return `${value.toFixed(2)}%`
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
        label: {
          backgroundColor: '#6a7985'
        }
      },
      formatter: (params) => {
        if (!params || params.length === 0) return ''
        const point = params[0]
        return `时间: ${point.axisValue}<br/>价格: ${point.value}`
      }
    },
    grid: {
      left: '3%',
      right: '3%',
      bottom: '8%',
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
        fontSize: 12,
        formatter: (value) => {
          // 只显示关键时间点
          if (['09:30', '11:30', '13:00', '15:00'].includes(value)) {
            return value
          }
          return ''
        }
      }
    },
    yAxis: {
      type: 'value',
      scale: true,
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
    series: [{
      type: 'line',
      data: [],
      smooth: true,
      symbol: 'circle',
      symbolSize: 6,
      showSymbol: false,
      lineStyle: {
        color: '#f56c6c',
        width: 2
      },
      areaStyle: {
        color: {
          type: 'linear',
          x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: 'rgba(245, 108, 108, 0.3)' },
            { offset: 1, color: 'rgba(245, 108, 108, 0.05)' }
          ]
        }
      }
    }]
  }

  chartInstance.value.setOption(option)
}

// 更新图表数据
const updateChart = (data) => {
  if (!chartInstance.value || !data.length) return

  const times = data.map(item => item.time)
  const prices = data.map(item => item.close)

  chartInstance.value.setOption({
    xAxis: { data: times },
    series: [{ data: prices }]
  })
}

// 获取数据
const fetchData = async () => {
  const processIntradayData = (data, isFromDatabase) => {
    console.log('处理分时数据:', data)
    
    // 统一处理数据格式（实时数据和数据库数据格式相同）
    const processedData = {
      current: data.current || 0,
      change: data.change || 0,
      changePercent: data.change_percent || data.changePercent || 0,
      intradayData: data.intraday_data || data.intradayData || []
    }
    
    indexData.value = {
      current: processedData.current || 0,
      change: processedData.change || 0,
      changePercent: processedData.changePercent || 0,
      intradayData: processedData.intradayData || []
    }
    
    console.log('处理后的分时数据:', indexData.value)
    updateChart(processedData.intradayData || [])
    
    return indexData.value
  }
  
  // 使用数据库回退：实时数据 -> 数据库历史数据
  return await fetchWithFallback(
    () => getIntradayData(selectedIndex.value),
    () => getIntradayDataFromDB(selectedIndex.value),
    processIntradayData
  )
}

// 指数切换
const onIndexChange = () => {
  fetchData()
}

const handleRefresh = async () => {
  if (loading.value) return
  await fetchData()
}

// 查看详情
const viewDetails = () => {
  // 路由跳转到详情页
  console.log('查看详情')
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
.index-card {
  min-height: 400px;
  height: auto;
  border-radius: 8px;
  transition: all 0.3s ease;
}

.index-card:hover {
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

.card-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.data-source-tag {
  margin-left: 8px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.card-content {
  min-height: 320px;
  height: auto;
  display: flex;
  flex-direction: column;
}

.index-stats {
  margin-bottom: 16px;
}

.main-stats {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
}

.index-value :deep(.el-statistic__content) {
  font-size: 32px;
  font-weight: 600;
  color: #303133;
}

.index-name {
  font-size: 14px;
  color: #606266;
  font-weight: 500;
}

.change-stats {
  display: flex;
  gap: 24px;
}

.change-item {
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
  font-size: 16px;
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

.chart-container {
  min-height: 250px;
  height: 300px;
}

.intraday-chart {
  width: 100%;
  height: 100%;
}

/* 响应式适配 */
@media (max-width: 768px) {
  .main-stats {
    flex-direction: column;
    gap: 16px;
  }
  
  .change-stats {
    gap: 16px;
  }
  
  .index-value :deep(.el-statistic__content) {
    font-size: 24px;
  }
}
</style>
