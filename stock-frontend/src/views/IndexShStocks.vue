<template>
  <div class="custom-container">
    <!-- 顶部操作栏 -->
    <div class="header-actions">
      <div class="left-controls" style="display: flex; align-items: center;">
        <span style="display: flex; align-items: center; margin-right: 16px; font-weight: bold; color: var(--el-text-color-primary);">
          <el-icon style="margin-right: 4px;"><TrendCharts /></el-icon>
          上证指数蜡烛图
        </span>
        <el-input
          v-model="searchKeyword"
          placeholder="输入代码或名称搜索，清空还原上证指数..."
          clearable
          style="width: 300px;"
          @change="handleSearch"
        />
        <el-button type="primary" plain class="ml-16" @click="handleSearch">搜索</el-button>
      </div>
    </div>

    <!-- 顶部四个统计卡片 -->
    <el-row :gutter="16" class="stat-cards-wrapper" style="margin-top: 16px;">
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card" style="text-align: center;">
          <div class="stat-title">最新收盘</div>
          <div class="stat-value" style="color: #666; margin-top: 8px;">{{ summary.latestClose || '-' }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card" style="text-align: center;">
          <div class="stat-title">涨跌</div>
          <div class="stat-value" :class="getChangeColorClass(summary.changeVal)" style="margin-top: 8px; font-weight: bold;">
            <span v-if="summary.changeVal !== undefined">{{ summary.changeVal > 0 ? '+' : '' }}{{ summary.changeVal }} ({{ summary.changePct > 0 ? '+' : '' }}{{ summary.changePct }}%)</span>
            <span v-else>-</span>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card" style="text-align: center;">
          <div class="stat-title">总数据</div>
          <div class="stat-value" style="color: #F56C6C; margin-top: 8px;">{{ summary.totalDays || '-' }}天</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="stat-card" style="text-align: center;">
          <div class="stat-title">当前显示</div>
          <div class="stat-value" style="color: #333; margin-top: 8px; font-size: 18px;">
            {{ displayDays }}天 <span style="font-size: 14px; font-weight: normal; color: #666;">({{ displayRange }})</span>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 图表容器 -->
    <div class="chart-panel" style="margin-top: 16px; background-color: #fff; border-radius: 4px; padding: 16px; border: 1px solid var(--el-border-color-light);" v-loading="loading">
      <ShCandlestickChart
        v-if="chartData.length > 0"
        :data="chartData"
        :ztPool="ztPool"
        @range-change="handleRangeChange"
        @date-click="handleDateClick"
      />
      <el-empty v-else description="暂无数据" />
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, computed } from 'vue'
import { getShIndexData, getZtPoolData } from '@/api/marketIndex'
import ShCandlestickChart from '@/components/index/ShCandlestickChart.vue'
import { TrendCharts } from '@element-plus/icons-vue'

const searchKeyword = ref('')
const loading = ref(false)
const chartData = ref([])
const ztPool = ref([])
const summary = ref({
  latestClose: 0,
  changeVal: 0,
  changePct: 0,
  totalDays: 0
})

const displayDays = ref(0)
const displayStartDate = ref('')
const displayEndDate = ref('')

const displayRange = computed(() => {
  if (!displayStartDate.value || !displayEndDate.value) return '-'
  return `${displayStartDate.value} 至 ${displayEndDate.value}`
})

const fetchIndexData = async () => {
  loading.value = true
  try {
    const res = await getShIndexData({ keyword: searchKeyword.value })
    if (res.success && res.data) {
      // 新 API 格式: { success, message, data: { kline, spot, ztPool, summary } }
      chartData.value = res.data.kline || []
      ztPool.value = res.data.ztPool || []
      summary.value = res.data.summary || {}
      
      // Default info when loaded
      if (chartData.value.length > 0) {
        displayDays.value = chartData.value.length
        displayStartDate.value = chartData.value[0].date
        displayEndDate.value = chartData.value[chartData.value.length - 1].date
      }
    }
  } catch (error) {
    console.error('获取指数数据失败:', error)
  } finally {
    loading.value = false
  }
}

const handleSearch = () => {
  fetchIndexData()
}

const handleRangeChange = (info) => {
  displayDays.value = info.days
  displayStartDate.value = info.startDate
  displayEndDate.value = info.endDate
}

// 点击蜡烛图某日时，按日期加载该日的涨停热点
const handleDateClick = async (date) => {
  try {
    const res = await getZtPoolData({ date })
    if (res.success) {
      ztPool.value = res.data || []
    }
  } catch (error) {
    console.error('获取涨停热点失败:', error)
  }
}

const getChangeColorClass = (val) => {
  if (val > 0) return 'text-danger'
  if (val < 0) return 'text-success'
  return ''
}

onMounted(() => {
  fetchIndexData()
})
</script>

<style lang="scss" scoped>
.custom-container {
  padding: 16px;
  min-height: calc(100vh - 60px);
  background-color: var(--el-bg-color-page);
}

.stat-cards-wrapper {
  .stat-card {
    border: 1px solid rgba(64, 158, 255, 0.2); // Light blue border to match UI
    border-radius: 4px;
    .stat-title {
      color: #333;
      font-weight: bold;
      font-size: 15px;
    }
    .stat-value {
      font-size: 24px;
    }
  }
}

.text-danger {
  color: #F56C6C !important;
}

.text-success {
  color: #67C23A !important;
}

.ml-16 {
  margin-left: 16px;
}
</style>
