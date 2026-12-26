<template>
  <div class="leader-limit-up-page custom-container" :class="{ 'is-preview': isPreview }">
    <!-- 统一数据面板：标题 + 控制栏 + 内容区 -->
    <div class="data-panel">
      <div class="panel-header">
        <el-icon class="panel-icon"><Medal /></el-icon>
        <h2 class="panel-title">涨停龙头</h2>
        <span v-if="isPreview" class="preview-badge">示例 5 日复盘预览</span>
        <span class="panel-subtitle">显示从选择日期开始的5个交易日涨停龙头数据，单击股票卡片查看个股详情；勾选“单击高亮同板块”后单击高亮，可点击名称/代码或双击查看详情</span>
      </div>

      <div v-if="!isPreview" class="panel-toolbar">
        <div class="toolbar-left">
          <span class="label field-label">选择日期</span>
          <el-date-picker
            v-model="currentDate"
            type="date"
            placeholder="选择日期"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            class="date-picker-single"
            @change="() => fetchData(false)"
          />

          <span class="label field-label">股票类型</span>
          <el-select v-model="stockType" placeholder="股票类型" class="stock-type-select" @change="() => fetchData(false)">
            <el-option label="全部股票" value="all" />
            <el-option label="300/688/301" value="300" />
          </el-select>

          <el-button type="primary" @click="() => fetchData(false)" class="refresh-btn" :loading="loading">
            <el-icon><Refresh /></el-icon> 刷新
          </el-button>

          <div class="auto-refresh-wrapper" v-show="false">
            <span class="label field-label" :class="{ 'label-active': autoRefresh }">自动刷新</span>
            <el-switch v-model="autoRefresh" @change="handleAutoRefresh" />
          </div>
        </div>

        <div class="toolbar-right">
          <el-checkbox v-model="highlightSameSector" class="highlight-checkbox" @change="handleHighlightModeChange">
            单击高亮同板块
          </el-checkbox>
        </div>
      </div>

      <!-- 横向滚动展示区 -->
      <div class="scroll-container" v-loading="loading">
        <div class="columns-wrapper">
          <div 
            class="day-column" 
            v-for="(col, index) in sortedTableData" 
            :key="col.date"
          >
            <!-- 列头 -->
            <div class="column-header">
              <div class="date-info">
                <el-icon class="calendar-icon"><Calendar /></el-icon>
                <span class="date-text">{{ col.date }} ({{ col.dayOfWeek }})</span>
                <span v-if="col.isLatest" class="latest-tag">最新</span>
              </div>
              <div class="total-text">共{{ col.total }}只</div>
            </div>

            <!-- 卡片列表 -->
            <div class="cards-list">
              <LimitUpCard 
                v-for="stock in col.stocks" 
                :key="stock.code + index" 
                :stock="stock" 
                :status="getCardStatus(stock)"
                @click="(s) => handleCardClick(s, col.stocks)"
                @open-detail="(s) => openStockDetail(s, col.stocks)"
              />
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, inject, onMounted, onBeforeUnmount } from 'vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import { normalizeStockCode } from '@/utils/stockUtils'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})
import { Refresh, Calendar, Medal } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import LimitUpCard from '@/components/LeaderLimitUp/LimitUpCard.vue'
import { getLeaderLimitUpData } from '@/api/leaderLimitUp'

import { getLatestDate } from '@/utils/dateDefaults'

const currentDate = ref(getLatestDate())
const stockType = ref('all')
const autoRefresh = ref(false)
const loading = ref(false)
const highlightSameSector = ref(false)

const tableData = ref([])
let refreshTimer = null

// 接入全局自动刷新调度器
useAutoRefresh('LeaderLimitUp', async (silent = true) => {
  await fetchData(silent)
})

// 全局个股详情抽屉
const openStockDiagnosis = inject('openStockDiagnosis', null)

// 高亮交互状态
const selectedStockCode = ref('')
const selectedSectors = ref([])

const handleAutoRefresh = (val) => {
  // 保持向后兼容（若有局部触发），实际调度已由全局 useAutoRefresh 接管
}

const fetchData = async (silent = false) => {
  if (!silent) loading.value = true
  try {
    const res = await getLeaderLimitUpData({ 
      date: currentDate.value, 
      type: stockType.value,
      days: 5,
      force_refresh: !silent
    })
    if (res.code === 200 || res.success) {
      tableData.value = res.data || []
    }
  } catch (error) {
    if (!silent) ElMessage.warning('获取数据失败')
    console.error(error)
  } finally {
    if (!silent) loading.value = false
  }
}

const openStockDetail = (stock, colStocks = []) => {
  if (props.isPreview) return
  const code = normalizeStockCode(stock?.code)
  if (!code || typeof openStockDiagnosis !== 'function') return
  const contextList = Array.isArray(colStocks)
    ? colStocks
      .map((item) => ({
        code: normalizeStockCode(item?.code),
        name: item?.name || '',
      }))
      .filter((item) => item.code)
    : []
  openStockDiagnosis(code, stock?.name || '', contextList)
}

const handleCardClick = (stock, colStocks = []) => {
  if (!props.isPreview && !highlightSameSector.value) {
    openStockDetail(stock, colStocks)
    return
  }
  if (selectedStockCode.value === stock.code) {
    selectedStockCode.value = ''
    selectedSectors.value = []
  } else {
    selectedStockCode.value = stock.code
    selectedSectors.value = stock.sectors || []
  }
}

// 排序：点击某只股票后，同板块的股票在各列中排到最前面
const sortedTableData = computed(() => {
  if (!selectedStockCode.value || !selectedSectors.value.length) {
    return tableData.value
  }
  return tableData.value.map(col => {
    const matched = []
    const unmatched = []
    for (const stock of col.stocks) {
      const hasCommon = stock.sectors && stock.sectors.some(s => selectedSectors.value.includes(s))
      if (hasCommon || stock.code === selectedStockCode.value) {
        matched.push(stock)
      } else {
        unmatched.push(stock)
      }
    }
    return { ...col, stocks: [...matched, ...unmatched] }
  })
})

const handleHighlightModeChange = (val) => {
  if (!val) {
    selectedStockCode.value = ''
    selectedSectors.value = []
  }
}

const getCardStatus = (stock) => {
  if (!selectedStockCode.value) {
    return 'normal'
  }
  
  if (highlightSameSector.value) {
    // 检查是否有交集的板块
    const hasCommonSector = stock.sectors && stock.sectors.some(s => selectedSectors.value.includes(s))
    return hasCommonSector ? 'highlighted' : 'dimmed'
  } else {
    // 默认按照相同股票高亮
    return stock.code === selectedStockCode.value ? 'highlighted' : 'dimmed'
  }
}

onMounted(() => {
  fetchData()
})

onBeforeUnmount(() => {
  if (refreshTimer) clearInterval(refreshTimer)
})
</script>

<style scoped>
.leader-limit-up-page {
  flex-shrink: 0;
  min-height: auto;
  display: flex;
  flex-direction: column;
  padding: 24px;
  box-sizing: border-box;
  background-color: var(--page-bg-color);
}

.data-panel {
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

.panel-header {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding: 16px 22px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.panel-icon {
  font-size: calc(var(--dash-card-title) - 2px);
  color: #e6a23c;
}

.panel-title {
  margin: 0;
  font-size: var(--dash-card-title);
  font-weight: 700;
  color: var(--text-color-primary);
}

.panel-subtitle {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
}

.panel-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 18px 22px;
  border-bottom: 1px dashed var(--dash-link);
}

.toolbar-left {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
  flex: 1;
  min-width: 0;
}

.toolbar-right {
  flex-shrink: 0;
  display: flex;
  align-items: center;
}

.field-label {
  color: var(--text-color-primary);
  font-size: var(--dash-content);
  font-weight: 700;
  white-space: nowrap;
}

.field-label.label-active {
  color: var(--dash-link);
}

.date-picker-single {
  width: 168px;
}

.date-picker-single :deep(.el-input__wrapper) {
  min-height: 44px;
  padding: 0 14px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  box-shadow: none;
}

.date-picker-single :deep(.el-input__inner) {
  color: var(--text-color-primary);
  font-size: var(--dash-content);
  font-weight: 700;
}

.date-picker-single :deep(.el-input__prefix .el-icon) {
  font-size: calc(var(--dash-content) + 2px);
  color: var(--dash-link);
}

.stock-type-select {
  width: 156px;
}

.stock-type-select :deep(.el-select__wrapper) {
  min-height: 44px;
  padding: 0 14px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  box-shadow: none;
}

.stock-type-select :deep(.el-select__selected-item),
.stock-type-select :deep(.el-select__placeholder) {
  color: var(--text-color-primary) !important;
  font-size: var(--dash-content);
  font-weight: 700;
}

.stock-type-select :deep(.el-select__caret) {
  font-size: calc(var(--dash-content-sm) + 2px);
  color: var(--dash-link);
}

.auto-refresh-wrapper {
  display: flex;
  align-items: center;
  gap: 10px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  padding: 8px 16px;
  border-radius: 22px;
  min-height: 44px;
}

.refresh-btn {
  height: 44px;
  padding: 0 24px;
  border-radius: 22px;
  font-weight: 700;
  font-size: var(--dash-content);
}

.refresh-btn :deep(.el-icon) {
  font-size: calc(var(--dash-content) + 2px);
}

.highlight-checkbox :deep(.el-checkbox__label) {
  color: var(--text-color-primary);
  font-size: var(--dash-content);
  font-weight: 700;
}

.highlight-checkbox :deep(.el-checkbox__inner) {
  width: 18px;
  height: 18px;
}

.highlight-checkbox :deep(.el-checkbox__inner::after) {
  height: 9px;
  width: 4px;
  border-width: 1.5px;
}

.scroll-container {
  overflow-x: auto;
  padding: 20px 22px;
}

.columns-wrapper {
  display: flex;
  gap: 20px;
  width: 100%;
}

.day-column {
  flex: 1;
  min-width: 200px;
  display: flex;
  flex-direction: column;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  background: var(--dash-box-bg);
  overflow: hidden;
}

.column-header {
  padding: 16px 14px;
  text-align: center;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
  background: var(--card-bg-color);
}

.date-info {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin-bottom: 6px;
}

.calendar-icon {
  color: var(--dash-link);
  font-size: calc(var(--dash-content) + 2px);
}

.date-text {
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
  color: var(--dash-link);
}

.latest-tag {
  background-color: #f56c6c;
  color: #fff;
  font-size: var(--dash-content-sm);
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 4px;
}

.total-text {
  font-size: var(--dash-content);
  color: var(--dash-text-label);
  font-weight: 600;
}

.cards-list {
  padding: 14px;
}

.preview-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: var(--dash-link);
  background: rgba(59, 113, 255, 0.1);
  border: 1px solid rgba(59, 113, 255, 0.25);
}

.leader-limit-up-page.is-preview {
  padding: 8px 12px;
}

.leader-limit-up-page.is-preview .panel-header {
  padding: 12px 16px;
}

.leader-limit-up-page.is-preview .scroll-container {
  padding: 12px;
}

.leader-limit-up-page.is-preview .columns-wrapper {
  gap: 10px;
}

.leader-limit-up-page.is-preview .day-column {
  min-width: 170px;
  border-width: 2px;
}

.leader-limit-up-page.is-preview .column-header {
  padding: 10px 8px;
}

.leader-limit-up-page.is-preview .cards-list {
  padding: 8px;
}
</style>
