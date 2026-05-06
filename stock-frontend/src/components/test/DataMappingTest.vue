<template>
  <div class="data-mapping-test">
    <el-card class="test-card" shadow="hover">
      <template #header>
        <div class="card-header">
          <div class="header-left">
            <el-icon><DataAnalysis /></el-icon>
            <span class="card-title">数据字段映射测试</span>
          </div>
          <div class="header-right">
            <el-button type="primary" @click="runTest" :loading="testing">
              {{ testing ? '测试中...' : '运行测试' }}
            </el-button>
          </div>
        </div>
      </template>

      <div v-loading="testing" class="test-content">
        <!-- 测试结果概览 -->
        <div v-if="testResults" class="test-overview">
          <el-alert
            :title="getTestSummary()"
            :type="testResults.validation_results.data_integrity ? 'success' : 'warning'"
            :closable="false"
            show-icon
          />
        </div>

        <!-- 字段映射对比 -->
        <div v-if="testResults" class="mapping-comparison">
          <el-row :gutter="20">
            <!-- 后端格式 -->
            <el-col :span="12">
              <el-card class="format-card">
                <template #header>
                  <span class="format-title">后端格式 (snake_case)</span>
                </template>
                <div class="data-display">
                  <pre>{{ JSON.stringify(testResults.backend_format, null, 2) }}</pre>
                </div>
              </el-card>
            </el-col>

            <!-- 前端格式 -->
            <el-col :span="12">
              <el-card class="format-card">
                <template #header>
                  <span class="format-title">前端格式 (camelCase)</span>
                </template>
                <div class="data-display">
                  <pre>{{ JSON.stringify(testResults.frontend_format, null, 2) }}</pre>
                </div>
              </el-card>
            </el-col>
          </el-row>
        </div>

        <!-- 字段映射表 -->
        <div v-if="testResults" class="mapping-table">
          <h3>字段映射关系</h3>
          <el-table :data="mappingTableData" border stripe>
            <el-table-column prop="backendField" label="后端字段" width="200">
              <template #default="{ row }">
                <code>{{ row.backendField }}</code>
              </template>
            </el-table-column>
            <el-table-column prop="frontendField" label="前端字段" width="200">
              <template #default="{ row }">
                <code>{{ row.frontendField }}</code>
              </template>
            </el-table-column>
            <el-table-column prop="backendValue" label="后端值" width="120">
              <template #default="{ row }">
                <span :class="getValueClass(row.backendValue)">
                  {{ formatValue(row.backendValue) }}
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="frontendValue" label="前端值" width="120">
              <template #default="{ row }">
                <span :class="getValueClass(row.frontendValue)">
                  {{ formatValue(row.frontendValue) }}
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="match" label="匹配状态" width="100">
              <template #default="{ row }">
                <el-tag :type="row.match ? 'success' : 'danger'">
                  {{ row.match ? '✓ 匹配' : '✗ 不匹配' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="description" label="字段说明" min-width="150" />
          </el-table>
        </div>

        <!-- 验证结果 -->
        <div v-if="testResults" class="validation-results">
          <h3>数据验证结果</h3>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="总数计算正确">
              <el-tag :type="testResults.validation_results.total_calculation_correct ? 'success' : 'danger'">
                {{ testResults.validation_results.total_calculation_correct ? '✓ 正确' : '✗ 错误' }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="比例总和正确">
              <el-tag :type="testResults.validation_results.ratio_sum_correct ? 'success' : 'danger'">
                {{ testResults.validation_results.ratio_sum_correct ? '✓ 正确' : '✗ 错误' }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="数据完整性">
              <el-tag :type="testResults.validation_results.data_integrity ? 'success' : 'danger'">
                {{ testResults.validation_results.data_integrity ? '✓ 完整' : '✗ 缺失字段' }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="缺失字段">
              <span v-if="testResults.validation_results.missing_fields.length === 0" class="text-success">
                无缺失字段
              </span>
              <el-tag v-else type="danger">
                {{ testResults.validation_results.missing_fields.join(', ') }}
              </el-tag>
            </el-descriptions-item>
          </el-descriptions>
        </div>

        <!-- 测试信息 -->
        <div v-if="testResults" class="test-info">
          <h3>测试信息</h3>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="测试目的">
              {{ testResults.test_info.purpose }}
            </el-descriptions-item>
            <el-descriptions-item label="后端命名规范">
              {{ testResults.test_info.backend_naming }}
            </el-descriptions-item>
            <el-descriptions-item label="前端命名规范">
              {{ testResults.test_info.frontend_naming }}
            </el-descriptions-item>
            <el-descriptions-item label="字段总数">
              {{ testResults.test_info.total_fields }}
            </el-descriptions-item>
            <el-descriptions-item label="数据来源">
              {{ testResults.test_info.data_source }}
            </el-descriptions-item>
            <el-descriptions-item label="测试时间">
              {{ testResults.test_info.test_time }}
            </el-descriptions-item>
          </el-descriptions>
        </div>

        <!-- 图表预览 -->
        <div v-if="testResults" class="chart-preview">
          <h3>图表数据预览</h3>
          <div ref="chartRef" class="preview-chart"></div>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, computed, nextTick, onMounted, onUnmounted } from 'vue'
import { DataAnalysis } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import { testDataMapping } from '@/api/distribution'

// 响应式数据
const testing = ref(false)
const testResults = ref(null)
const chartRef = ref(null)
const chartInstance = ref(null)

// 字段说明映射
const fieldDescriptions = {
  'limit_down': '跌停股票数量',
  'down_5_to_limit': '跌幅5%-跌停股票数量',
  'down_1_to_5': '跌幅1%-5%股票数量',
  'down_0_to_1': '跌幅0%-1%股票数量',
  'flat': '平盘股票数量',
  'up_0_to_1': '涨幅0%-1%股票数量',
  'up_1_to_5': '涨幅1%-5%股票数量',
  'up_5_to_limit': '涨幅5%-涨停股票数量',
  'limit_up': '涨停股票数量',
  'total_up': '上涨股票总数',
  'total_down': '下跌股票总数',
  'total_flat': '平盘股票总数',
  'up_ratio': '上涨股票比例(%)',
  'down_ratio': '下跌股票比例(%)',
  'flat_ratio': '平盘股票比例(%)',
  'total_stocks': '股票总数',
  'data_source': '数据来源',
  'date': '数据时间'
}

// 计算映射表数据
const mappingTableData = computed(() => {
  if (!testResults.value) return []
  
  const { backend_format, frontend_format, field_mapping } = testResults.value
  
  return Object.entries(field_mapping).map(([backendField, frontendField]) => ({
    backendField,
    frontendField,
    backendValue: backend_format[backendField],
    frontendValue: frontend_format[frontendField],
    match: backend_format[backendField] === frontend_format[frontendField],
    description: fieldDescriptions[backendField] || '未知字段'
  }))
})

// 获取测试总结
const getTestSummary = () => {
  if (!testResults.value) return ''
  
  const { validation_results } = testResults.value
  const totalFields = mappingTableData.value.length
  const matchedFields = mappingTableData.value.filter(item => item.match).length
  
  if (validation_results.data_integrity) {
    return `✅ 测试通过！所有 ${totalFields} 个字段映射正确，数据完整性验证通过`
  } else {
    return `⚠️ 测试发现问题：${totalFields - matchedFields} 个字段不匹配，请检查字段映射`
  }
}

// 获取值的样式类
const getValueClass = (value) => {
  if (typeof value === 'number') {
    if (value > 0) return 'text-success'
    if (value < 0) return 'text-danger'
    return 'text-info'
  }
  return ''
}

// 格式化值显示
const formatValue = (value) => {
  if (typeof value === 'number') {
    return value.toLocaleString()
  }
  return value
}

// 初始化图表
const initChart = () => {
  if (!chartRef.value) return

  chartInstance.value = echarts.init(chartRef.value)
  
  const option = {
    title: {
      text: '涨跌分布测试数据',
      left: 'center',
      textStyle: { fontSize: 14 }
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

// 更新图表数据
const updateChart = (data) => {
  if (!chartInstance.value || !data) return

  const chartData = [
    data.limitDown,
    data.down5ToLimit,
    data.down1To5,
    data.down0To1,
    data.flat,
    data.up0To1,
    data.up1To5,
    data.up5ToLimit,
    data.limitUp
  ]

  chartInstance.value.setOption({
    series: [{ data: chartData }]
  })
}

// 运行测试
const runTest = async () => {
  try {
    testing.value = true
    ElMessage.info('开始运行数据字段映射测试...')
    
    const response = await testDataMapping()
    
    if (response.success) {
      testResults.value = response.data
      ElMessage.success('测试完成！')
      
      // 更新图表
      await nextTick()
      if (testResults.value.frontend_format) {
        updateChart(testResults.value.frontend_format)
      }
    } else {
      ElMessage.error('测试失败：' + response.message)
    }
  } catch (error) {
    console.error('测试失败:', error)
    ElMessage.error('测试失败：' + error.message)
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
.data-mapping-test {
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

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.card-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.test-content {
  min-height: 400px;
}

.test-overview {
  margin-bottom: 24px;
}

.mapping-comparison {
  margin-bottom: 24px;
}

.format-card {
  height: 400px;
}

.format-title {
  font-weight: 600;
  color: #303133;
}

.data-display {
  height: 320px;
  overflow-y: auto;
  background-color: #f8f9fa;
  padding: 12px;
  border-radius: 4px;
}

.data-display pre {
  margin: 0;
  font-size: 12px;
  line-height: 1.4;
  color: #606266;
}

.mapping-table,
.validation-results,
.test-info,
.chart-preview {
  margin-bottom: 24px;
}

.mapping-table h3,
.validation-results h3,
.test-info h3,
.chart-preview h3 {
  margin-bottom: 16px;
  color: #303133;
  font-size: 16px;
  font-weight: 600;
}

.preview-chart {
  height: 300px;
  border: 1px solid #e4e7ed;
  border-radius: 4px;
}

.text-success {
  color: #67c23a;
}

.text-danger {
  color: #f56c6c;
}

.text-info {
  color: #909399;
}

code {
  background-color: #f1f2f3;
  padding: 2px 4px;
  border-radius: 3px;
  font-size: 12px;
  color: #e6a23c;
}
</style>