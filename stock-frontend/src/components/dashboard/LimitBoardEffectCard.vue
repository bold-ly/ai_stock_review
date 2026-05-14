<template>
  <el-card class="effect-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon><Promotion /></el-icon>
          <span class="card-title">赚钱效应</span>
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
            效应分析
          </el-button>
        </div>
      </div>
    </template>

    <div v-loading="loading" class="card-content">
      <!-- 核心指标 -->
      <div class="effect-metrics">
        <el-row :gutter="16">
          <el-col :span="8">
            <div class="metric-card">
              <div class="metric-value success-rate">
                {{ effectData.successRate.toFixed(1) }}%
              </div>
              <div class="metric-label">打板成功率</div>
              <el-progress
                :percentage="effectData.successRate"
                :stroke-width="4"
                :show-text="false"
                color="#67c23a"
              />
            </div>
          </el-col>
          <el-col :span="8">
            <div class="metric-card">
              <div class="metric-value profit-rate" :class="getProfitClass()">
                {{ formatPercent(effectData.profitRate) }}
              </div>
              <div class="metric-label">打板盈利率</div>
              <el-progress
                :percentage="Math.abs(effectData.profitRate) * 10"
                :stroke-width="4"
                :show-text="false"
                :color="getProfitColor()"
              />
            </div>
          </el-col>
          <el-col :span="8">
            <div class="metric-card">
              <div class="metric-value comprehensive-score">
                {{ effectData.comprehensiveScore.toFixed(0) }}分
              </div>
              <div class="metric-label">综合评分</div>
              <el-progress
                :percentage="effectData.comprehensiveScore"
                :stroke-width="4"
                :show-text="false"
                :color="getScoreColor()"
              />
            </div>
          </el-col>
        </el-row>
      </div>

      <!-- 效应等级 -->
      <div class="effect-level">
        <el-tag
          :type="getEffectTagType()"
          effect="light"
          size="large"
          class="level-tag"
        >
          {{ getEffectLevel() }} · {{ getRiskLevel() }}风险
        </el-tag>
        <span class="non-yizi-count">昨日非一字涨停: {{ effectData.nonYiziCount }}只</span>
      </div>

      <!-- 收益分布图 -->
      <div class="chart-container">
        <div class="chart-title">今日开盘涨幅分布</div>
        <div ref="chartRef" class="effect-chart"></div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { Promotion, Refresh } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getLimitBoardEffectData, getLimitBoardEffectDataFromDB } from '@/api/limitBoard'
import { useDataSource } from '@/components/common/DataSourceMixin.js'

// 使用数据源混入
const { dataSourceInfo, loading, getDataSourceType, fetchWithFallback } = useDataSource()
const chartRef = ref(null)
const chartInstance = ref(null)

const effectData = ref({
  successRate: 0,
  profitRate: 0,
  comprehensiveScore: 0,
  nonYiziCount: 0,
  distribution: {
    down10: 0,
    down8: 0,
    down6: 0,
    down4: 0,
    down2: 0,
    flat: 0,
    up2: 0,
    up4: 0,
    up6: 0,
    up8: 0,
    up10: 0
  }
})

// 计算属性
const getEffectLevel = () => {
  const score = effectData.value.comprehensiveScore
  if (score >= 80) return '极强效应'
  if (score >= 60) return '强效应'
  if (score >= 40) return '中等效应'
  if (score >= 20) return '弱效应'
  return '极弱效应'
}

const getRiskLevel = () => {
  const score = effectData.value.comprehensiveScore
  if (score >= 80) return '低'
  if (score >= 60) return '较低'
  if (score >= 40) return '中等'
  if (score >= 20) return '较高'
  return '高'
}

const getEffectTagType = () => {
  const score = effectData.value.comprehensiveScore
  if (score >= 80) return 'success'
  if (score >= 60) return 'warning'
  if (score >= 40) return 'info'
  return 'danger'
}

const getProfitClass = () => {
  const rate = effectData.value.profitRate
  if (rate > 0) return 'positive'
  if (rate < 0) return 'negative'
  return 'neutral'
}

const getProfitColor = () => {
  const rate = effectData.value.profitRate
  return rate >= 0 ? '#f56c6c' : '#67c23a'
}

const getScoreColor = () => {
  const score = effectData.value.comprehensiveScore
  if (score >= 80) return '#67c23a'
  if (score >= 60) return '#e6a23c'
  if (score >= 40) return '#409eff'
  return '#f56c6c'
}

// 格式化函数
const formatPercent = (value) => {
  if (value > 0) return `+${value.toFixed(2)}%`
  return `${value.toFixed(2)}%`
}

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
      bottom: '8%',
      top: '10%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: ['-10%', '-8%', '-6%', '-4%', '-2%', '0%', '+2%', '+4%', '+6%', '+8%', '+10%'],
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
      },
      minInterval: 1,
      scale: true
    },
    series: [{
      type: 'bar',
      data: [],
      barWidth: '60%',
      barMinHeight: 3,
      itemStyle: {
        color: (params) => {
          const colors = [
            '#67c23a', '#85ce61', '#95d475', '#b3e19d', '#c0c4cc',
            '#909399', '#fca5a5', '#f78989', '#f56c6c', '#e6a23c', '#f56c6c'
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
        fontSize: 11,
        color: '#303133',
        fontWeight: 500,
        distance: 5
      }
    }]
  }

  chartInstance.value.setOption(option)
  console.log('图表配置设置成功')
}

// 更新图表数据
const updateChart = (distribution) => {
  console.log('updateChart被调用, chartInstance存在:', !!chartInstance.value)
  console.log('分布数据:', distribution)
  
  if (!chartInstance.value) {
    console.error('图表实例不存在，尝试重新初始化')
    initChart()
    if (!chartInstance.value) {
      console.error('重新初始化失败')
      return
    }
  }

  const chartData = [
    distribution.down10 || 0,
    distribution.down8 || 0,
    distribution.down6 || 0,
    distribution.down4 || 0,
    distribution.down2 || 0,
    distribution.flat || 0,
    distribution.up2 || 0,
    distribution.up4 || 0,
    distribution.up6 || 0,
    distribution.up8 || 0,
    distribution.up10 || 0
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

// 获取数据
const fetchData = async () => {
  const processEffectData = (data, isFromDatabase) => {
    console.log('处理打板效应数据:', data)
    
    // 统一处理数据格式 - 后端返回驼峰格式
    effectData.value = {
      successRate: data.successRate || data.success_rate || 0,
      profitRate: data.profitRate || data.profit_rate || 0,
      comprehensiveScore: data.comprehensiveScore || data.comprehensive_score || 0,
      nonYiziCount: data.nonYiziCount || data.non_yizi_count || 0,
      distribution: {
        down10: data.distDown10 || data.dist_down_10 || 0,
        down8: data.distDown8 || data.dist_down_8 || 0,
        down6: data.distDown6 || data.dist_down_6 || 0,
        down4: data.distDown4 || data.dist_down_4 || 0,
        down2: data.distDown2 || data.dist_down_2 || 0,
        flat: data.distFlat || data.dist_flat || 0,
        up2: data.distUp2 || data.dist_up_2 || 0,
        up4: data.distUp4 || data.dist_up_4 || 0,
        up6: data.distUp6 || data.dist_up_6 || 0,
        up8: data.distUp8 || data.dist_up_8 || 0,
        up10: data.distUp10 || data.dist_up_10 || 0
      }
    }
    
    console.log('处理后的打板效应数据:', effectData.value)
    console.log('分布数据:', effectData.value.distribution)
    updateChart(effectData.value.distribution)
    
    return effectData.value
  }
  
  return await fetchWithFallback(
    () => getLimitBoardEffectData(),
    () => getLimitBoardEffectDataFromDB(),
    processEffectData
  )
}

// 查看详情
const viewDetails = () => {
  console.log('查看赚钱效应详细分析')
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
.effect-card {
  min-height: 400px;
  height: auto;
  border-radius: 8px;
  transition: all 0.3s ease;
}

.effect-card:hover {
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
  gap: 16px;
}

.effect-metrics {
  margin-bottom: 8px;
}

.metric-card {
  text-align: center;
  padding: 12px;
  background-color: #f8f9fa;
  border-radius: 6px;
}

.metric-value {
  font-size: 20px;
  font-weight: 600;
  margin-bottom: 4px;
}

.metric-label {
  font-size: 12px;
  color: #909399;
  margin-bottom: 8px;
}

.success-rate {
  color: #67c23a;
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

.comprehensive-score {
  color: #409eff;
}

.effect-level {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 16px;
  background-color: #f8f9fa;
  border-radius: 6px;
}

.level-tag {
  font-size: 14px;
  padding: 8px 16px;
}

.non-yizi-count {
  font-size: 13px;
  color: #606266;
}

.chart-container {
  min-height: 150px;
  margin-top: 8px;
  position: relative;
}

.chart-title {
  font-size: 13px;
  color: #606266;
  margin-bottom: 8px;
  text-align: center;
}

.effect-chart {
  width: 100%;
  height: calc(100% - 24px);
  min-height: 100px;
}

/* 响应式适配 */
@media (max-width: 768px) {
  .effect-level {
    flex-direction: column;
    gap: 8px;
    text-align: center;
  }
  
  .metric-value {
    font-size: 18px;
  }
}
</style>
