<template>
  <div class="custom-container">
    <!-- 顶部操作栏 -->
    <div class="header-actions">
      <div class="left-controls" style="display: flex; align-items: center;">
        <span class="page-title">
          <el-icon style="margin-right: 4px;"><TrendCharts /></el-icon>
          {{ chartTitle }}
        </span>
        <el-input
          v-model="searchKeyword"
          placeholder="输入代码或名称搜索，清空还原上证指数..."
          clearable
          class="search-input"
          @change="handleSearch"
          @clear="handleSearch"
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
          <div class="stat-value stat-value-range">
            {{ displayDays }}天 <span class="stat-range-sub">({{ displayRange }})</span>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 图表容器 -->
    <div class="chart-panel chart-panel-block" v-loading="loading">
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
import { ElMessage } from 'element-plus'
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
const symbolInfo = ref({
  symbol: 'sh000001',
  symbolName: '上证指数',
  symbolType: 'index'
})

const chartTitle = computed(() => {
  if (symbolInfo.value.symbolType === 'stock') {
    return `${symbolInfo.value.symbolName}（${symbolInfo.value.symbol}）K线`
  }
  return '上证指数蜡烛图'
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
    const params = {}
    const kw = searchKeyword.value?.trim()
    if (kw) {
      params.keyword = kw
    }
    const res = await getShIndexData(params)
    if (res.success && res.data) {
      chartData.value = res.data.kline || []
      ztPool.value = res.data.ztPool || []
      summary.value = res.data.summary || {}
      symbolInfo.value = {
        symbol: res.data.symbol || 'sh000001',
        symbolName: res.data.symbolName || '上证指数',
        symbolType: res.data.symbolType || 'index'
      }

      if (chartData.value.length > 0) {
        displayDays.value = chartData.value.length
        displayStartDate.value = chartData.value[0].date
        displayEndDate.value = chartData.value[chartData.value.length - 1].date
      } else {
        displayDays.value = 0
        displayStartDate.value = ''
        displayEndDate.value = ''
      }
    } else {
      chartData.value = []
      ztPool.value = []
      ElMessage.warning(res.message || '未找到匹配的股票或指数')
    }
  } catch (error) {
    console.error('获取K线数据失败:', error)
    ElMessage.error('获取K线数据失败')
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

.page-title {
  display: flex;
  align-items: center;
  margin-right: 16px;
  font-weight: 600;
  font-size: 17px;
  color: var(--el-text-color-primary);
}

.search-input {
  width: 320px;

  :deep(.el-input__inner) {
    font-size: 15px;
  }
}

.header-actions :deep(.el-button) {
  font-size: 15px;
}

.stat-cards-wrapper {
  .stat-card {
    border: 1px solid rgba(64, 158, 255, 0.2);
    border-radius: 4px;

    .stat-title {
      color: #333;
      font-weight: 600;
      font-size: 17px;
    }

    .stat-value {
      font-size: 28px;
      font-weight: 600;
    }

    .stat-value-range {
      color: #333;
      margin-top: 8px;
      font-size: 22px;
    }

    .stat-range-sub {
      font-size: 16px;
      font-weight: normal;
      color: #666;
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

.chart-panel-block {
  margin-top: 16px;
  background-color: var(--card-bg-color);
  border-radius: 4px;
  padding: 16px;
  border: 1px solid var(--el-border-color-light);
}
</style>
