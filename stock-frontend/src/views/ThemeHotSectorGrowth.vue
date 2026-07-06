<template>
  <div class="theme-hot-sector-growth-page">
    <!-- 顶部控制栏 -->
    <header class="page-header control-bar">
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
            :disabled-date="disabledDate"
            class="base-date-picker"
            placeholder="选择日期"
          />
        </div>

        <div class="auto-refresh-pill">
          <span class="field-label">自动刷新</span>
          <el-switch v-model="autoRefresh" />
        </div>

        <el-button type="primary" round :loading="loading" class="action-btn" @click="handleRefresh">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
      </div>
    </header>

    <!-- 数据表格面板 -->
    <section class="table-panel">
      <div class="panel-header">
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
import { getLatestDate } from '@/utils/dateDefaults'

const query = ref({
  date: getLatestDate()
})

const autoRefresh = ref(true)
const loading = ref(false)
const currentPage = ref(1)
const pageSize = ref(15)
const totalCount = ref(0)
const dataList = ref([])
const cachedAt = ref('')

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

const handleRefresh = () => {
  currentPage.value = 1
  fetchData()
}

const handleSizeChange = (val) => {
  pageSize.value = val
  currentPage.value = 1
  fetchData()
}

const handleCurrentChange = (val) => {
  currentPage.value = val
  fetchData()
}

watch(() => query.value.date, (newVal, oldVal) => {
  if (newVal && newVal !== oldVal) {
    handleRefresh()
  }
})

const disabledDate = (time) => {
  return time.getTime() > Date.now()
}

onMounted(() => {
  fetchData()
})
</script>

<style scoped>
.theme-hot-sector-growth-page {
  flex-shrink: 0;
  min-height: auto;
  padding: 24px;
  padding-bottom: 32px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
  display: flex;
  flex-direction: column;
  gap: 20px;
  box-sizing: border-box;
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

.control-pill,
.auto-refresh-pill {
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
}

.table-panel {
  padding: 0;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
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
}

.total-count {
  font-weight: 600;
  color: var(--dash-text-label);
  font-size: var(--dash-content);
  margin-left: 4px;
}

.cache-time {
  font-size: var(--dash-content-sm);
  color: var(--dash-link);
  font-weight: 600;
}

.table-wrap {
  overflow-x: auto;
  padding: 0 22px;
}

.data-table {
  width: 100%;
  min-width: 1320px;
  border-collapse: collapse;
  table-layout: fixed;
}

.data-table thead {
  background: var(--dash-box-bg);
}

.data-table th {
  height: 60px;
  padding: 0 16px;
  color: var(--text-color-primary);
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
  text-align: left;
  white-space: nowrap;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.data-table td {
  min-height: 64px;
  height: auto;
  padding: 14px 16px;
  border-bottom: 1px dashed var(--dash-link);
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 600;
  line-height: 1.55;
  vertical-align: middle;
  color: var(--text-color-primary);
}

.data-table tbody tr:last-child td {
  border-bottom: none;
}

.data-row:hover {
  background: var(--dash-box-hover);
}

.data-row:hover td {
  border-bottom-color: var(--dash-grid-border-accent);
}

.sort-icon {
  margin-left: 2px;
  font-size: calc(var(--dash-content-sm) + 1px);
  color: var(--dash-link);
  cursor: pointer;
  vertical-align: middle;
}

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
  color: var(--text-color-primary);
  font-weight: 700;
  font-size: calc(var(--dash-content) + 2px);
}

.stock-link {
  color: var(--dash-link);
  cursor: pointer;
  font-weight: 700;
  font-size: calc(var(--dash-content) + 2px);
}

.stock-link:hover {
  text-decoration: underline;
}

.stock-code-sub {
  color: var(--dash-text-label);
  font-size: var(--dash-content);
  font-weight: 600;
}

.cell-sector,
.cell-explanation {
  line-height: 1.6;
  word-break: break-word;
}

.cell-price,
.cell-marketcap,
.cell-turnover {
  text-align: right;
  font-family: monospace;
  font-size: calc(var(--dash-content) + 2px);
}

.cell-change {
  text-align: right;
  font-weight: 700;
  font-family: monospace;
  font-size: calc(var(--dash-content) + 3px);
}

.cell-days,
.cell-consecutive,
.cell-firstseal {
  text-align: center;
  color: var(--text-color-primary);
  font-weight: 700;
  font-size: calc(var(--dash-content) + 2px);
}

.text-truncate {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  cursor: default;
}

.rise {
  color: #ef4444;
  font-weight: 800;
}

.empty-text {
  text-align: center !important;
  color: var(--dash-text-label);
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 600;
  padding: 40px 0 !important;
  border-bottom: none !important;
}

.table-pagination {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 16px;
  padding: 14px 22px 18px;
  border-top: 1px dashed var(--dash-link);
}

.total-text {
  color: var(--text-color-primary);
  font-size: var(--dash-content);
  font-weight: 600;
}

:deep(.el-pagination.is-background .el-pager li.is-active) {
  background: var(--dash-link);
}
</style>
