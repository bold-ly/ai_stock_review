<template>
  <div class="hot-day-expectation-page" :class="{ 'is-preview': isPreview }">
    <!-- 顶部控制栏 -->
    <header v-if="!isPreview" class="page-header control-bar">
      <div class="control-left">
        <div class="control-pill date-pill">
          <el-icon class="field-icon"><Filter /></el-icon>
          <span class="field-label">选择日期</span>
          <el-date-picker
            v-model="query.date"
            type="date"
            value-format="YYYY-MM-DD"
            format="YYYY-MM-DD"
            :clearable="false"
            :editable="false"
            class="base-date-picker"
            placeholder="选择日期"
            @change="handleRefresh"
          />
        </div>
        <el-button type="primary" round :loading="loading" class="action-btn" @click="handleRefresh">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
      </div>
    </header>

    <!-- 预期热点 卡片 -->
    <section class="table-panel">
      <div class="panel-header">
        <h3 class="table-title">
          <el-icon class="title-icon text-orange"><MagicStick /></el-icon>
          预期热点
        </h3>
        <span class="total-count">共 {{ expectedTotal }} 条</span>
      </div>
      
      <div class="table-wrap">
        <el-table
          :data="paginatedExpectedList"
          style="width: 100%"
          v-loading="loadingExpected"
          class="custom-table"
        >
          <el-table-column prop="summary" label="摘要" min-width="500">
            <template #default="scope">
              <el-tooltip
                effect="dark"
                placement="top"
                :show-after="200"
                trigger="hover"
              >
                <template #content>
                  <div style="max-width: 600px; max-height: 400px; overflow-y: auto; white-space: normal; line-height: 1.5;">
                    {{ scope.row.fullContent || scope.row.summary }}
                  </div>
                </template>
                <div class="summary-cell-content" style="white-space: nowrap; overflow: hidden; text-overflow: ellipsis;">
                  {{ scope.row.summary }}
                </div>
              </el-tooltip>
            </template>
          </el-table-column>
          <el-table-column prop="eventDate" label="事件时间" width="200" align="center" />
          <el-table-column prop="relatedTheme" label="关联题材" width="200" align="center" />
        </el-table>
      </div>

      <!-- 分页区 -->
      <div class="table-pagination">
        <el-pagination
          v-model:current-page="expectedCurrentPage"
          v-model:page-size="expectedPageSize"
          :page-sizes="[10, 20, 50]"
          :total="expectedTotal"
          layout="prev, pager, next, jumper, sizes"
          background
          @size-change="handleExpectedSizeChange"
          @current-change="handleExpectedCurrentChange"
        />
      </div>
    </section>

    <!-- 每日新闻热点个股 卡片 -->
    <section class="table-panel">
      <div class="panel-header">
        <h3 class="table-title">
          <el-icon class="title-icon text-blue"><Document /></el-icon>
          每日新闻热点个股
        </h3>
        <span class="total-count">共 {{ totalCount }} 条数据</span>
      </div>
      
      <div class="table-wrap">
        <el-table
          :data="dailyList"
          style="width: 100%"
          v-loading="loadingDaily"
          class="custom-table"
        >
          <el-table-column prop="date" label="日期" width="120" align="center">
            <template #default="scope">
              <span class="text-blue font-semibold">{{ scope.row.date }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="sectorName" label="板块名称" min-width="120" align="center">
            <template #default="scope">
              <span class="font-semibold">{{ scope.row.sectorName }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="stockCode" label="股票代码" width="100" align="center">
            <template #default="scope">
              <a href="javascript:void(0)" class="stock-link" @click.prevent.stop="openStockDiagnosis?.(scope.row.stockCode, scope.row.stockName)" style="text-decoration: none; cursor: pointer;">{{ scope.row.stockCode }}</a>
            </template>
          </el-table-column>
          <el-table-column prop="stockName" label="股票名称" min-width="150" align="center">
            <template #default="scope">
              <a href="javascript:void(0)" class="text-blue stock-link" @click.prevent.stop="openStockDiagnosis?.(scope.row.stockCode, scope.row.stockName)" style="text-decoration: none; cursor: pointer;">{{ scope.row.stockName }}</a>
            </template>
          </el-table-column>
          <el-table-column prop="increasePct" label="涨幅" width="120" align="center">
            <template #default="scope">
              <span :class="getPriceColorClass(scope.row.increasePct)">{{ formatIncrease(scope.row.increasePct) }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="turnover" label="换手率" width="120" align="center" />
          <el-table-column prop="volume" label="成交额" width="120" align="center" />
          <el-table-column prop="rank" label="排序" width="120" align="center">
            <template #default="scope">
              <div v-if="scope.row.rank === 1" class="rank-badge rank-first">热度第一</div>
              <div v-else class="rank-badge">{{ scope.row.rank }}</div>
            </template>
          </el-table-column>
        </el-table>
      </div>

      <!-- 分页区 -->
      <div class="table-pagination">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="totalCount"
          layout="prev, pager, next, jumper, sizes"
          background
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
        />
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, inject } from 'vue'

const openStockDiagnosis = inject('openStockDiagnosis', null)
import { Filter, Refresh, MagicStick, Document } from '@element-plus/icons-vue'
import { getExpectedHotSpots, getDailyNewsHotStocks } from '@/api/hotDayExpectation'
import { ElMessage } from 'element-plus'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})

import { getLatestDate } from '@/utils/dateDefaults'

const query = ref({
  date: getLatestDate()
})

const loadingExpected = ref(false)
const loadingDaily = ref(false)
const loading = ref(false)

const expectedList = ref([])
const dailyList = ref([])

// ── 预期热点分页 ──
const expectedRaw = ref([])
const expectedCurrentPage = ref(1)
const expectedPageSize = ref(10)
const expectedTotal = computed(() => expectedRaw.value.length)
const paginatedExpectedList = computed(() => {
  const start = (expectedCurrentPage.value - 1) * expectedPageSize.value
  return expectedRaw.value.slice(start, start + expectedPageSize.value)
})

// ── 每日新闻热点个股分页 ──
const currentPage = ref(1)
const pageSize = ref(10)
const totalCount = ref(0)

const fetchExpectedData = async () => {
  loadingExpected.value = true
  try {
    const res = await getExpectedHotSpots({ date: query.value.date })
    if (res && res.success) {
      expectedRaw.value = res.data || []
      expectedCurrentPage.value = 1
    }
  } catch (error) {
    console.error('获取预期热点失败:', error)
    ElMessage.warning('获取预期热点失败')
  } finally {
    loadingExpected.value = false
  }
}

const fetchDailyData = async () => {
  loadingDaily.value = true
  try {
    const res = await getDailyNewsHotStocks({
      date: query.value.date,
      page: currentPage.value,
      pageSize: pageSize.value
    })
    if (res && res.success) {
      dailyList.value = res.data.list || []
      totalCount.value = res.data.total || 0
    }
  } catch (error) {
    console.error('获取每日新闻热点个股失败:', error)
    ElMessage.warning('获取每日新闻热点个股失败')
  } finally {
    loadingDaily.value = false
  }
}

const handleRefresh = async () => {
  loading.value = true
  await Promise.all([fetchExpectedData(), fetchDailyData()])
  loading.value = false
}

let lastPageSize = pageSize.value
const handleSizeChange = (val) => {
  if (val === lastPageSize) return
  lastPageSize = val
  pageSize.value = val
  currentPage.value = 1
  fetchDailyData()
}

const handleCurrentChange = (val) => {
  currentPage.value = val
  fetchDailyData()
}

// ── 预期热点分页处理器 ──
let expectedLastPageSize = expectedPageSize.value
const handleExpectedSizeChange = (val) => {
  if (val === expectedLastPageSize) return
  expectedLastPageSize = val
  expectedPageSize.value = val
  expectedCurrentPage.value = 1
}

const handleExpectedCurrentChange = (val) => {
  expectedCurrentPage.value = val
}

// ── 摘要列 cell 样式：Element Plus 默认 .cell 会截断，通过 class 覆盖 ──
const summaryCellClassName = ({ column }) => {
  if (column.property === 'summary') return 'col-summary'
  return ''
}

const getPriceColorClass = (val) => {
  if (val == null) return 'text-gray'
  const num = Number(val)
  if (num > 0) return 'text-red'
  if (num < 0) return 'text-green'
  return 'text-gray'
}

const formatIncrease = (val) => {
  if (val == null) return '--'
  const num = Number(val)
  return `${num > 0 ? '+' : ''}${num.toFixed(2)}%`
}

onMounted(() => {
  handleRefresh()
})
</script>

<style scoped>
.hot-day-expectation-page {
  flex-shrink: 0;
  min-height: auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding: 24px;
  box-sizing: border-box;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
}

.page-header,
.table-panel {
  flex-shrink: 0;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

.control-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 18px 22px;
}

.control-left {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.control-pill {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 42px;
  padding: 0 16px;
  border-radius: 20px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
}

.field-icon {
  color: var(--dash-link);
}

.field-label {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 600;
  white-space: nowrap;
}

.base-date-picker {
  width: 140px;
}

.base-date-picker :deep(.el-input__wrapper) {
  padding: 0;
  background: transparent;
  box-shadow: none;
}

.base-date-picker :deep(.el-input__inner) {
  color: var(--text-color-primary);
  font-weight: 700;
  font-size: var(--dash-content);
}

.action-btn {
  height: 42px;
  border-radius: 20px;
  font-weight: 600;
  font-size: var(--dash-content-sm);
  padding: 0 22px;
}

.table-panel {
  padding: 0;
}

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  min-height: 60px;
  padding: 16px 22px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.table-title {
  margin: 0;
  font-size: var(--dash-card-title);
  font-weight: 700;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 8px;
}

.title-icon {
  font-size: calc(var(--dash-card-title) - 2px);
}

.text-orange {
  color: #e6a23c;
}

.text-blue {
  color: var(--dash-link);
}

.text-red {
  color: #f56c6c;
}

.text-green {
  color: #67c23a;
}

.text-gray {
  color: var(--text-color-primary);
}

.font-semibold {
  font-weight: 700;
  color: var(--text-color-primary);
  font-size: calc(var(--dash-content) + 2px);
}

.total-count {
  font-weight: 600;
  color: var(--dash-text-label);
  font-size: var(--dash-content);
}

.table-wrap {
  overflow-x: auto;
  padding: 0 22px;
}

.custom-table :deep(.el-table) {
  --el-table-bg-color: var(--card-bg-color);
  --el-table-tr-bg-color: var(--card-bg-color);
  --el-table-header-bg-color: var(--dash-box-bg);
  --el-table-row-hover-bg-color: var(--dash-box-hover);
  --el-table-border-color: transparent;
  --el-table-text-color: var(--text-color-primary);
  --el-table-header-text-color: var(--text-color-primary);
}

.custom-table :deep(.el-table__header th) {
  background-color: var(--dash-box-bg) !important;
  color: var(--text-color-primary) !important;
  font-weight: 700;
  font-size: calc(var(--dash-content) + 2px);
  height: 60px;
  border-bottom: 3px solid transparent !important;
  border-image: var(--dash-section-header-line) 1 !important;
}

.custom-table :deep(.el-table__body td) {
  background-color: var(--card-bg-color);
  border-bottom: 1px dashed var(--dash-link) !important;
}

.custom-table :deep(.el-table__body tr:last-child td) {
  border-bottom: none !important;
}

.custom-table :deep(.el-table__body tr:hover > td) {
  background-color: var(--dash-box-hover) !important;
  border-bottom-color: var(--dash-grid-border-accent) !important;
}

.custom-table :deep(.el-table__cell) {
  padding: 16px 0;
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 600;
  color: var(--text-color-primary) !important;
}

.summary-cell {
  color: var(--text-color-primary);
  line-height: 1.8;
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 600;
}

.rank-badge {
  display: inline-block;
  min-width: 52px;
  padding: 6px 16px;
  background-color: var(--dash-tab-bg);
  border: 1px solid var(--dash-grid-border);
  border-radius: 4px;
  color: var(--text-color-primary);
  font-size: var(--dash-content-sm);
  font-weight: 700;
  text-align: center;
}

.rank-first {
  background-color: rgba(230, 162, 60, 0.15);
  border: 1px solid rgba(230, 162, 60, 0.45);
  color: #e6a23c;
}

.table-pagination {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  margin-top: 0;
  padding: 14px 22px 18px;
  border-top: 1px dashed var(--dash-link);
}

.table-pagination :deep(.el-pagination) {
  --el-pagination-bg-color: transparent;
  --el-pagination-button-bg-color: var(--dash-tab-bg);
  --el-pagination-hover-color: var(--dash-link);
  --el-pagination-text-color: var(--text-color-primary);
}

.table-pagination :deep(.el-pagination.is-background .el-pager li:not(.is-disabled).is-active) {
  background-color: var(--dash-link);
  color: #fff;
  border: 1px solid var(--dash-link);
}

.table-pagination :deep(.el-pagination.is-background .el-pager li) {
  background-color: transparent;
  border: 1px solid var(--dash-grid-border);
  color: var(--text-color-primary);
  font-weight: 600;
}

.table-pagination :deep(.el-pagination__total),
.table-pagination :deep(.el-pagination__jump),
.table-pagination :deep(.el-select .el-input__inner) {
  color: var(--text-color-primary);
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

.hot-day-expectation-page.is-preview {
  padding: 8px 12px;
  gap: 14px;
}

.hot-day-expectation-page.is-preview .panel-header {
  padding: 12px 16px;
}

.hot-day-expectation-page.is-preview .table-wrap {
  padding: 0 12px;
}
</style>

<style>
/* 摘要列：不再覆盖 Element Plus .cell 的截断，依赖 show-overflow-tooltip */
</style>
