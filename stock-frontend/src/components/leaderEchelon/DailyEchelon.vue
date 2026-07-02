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
            <tr v-for="row in dailyData.rows" :key="row.level" :class="'row-level-' + getBoardNum(row.level)">
              <td class="sticky-col font-bold level-label">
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
                      <div class="stock-name level-name-tag" :title="stock.name">{{ stock.name }}</div>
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
        <!-- 单日视图：只展示选中日期的数据 -->
        <template v-if="dailyData.columns.length > 0">
          <!-- 日期头部 -->
          <div class="single-day-header">
            <div class="single-day-date-wrap">
              <span class="single-day-date">{{ dailyData.columns[0].date }}</span>
            </div>
            <div class="single-day-stats">
              <div class="single-stat-item">
                <span class="single-stat-label">涨停总数</span>
                <span class="single-stat-value text-red">{{ dailyData.columns[0].total }}</span>
              </div>
              <div class="single-stat-divider"></div>
              <div class="single-stat-item">
                <span class="single-stat-label">整体晋级率</span>
                <span class="single-stat-value text-blue">{{ dailyData.columns[0].rate }}</span>
              </div>
            </div>
          </div>

          <!-- 各板级分组 -->
          <div class="single-level-list">
            <div 
              v-for="row in dailyData.rows" 
              :key="row.level"
              :class="'single-level-section row-level-' + getBoardNum(row.level)"
            >
              <!-- 板级标题栏 -->
              <div class="single-level-bar">
                <span class="single-level-badge">{{ row.level }}</span>
                <span class="single-level-info">
                  共 <b>{{ row.cells[0]?.total || 0 }}</b> 只 · 晋级率 <b>{{ row.cells[0]?.rate || '0%' }}</b>
                </span>
              </div>

              <!-- 股票卡片网格 -->
              <div class="single-stock-grid" v-if="row.cells[0]?.stocks?.length > 0">
                <div 
                  v-for="stock in row.cells[0].stocks" 
                  :key="stock.code"
                  class="single-stock-card"
                  :class="{ 'is-highlight': searchKeyword && stock.name.includes(searchKeyword) }"
                >
                  <div class="single-card-top">
                    <span class="level-name-tag single-card-name" :title="stock.name">{{ stock.name }}</span>
                    <span class="single-card-code">{{ stock.code }}</span>
                  </div>
                  <div class="single-card-days">
                    <span class="text-blue">{{ stock.days }}</span>
                    <span class="text-muted single-card-time">{{ stock.time }}</span>
                  </div>
                  <div class="single-card-amounts">
                    <span class="text-red">封单 {{ stock.seal }}</span>
                    <span class="text-blue">流通 {{ stock.flow }}</span>
                  </div>
                  <div class="single-card-reason">
                    <span class="single-reason-title">{{ stock.reason || '--' }}</span>
                    <span class="single-reason-desc text-muted">{{ stock.desc }}</span>
                  </div>
                </div>
              </div>

              <!-- 无股票 -->
              <div v-else class="single-level-empty">
                <span class="text-muted">暂无股票</span>
              </div>
            </div>
          </div>
        </template>

        <el-empty v-else description="暂无数据" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from 'vue'
import { Filter, CaretBottom } from '@element-plus/icons-vue'
import { getDailyEchelon } from '@/api/leaderEchelon'

const queryParams = reactive({
  date: new Date().toISOString().slice(0, 10),
  sort: 'seal'
})

const viewMode = ref('multi')
const searchKeyword = ref('')
const loading = ref(false)
const dailyData = ref({ columns: [], rows: [] })

const getBoardNum = (level) => {
  const match = String(level).match(/(\d+)/)
  return match ? parseInt(match[1]) : 0
}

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

/* ── 各板级行颜色主题 ── */

/* 3板 — 橙色系 */
.row-level-3 .level-label { background-color: #e6a23c; color: #fff; }
.row-level-3 .level-name-tag { background-color: #faecd8; color: #cf8a15; }
.row-level-3 .cell-stats { background-color: #fef9ef; }

/* 4板 — 蓝色系 */
.row-level-4 .level-label { background-color: #3498db; color: #fff; }
.row-level-4 .level-name-tag { background-color: #ecf5ff; color: #2980b9; }
.row-level-4 .cell-stats { background-color: #f7fbfe; }

/* 5板 — 绿色系 */
.row-level-5 .level-label { background-color: #2ecc71; color: #fff; }
.row-level-5 .level-name-tag { background-color: #edfbf3; color: #27ae60; }
.row-level-5 .cell-stats { background-color: #f7fef9; }

/* 6板 — 青绿系 */
.row-level-6 .level-label { background-color: #1abc9c; color: #fff; }
.row-level-6 .level-name-tag { background-color: #e8f8f5; color: #16a085; }
.row-level-6 .cell-stats { background-color: #f5fdfb; }

/* 7板 — 紫色系 */
.row-level-7 .level-label { background-color: #9b59b6; color: #fff; }
.row-level-7 .level-name-tag { background-color: #f6effb; color: #8e44ad; }
.row-level-7 .cell-stats { background-color: #fcf9fd; }

/* 8板 — 深红系 */
.row-level-8 .level-label { background-color: #e74c3c; color: #fff; }
.row-level-8 .level-name-tag { background-color: #fdf0ee; color: #c0392b; }
.row-level-8 .cell-stats { background-color: #fef8f7; }

/* 9板+ — 深紫系 */
.row-level-9 .level-label,
.row-level-10 .level-label { background-color: #34495e; color: #fff; }
.row-level-9 .level-name-tag,
.row-level-10 .level-name-tag { background-color: #eef0f3; color: #2c3e50; }
.row-level-9 .cell-stats,
.row-level-10 .cell-stats { background-color: #fafbfc; }

/* 通用 level-label 样式覆盖 */
.level-label {
  color: #fff !important;
  font-size: 15px;
}
.level-label .caret-icon {
  color: rgba(255,255,255,0.7);
}
.level-name-tag {
  border-radius: 4px;
  padding: 2px 6px;
}

/* ── 单日视图样式 ── */

.single-view {
  min-height: 200px;
}

/* 日期头部 */
.single-day-header {
  display: flex;
  align-items: center;
  gap: 24px;
  padding: 16px 20px;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  border-radius: 8px;
  margin-bottom: 20px;
  color: #fff;
}
.single-day-date-wrap {
  flex-shrink: 0;
}
.single-day-date {
  font-size: 22px;
  font-weight: bold;
  color: #fff;
}
.single-day-stats {
  display: flex;
  align-items: center;
  gap: 20px;
}
.single-stat-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.single-stat-label {
  font-size: 12px;
  color: rgba(255,255,255,0.7);
}
.single-stat-value {
  font-size: 20px;
  font-weight: bold;
  color: #fff !important;
}
.single-stat-divider {
  width: 1px;
  height: 30px;
  background: rgba(255,255,255,0.3);
}

/* 板级分组 */
.single-level-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.single-level-section {
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid #ebeef5;
}

/* 板级标题栏 */
.single-level-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 10px 16px;
}
.single-level-badge {
  font-size: 16px;
  font-weight: bold;
  color: #fff;
  padding: 4px 14px;
  border-radius: 6px;
}
.single-level-info {
  font-size: 13px;
  color: #606266;
}
.single-level-info b {
  color: #303133;
}

/* 给 badge 绑定各板级颜色 */
.row-level-3 .single-level-badge { background-color: #e6a23c; }
.row-level-3 .single-level-bar { background-color: #fef9ef; }
.row-level-4 .single-level-badge { background-color: #3498db; }
.row-level-4 .single-level-bar { background-color: #f7fbfe; }
.row-level-5 .single-level-badge { background-color: #2ecc71; }
.row-level-5 .single-level-bar { background-color: #f7fef9; }
.row-level-6 .single-level-badge { background-color: #1abc9c; }
.row-level-6 .single-level-bar { background-color: #f5fdfb; }
.row-level-7 .single-level-badge { background-color: #9b59b6; }
.row-level-7 .single-level-bar { background-color: #fcf9fd; }
.row-level-8 .single-level-badge { background-color: #e74c3c; }
.row-level-8 .single-level-bar { background-color: #fef8f7; }
.row-level-9 .single-level-badge,
.row-level-10 .single-level-badge { background-color: #34495e; }
.row-level-9 .single-level-bar,
.row-level-10 .single-level-bar { background-color: #fafbfc; }

/* 股票卡片网格 */
.single-stock-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 12px;
  padding: 14px 16px;
  background: #fff;
}
.single-stock-card {
  border: 1px solid #ebeef5;
  border-radius: 6px;
  padding: 12px;
  transition: all 0.2s;
  background: #fff;
}
.single-stock-card:hover {
  box-shadow: 0 2px 8px rgba(0,0,0,0.08);
  transform: translateY(-1px);
}
.single-stock-card.is-highlight {
  background-color: #ecf5ff;
  border-color: #409eff;
}
.single-card-top {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.single-card-name {
  font-size: 14px;
  font-weight: bold;
}
.single-card-code {
  font-size: 12px;
  color: #909399;
}
.single-card-days {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  font-size: 13px;
}
.single-card-time {
  font-size: 11px;
}
.single-card-amounts {
  display: flex;
  gap: 16px;
  margin-bottom: 8px;
  font-size: 12px;
}
.single-card-reason {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding-top: 8px;
  border-top: 1px dashed #ebeef5;
}
.single-reason-title {
  font-size: 13px;
  font-weight: bold;
  color: #303133;
}
.single-reason-desc {
  font-size: 11px;
}

/* 无股票 */
.single-level-empty {
  padding: 20px;
  text-align: center;
  background: #fff;
}
</style>
