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
        <div class="chart-title">昨日涨停次日涨幅分布</div>
        <div ref="chartRef" class="effect-chart"></div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { Promotion } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getLimitBoardEffectData, testLimitBoardEffectDataMapping } from '@/api/limitBoard'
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
  if (!chartRef.value) return

  chartInstance.value = echarts.init(chartRef.value)
  
  const option = {
    grid: {
      left: '3%',
      right: '3%',
      bottom: '8%',
      top: '5%',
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
      }
    },
    series: [{
      type: 'bar',
      data: [],
      barWidth: '60%',
      itemStyle: {
        color: (params) => {
          const colors = [
            '#67c23a', '#85ce61', '#95d475', '#b3e19d', '#c0c4cc',
            '#909399', '#fca5a5', '#f78989', '#f56c6c', '#e6a23c', '#f56c6c'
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
const updateChart = (distribution) => {
  if (!chartInstance.value) return

  const chartData = [
    distribution.down10,
    distribution.down8,
    distribution.down6,
    distribution.down4,
    distribution.down2,
    distribution.flat,
    distribution.up2,
    distribution.up4,
    distribution.up6,
    distribution.up8,
    distribution.up10
  ]

  chartInstance.value.setOption({
    series: [{ data: chartData }]
  })
}

// 获取数据
const fetchData = async () => {
  const processEffectData = (data, isFromFallback) => {
    console.log('处理打板效应数据:', data)
    
    // 处理不同的数据格式
    let processedData
    
    if (isFromFallback) {
      // 测试接口数据格式
      if (data.frontend_format) {
        processedData = data.frontend_format
      } else {
        processedData = {
          successRate: data.successRate || 0,
          profitRate: data.profitRate || 0,
          comprehensiveScore: data.comprehensiveScore || 0,
          nonYiziCount: data.nonYiziCount || 0,
          distDown10: data.distDown10 || 0,
          distDown8: data.distDown8 || 0,
          distDown6: data.distDown6 || 0,
          distDown4: data.distDown4 || 0,
          distDown2: data.distDown2 || 0,
          distFlat: data.distFlat || 0,
          distUp2: data.distUp2 || 0,
          distUp4: data.distUp4 || 0,
          distUp6: data.distUp6 || 0,
          distUp8: data.distUp8 || 0,
          distUp10: data.distUp10 || 0
        }
      }
    } else {
      // 正式API数据格式
      processedData = {
        successRate: data.success_rate || data.successRate || 0,
        profitRate: data.profit_rate || data.profitRate || 0,
        comprehensiveScore: data.comprehensive_score || data.comprehensiveScore || 0,
        nonYiziCount: data.non_yizi_count || data.nonYiziCount || 0,
        distDown10: data.dist_down_10 || data.distDown10 || 0,
        distDown8: data.dist_down_8 || data.distDown8 || 0,
        distDown6: data.dist_down_6 || data.distDown6 || 0,
        distDown4: data.dist_down_4 || data.distDown4 || 0,
        distDown2: data.dist_down_2 || data.distDown2 || 0,
        distFlat: data.dist_flat || data.distFlat || 0,
        distUp2: data.dist_up_2 || data.distUp2 || 0,
        distUp4: data.dist_up_4 || data.distUp4 || 0,
        distUp6: data.dist_up_6 || data.distUp6 || 0,
        distUp8: data.dist_up_8 || data.distUp8 || 0,
        distUp10: data.dist_up_10 || data.distUp10 || 0
      }
    }
    
    effectData.value = {
      successRate: processedData.successRate || 0,
      profitRate: processedData.profitRate || 0,
      comprehensiveScore: processedData.comprehensiveScore || 0,
      nonYiziCount: processedData.nonYiziCount || 0,
      distribution: {
        down10: processedData.distDown10 || 0,
        down8: processedData.distDown8 || 0,
        down6: processedData.distDown6 || 0,
        down4: processedData.distDown4 || 0,
        down2: processedData.distDown2 || 0,
        flat: processedData.distFlat || 0,
        up2: processedData.distUp2 || 0,
        up4: processedData.distUp4 || 0,
        up6: processedData.distUp6 || 0,
        up8: processedData.distUp8 || 0,
        up10: processedData.distUp10 || 0
      }
    }
    
    console.log('处理后的打板效应数据:', effectData.value)
    updateChart(effectData.value.distribution)
    
    return effectData.value
  }
  
  return await fetchWithFallback(
    () => getLimitBoardEffectData(),
    () => testLimitBoardEffectDataMapping(),
    processEffectData
  )
}

// 查看详情
const viewDetails = () => {
  console.log('查看赚钱效应详细分析')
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
.effect-card {
  height: 400px;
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
  flex: 1;
  min-height: 0;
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