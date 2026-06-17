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
      </div>
      
      <div class="table-wrap">
        <el-table
          :data="expectedList"
          style="width: 100%"
          v-loading="loadingExpected"
          class="custom-table"
        >
          <el-table-column prop="summary" label="摘要" min-width="500" />
          <el-table-column prop="eventDate" label="事件时间" width="200" align="center" />
          <el-table-column prop="relatedTheme" label="关联题材" width="200" align="center" />
        </el-table>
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
              <span class="text-blue">{{ scope.row.stockName }}</span> <span class="text-muted">({{ scope.row.stockCode }})</span>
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
import { ref, onMounted } from 'vue'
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

const currentPage = ref(1)
const pageSize = ref(10)
const totalCount = ref(0)

const fetchExpectedData = async () => {
  loadingExpected.value = true
  try {
    const res = await getExpectedHotSpots({ date: query.value.date })
    if (res && res.success) {
      expectedList.value = res.data || []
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
  query.value.date = '2026-06-03' // 初始化日期
  if (props.isPreview) return
  handleRefresh()
})
</script>

<style scoped>
.hot-day-expectation-page {
  min-height: 100%;
  padding: 18px;
  background: #f5f7f9;
  color: #0f172a;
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
  background: #ffffff;
  box-shadow: 0 2px 8px rgba(42, 56, 89, 0.04);
}

.muted {
  color: #8090b3;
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
  color: #0f172a;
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
.module-card {
  border-radius: 12px;
  background: #ffffff;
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
  font-size: 16px;
  font-weight: 600;
  color: #0f172a;
  display: flex;
  align-items: center;
  gap: 8px;
}

.title-icon {
  font-size: 20px;
}

.text-orange {
  color: #ff9800;
}

.text-blue {
  color: #1890ff;
}

.text-red {
  color: #f56c6c;
}

.text-green {
  color: #52c41a;
}

.text-gray {
  color: #909399;
}

.text-muted {
  color: #94a3b8;
  font-size: 12px;
}

.font-semibold {
  font-weight: 600;
}

.total-count {
  font-weight: normal;
  color: #8792a8;
  font-size: 13px;
}

.table-wrap {
  overflow-x: auto;
}

/* Custom Table Overrides */
.custom-table :deep(.el-table__header th) {
  background-color: #fcfcfd;
  color: #334155;
  font-weight: 600;
  height: 48px;
}

.custom-table :deep(.el-table__cell) {
  padding: 12px 0;
}

/* Ranking Badge */
.rank-badge {
  display: inline-block;
  min-width: 40px;
  padding: 4px 12px;
  background-color: #f8fafc;
  border: 1px solid #e2e8f0;
  border-radius: 4px;
  color: #64748b;
  font-size: 12px;
  font-weight: 600;
  text-align: center;
}

.rank-first {
  background-color: #f1f5f9;
  border: none;
  color: #475569;
}

/* ===== 分页 ===== */
.table-pagination {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  margin-top: 20px;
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
