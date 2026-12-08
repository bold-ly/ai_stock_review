<template>
  <div class="index-sh-stocks-page">
    <div class="overview-panel">
      <div class="overview-header" v-loading="loading">
        <div class="overview-toolbar">
          <div class="toolbar-left">
            <h1 class="page-title">
              <el-icon><TrendCharts /></el-icon>
              {{ chartTitle }}
            </h1>
            <el-input
              v-model="searchKeyword"
              placeholder="输入代码或名称搜索，清空还原上证指数..."
              clearable
              class="search-input"
              @keyup.enter="handleSearch"
              @clear="handleSearch"
            />
            <button class="header-action-btn primary" :disabled="loading" @click="handleSearch">搜索</button>
          </div>
          <div class="toolbar-right">
            <span class="date-label">日期范围</span>
            <el-date-picker
              v-model="rangeStart"
              type="date"
              placeholder="开始日期"
              value-format="YYYY-MM-DD"
              :disabled="!dateBounds.min"
              :disabled-date="disableInvalidDate"
              :clearable="false"
              class="index-date-picker"
              @change="onRangeStartChange"
            />
            <span class="range-separator">至</span>
            <el-date-picker
              v-model="rangeEnd"
              type="date"
              placeholder="结束日期"
              value-format="YYYY-MM-DD"
              :disabled="!dateBounds.max"
              :disabled-date="disableInvalidDate"
              :clearable="false"
              class="index-date-picker"
              @change="onRangeEndChange"
            />
            <span v-if="dateBounds.min" class="bounds-hint">
              可选 {{ dateBounds.min }} ~ {{ dateBounds.max }}
            </span>
          </div>
        </div>
      </div>

      <div class="chart-body">
        <ShCandlestickChart
          v-if="chartData.length > 0"
          :key="chartInstanceKey"
          :data="chartData"
          :ztPool="ztPool"
          @date-click="handleDateClick"
        />
        <div v-else-if="!loading" class="empty-band">暂无数据</div>
      </div>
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
const symbolInfo = ref({
  symbol: 'sh000001',
  symbolName: '上证指数',
  symbolType: 'index'
})
const chartInstanceKey = ref('sh000001')
const rangeStart = ref('')
const rangeEnd = ref('')
const dateBounds = ref({ min: '', max: '' })
const dateRangeReady = ref(false)
const lastKeyword = ref('')

const chartTitle = computed(() => {
  if (symbolInfo.value.symbolType === 'stock') {
    return `${symbolInfo.value.symbolName}（${symbolInfo.value.symbol}）K线图`
  }
  return '上证指数K线图'
})

const disableInvalidDate = (date) => {
  const y = date.getFullYear()
  const m = String(date.getMonth() + 1).padStart(2, '0')
  const d = String(date.getDate()).padStart(2, '0')
  const dateStr = `${y}-${m}-${d}`

  if (dateBounds.value.min && dateStr < dateBounds.value.min) return true

  const today = new Date()
  const ty = today.getFullYear()
  const tm = String(today.getMonth() + 1).padStart(2, '0')
  const td = String(today.getDate()).padStart(2, '0')
  const todayStr = `${ty}-${tm}-${td}`

  return dateStr > todayStr
}

const applyDateBounds = (bounds, resetSelection = false) => {
  if (!bounds?.min || !bounds?.max) {
    dateBounds.value = { min: '', max: '' }
    if (resetSelection) {
      rangeStart.value = ''
      rangeEnd.value = ''
      dateRangeReady.value = false
    }
    return
  }
  dateBounds.value = { min: bounds.min, max: bounds.max }
  if (resetSelection || !dateRangeReady.value) {
    rangeStart.value = bounds.min
    rangeEnd.value = bounds.max
    dateRangeReady.value = true
  } else {
    if (rangeStart.value < bounds.min) rangeStart.value = bounds.min
    if (rangeEnd.value > bounds.max) rangeEnd.value = bounds.max
    if (rangeStart.value > rangeEnd.value) rangeStart.value = bounds.min
  }
}

const onRangeStartChange = (val) => {
  if (val && rangeEnd.value && val > rangeEnd.value) {
    rangeEnd.value = val
  }
}

const onRangeEndChange = (val) => {
  if (val && rangeStart.value && val < rangeStart.value) {
    rangeStart.value = val
  }
}

const fetchIndexData = async (options = {}) => {
  const { resetDateRange = false } = options
  loading.value = true
  try {
    const params = {}
    const kw = searchKeyword.value?.trim()
    params.keyword = kw || ''

    if (!resetDateRange && dateRangeReady.value && rangeStart.value && rangeEnd.value) {
      params.start_date = rangeStart.value
      params.end_date = rangeEnd.value
    }

    const res = await getShIndexData(params)
    if (res.success && res.data) {
      if (res.data.dateBounds) {
        applyDateBounds(res.data.dateBounds, resetDateRange)
      }

      const needRefetch =
        resetDateRange &&
        res.data.dateBounds?.min &&
        res.data.dateBounds?.max &&
        (!params.start_date ||
          params.start_date !== res.data.dateBounds.min ||
          params.end_date !== res.data.dateBounds.max)

      if (needRefetch) {
        loading.value = false
        await fetchIndexData({ resetDateRange: false })
        return
      }

      chartData.value = res.data.kline || []
      ztPool.value = res.data.ztPool || []
      symbolInfo.value = {
        symbol: res.data.symbol || 'sh000001',
        symbolName: res.data.symbolName || '上证指数',
        symbolType: res.data.symbolType || 'index'
      }
      chartInstanceKey.value = `${symbolInfo.value.symbol}-${rangeStart.value}-${rangeEnd.value}`
    } else {
      chartData.value = []
      ztPool.value = []
      ElMessage.warning(res.message || '未找到匹配的股票或指数')
    }
  } catch (error) {
    console.error('获取K线数据失败:', error)
    ElMessage.warning('获取K线数据失败')
  } finally {
    loading.value = false
  }
}

const handleSearch = () => {
  const kw = searchKeyword.value?.trim() || ''
  const keywordChanged = kw !== lastKeyword.value
  lastKeyword.value = kw
  fetchIndexData({ resetDateRange: keywordChanged })
}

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

onMounted(() => {
  lastKeyword.value = ''
  fetchIndexData({ resetDateRange: true })
})
</script>

<style scoped lang="scss">
.index-sh-stocks-page {
  flex: 1;
  width: 100%;
  min-height: calc(100vh - 108px);
  height: calc(100vh - 108px);
  padding: 10px 12px 12px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  display: flex;
  flex-direction: column;
  box-sizing: border-box;
}

.overview-panel {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: visible;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

.overview-header {
  flex-shrink: 0;
}

.overview-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  min-height: 64px;
  padding: 14px 20px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.toolbar-left,
.toolbar-right {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  min-width: 0;
}

.page-title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  font-size: var(--dash-card-title);
  font-weight: 700;
  color: var(--text-color-primary);
  white-space: nowrap;
}

.page-title .el-icon {
  color: var(--dash-link);
}

.search-input {
  width: 280px;
}

.search-input :deep(.el-input__wrapper) {
  background-color: var(--dash-box-bg);
  box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
}

.search-input :deep(.el-input__inner) {
  color: var(--dash-text-label) !important;
  font-size: var(--dash-content);
}

.date-label {
  font-size: var(--dash-content);
  font-weight: 600;
  color: var(--dash-text-label);
  white-space: nowrap;
}

.range-separator {
  color: var(--dash-text-label);
  font-size: var(--dash-content);
}

.bounds-hint {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  white-space: nowrap;
}

.index-date-picker {
  width: 150px;
}

.index-date-picker :deep(.el-input__wrapper) {
  background-color: var(--dash-box-bg);
  box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
}

.header-action-btn {
  display: inline-flex;
  align-items: center;
  height: 36px;
  padding: 0 16px;
  border-radius: 8px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  color: var(--text-color-primary);
  font-size: var(--dash-content);
  font-weight: 600;
  cursor: pointer;
}

.header-action-btn.primary {
  border-color: var(--dash-link);
  background: var(--dash-link);
  color: #fff;
}

.header-action-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.chart-body {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding: 10px 14px 14px;
  overflow: visible;
  background: linear-gradient(180deg, rgba(59, 113, 255, 0.03) 0%, transparent 120px);
}

.empty-band {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 400px;
  color: var(--dash-text-label);
  font-size: var(--dash-content);
}

@media (max-width: 1200px) {
  .overview-toolbar {
    flex-direction: column;
    align-items: flex-start;
  }

  .toolbar-left,
  .toolbar-right {
    width: 100%;
  }
}

@media (max-width: 768px) {
  .index-sh-stocks-page {
    height: auto;
    min-height: calc(100vh - 108px);
    padding: 8px;
  }

  .search-input,
  .index-date-picker {
    width: 100%;
  }

  .bounds-hint {
    width: 100%;
  }
}
</style>
