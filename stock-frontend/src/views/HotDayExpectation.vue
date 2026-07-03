<template>
  <div class="hot-day-expectation-page">
    <!-- 顶部控制栏 -->
    <div class="control-bar">
      <div class="control-left">
        <div class="control-pill date-pill">
          <el-icon class="muted"><Filter /></el-icon>
          <span class="muted">选择日期</span>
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
    </div>

    <!-- 预期热点 卡片 -->
    <section class="table-panel module-card">
      <div class="table-header">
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
          :cell-class-name="summaryCellClassName"
        >
          <el-table-column prop="summary" label="摘要" min-width="500">
            <template #default="scope">
              <div class="summary-cell">{{ scope.row.summary }}</div>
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
    <section class="table-panel module-card mt-16">
      <div class="table-header">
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
          <el-table-column prop="stockCode" label="股票代码" width="100" align="center" />
          <el-table-column prop="stockName" label="股票名称" min-width="150" align="center">
            <template #default="scope">
              <span class="text-blue">{{ scope.row.stockName }}</span>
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
import { ref, computed, onMounted } from 'vue'
import { Filter, Refresh, MagicStick, Document } from '@element-plus/icons-vue'
import { getExpectedHotSpots, getDailyNewsHotStocks } from '@/api/hotDayExpectation'
import { ElMessage } from 'element-plus'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})

const query = ref({
  date: ''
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
    ElMessage.error('获取预期热点失败')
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
    ElMessage.error('获取每日新闻热点个股失败')
  } finally {
    loadingDaily.value = false
  }
}

const handleRefresh = async () => {
  loading.value = true
  await Promise.all([fetchExpectedData(), fetchDailyData()])
  loading.value = false
}

const handleSizeChange = (val) => {
  pageSize.value = val
  currentPage.value = 1
  fetchDailyData()
}

const handleCurrentChange = (val) => {
  currentPage.value = val
  fetchDailyData()
}

// ── 预期热点分页处理器 ──
const handleExpectedSizeChange = (val) => {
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

// 获取今天的日期字符串 YYYY-MM-DD
const todayStr = () => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

onMounted(() => {
  query.value.date = todayStr()
  if (props.isPreview) return
  handleRefresh()
})
</script>

<style scoped>
.hot-day-expectation-page {
  min-height: 100%;
  padding: 20px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
}

/* ===== 控制栏 ===== */
.control-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 18px;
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
  height: 38px;
  padding: 0 18px;
  border-radius: 19px;
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  box-shadow: 0 2px 8px rgba(42, 56, 89, 0.04);
}

.muted {
  color: var(--text-color-secondary);
  font-size: 14px;
  white-space: nowrap;
}

.base-date-picker {
  width: 130px;
}

.base-date-picker :deep(.el-input__wrapper) {
  padding: 0;
  background: transparent;
  box-shadow: none;
}

.base-date-picker :deep(.el-input__inner) {
  color: var(--text-color-primary);
  font-weight: 600;
  font-size: 14px;
}

.action-btn {
  height: 38px;
  border-radius: 19px;
  font-weight: 600;
  font-size: 14px;
  padding: 0 22px;
}

/* ===== 表格面板 ===== */
.module-card {
  border-radius: 12px;
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  padding: 20px;
  box-shadow: 0 2px 10px 0 rgba(0, 0, 0, 0.03);
}

.mt-16 {
  margin-top: 16px;
}

.table-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}

.table-title {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 8px;
}

.title-icon {
  font-size: 22px;
}

.text-orange {
  color: #e6a23c;
}

.text-blue {
  color: #409eff;
}

.text-red {
  color: #f56c6c;
}

.text-green {
  color: #67c23a;
}

.text-gray {
  color: var(--text-color-secondary);
}

.text-muted {
  color: var(--text-color-secondary);
  font-size: 14px;
}

.font-semibold {
  font-weight: 600;
  color: var(--text-color-regular);
}

.total-count {
  font-weight: 500;
  color: var(--text-color-secondary);
  font-size: 15px;
}

.table-wrap {
  overflow-x: auto;
}

/* Custom Table Overrides */
.custom-table :deep(.el-table) {
  --el-table-bg-color: var(--capital-surface-bg);
  --el-table-tr-bg-color: var(--capital-surface-bg);
  --el-table-header-bg-color: var(--dash-box-bg);
  --el-table-row-hover-bg-color: var(--dash-box-hover);
  --el-table-border-color: var(--border-color-lighter);
  --el-table-text-color: var(--text-color-regular);
  --el-table-header-text-color: var(--text-color-primary);
}

.custom-table :deep(.el-table__header th) {
  background-color: var(--dash-box-bg) !important;
  color: var(--text-color-primary) !important;
  font-weight: 700;
  font-size: 15px;
  height: 54px;
}

.custom-table :deep(.el-table__body td) {
  background-color: var(--capital-surface-bg);
}

.custom-table :deep(.el-table__body tr:hover > td) {
  background-color: var(--dash-box-hover) !important;
}

.custom-table :deep(.el-table__cell) {
  padding: 16px 0;
  font-size: 15px;
  color: var(--text-color-regular) !important;
}

.summary-cell {
  color: var(--text-color-regular);
  line-height: 1.8;
}

/* Ranking Badge */
.rank-badge {
  display: inline-block;
  min-width: 48px;
  padding: 6px 16px;
  background-color: var(--dash-tab-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 4px;
  color: var(--text-color-regular);
  font-size: 14px;
  font-weight: 600;
  text-align: center;
}

.rank-first {
  background-color: rgba(230, 162, 60, 0.15);
  border: 1px solid rgba(230, 162, 60, 0.45);
  color: #e6a23c;
}

/* ===== 分页 ===== */
.table-pagination {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  margin-top: 20px;
}

.table-pagination :deep(.el-pagination) {
  --el-pagination-bg-color: transparent;
  --el-pagination-button-bg-color: var(--dash-tab-bg);
  --el-pagination-hover-color: var(--el-color-primary);
  --el-pagination-text-color: var(--text-color-regular);
}

.table-pagination :deep(.el-pagination.is-background .el-pager li:not(.is-disabled).is-active) {
  background-color: var(--dash-tab-bg);
  color: var(--text-color-primary);
  border: 1px solid var(--border-color-lighter);
}

.table-pagination :deep(.el-pagination.is-background .el-pager li) {
  background-color: transparent;
  border: 1px solid transparent;
  color: var(--text-color-regular);
}

.table-pagination :deep(.el-pagination__total),
.table-pagination :deep(.el-pagination__jump),
.table-pagination :deep(.el-select .el-input__inner) {
  color: var(--text-color-regular);
}
</style>

<style>
/* 摘要列：覆盖 Element Plus .cell 的 nowrap / ellipsis 截断 */
td.col-summary .cell,
.el-table td.col-summary .cell,
.el-table__body td.col-summary .cell {
  white-space: normal !important;
  word-break: break-word;
  overflow: visible !important;
  text-overflow: unset !important;
  line-height: 1.8;
  height: auto !important;
  display: block !important;
}
</style>
