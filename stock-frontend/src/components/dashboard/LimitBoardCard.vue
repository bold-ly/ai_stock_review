<template>
  <el-card class="limit-board-card" shadow="hover">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon><Trophy /></el-icon>
          <span class="card-title">涨停强度</span>
          <el-tag v-if="dataSourceInfo" :type="getDataSourceType()" size="small" class="data-source-tag">
            {{ dataSourceInfo }}
          </el-tag>
        </div>
        <div class="header-right">
          <el-button type="primary" link size="small" @click="viewDetails">
            详细分析
          </el-button>
        </div>
      </div>
    </template>

    <div v-loading="loading" class="card-content">
      <!-- 涨停强度环形进度条 -->
      <div class="strength-section">
        <div class="strength-chart">
          <el-progress
            type="circle"
            :percentage="limitBoardData.strengthScore"
            :width="120"
            :stroke-width="8"
            :color="getStrengthColor()"
          >
            <template #default="{ percentage }">
              <div class="progress-content">
                <div class="strength-value">{{ percentage.toFixed(1) }}%</div>
                <div class="strength-label">涨停强度</div>
              </div>
            </template>
          </el-progress>
        </div>
        
        <div class="strength-metrics">
          <div class="metric-item">
            <div class="metric-title">炸板率</div>
            <div class="metric-value" :class="getBombRateClass()">
              {{ limitBoardData.bombRate.toFixed(2) }}%
            </div>
          </div>
          <div class="metric-item">
            <div class="metric-title">封板资金</div>
            <div class="metric-value seal-amount">
              {{ limitBoardData.sealAmount.toFixed(0) }}亿
            </div>
          </div>
        </div>
      </div>

      <!-- 最高连板信息 -->
      <div class="max-board-section">
        <el-alert
          :title="`市场最高连板：${limitBoardData.maxBoardStock} (${limitBoardData.maxBoardCount}连板)`"
          type="warning"
          :closable="false"
          show-icon
        />
      </div>

      <!-- 连板梯队表格 -->
      <div class="ladder-section">
        <div class="section-title">连板梯队分布</div>
        <el-table
          :data="ladderTableData"
          size="small"
          :show-header="false"
          class="ladder-table"
        >
          <el-table-column prop="label" width="80" />
          <el-table-column prop="count" width="60" align="center">
            <template #default="{ row }">
              <span class="count-value">{{ row.count }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="rate" align="right">
            <template #default="{ row }">
              <el-progress
                :percentage="row.rate"
                :stroke-width="6"
                :show-text="false"
                :color="row.color"
              />
              <span class="rate-text">{{ row.rate.toFixed(1) }}%</span>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { Trophy } from '@element-plus/icons-vue'
import { getLimitBoardData, testLimitBoardDataMapping } from '@/api/limitBoard'
import { useDataSource } from '@/components/common/DataSourceMixin.js'

// 使用数据源混入
const { dataSourceInfo, loading, getDataSourceType, fetchWithFallback } = useDataSource()

const limitBoardData = ref({
  strengthScore: 0,
  bombRate: 0,
  sealAmount: 0,
  maxBoardStock: '',
  maxBoardCount: 0,
  oneBoard: 0,
  twoBoard: 0,
  threeBoard: 0,
  highBoard: 0,
  oneBoardRate: 0,
  twoBoardRate: 0,
  threeBoardRate: 0,
  highBoardRate: 0,
  limitUpCount: 0
})

// 计算属性
const ladderTableData = computed(() => [
  {
    label: '一板',
    count: limitBoardData.value.oneBoard,
    rate: limitBoardData.value.oneBoardRate,
    color: '#67c23a'
  },
  {
    label: '二板',
    count: limitBoardData.value.twoBoard,
    rate: limitBoardData.value.twoBoardRate,
    color: '#e6a23c'
  },
  {
    label: '三板',
    count: limitBoardData.value.threeBoard,
    rate: limitBoardData.value.threeBoardRate,
    color: '#f56c6c'
  },
  {
    label: '高度板',
    count: limitBoardData.value.highBoard,
    rate: limitBoardData.value.highBoardRate,
    color: '#909399'
  }
])

// 获取强度颜色
const getStrengthColor = () => {
  const score = limitBoardData.value.strengthScore
  if (score >= 80) return '#f56c6c'
  if (score >= 60) return '#e6a23c'
  if (score >= 40) return '#409eff'
  return '#67c23a'
}

// 获取炸板率样式类
const getBombRateClass = () => {
  const rate = limitBoardData.value.bombRate
  if (rate <= 10) return 'excellent'
  if (rate <= 20) return 'good'
  if (rate <= 30) return 'normal'
  return 'poor'
}

// 计算涨停强度评分
const calculateStrengthScore = (data) => {
  const bombRate = data.bombRate || 0
  const highBoardRate = data.highBoardRate || 0
  const limitUpCount = data.limitUpCount || 0
  
  // 基础分数：涨停数量影响
  let score = Math.min(limitUpCount * 2, 40)
  
  // 炸板率影响（炸板率越低越好）
  if (bombRate <= 10) score += 30
  else if (bombRate <= 20) score += 20
  else if (bombRate <= 30) score += 10
  
  // 高度板占比影响
  score += highBoardRate * 0.5
  
  return Math.min(score, 100)
}

// 获取数据
const fetchData = async () => {
  const processLimitBoardData = (data, isFromFallback) => {
    console.log('处理涨停板数据:', data)
    
    // 处理不同的数据格式
    let processedData
    
    if (isFromFallback) {
      // 测试接口数据格式
      if (data.frontend_format) {
        processedData = data.frontend_format
      } else {
        processedData = {
          bombRate: data.bombRate || 0,
          sealAmount: data.sealAmount || 0,
          maxBoardStock: data.maxBoardStock || '',
          maxBoardCount: data.maxBoardCount || 0,
          oneBoard: data.oneBoard || 0,
          twoBoard: data.twoBoard || 0,
          threeBoard: data.threeBoard || 0,
          highBoard: data.highBoard || 0,
          oneBoardRate: data.oneBoardRate || 0,
          twoBoardRate: data.twoBoardRate || 0,
          threeBoardRate: data.threeBoardRate || 0,
          highBoardRate: data.highBoardRate || 0,
          limitUpCount: data.limitUpCount || 0
        }
      }
    } else {
      // 正式API数据格式
      processedData = {
        bombRate: data.bomb_rate || data.bombRate || 0,
        sealAmount: data.seal_amount || data.sealAmount || 0,
        maxBoardStock: data.max_board_stock || data.maxBoardStock || '',
        maxBoardCount: data.max_board_count || data.maxBoardCount || 0,
        oneBoard: data.one_board || data.oneBoard || 0,
        twoBoard: data.two_board || data.twoBoard || 0,
        threeBoard: data.three_board || data.threeBoard || 0,
        highBoard: data.high_board || data.highBoard || 0,
        oneBoardRate: data.one_board_rate || data.oneBoardRate || 0,
        twoBoardRate: data.two_board_rate || data.twoBoardRate || 0,
        threeBoardRate: data.three_board_rate || data.threeBoardRate || 0,
        highBoardRate: data.high_board_rate || data.highBoardRate || 0,
        limitUpCount: data.limit_up_count || data.limitUpCount || 0
      }
    }
    
    // 计算涨停强度评分
    const strengthScore = calculateStrengthScore(processedData)
    
    limitBoardData.value = {
      ...processedData,
      strengthScore
    }
    
    console.log('处理后的涨停板数据:', limitBoardData.value)
    
    return limitBoardData.value
  }
  
  return await fetchWithFallback(
    () => getLimitBoardData(),
    () => testLimitBoardDataMapping(),
    processLimitBoardData
  )
}

// 查看详情
const viewDetails = () => {
  console.log('查看涨停强度详细分析')
}

// 刷新数据（供父组件调用）
const refreshData = async () => {
  await fetchData()
}

// 生命周期
onMounted(() => {
  fetchData()
})

// 暴露方法给父组件
defineExpose({
  refreshData
})
</script>

<style scoped>
.limit-board-card {
  height: 400px;
  border-radius: 8px;
  transition: all 0.3s ease;
}

.limit-board-card:hover {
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

.strength-section {
  display: flex;
  align-items: center;
  gap: 24px;
  padding: 16px;
  background-color: #f8f9fa;
  border-radius: 8px;
}

.progress-content {
  text-align: center;
}

.strength-value {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.strength-label {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}

.strength-metrics {
  flex: 1;
  display: flex;
  justify-content: space-around;
}

.metric-item {
  text-align: center;
}

.metric-title {
  font-size: 12px;
  color: #909399;
  margin-bottom: 8px;
}

.metric-value {
  font-size: 20px;
  font-weight: 600;
}

.excellent {
  color: #67c23a;
}

.good {
  color: #409eff;
}

.normal {
  color: #e6a23c;
}

.poor {
  color: #f56c6c;
}

.seal-amount {
  color: #409eff;
}

.max-board-section :deep(.el-alert) {
  border-radius: 6px;
}

.max-board-section :deep(.el-alert__title) {
  font-size: 14px;
  font-weight: 500;
}

.ladder-section {
  flex: 1;
}

.section-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 12px;
}

.ladder-table {
  border-radius: 6px;
}

.ladder-table :deep(.el-table__body-wrapper) {
  border-radius: 6px;
}

.ladder-table :deep(.el-table td) {
  padding: 8px 0;
  border-bottom: 1px solid #f0f2f5;
}

.count-value {
  font-weight: 600;
  color: #303133;
}

.rate-text {
  font-size: 12px;
  color: #606266;
  margin-left: 8px;
}

/* 响应式适配 */
@media (max-width: 768px) {
  .strength-section {
    flex-direction: column;
    gap: 16px;
    text-align: center;
  }
  
  .strength-metrics {
    width: 100%;
  }
}
</style>