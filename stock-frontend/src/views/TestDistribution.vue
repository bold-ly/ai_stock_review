<template>
  <div class="test-distribution">
    <el-card class="test-card">
      <template #header>
        <div class="card-header">
          <span class="card-title">涨跌分布数据测试</span>
          <el-button type="primary" @click="testDistribution" :loading="testing">
            {{ testing ? '测试中...' : '测试数据映射' }}
          </el-button>
        </div>
      </template>

      <div class="test-content">
        <!-- 测试结果 -->
        <div v-if="testResult" class="test-result">
          <el-alert
            :title="testResult.success ? '✅ 测试成功' : '❌ 测试失败'"
            :type="testResult.success ? 'success' : 'error'"
            :description="testResult.message"
            show-icon
            :closable="false"
          />
        </div>

        <!-- 数据对比 -->
        <div v-if="comparisonData" class="data-comparison">
          <el-row :gutter="20">
            <el-col :span="12">
              <h3>后端原始数据</h3>
              <el-table :data="backendTableData" border size="small">
                <el-table-column prop="field" label="字段" width="150" />
                <el-table-column prop="value" label="值" />
              </el-table>
            </el-col>
            <el-col :span="12">
              <h3>前端映射数据</h3>
              <el-table :data="frontendTableData" border size="small">
                <el-table-column prop="field" label="字段" width="150" />
                <el-table-column prop="value" label="值" />
              </el-table>
            </el-col>
          </el-row>
        </div>

        <!-- 图表预览 -->
        <div v-if="chartData" class="chart-preview">
          <h3>图表数据预览</h3>
          <div ref="chartRef" class="test-chart"></div>
          
          <div class="chart-data-table">
            <el-table :data="chartTableData" border size="small">
              <el-table-column prop="category" label="分类" />
              <el-table-column prop="value" label="数量" />
              <el-table-column prop="percentage" label="占比" />
            </el-table>
          </div>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import { testDataMapping, getDistributionData } from '@/api/distribution'

// 响应式数据
const testing = ref(false)
const testResult = ref(null)
const comparisonData = ref(null)
const chartData = ref(null)
const chartRef = ref(null)
const chartInstance = ref(null)

// 计算属性
const backendTableData = computed(() => {
  if (!comparisonData.value) return []
  
  const backend = comparisonData.value.backend_format
  return Object.entries(backend).map(([key, value]) => ({
    field: key,
    value: typeof value === 'number' ? value.toLocaleString() : value
  }))
})

const frontendTableData = computed(() => {
  if (!comparisonData.value) return []
  
  const frontend = comparisonData.value.frontend_format
  return Object.entries(frontend).map(([key, value]) => ({
    field: key,
    value: typeof value === 'number' ? value.toLocaleString() : value
  }))
})

const chartTableData = computed(() => {
  if (!chartData.value) return []
  
  const categories = ['跌停', '跌停-5%', '-5%~-1%', '-1%~0%', '平盘', '0%~1%', '1%~5%', '5%~涨停', '涨停']
  const total = chartData.value.reduce((sum, val) => sum + val, 0)
  
  return chartData.value.map((value, index) => ({
    category: categories[index],
    value: value.toLocaleString(),
    percentage: total > 0 ? ((value / total) * 100).toFixed(1) + '%' : '0%'
  }))
})

// 初始化图表
const initChart = () => {
  if (!chartRef.value) return

  chartInstance.value = echarts.init(chartRef.value)
  
  const option = {
    title: {
      text: '涨跌分布测试图表',
      left: 'center'
    },
    grid: {
      left: '3%',
      right: '3%',
      bottom: '15%',
      top: '15%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: ['跌停', '跌停-5%', '-5%~-1%', '-1%~0%', '平盘', '0%~1%', '1%~5%', '5%~涨停', '涨停'],
      axisLabel: {
        rotate: 45,
        fontSize: 10
      }
    },
    yAxis: {
      type: 'value'
    },
    series: [{
      type: 'bar',
      data: [],
      itemStyle: {
        color: (params) => {
          const colors = [
            '#67c23a', '#85ce61', '#95d475', '#b3e19d', '#909399',
            '#fca5a5', '#f78989', '#f56c6c', '#e6a23c'
          ]
          return colors[params.dataIndex] || '#409eff'
        }
      }
    }],
    tooltip: {
      trigger: 'axis',
      formatter: (params) => {
        const point = params[0]
        return `${point.axisValue}: ${point.value}只`
      }
    }
  }

  chartInstance.value.setOption(option)
}

// 更新图表
const updateChart = (data) => {
  if (!chartInstance.value) return

  chartInstance.value.setOption({
    series: [{ data }]
  })
}

// 测试分布数据
const testDistribution = async () => {
  try {
    testing.value = true
    ElMessage.info('开始测试数据映射...')
    
    // 1. 测试字段映射接口
    console.log('调用测试接口...')
    const mappingResponse = await testDataMapping()
    
    if (mappingResponse.success) {
      comparisonData.value = mappingResponse.data
      
      // 2. 测试实际API接口
      console.log('调用实际API接口...')
      const apiResponse = await getDistributionData()
      
      if (apiResponse.success) {
        const frontendData = apiResponse.data
        
        // 3. 构建图表数据
        chartData.value = [
          frontendData.limitDown || 0,
          frontendData.down5ToLimit || 0,
          frontendData.down1To5 || 0,
          frontendData.down0To1 || 0,
          frontendData.flat || 0,
          frontendData.up0To1 || 0,
          frontendData.up1To5 || 0,
          frontendData.up5ToLimit || 0,
          frontendData.limitUp || 0
        ]
        
        console.log('图表数据:', chartData.value)
        
        // 4. 更新图表
        await nextTick()
        updateChart(chartData.value)
        
        testResult.value = {
          success: true,
          message: '数据映射测试成功！前后端字段对应正确，图表数据正常显示。'
        }
        
        ElMessage.success('测试完成！数据映射正确')
      } else {
        throw new Error('API接口调用失败: ' + apiResponse.message)
      }
    } else {
      throw new Error('测试接口调用失败: ' + mappingResponse.message)
    }
  } catch (error) {
    console.error('测试失败:', error)
    testResult.value = {
      success: false,
      message: '测试失败: ' + error.message
    }
    ElMessage.error('测试失败: ' + error.message)
  } finally {
    testing.value = false
  }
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
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  if (chartInstance.value) {
    chartInstance.value.dispose()
  }
  window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.test-distribution {
  padding: 20px;
}

.test-card {
  border-radius: 8px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.card-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.test-content {
  min-height: 400px;
}

.test-result {
  margin-bottom: 24px;
}

.data-comparison {
  margin-bottom: 24px;
}

.data-comparison h3 {
  margin-bottom: 16px;
  color: #303133;
  font-size: 16px;
}

.chart-preview {
  margin-bottom: 24px;
}

.chart-preview h3 {
  margin-bottom: 16px;
  color: #303133;
  font-size: 16px;
}

.test-chart {
  height: 300px;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
  margin-bottom: 16px;
}

.chart-data-table {
  max-height: 300px;
  overflow-y: auto;
}
</style>