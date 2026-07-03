<template>
  <div class="theme-hot-sector-growth-page">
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
            :disabled-date="disabledDate"
            class="base-date-picker"
            placeholder="选择日期"
          />
        </div>

        <div class="auto-refresh-pill">
          <span class="muted">自动刷新</span>
          <el-switch v-model="autoRefresh" />
        </div>

        <el-button type="primary" round :loading="loading" class="action-btn" @click="handleRefresh">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
      </div>
    </div>

    <!-- 数据表格面板 -->
    <section class="table-panel">
      <div class="table-header">
        <h3 class="table-title">热点板块涨幅数据 <span class="total-count">({{ totalCount }} 条)</span></h3>
        <span v-if="cachedAt" class="cache-time">数据更新于 {{ cachedAt }}</span>
      </div>
      
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th class="col-code">股票代码 <el-icon class="sort-icon"><Sort /></el-icon></th>
              <th class="col-name">股票名称 <el-icon class="sort-icon"><Sort /></el-icon></th>
              <th class="col-sector">板块 <el-icon class="sort-icon"><Sort /></el-icon></th>
              <th class="col-explanation">涨停解读</th>
              <th class="col-price">涨停价 <el-icon class="sort-icon"><Sort /></el-icon></th>
              <th class="col-change">涨幅 <el-icon class="sort-icon"><Sort /></el-icon></th>
              <th class="col-days">几天几板 <el-icon class="sort-icon"><Sort /></el-icon></th>
              <th class="col-consecutive">连板 <el-icon class="sort-icon"><Sort /></el-icon></th>
              <th class="col-marketcap">流通市值(亿) <el-icon class="sort-icon"><Sort /></el-icon></th>
              <th class="col-firstseal">首封 <el-icon class="sort-icon"><Sort /></el-icon></th>
              <th class="col-turnover">换手率 <el-icon class="sort-icon"><Sort /></el-icon></th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="loading && dataList.length === 0">
              <td colspan="11" class="empty-text">数据加载中...</td>
            </tr>
            <tr v-else-if="dataList.length === 0">
              <td colspan="11" class="empty-text">暂无数据</td>
            </tr>
            <tr v-for="row in dataList" :key="row.stockCode" class="data-row">
              <td class="cell-code">{{ row.stockCode }}</td>
              <td class="cell-name"><span class="stock-link">{{ row.stockName }}</span> <span class="stock-code-sub">({{ row.stockCode }})</span></td>
              <td class="cell-sector">{{ row.sector }}</td>
              <td class="cell-explanation">
                <el-tooltip
                  effect="dark"
                  :content="row.explanation"
                  placement="top"
                  :max-width="400"
                >
                  <div class="text-truncate">{{ row.explanation }}</div>
                </el-tooltip>
              </td>
              <td class="cell-price">¥{{ row.limitPrice.toFixed(2) }}</td>
              <td class="cell-change rise">{{ row.changePct.toFixed(2) }}</td>
              <td class="cell-days">{{ row.daysBoards }}</td>
              <td class="cell-consecutive">{{ row.consecutiveBoards }}</td>
              <td class="cell-marketcap">{{ row.circulatingMarketCap.toFixed(2) }}</td>
              <td class="cell-firstseal">{{ row.firstSealTime }}</td>
              <td class="cell-turnover">{{ row.turnoverRate.toFixed(2) }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- 分页区 -->
      <div class="table-pagination">
        <span class="total-text">共{{ totalCount }}条</span>
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[5, 10, 20, 50, 100]"
          :total="totalCount"
          layout="sizes, prev, pager, next, jumper"
          background
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
        />
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'
import { Filter, Refresh, Sort } from '@element-plus/icons-vue'
import { getHotSectorGrowth } from '@/api/themeHotSectorGrowth'

const query = ref({
  date: ''
})

const autoRefresh = ref(true)
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(15)
const totalCount = ref(0)
const dataList = ref([])
const cachedAt = ref('')

// 获取数据
const fetchData = async () => {
  loading.value = true
  try {
    const res = await getHotSectorGrowth({
      date: query.value.date,
      page: currentPage.value,
      pageSize: pageSize.value
    })

    if (res && res.success) {
      dataList.value = res.data.items || []
      totalCount.value = res.data.total || 0
      cachedAt.value = res.data.cachedAt || ''
    } else {
      dataList.value = []
      totalCount.value = 0
      cachedAt.value = ''
    }
  } catch (error) {
    console.error('获取热点板块涨幅数据失败:', error)
    dataList.value = []
  } finally {
    loading.value = false
  }
}

// 刷新处理
const handleRefresh = () => {
  currentPage.value = 1
  fetchData()
}

// 分页处理
const handleSizeChange = (val) => {
  pageSize.value = val
  currentPage.value = 1
  fetchData()
}

const handleCurrentChange = (val) => {
  currentPage.value = val
  fetchData()
}

// 监听日期变化
watch(() => query.value.date, (newVal, oldVal) => {
  if (newVal && newVal !== oldVal) {
    handleRefresh()
  }
})

// 获取今天日期字符串 YYYY-MM-DD
const getTodayStr = () => {
  const d = new Date()
  const yyyy = d.getFullYear()
  const mm = String(d.getMonth() + 1).padStart(2, '0')
  const dd = String(d.getDate()).padStart(2, '0')
  return `${yyyy}-${mm}-${dd}`
}

// 禁用未来日期
const disabledDate = (time) => {
  return time.getTime() > Date.now()
}

onMounted(() => {
  query.value.date = getTodayStr()
  fetchData()
})
</script>

<style scoped>
.theme-hot-sector-growth-page {
  min-height: 100%;
  padding: 18px;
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
}

.control-pill {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 16px;
  border-radius: 18px;
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  box-shadow: 0 2px 8px rgba(42, 56, 89, 0.04);
}

.auto-refresh-pill {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 16px;
  border-radius: 18px;
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  box-shadow: 0 2px 8px rgba(42, 56, 89, 0.04);
}

.muted {
  color: var(--text-color-secondary);
  font-size: 13px;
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
  font-size: 13px;
}

.action-btn {
  height: 36px;
  border-radius: 18px;
  font-weight: 600;
  padding: 0 20px;
}

/* ===== 表格面板 ===== */
.table-panel {
  border-radius: 12px;
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  padding: 20px;
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
}

.table-header {
  margin-bottom: 16px;
}

.table-title {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  color: var(--text-color-primary);
}

.total-count {
  font-weight: normal;
  color: var(--text-color-secondary);
  font-size: 15px;
  margin-left: 4px;
}

.cache-time {
  font-size: 13px;
  color: var(--text-color-secondary);
  margin-left: 16px;
}

.table-wrap {
  overflow-x: auto;
}

.data-table {
  width: 100%;
  min-width: 1320px;
  border-collapse: collapse;
  table-layout: fixed;
}

.data-table thead {
  background: var(--dash-box-bg);
  border-top: 1px solid var(--border-color-lighter);
  border-bottom: 1px solid var(--border-color-lighter);
}

.data-table th {
  height: 48px;
  padding: 0 14px;
  color: var(--text-color-regular);
  font-size: 15px;
  font-weight: 600;
  text-align: left;
  white-space: nowrap;
}

.data-table td {
  height: 56px;
  padding: 10px 14px;
  border-bottom: 1px solid var(--border-color-lighter);
  font-size: 15px;
  vertical-align: middle;
  color: var(--text-color-primary);
}

.data-row:hover {
  background: var(--dash-box-hover);
}

.sort-icon {
  margin-left: 2px;
  font-size: 14px;
  color: #cbd5e1;
  cursor: pointer;
  vertical-align: middle;
}

/* 列宽配置 */
.col-code { width: 88px; }
.col-name { width: 150px; }
.col-sector { width: 175px; }
.col-explanation { width: 320px; }
.col-price { width: 90px; text-align: right; }
.col-change { width: 88px; text-align: right; }
.col-days { width: 96px; text-align: center; }
.col-consecutive { width: 76px; text-align: center; }
.col-marketcap { width: 120px; text-align: right; }
.col-firstseal { width: 96px; text-align: center; }
.col-turnover { width: 88px; text-align: right; }

.cell-code {
  color: var(--text-color-secondary);
}

.stock-link {
  color: #3b82f6;
  cursor: pointer;
}

.stock-link:hover {
  text-decoration: underline;
}

.stock-code-sub {
  color: var(--text-color-secondary);
  font-size: 13px;
}

.cell-price {
  text-align: right;
  font-family: monospace;
  font-size: 15px;
}

.cell-change {
  text-align: right;
  font-weight: 600;
  font-family: monospace;
  font-size: 15px;
}

.cell-days, .cell-consecutive, .cell-firstseal {
  text-align: center;
  color: var(--text-color-secondary);
  font-size: 15px;
}

.cell-marketcap, .cell-turnover {
  text-align: right;
  font-family: monospace;
  font-size: 15px;
}

.text-truncate {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  cursor: default;
}

.rise {
  color: #ef4444;
}

.empty-text {
  text-align: center !important;
  color: var(--text-color-secondary);
  font-size: 15px;
  padding: 40px 0 !important;
}

/* ===== 分页 ===== */
.table-pagination {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 16px;
  margin-top: 20px;
}

.total-text {
  color: var(--text-color-regular);
  font-size: 14px;
}

:deep(.el-pagination.is-background .el-pager li:not(.is-disabled).is-active) {
  background-color: #f1f5f9;
  color: #334155;
  border: 1px solid #e2e8f0;
}

:deep(.el-pagination.is-background .el-pager li) {
  background-color: transparent;
  border: 1px solid transparent;
}
</style>
