<template>
  <div class="sentiment-short-term-page">
    <!-- 顶部控制栏 -->
    <div class="control-bar">
      <div class="control-left">
        <div class="control-pill date-pill">
          <el-icon class="muted"><Filter /></el-icon>
          <span class="muted">选择日期</span>
          <el-date-picker
            v-model="currentDate"
            type="date"
            placeholder="选择日期"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            class="custom-date-picker ml-2 mr-2"
            :clearable="false"
            style="width: 140px"
          />
          <el-icon class="muted"><Calendar /></el-icon>
          <span class="muted ml-4">日期范围</span>
          <el-select v-model="dateRangeType" class="custom-select" style="width: 100px; margin-left: 8px;">
            <el-option label="最近7天" value="7" />
            <el-option label="最近30天" value="30" />
          </el-select>
        </div>

        <el-switch
          v-model="isAutoRefresh"
          class="auto-refresh-switch"
          inline-prompt
          active-text="自动刷新"
          inactive-text="自动刷新"
          style="--el-switch-on-color: #409eff;"
          @change="handleAutoRefreshChange"
        />
        <el-button type="primary" round :loading="loading" class="action-btn" @click="handleRefresh">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
        
        <span class="data-hint">基准日期: {{ currentDate }} 往前 {{ dateRangeType }} 天</span>
      </div>
    </div>

    <!-- 短线交易情绪分析图表 -->
    <div class="chart-panel">
      <div class="card-header">
        <div class="title-wrapper">
          <span class="title-main font-bold">短线交易情绪分析</span>
          <span class="subtitle-text ml-2">
            <span style="color: #e6a23c; font-weight: bold;">· 午间休市</span> 
            <span class="text-muted ml-1">三线指标综合反映短线市场情绪变化，黄线反映人气高低，红线反映资金接力意愿，蓝线反映整体活跃度。建议结合三线走势和风险指数判断市场短线机会与风险点。</span>
          </span>
        </div>
        <div class="legend-hint text-muted text-sm">
          点击图标可控制图表线条显示
        </div>
      </div>
      
      <div v-loading="loading" class="chart-wrapper" style="height: 420px;">
        <ShortTermSentimentChart :data="sentimentData" />
      </div>
    </div>

    <!-- 底部控制栏 -->
    <div class="control-bar mt-2">
      <div class="control-left">
        <div class="control-pill date-pill">
          <el-icon class="muted"><Filter /></el-icon>
          <span class="muted ml-2">日期范围</span>
          <el-select v-model="dateRangeTypeBottom" class="custom-select" style="width: 100px; margin-left: 8px;">
            <el-option label="7天" value="7" />
            <el-option label="30天" value="30" />
          </el-select>
        </div>

        <el-button type="primary" round :loading="loading" class="action-btn" @click="handleRefresh">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
      </div>
    </div>

    <!-- 板数晋级率分析图表 -->
    <div class="chart-panel">
      <div class="card-header">
        <div class="title-wrapper">
          <span class="title-main font-bold">板数晋级率分析</span>
          <span class="subtitle-text text-muted ml-2">(平均晋级率: 29.25%)</span>
        </div>
        <div class="legend-hint text-muted text-sm">
          点击图标可控制图表线条显示
        </div>
      </div>
      
      <div class="chart-title-center font-bold text-center mt-2 mb-2 text-muted">
        连板晋级率趋势图 (最大值: 110%)
      </div>
      <div v-loading="loading" class="chart-wrapper" style="height: 420px;">
        <PromotionRateChart :data="promotionData" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'
import { Filter, Refresh, Calendar } from '@element-plus/icons-vue'
import ShortTermSentimentChart from '@/components/sentiment/ShortTermSentimentChart.vue'
import PromotionRateChart from '@/components/sentiment/PromotionRateChart.vue'
import { getShortTermSentimentData, getPromotionRateData } from '@/api/sentimentShortTerm'

const getTodayDate = () => {
  const now = new Date()
  const year = now.getFullYear()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

const currentDate = ref(getTodayDate())

const loading = ref(false)
const dateRangeType = ref('7')
const dateRangeTypeBottom = ref('7')
const isAutoRefresh = ref(true)

const sentimentData = ref([])
const promotionData = ref([])

const fetchData = async () => {
  loading.value = true
  try {
    const params1 = {
      days: parseInt(dateRangeType.value),
      end_date: currentDate.value
    }
    const params2 = {
      days: parseInt(dateRangeTypeBottom.value),
      end_date: currentDate.value
    }
    const [sentimentRes, promotionRes] = await Promise.all([
      getShortTermSentimentData(params1),
      getPromotionRateData(params2)
    ])
    
    if (sentimentRes.success) {
      sentimentData.value = sentimentRes.data
    }
    if (promotionRes.success) {
      promotionData.value = promotionRes.data
    }
  } catch (err) {
    console.error('获取短线交易情绪数据失败:', err)
  } finally {
    loading.value = false
  }
}

const handleRefresh = () => {
  fetchData()
}

const handleAutoRefreshChange = (val) => {
  if (val) {
    fetchData()
  }
}

watch([currentDate, dateRangeType, dateRangeTypeBottom], () => {
  fetchData()
})

onMounted(() => {
  fetchData()
})

/*
   附加说明逻辑记录（不展示在UI）：
   判定公式：挣钱效应 (最高连板) - 砸盘系数 = 风险指数。这个指数越低风险越大，具体大家自行收集查询历史数据查看。
   判断标准：砸盘系数为趋势指数，需结合历史数据分析不同市场阶段的特征。
   注意事项：市场会因政策、消息面等不可抗因素发生变化，建议动态调整判断标准。

   指标物理意义：
   - 挣钱效应(黄线)：计算方式：当日连板股票最大值。物理意义：市场最高人气股高度，反映市场赚钱效应强弱。
   - 砸盘系数(红线)：计算方式：晋级率均值 * 4 * 10。物理意义：接力资金情绪温度。
   - 辅助线(蓝线)：计算方式：连板总数 ÷ 84 * 4 * 10。物理意义：整体短线热度，衡量连板股占市场比例。
*/
</script>

<style scoped>
.sentiment-short-term-page {
  padding: 18px;
  background: #f2f5fa;
  min-height: 100%;
  display: flex;
  flex-direction: column;
  gap: 18px;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
}

.control-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: #ffffff;
  padding: 14px 20px;
  border-radius: 8px;
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
}

.control-left {
  display: flex;
  align-items: center;
  gap: 14px;
}

.control-pill {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 16px;
  border-radius: 18px;
  background: #f8fafc;
}

.muted {
  color: #64748b;
  font-size: 13px;
  white-space: nowrap;
}

.font-bold {
  font-weight: bold;
}

.ml-1 { margin-left: 4px; }
.ml-2 { margin-left: 8px; }
.mr-2 { margin-right: 8px; }
.ml-4 { margin-left: 16px; }
.mt-2 { margin-top: 8px; }
.mb-2 { margin-bottom: 8px; }

.custom-select :deep(.el-input__wrapper) {
  background: transparent;
  box-shadow: none;
  padding: 0;
}

.custom-select :deep(.el-input__inner) {
  font-weight: 600;
  color: #0f172a;
}

.action-btn {
  height: 36px;
  border-radius: 18px;
  font-weight: 600;
  padding: 0 20px;
}

.auto-refresh-switch {
  height: 36px;
}

.auto-refresh-switch :deep(.el-switch__core) {
  height: 36px;
  border-radius: 18px;
  min-width: 105px;
}

.auto-refresh-switch :deep(.el-switch__inner) {
  font-weight: 600;
  font-size: 14px;
}

.auto-refresh-switch :deep(.el-switch__action) {
  width: 26px;
  height: 26px;
}

.auto-refresh-switch.is-checked :deep(.el-switch__core .el-switch__action) {
  left: 100%;
  margin-left: -31px;
}

.data-hint {
  color: #94a3b8;
  font-size: 13px;
  margin-left: 10px;
}

.chart-panel {
  background: #ffffff;
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

.title-main {
  font-size: 16px;
}

.subtitle-text {
  font-size: 13px;
}

.text-muted {
  color: #909399;
}

.text-sm {
  font-size: 14px;
}

.chart-wrapper {
  width: 100%;
}

.chart-title-center {
  font-size: 15px;
}

.text-center {
  text-align: center;
}
</style>
