<template>
  <div class="index-sh-stocks-page">
    <div class="overview-panel">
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
            @change="handleSearch"
            @clear="handleSearch"
          />
          <button class="header-action-btn primary" @click="handleSearch">搜索</button>
        </div>
      </div>

      <div class="summary-grid">
        <div class="summary-cell accent-blue">
          <div class="cell-glow"></div>
          <div class="card-decor bg-blue"></div>
          <div class="summary-content">
            <div class="summary-label">最新收盘</div>
            <div class="summary-value value-primary">{{ summary.latestClose || '-' }}</div>
          </div>
        </div>
        <div class="summary-cell accent-coral">
          <div class="cell-glow"></div>
          <div class="card-decor bg-coral"></div>
          <div class="summary-content">
            <div class="summary-label">涨跌</div>
            <div class="summary-value" :class="getChangeColorClass(summary.changeVal)">
              <template v-if="summary.changeVal !== undefined">
                {{ summary.changeVal > 0 ? '+' : '' }}{{ summary.changeVal }}
                ({{ summary.changePct > 0 ? '+' : '' }}{{ summary.changePct }}%)
              </template>
              <template v-else>-</template>
            </div>
          </div>
        </div>
        <div class="summary-cell accent-pink">
          <div class="cell-glow"></div>
          <div class="card-decor bg-pink"></div>
          <div class="summary-content">
            <div class="summary-label">总数据</div>
            <div class="summary-value text-red">{{ summary.totalDays || '-' }}<span class="value-unit">天</span></div>
          </div>
        </div>
        <div class="summary-cell accent-teal">
          <div class="cell-glow"></div>
          <div class="card-decor bg-teal"></div>
          <div class="summary-content">
            <div class="summary-label">当前显示</div>
            <div class="summary-value summary-value-sm value-primary">
              {{ displayDays }}<span class="value-unit">天</span>
              <span class="summary-desc">({{ displayRange }})</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <section class="chart-panel" v-loading="loading">
      <div class="panel-header">
        <span class="panel-title">K 线图表</span>
        <span class="panel-hint">拖动缩放区间 · 点击蜡烛查看当日涨停热点</span>
      </div>
      <div class="chart-body">
        <ShCandlestickChart
          v-if="chartData.length > 0"
          :data="chartData"
          :ztPool="ztPool"
          @range-change="handleRangeChange"
          @date-click="handleDateClick"
        />
        <div v-else class="empty-band">暂无数据</div>
      </div>
    </section>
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
  if (val > 0) return 'text-red'
  if (val < 0) return 'text-green'
  return ''
}

onMounted(() => {
  fetchIndexData()
})
</script>

<style scoped lang="scss">
.index-sh-stocks-page {
  flex-shrink: 0;
  width: 100%;
  min-height: auto;
  padding: 24px;
  padding-bottom: 32px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  display: flex;
  flex-direction: column;
  gap: 20px;
  box-sizing: border-box;
}

.overview-panel,
.chart-panel {
  flex-shrink: 0;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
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

.toolbar-left {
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
  width: 320px;
}

.search-input :deep(.el-input__wrapper) {
  background-color: var(--dash-box-bg);
  box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
}

.search-input :deep(.el-input__inner) {
  color: var(--dash-text-label) !important;
  font-size: var(--dash-content);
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

.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.summary-cell {
  position: relative;
  min-height: 124px;
  padding: 20px 24px;
  overflow: hidden;
  transition: transform 0.25s ease, box-shadow 0.25s ease;

  &:hover {
    transform: translateY(-2px);
  }
}

.cell-glow {
  position: absolute;
  inset: 0;
  pointer-events: none;
  opacity: 0.85;
  z-index: 0;
}

.summary-cell.accent-blue {
  background: linear-gradient(135deg, rgba(100, 150, 230, 0.16) 0%, transparent 58%);
  box-shadow: inset 0 1px 0 rgba(100, 150, 230, 0.45);

  .cell-glow {
    background: radial-gradient(circle at 88% 12%, rgba(100, 150, 230, 0.28), transparent 42%);
  }

  &:hover {
    box-shadow:
      inset 0 1px 0 rgba(100, 150, 230, 0.55),
      0 8px 24px rgba(100, 150, 230, 0.14);
  }
}

.summary-cell.accent-coral {
  background: linear-gradient(135deg, rgba(251, 131, 126, 0.14) 0%, transparent 58%);
  box-shadow: inset 0 1px 0 rgba(251, 131, 126, 0.4);

  .cell-glow {
    background: radial-gradient(circle at 88% 12%, rgba(251, 131, 126, 0.26), transparent 42%);
  }

  &:hover {
    box-shadow:
      inset 0 1px 0 rgba(251, 131, 126, 0.5),
      0 8px 24px rgba(251, 131, 126, 0.12);
  }
}

.summary-cell.accent-pink {
  background: linear-gradient(135deg, rgba(239, 108, 192, 0.14) 0%, transparent 58%);
  box-shadow: inset 0 1px 0 rgba(239, 108, 192, 0.4);

  .cell-glow {
    background: radial-gradient(circle at 88% 12%, rgba(239, 108, 192, 0.26), transparent 42%);
  }

  &:hover {
    box-shadow:
      inset 0 1px 0 rgba(239, 108, 192, 0.5),
      0 8px 24px rgba(239, 108, 192, 0.12);
  }
}

.summary-cell.accent-teal {
  background: linear-gradient(135deg, rgba(61, 185, 165, 0.14) 0%, transparent 58%);
  box-shadow: inset 0 1px 0 rgba(61, 185, 165, 0.4);

  .cell-glow {
    background: radial-gradient(circle at 88% 12%, rgba(61, 185, 165, 0.26), transparent 42%);
  }

  &:hover {
    box-shadow:
      inset 0 1px 0 rgba(61, 185, 165, 0.5),
      0 8px 24px rgba(61, 185, 165, 0.12);
  }
}

.summary-cell:not(:last-child)::after {
  content: '';
  position: absolute;
  top: 12px;
  right: 0;
  bottom: 12px;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
  z-index: 2;
}

.card-decor {
  position: absolute;
  top: 0;
  right: 0;
  width: 120px;
  height: 32px;
  clip-path: polygon(0 0, 100% 0, 100% 100%, 24px 100%);

  &.bg-blue { background: linear-gradient(90deg, #9ec3fb 0%, #6396e6 100%); }
  &.bg-coral { background: linear-gradient(90deg, #ffc286 0%, #fb837e 100%); }
  &.bg-pink { background: linear-gradient(90deg, #ff86a2 0%, #ef6cc0 100%); }
  &.bg-teal { background: linear-gradient(90deg, #7ee8d6 0%, #3db9a5 100%); }
}

.summary-content {
  position: relative;
  z-index: 1;
}

.summary-label {
  color: var(--text-color-primary);
  font-size: var(--dash-content);
  font-weight: 600;
  margin-bottom: 10px;
  letter-spacing: 0.3px;
}

.summary-value {
  color: var(--dash-number);
  font-size: calc(var(--dash-number-stat) + 2px);
  font-weight: 800;
  line-height: 1.15;
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
  word-break: break-all;
}

.value-primary {
  color: var(--text-color-primary);
}

.value-unit {
  font-size: var(--dash-content);
  font-weight: 700;
  margin-left: 2px;
}

.summary-value-sm {
  font-size: calc(var(--dash-content) + 2px);
}

.summary-desc {
  display: block;
  margin-top: 6px;
  font-size: var(--dash-content);
  font-weight: 600;
  color: var(--dash-link);
  font-family: inherit;
}

.panel-header {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  min-height: 56px;
  padding: 14px 20px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.panel-title {
  font-size: var(--dash-card-title);
  font-weight: 600;
  color: var(--text-color-primary);
}

.panel-hint {
  font-size: var(--dash-content);
  color: var(--dash-text-label);
  padding-left: 10px;
  border-left: 2px solid var(--dash-grid-border);
}

.chart-body {
  padding: 16px 20px 20px;
  background: linear-gradient(180deg, rgba(59, 113, 255, 0.03) 0%, transparent 120px);
}

.empty-band {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 400px;
  color: var(--dash-text-label);
  font-size: var(--dash-content);
}

.text-red { color: #f56c6c; }
.text-green { color: #67c23a; }

@media (max-width: 1200px) {
  .summary-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .summary-cell:nth-child(2n)::after {
    display: none;
  }
}

@media (max-width: 768px) {
  .index-sh-stocks-page {
    padding: 12px;
    padding-bottom: 24px;
  }

  .toolbar-left {
    width: 100%;
    flex-direction: column;
    align-items: flex-start;
  }

  .search-input {
    width: 100%;
  }

  .summary-grid {
    grid-template-columns: 1fr;
  }

  .summary-cell::after {
    display: none;
  }

  .summary-cell:not(:last-child) {
    border-bottom: 1px solid var(--dash-grid-border);
  }

  .panel-hint {
    padding-left: 0;
    border-left: none;
  }
}
</style>
