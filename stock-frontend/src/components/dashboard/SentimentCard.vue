<template>
  <el-card class="sentiment-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon><Odometer /></el-icon>
          <span class="card-title">市场情绪</span>
          <el-tag v-if="dataSourceInfo" :type="getDataSourceType()" size="small" class="data-source-tag">
            {{ dataSourceInfo }}
          </el-tag>
        </div>
        <div class="header-right">
          <el-button type="primary" link size="small" @click="viewDetails">
            情绪周期详情
          </el-button>
        </div>
      </div>
    </template>

    <div v-loading="loading" class="card-content">
      <!-- 情绪指标 -->
      <div class="sentiment-header">
        <div class="sentiment-main">
          <div class="sentiment-temp">
            <span class="temp-value">{{ sentimentData.sentimentScore.toFixed(0) }}</span>
            <span class="temp-unit">℃</span>
          </div>
          <div class="sentiment-desc">
            <div class="sentiment-level">{{ getSentimentLevel() }}</div>
            <div class="sentiment-status">{{ getSentimentStatus() }}</div>
          </div>
        </div>
        
        <div class="sentiment-progress">
          <el-progress
            :percentage="sentimentData.sentimentScore"
            :color="getSentimentColor()"
            :stroke-width="8"
            :show-text="false"
          />
        </div>
      </div>

      <!-- 关键数据卡片 -->
      <div class="key-metrics">
        <el-row :gutter="12">
          <el-col :span="8">
            <el-card class="metric-card" shadow="never">
              <div class="metric-value" :class="getChangeClass(sentimentData.yesterdayAvgChange)">
                {{ formatPercent(sentimentData.yesterdayAvgChange) }}
              </div>
              <div class="metric-label">昨日涨停表现</div>
            </el-card>
          </el-col>
          <el-col :span="8">
            <el-card class="metric-card" shadow="never">
              <div class="metric-value board-height">
                {{ sentimentData.maxContinuousBoard }}板
              </div>
              <div class="metric-label">连板高度</div>
            </el-card>
          </el-col>
          <el-col :span="8">
            <el-card class="metric-card" shadow="never">
              <div class="metric-value limit-count">
                {{ sentimentData.limitUpCount }}/{{ sentimentData.limitDownCount }}
              </div>
              <div class="metric-label">涨停/跌停</div>
            </el-card>
          </el-col>
        </el-row>
      </div>

      <!-- 分时情绪图 -->
      <div class="chart-container">
        <div ref="chartRef" class="sentiment-chart"></div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { Odometer } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getSentimentData, testSentimentDataMapping } from '@/api/sentiment'
import { useDataSource } from '@/components/common/DataSourceMixin.js'

// 使用数据源混入
const { dataSourceInfo, loading, getDataSourceType, fetchWithFallback } = useDataSource()

// 响应式数据
const chartRef = ref(null)
const chartInstance = ref(null)

const sentimentData = ref({
  sentimentScore: 0,
  yesterdayAvgChange: 0,
  maxContinuousBoard: 0,
  limitUpCount: 0,
  limitDownCount: 0,
  continuousBoardRate: 0,
  bombRate: 0,
  timeseries: []
})

// 计算属性
const getSentimentLevel = () => {
  const score = sentimentData.value.sentimentScore
  if (score >= 80) return '极度乐观'
  if (score >= 60) return '乐观'
  if (score >= 40) return '中性'
  if (score >= 20) return '悲观'
  return '极度悲观'
}

const getSentimentStatus = () => {
  const upCount = sentimentData.value.limitUpCount
  const downCount = sentimentData.value.limitDownCount
  
  if (upCount > downCount * 2) return '多头占优'
  if (downCount > upCount * 2) return '空头占优'
  return '多空均衡'
}

const getSentimentColor = () => {
  const score = sentimentData.value.sentimentScore
  if (score >= 80) return '#f56c6c'
  if (score >= 60) return '#e6a23c'
  if (score >= 40) return '#409eff'
  if (score >= 20) return '#67c23a'
  return '#909399'
}

const getChangeClass = (value) => {
  if (value > 0) return 'positive'
  if (value < 0) return 'negative'
  return 'neutral'
}

// 格式化函数
const formatPercent = (value) => {
  if (value > 0) return `+${value.toFixed(2)}%`
  return `${value.toFixed(2)}%`
}

// 初始化图表
const initChart = () => {
  if (!chartRef.value) return

  chartInstance.value = echarts.init(chartRef.value)
  
  const option = {
    grid: {
      left: '3%',
      right: '3%',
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
        fontSize: 11
      }
    },
    yAxis: {
      type: 'value',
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
    series: [
      {
        name: '涨停',
        type: 'line',
        data: [],
        lineStyle: {
          color: '#f56c6c',
          width: 2
        },
        itemStyle: {
          color: '#f56c6c'
        },
        symbol: 'circle',
        symbolSize: 4
      },
      {
        name: '跌停',
        type: 'line',
        data: [],
        lineStyle: {
          color: '#67c23a',
          width: 2
        },
        itemStyle: {
          color: '#67c23a'
        },
        symbol: 'circle',
        symbolSize: 4
      }
    ],
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(50, 50, 50, 0.9)',
      borderColor: 'transparent',
      textStyle: { color: '#fff' },
      formatter: (params) => {
        let result = `时间: ${params[0].axisValue}<br/>`
        params.forEach(param => {
          result += `${param.seriesName}: ${param.value}只<br/>`
        })
        return result
      }
    },
    legend: {
      data: ['涨停', '跌停'],
      bottom: 0,
      textStyle: {
        color: '#606266',
        fontSize: 12
      }
    }
  }

  chartInstance.value.setOption(option)
}

// 更新图表数据
const updateChart = (data) => {
  if (!chartInstance.value || !data.length) return

  const times = data.map(item => item.time)
  const limitUps = data.map(item => item.limitUpCount)
  const limitDowns = data.map(item => item.limitDownCount)

  chartInstance.value.setOption({
    xAxis: { data: times },
    series: [
      { data: limitUps },
      { data: limitDowns }
    ]
  })
}

// 获取数据
const fetchData = async () => {
  const processSentimentData = (data, isFromFallback) => {
    console.log('处理市场情绪数据:', data)
    
    // 处理不同的数据格式
    let processedData
    
    if (isFromFallback) {
      // 测试接口数据格式
      if (data.frontend_format) {
        processedData = data.frontend_format
      } else {
        processedData = {
          sentimentScore: data.sentimentScore || 0,
          yesterdayAvgChange: data.yesterdayAvgChange || 0,
          maxContinuousBoard: data.maxContinuousBoard || 0,
          limitUpCount: data.limitUpCount || 0,
          limitDownCount: data.limitDownCount || 0,
          continuousBoardRate: data.continuousBoardRate || 0,
          bombRate: data.bombRate || 0,
          timeseriesData: data.timeseriesData || []
        }
      }
    } else {
      // 正式API数据格式
      processedData = {
        sentimentScore: data.sentiment_score || data.sentimentScore || 0,
        yesterdayAvgChange: data.yesterday_avg_change || data.yesterdayAvgChange || 0,
        maxContinuousBoard: data.max_continuous_board || data.maxContinuousBoard || 0,
        limitUpCount: data.limit_up_count || data.limitUpCount || 0,
        limitDownCount: data.limit_down_count || data.limitDownCount || 0,
        continuousBoardRate: data.continuous_board_rate || data.continuousBoardRate || 0,
        bombRate: data.bomb_rate || data.bombRate || 0,
        timeseriesData: data.timeseries_data || data.timeseriesData || []
      }
    }
    
    sentimentData.value = {
      sentimentScore: processedData.sentimentScore || 0,
      yesterdayAvgChange: processedData.yesterdayAvgChange || 0,
      maxContinuousBoard: processedData.maxContinuousBoard || 0,
      limitUpCount: processedData.limitUpCount || 0,
      limitDownCount: processedData.limitDownCount || 0,
      continuousBoardRate: processedData.continuousBoardRate || 0,
      bombRate: processedData.bombRate || 0,
      timeseries: processedData.timeseriesData || []
    }
    
    console.log('处理后的市场情绪数据:', sentimentData.value)
    updateChart(processedData.timeseriesData || [])
    
    return sentimentData.value
  }
  
  return await fetchWithFallback(
    () => getSentimentData(),
    () => testSentimentDataMapping(),
    processSentimentData
  )
}

// 查看详情
const viewDetails = () => {
  console.log('查看情绪周期详情')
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
  await fetchData()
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
.sentiment-card {
  height: 400px;
  border-radius: 8px;
  transition: all 0.3s ease;
}

.sentiment-card:hover {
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

.card-content {
  height: 320px;
  display: flex;
  flex-direction: column;
}

.sentiment-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  padding: 16px;
  background: linear-gradient(135deg, #f8f9fa 0%, #e9ecef 100%);
  border-radius: 8px;
}

.sentiment-main {
  display: flex;
  align-items: center;
  gap: 16px;
}

.sentiment-temp {
  display: flex;
  align-items: baseline;
}

.temp-value {
  font-size: 36px;
  font-weight: 700;
  color: #303133;
}

.temp-unit {
  font-size: 18px;
  color: #606266;
  margin-left: 2px;
}

.sentiment-desc {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.sentiment-level {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.sentiment-status {
  font-size: 12px;
  color: #909399;
}

.sentiment-progress {
  width: 120px;
}

.key-metrics {
  margin-bottom: 16px;
}

.metric-card {
  text-align: center;
  border: 1px solid #f0f2f5;
  border-radius: 6px;
}

.metric-card :deep(.el-card__body) {
  padding: 12px 8px;
}

.metric-value {
  font-size: 18px;
  font-weight: 600;
  margin-bottom: 4px;
}

.metric-label {
  font-size: 11px;
  color: #909399;
}

.positive {
  color: #f56c6c;
}

.negative {
  color: #67c23a;
}

.neutral {
  color: #909399;
}

.board-height {
  color: #e6a23c;
}

.limit-count {
  color: #409eff;
}

.chart-container {
  flex: 1;
  min-height: 0;
}

.sentiment-chart {
  width: 100%;
  height: 100%;
}

/* 响应式适配 */
@media (max-width: 768px) {
  .sentiment-header {
    flex-direction: column;
    gap: 12px;
    text-align: center;
  }
  
  .sentiment-main {
    flex-direction: column;
    gap: 8px;
  }
  
  .temp-value {
    font-size: 28px;
  }
  
  .metric-value {
    font-size: 16px;
  }
}
</style>