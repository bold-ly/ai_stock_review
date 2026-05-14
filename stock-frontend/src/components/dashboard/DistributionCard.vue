<template>
  <el-card class="distribution-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon><DataAnalysis /></el-icon>
          <span class="card-title">市场涨跌分布</span>
          <el-tag v-if="dataSourceInfo" :type="getDataSourceType()" size="small" class="data-source-tag">
            {{ dataSourceInfo }}
          </el-tag>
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
            查看详情
          </el-button>
        </div>
      </div>
    </template>

    <div v-loading="loading" class="card-content">
      <!-- 汇总数据 -->
      <div class="summary-stats">
        <el-row :gutter="16">
          <el-col :span="8">
            <div class="stat-item positive">
              <div class="stat-value">{{ distributionData.totalUp }}</div>
              <div class="stat-label">上涨家数</div>
              <div class="stat-percent">{{ distributionData.upRatio.toFixed(1) }}%</div>
            </div>
          </el-col>
          <el-col :span="8">
            <div class="stat-item negative">
              <div class="stat-value">{{ distributionData.totalDown }}</div>
              <div class="stat-label">下跌家数</div>
              <div class="stat-percent">{{ distributionData.downRatio.toFixed(1) }}%</div>
            </div>
          </el-col>
          <el-col :span="8">
            <div class="stat-item neutral">
              <div class="stat-value">{{ distributionData.totalFlat }}</div>
              <div class="stat-label">平盘/停牌</div>
              <div class="stat-percent">{{ distributionData.flatRatio.toFixed(1) }}%</div>
            </div>
          </el-col>
        </el-row>
        
        <!-- 数据来源信息 -->
        <div class="data-source-info">
          <span class="total-stocks">总计: {{ distributionData.totalStocks }} 只</span>
        </div>
      </div>

      <!-- 分布柱状图 -->
      <div class="chart-container">
        <div ref="chartRef" class="distribution-chart"></div>
      </div>

      <!-- 市场解读 -->
      <div class="market-analysis">
        <el-alert
          :title="getMarketAnalysis()"
          type="info"
          :closable="false"
          show-icon
        />
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import { DataAnalysis, Refresh } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getDistributionData, getDistributionDataFromDB } from '@/api/distribution'
import { useDataSource } from '@/components/common/DataSourceMixin.js'

// 使用数据源混入
const { dataSourceInfo, loading, getDataSourceType, fetchWithFallback } = useDataSource()

// 图表相关
const chartRef = ref(null)
const chartInstance = ref(null)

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

// 初始化图表
const initChart = () => {
  console.log('initChart被调用, chartRef存在:', !!chartRef.value)
  
  if (!chartRef.value) {
    console.warn('图表容器DOM未就绪')
    return
  }

  // 检查容器尺寸
  const rect = chartRef.value.getBoundingClientRect()
  console.log('图表容器尺寸:', rect.width, 'x', rect.height)
  
  if (rect.width === 0 || rect.height === 0) {
    console.warn('图表容器尺寸为0，延迟初始化')
    setTimeout(() => initChart(), 100)
    return
  }

  try {
    chartInstance.value = echarts.init(chartRef.value)
    console.log('ECharts实例创建成功')
  } catch (error) {
    console.error('ECharts实例创建失败:', error)
    return
  }
  
  const option = {
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(50, 50, 50, 0.9)',
      borderColor: 'transparent',
      textStyle: { color: '#fff', fontSize: 12 },
      axisPointer: {
        type: 'shadow'
      },
      formatter: (params) => {
        if (!params || params.length === 0) return ''
        const point = params[0]
        return `${point.axisValue}: ${point.value}只`
      }
    },
    grid: {
      left: '3%',
      right: '3%',
      bottom: '20%',
      top: '10%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: ['跌停', '跌停-5%', '-5%~-1%', '-1%~0%', '平盘', '0%~1%', '1%~5%', '5%~涨停', '涨停'],
      axisLine: {
        lineStyle: { color: '#e4e7ed' }
      },
      axisTick: { show: false },
      axisLabel: {
        color: '#909399',
        fontSize: 10,
        rotate: 45,
        interval: 0
      }
    },
    yAxis: {
      type: 'value',
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: {
        color: '#909399',
        fontSize: 11,
        margin: 8,
        formatter: (value) => {
          // 大数值简化显示
          if (value >= 1000) {
            return (value / 1000).toFixed(1) + 'k'
          }
          return value
        }
      },
      splitLine: {
        lineStyle: { color: '#f0f2f5' }
      },
      // 设置合理的刻度间隔，避免重叠
      interval: 'auto',
      minInterval: 100
    },
    series: [{
      type: 'bar',
      data: [],
      barWidth: '70%',
      barMinHeight: 3,
      itemStyle: {
        color: (params) => {
          const colors = [
            '#67c23a', // 跌停 - 绿色
            '#85ce61', // 跌停-5% - 浅绿
            '#95d475', // -5%~-1% - 更浅绿
            '#b3e19d', // -1%~0% - 很浅绿
            '#909399', // 平盘 - 灰色
            '#fca5a5', // 0%~1% - 很浅红
            '#f78989', // 1%~5% - 浅红
            '#f56c6c', // 5%~涨停 - 红色
            '#e6a23c'  // 涨停 - 橙红色
          ]
          return colors[params.dataIndex] || '#409eff'
        }
      },
      label: {
        show: true,
        position: 'top',
        formatter: (params) => {
          return params.value > 0 ? params.value : ''
        },
        fontSize: 10,
        color: '#303133',
        fontWeight: 500,
        distance: 3
      }
    }]
  }

  chartInstance.value.setOption(option)
  console.log('图表配置设置成功')
}

// 更新图表数据
const updateChart = (data) => {
  console.log('updateChart被调用, chartInstance存在:', !!chartInstance.value)
  console.log('更新图表数据:', data)
  
  if (!chartInstance.value) {
    console.error('图表实例不存在，尝试重新初始化')
    initChart()
    if (!chartInstance.value) {
      console.error('重新初始化失败')
      return
    }
  }

  const chartData = [
    data.limitDown || 0,      // 跌停
    data.down5ToLimit || 0,   // 跌停-5%
    data.down1To5 || 0,       // -5%~-1%
    data.down0To1 || 0,       // -1%~0%
    data.flat || 0,           // 平盘
    data.up0To1 || 0,         // 0%~1%
    data.up1To5 || 0,         // 1%~5%
    data.up5ToLimit || 0,     // 5%~涨停
    data.limitUp || 0         // 涨停
  ]

  console.log('图表数据数组:', chartData)

  try {
    chartInstance.value.setOption({
      series: [{ data: chartData }]
    })
    console.log('图表更新成功')
  } catch (error) {
    console.error('图表更新失败:', error)
  }
}

// 获取市场解读
const getMarketAnalysis = () => {
  const data = distributionData.value
  const upRatio = data.upRatio
  const limitUpCount = data.limitUp
  const limitDownCount = data.limitDown
  
  if (upRatio >= 70) {
    return `市场情绪高涨，上涨家数占比${upRatio.toFixed(1)}%，多头占优，空间打开`
  } else if (upRatio >= 50) {
    return `市场情绪偏强，上涨家数占比${upRatio.toFixed(1)}%，多空相对均衡`
  } else if (upRatio >= 30) {
    return `市场情绪偏弱，上涨家数占比${upRatio.toFixed(1)}%，空头占优`
  } else {
    return `市场情绪低迷，上涨家数占比${upRatio.toFixed(1)}%，谨慎操作`
  }
}

// 获取数据
const fetchData = async () => {
  const processDistributionData = (data, isFromDatabase) => {
    console.log('处理涨跌分布数据:', data)
    
    // 统一处理数据格式 - 后端返回驼峰格式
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
    
    console.log('处理后的涨跌分布数据:', distributionData.value)
    console.log('图表数据检查 - limitUp:', distributionData.value.limitUp, 'totalStocks:', distributionData.value.totalStocks)
    updateChart(distributionData.value)
    
    return distributionData.value
  }
  
  return await fetchWithFallback(
    () => getDistributionData(),
    () => getDistributionDataFromDB(),
    processDistributionData
  )
}

// 查看详情
const viewDetails = () => {
  console.log('查看涨跌分布详情')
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
.distribution-card {
  min-height: 400px;
  height: auto;
  border-radius: 8px;
  transition: all 0.3s ease;
}

.distribution-card:hover {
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

.data-source-tag {
  margin-left: 8px;
}

.card-content {
  min-height: 320px;
  height: auto;
  display: flex;
  flex-direction: column;
}

.summary-stats {
  margin-bottom: 16px;
}

.data-source-info {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 12px;
  padding-top: 8px;
  border-top: 1px solid #f0f2f5;
}

.total-stocks {
  font-size: 12px;
  color: #909399;
}

.stat-item {
  text-align: center;
  padding: 12px;
  border-radius: 6px;
  background-color: #f8f9fa;
}

.stat-value {
  font-size: 24px;
  font-weight: 600;
  margin-bottom: 4px;
}

.stat-label {
  font-size: 12px;
  color: #606266;
  margin-bottom: 2px;
}

.stat-percent {
  font-size: 11px;
  font-weight: 500;
}

.positive .stat-value,
.positive .stat-percent {
  color: #f56c6c;
}

.negative .stat-value,
.negative .stat-percent {
  color: #67c23a;
}

.neutral .stat-value,
.neutral .stat-percent {
  color: #909399;
}

.chart-container {
  min-height: 180px;
  height: 250px;
  margin-bottom: 12px;
  position: relative;
}

.distribution-chart {
  width: 100%;
  height: 100%;
  min-height: 120px;
}

.market-analysis {
  margin-top: auto;
}

.market-analysis :deep(.el-alert) {
  border-radius: 6px;
  padding: 8px 12px;
}

.market-analysis :deep(.el-alert__title) {
  font-size: 13px;
  line-height: 1.4;
}

/* 响应式适配 */
@media (max-width: 768px) {
  .stat-value {
    font-size: 20px;
  }
  
  .stat-item {
    padding: 8px;
  }
}
</style>
