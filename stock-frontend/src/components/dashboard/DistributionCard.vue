<template>
  <el-card class="distribution-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon><DataAnalysis /></el-icon>
          <span class="card-title">市场涨跌分布</span>
        </div>
        <div class="header-right">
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
          <el-tag v-if="dataSourceInfo" :type="getDataSourceType()" size="small">
            {{ dataSourceInfo }}
          </el-tag>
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
import { DataAnalysis } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getDistributionData, testDataMapping } from '@/api/distribution'

// 响应式数据
const loading = ref(false)
const chartRef = ref(null)
const chartInstance = ref(null)
const dataSourceInfo = ref('')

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
      data: ['跌停', '跌停-5%', '-5%~-1%', '-1%~0%', '平盘', '0%~1%', '1%~5%', '5%~涨停', '涨停'],
      axisLine: {
        lineStyle: { color: '#e4e7ed' }
      },
      axisTick: { show: false },
      axisLabel: {
        color: '#909399',
        fontSize: 11,
        rotate: 45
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
    series: [{
      type: 'bar',
      data: [],
      barWidth: '70%',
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
      }
    }],
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(50, 50, 50, 0.9)',
      borderColor: 'transparent',
      textStyle: { color: '#fff' },
      formatter: (params) => {
        const point = params[0]
        return `${point.axisValue}: ${point.value}只`
      }
    }
  }

  chartInstance.value.setOption(option)
}

// 更新图表数据
const updateChart = (data) => {
  if (!chartInstance.value) return

  console.log('更新图表数据:', data)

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

  chartInstance.value.setOption({
    series: [{ data: chartData }]
  })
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

// 获取数据来源类型
const getDataSourceType = () => {
  if (dataSourceInfo.value.includes('实时')) return 'success'
  if (dataSourceInfo.value.includes('数据库')) return 'info'
  if (dataSourceInfo.value.includes('历史')) return 'warning'
  if (dataSourceInfo.value.includes('模拟')) return 'danger'
  return 'info'
}

// 获取数据
const fetchData = async () => {
  try {
    loading.value = true
    console.log('开始获取涨跌分布数据...')
    
    // 调用修复后的市场分布API
    const response = await getDistributionData()
    
    if (response.success && response.data) {
      console.log('API返回数据:', response.data)
      
      // 直接使用驼峰格式的数据
      distributionData.value = {
        limitDown: response.data.limitDown || 0,
        down5ToLimit: response.data.down5ToLimit || 0,
        down1To5: response.data.down1To5 || 0,
        down0To1: response.data.down0To1 || 0,
        flat: response.data.flat || 0,
        up0To1: response.data.up0To1 || 0,
        up1To5: response.data.up1To5 || 0,
        up5ToLimit: response.data.up5ToLimit || 0,
        limitUp: response.data.limitUp || 0,
        totalUp: response.data.totalUp || 0,
        totalDown: response.data.totalDown || 0,
        totalFlat: response.data.totalFlat || 0,
        upRatio: response.data.upRatio || 0,
        downRatio: response.data.downRatio || 0,
        flatRatio: response.data.flatRatio || 0,
        totalStocks: response.data.totalStocks || 0
      }
      
      console.log('处理后的数据:', distributionData.value)
      
      // 检查数据来源
      let sourceInfo = '实时数据'
      if (response.data.fromDatabase) {
        sourceInfo = '数据库数据'
      }
      if (response.data.isHistorical) {
        sourceInfo = `历史数据 (${response.data.historicalDate})`
      }
      if (response.data.isMock) {
        sourceInfo = '模拟数据'
      }
      dataSourceInfo.value = sourceInfo
      
      console.log('数据来源:', sourceInfo)
      
      updateChart(distributionData.value)
    } else {
      console.error('API返回失败:', response.message)
    }
  } catch (error) {
    console.error('获取涨跌分布数据失败:', error)
    
    // 如果API调用失败，尝试使用测试接口获取数据
    try {
      console.log('尝试使用测试接口获取数据...')
      const testResponse = await testDataMapping()
      
      if (testResponse.success && testResponse.data && testResponse.data.frontend_format) {
        console.log('测试接口返回数据:', testResponse.data.frontend_format)
        
        const testData = testResponse.data.frontend_format
        distributionData.value = {
          limitDown: testData.limitDown || 0,
          down5ToLimit: testData.down5ToLimit || 0,
          down1To5: testData.down1To5 || 0,
          down0To1: testData.down0To1 || 0,
          flat: testData.flat || 0,
          up0To1: testData.up0To1 || 0,
          up1To5: testData.up1To5 || 0,
          up5ToLimit: testData.up5ToLimit || 0,
          limitUp: testData.limitUp || 0,
          totalUp: testData.totalUp || 0,
          totalDown: testData.totalDown || 0,
          totalFlat: testData.totalFlat || 0,
          upRatio: testData.upRatio || 0,
          downRatio: testData.downRatio || 0,
          flatRatio: testData.flatRatio || 0,
          totalStocks: testData.totalStocks || 0
        }
        
        console.log('使用测试数据:', distributionData.value)
        dataSourceInfo.value = '测试接口数据'
        updateChart(distributionData.value)
      }
    } catch (testError) {
      console.error('测试接口也失败:', testError)
    }
  } finally {
    loading.value = false
  }
}

// 查看详情
const viewDetails = () => {
  console.log('查看涨跌分布详情')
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
.distribution-card {
  height: 400px;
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

.card-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.card-content {
  height: 320px;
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
  flex: 1;
  min-height: 0;
  margin-bottom: 12px;
}

.distribution-chart {
  width: 100%;
  height: 100%;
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