<template>
  <div class="daily-echelon-container">
    <div class="header">
      <h2 class="title">每日涨停梯队</h2>
      <div class="search-wrap">
        <el-input v-model="searchKeyword" placeholder="单击股票高亮显示" class="search-input" clearable />
      </div>
    </div>

    <div class="filter-row">
      <div class="left-filters">
        <span class="filter-label"><el-icon><Filter /></el-icon> 选择日期</span>
        <el-date-picker
          v-model="queryParams.date"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          class="date-picker mr-4"
        />
        <span class="filter-label ml-4">排序</span>
        <el-select v-model="queryParams.sort" class="sort-select mr-4" placeholder="封单额">
          <el-option label="封单额" value="seal" />
          <el-option label="封单比" value="seal_ratio" />
          <el-option label="涨停时间" value="time" />
          <el-option label="连板数" value="days" />
        </el-select>

        <el-radio-group v-model="viewMode" class="view-group ml-4">
          <el-radio-button label="multi">多日视图</el-radio-button>
          <el-radio-button label="single">单日视图</el-radio-button>
        </el-radio-group>
        <el-button type="primary" @click="fetchData" class="ml-4">刷新</el-button>
      </div>
    </div>

    <div class="daily-body" v-loading="loading">
      <div v-if="viewMode === 'multi'" class="multi-view">
        <table class="daily-table">
          <thead>
            <tr>
              <th class="sticky-col">板数</th>
              <th v-for="col in dailyData.columns" :key="col.date">
                <div class="col-header-date">{{ col.date }}</div>
                <div class="col-header-stats">
                  <span class="text-blue">共{{ col.total }}只</span>
                  <span class="text-blue ml-2">晋级率{{ col.rate }}</span>
                </div>
                <div class="col-header-sub">
                  <span>名称</span>
                  <span>封单额</span>
                  <span>涨停原因</span>
                </div>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in dailyData.rows" :key="row.level">
              <td class="sticky-col font-bold">
                <div class="level-box">
                  {{ row.level }}
                  <el-icon class="caret-icon"><CaretBottom /></el-icon>
                </div>
              </td>
              <td v-for="(cell, cIndex) in row.cells" :key="cIndex" class="data-cell">
                <div class="cell-stats">
                  <span class="text-muted">共{{ cell.total }}只</span>
                  <span class="text-muted">晋级率{{ cell.rate }}</span>
                </div>
                <div class="stock-list">
                  <div 
                    v-for="stock in cell.stocks" :key="stock.code"
                    class="stock-card"
                    :class="{ 'is-highlight': searchKeyword && stock.name.includes(searchKeyword) }"
                  >
                    <div class="stock-name-col">
                      <div class="stock-name" :class="'type-' + (stock.type || 0) + '-bg'">{{ stock.name }}</div>
                      <div class="stock-code">{{ stock.code }}</div>
                    </div>
                    <div class="stock-amount-col">
                      <div class="seal-amount text-red">封:{{ stock.seal }}</div>
                      <div class="flow-amount text-blue">流:{{ stock.flow }}</div>
                      <div class="stock-time text-muted">{{ stock.time }} <span class="text-blue">{{ stock.days }}</span></div>
                    </div>
                    <div class="stock-reason-col">
                      <div class="reason-title">{{ stock.reason }}</div>
                      <div class="reason-desc text-muted" :title="stock.desc">{{ stock.desc }}</div>
                    </div>
                  </div>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div v-else class="single-view">
        <!-- 单日视图结构预留 -->
        <el-empty description="单日视图开发中" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { Filter, CaretBottom } from '@element-plus/icons-vue'
import { getDailyEchelon } from '@/api/leaderEchelon'

const queryParams = reactive({
  date: '2026-06-04',
  sort: 'seal'
})

const viewMode = ref('multi')
const searchKeyword = ref('')
const loading = ref(false)
const dailyData = ref({ columns: [], rows: [] })

const fetchData = async () => {
  loading.value = true
  try {
    const res = await getDailyEchelon(queryParams)
    if (res.success) {
      dailyData.value = res.data
    }
  } catch (error) {
    console.error('获取每日梯队数据失败', error)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  fetchData()
})
</script>

<style scoped>
.daily-echelon-container {
  background: #fff;
  border-radius: 8px;
  padding: 16px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.05);
}
.header {
  display: flex;
  justify-content: center;
  align-items: center;
  position: relative;
  margin-bottom: 20px;
}
.title {
  font-size: 20px;
  font-weight: bold;
  color: #303133;
  margin: 0;
}
.search-wrap {
  position: absolute;
  right: 0;
  top: 50%;
  transform: translateY(-50%);
}
.search-input {
  width: 200px;
}

.filter-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  border-bottom: 1px solid #ebeef5;
  padding-bottom: 16px;
}
.left-filters {
  display: flex;
  align-items: center;
}
.filter-label {
  font-size: 14px;
  color: #606266;
  margin-right: 8px;
  display: flex;
  align-items: center;
  gap: 4px;
}
.ml-4 { margin-left: 16px; }
.ml-2 { margin-left: 8px; }
.mr-4 { margin-right: 16px; }
.date-picker { width: 150px; }
.sort-select { width: 120px; }

.multi-view {
  width: 100%;
  overflow-x: auto;
}

.daily-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12px;
}
.daily-table th, .daily-table td {
  border: 1px solid #ebeef5;
  padding: 0;
  vertical-align: top;
}
.daily-table th {
  background-color: #fafafa;
  font-weight: normal;
  text-align: center;
}
.sticky-col {
  position: sticky;
  left: 0;
  background-color: #fff;
  z-index: 1;
  width: 60px;
  vertical-align: middle !important;
  text-align: center !important;
}

.col-header-date {
  font-size: 14px;
  font-weight: bold;
  color: #303133;
  padding: 12px 0 4px;
}
.col-header-stats {
  font-size: 12px;
  padding-bottom: 8px;
}
.col-header-sub {
  display: flex;
  background-color: #f5f7fa;
  padding: 8px 12px;
  color: #606266;
  font-weight: bold;
  border-top: 1px solid #ebeef5;
}
.col-header-sub span:nth-child(1) { width: 60px; text-align: left; }
.col-header-sub span:nth-child(2) { flex: 1; text-align: left; padding-left: 8px; }
.col-header-sub span:nth-child(3) { width: 100px; text-align: left; }

.text-blue { color: #409eff; }
.text-red { color: #f56c6c; }
.text-muted { color: #909399; }
.font-bold { font-weight: bold; color: #409eff; }

.level-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
}
.caret-icon {
  margin-top: 4px;
  color: #c0c4cc;
}

.data-cell {
  min-width: 280px;
}
.cell-stats {
  display: flex;
  justify-content: space-between;
  padding: 6px 12px;
  background-color: #fafafa;
  border-bottom: 1px solid #ebeef5;
  font-size: 11px;
}

.stock-list {
  padding: 0;
}
.stock-card {
  display: flex;
  padding: 8px 12px;
  border-bottom: 1px dashed #ebeef5;
  transition: background-color 0.2s;
}
.stock-card:last-child {
  border-bottom: none;
}
.stock-card:hover {
  background-color: #f5f7fa;
}
.stock-card.is-highlight {
  background-color: #ecf5ff;
}

.stock-name-col {
  width: 60px;
  flex-shrink: 0;
}
.stock-name {
  font-size: 13px;
  font-weight: bold;
  color: #303133;
  margin-bottom: 4px;
  padding: 2px 4px;
  border-radius: 2px;
  display: inline-block;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
  box-sizing: border-box;
}
.stock-code {
  font-size: 11px;
  color: #909399;
}

.stock-amount-col {
  flex: 1;
  padding-left: 8px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  line-height: 1.4;
}
.stock-reason-col {
  width: 100px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  line-height: 1.4;
}
.reason-title {
  font-weight: bold;
  color: #303133;
  margin-bottom: 4px;
}
.reason-desc {
  font-size: 11px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.type-1-bg { background-color: #fdf6ec; color: #e6a23c; }
.type-0-bg { background-color: transparent; }
</style>
