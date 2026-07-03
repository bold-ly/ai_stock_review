<template>
  <div class="daily-echelon-container">
    <div class="header">
      <h2 class="title">每日涨停梯队</h2>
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
                  <span class="header-stat-text">共{{ col.total }}只</span>
                  <span class="header-stat-text ml-2">晋级率{{ col.rate }}</span>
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
                  <span class="cell-stat-text">共{{ cell.total }}只</span>
                  <span class="cell-stat-text">晋级率{{ cell.rate }}</span>
                </div>
                <div class="stock-list">
                  <div 
                    v-for="stock in cell.stocks" :key="stock.code"
                    class="stock-card"
                  >
                    <div class="stock-name-col">
                      <div class="stock-name level-name-tag" :title="stock.name">{{ stock.name }}</div>
                      <div class="stock-code">{{ stock.code }}</div>
                    </div>
                    <div class="stock-amount-col">
                      <div class="seal-amount text-red">封:{{ stock.seal }}</div>
                      <div class="flow-amount text-muted">流:{{ stock.flow }}</div>
                      <div class="stock-time text-muted">{{ stock.time }} <span class="days-text text-red">{{ stock.days }}</span></div>
                    </div>
                    <div class="stock-reason-col">
                      <div class="reason-title">{{ stock.reason }}</div>
                      <div class="reason-desc" :title="stock.desc">{{ stock.desc }}</div>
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
                >
                  <div class="single-card-top">
                    <span class="level-name-tag single-card-name" :title="stock.name">{{ stock.name }}</span>
                    <span class="single-card-code">{{ stock.code }}</span>
                  </div>
                  <div class="single-card-days">
                    <span class="days-text-single">{{ stock.days }}</span>
                    <span class="text-muted single-card-time">{{ stock.time }}</span>
                  </div>
                  <div class="single-card-amounts">
                    <span class="text-red">封单 {{ stock.seal }}</span>
                    <span class="text-muted single-flow-text">流通 {{ stock.flow }}</span>
                  </div>
                  <div class="single-card-reason">
                    <span class="single-reason-title">{{ stock.reason || '--' }}</span>
                    <span class="single-reason-desc">{{ stock.desc }}</span>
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
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  padding: 16px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.05);
}
.header {
  margin-bottom: 20px;
}
.title {
  font-size: 20px;
  font-weight: bold;
  color: var(--text-color-primary);
  margin: 0;
}

.filter-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  border-bottom: 1px solid var(--border-color-lighter);
  padding-bottom: 16px;
}
.left-filters {
  display: flex;
  align-items: center;
}
.filter-label {
  font-size: 14px;
  color: var(--text-color-regular);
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
  font-size: 14px;
}
.daily-table th, .daily-table td {
  border: 1px solid var(--border-color-lighter);
  padding: 0;
  vertical-align: top;
}
.daily-table th {
  background-color: var(--dash-box-bg);
  font-weight: normal;
  text-align: center;
}
.sticky-col {
  position: sticky;
  left: 0;
  background-color: var(--dash-box-bg);
  z-index: 1;
  width: 70px;
  vertical-align: middle !important;
  text-align: center !important;
}

.col-header-date {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-color-primary);
  padding: 12px 0 4px;
}
.col-header-stats {
  font-size: 13px;
  padding-bottom: 8px;
}
.header-stat-text {
  color: var(--text-color-regular);
  font-weight: 500;
}
.col-header-sub {
  display: flex;
  background-color: var(--dash-tab-bg);
  padding: 8px 12px;
  color: var(--text-color-secondary);
  font-weight: 400;
  font-size: 12px;
  border-top: 1px solid var(--border-color-lighter);
}
.col-header-sub span:nth-child(1) { width: 110px; text-align: left; }
.col-header-sub span:nth-child(2) { flex: 1; text-align: left; padding-left: 8px; }
.col-header-sub span:nth-child(3) { width: 90px; text-align: left; }

.text-blue { color: #409eff; font-weight: 600; }
.text-red { color: #f56c6c; font-weight: 700; }
.text-muted { color: var(--text-color-secondary); }
.font-bold { font-weight: bold; color: #409eff; }

.stock-name-col {
  width: 110px;
  flex-shrink: 0;
}

.level-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  height: 100%;
  background: var(--dash-box-bg);
}
.caret-icon {
  margin-top: 4px;
  color: var(--text-color-secondary);
}

.data-cell {
  min-width: 280px;
  background: var(--capital-surface-bg);
}
.cell-stats {
  display: flex;
  justify-content: space-between;
  padding: 8px 12px;
  background-color: var(--dash-box-bg);
  border-bottom: 1px solid var(--border-color-lighter);
  font-size: 13px;
}
.cell-stat-text {
  color: var(--text-color-regular);
  font-weight: 500;
}

.stock-list {
  padding: 0;
}
.stock-card {
  display: flex;
  padding: 10px 12px;
  border-bottom: 1px solid var(--border-color-lighter);
  transition: background-color 0.2s;
  background: var(--capital-surface-bg);
}
.stock-card:last-child {
  border-bottom: none;
}
.stock-card:hover {
  background-color: var(--dash-box-hover);
}

.stock-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-color-primary);
  margin-bottom: 4px;
  padding: 2px 6px;
  border-radius: 3px;
  display: inline-block;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
  box-sizing: border-box;
}
.stock-code {
  font-size: 11px;
  color: var(--text-color-secondary);
}

.stock-amount-col {
  flex: 1;
  padding-left: 8px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  font-size: 13px;
  line-height: 1.6;
}
.seal-amount {
  font-size: 14px;
}
.flow-amount {
  font-size: 13px;
  font-weight: 400;
}
.stock-time {
  font-size: 13px;
}
.days-text {
  font-size: 14px;
  font-weight: 700;
  margin-left: 2px;
}
.stock-reason-col {
  width: 90px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  font-size: 13px;
  line-height: 1.5;
}
.reason-title {
  font-weight: 500;
  color: var(--text-color-primary);
  margin-bottom: 4px;
}
.reason-desc {
  font-size: 13px;
  color: var(--text-color-regular);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.level-label {
  color: #fff !important;
  font-size: 16px;
}
.level-label .caret-icon {
  color: rgba(255,255,255,0.7);
}
.level-name-tag {
  border-radius: 4px;
  padding: 2px 6px;
}

/* ── 各板级行颜色主题（与矩阵页 type-N 色严格对齐）── */

/* 3板 — 橙色（矩阵 type-3: #e6a23c） */
.row-level-3 .level-label { background-color: #e6a23c; color: #fff; }
.row-level-3 .level-name-tag { background-color: rgba(230, 162, 60, 0.2); color: #e6a23c; }
.row-level-3 .cell-stats { background-color: var(--dash-box-bg); }

.row-level-4 .level-label { background-color: #3498db; color: #fff; }
.row-level-4 .level-name-tag { background-color: rgba(52, 152, 219, 0.2); color: #3498db; }
.row-level-4 .cell-stats { background-color: var(--dash-box-bg); }

.row-level-5 .level-label { background-color: #2ecc71; color: #fff; }
.row-level-5 .level-name-tag { background-color: rgba(46, 204, 113, 0.2); color: #2ecc71; }
.row-level-5 .cell-stats { background-color: var(--dash-box-bg); }

.row-level-6 .level-label { background-color: #1abc9c; color: #fff; }
.row-level-6 .level-name-tag { background-color: rgba(26, 188, 156, 0.2); color: #1abc9c; }
.row-level-6 .cell-stats { background-color: var(--dash-box-bg); }

.row-level-7 .level-label { background-color: #1e3a5f; color: #fff; }
.row-level-7 .level-name-tag { background-color: rgba(30, 58, 95, 0.35); color: #7eb3e8; }
.row-level-7 .cell-stats { background-color: var(--dash-box-bg); }

.row-level-8 .level-label { background-color: #e91e63; color: #fff; }
.row-level-8 .level-name-tag { background-color: rgba(233, 30, 99, 0.2); color: #e91e63; }
.row-level-8 .cell-stats { background-color: var(--dash-box-bg); }

.row-level-9 .level-label,
.row-level-10 .level-label { background-color: #34495e; color: #fff; }
.row-level-9 .level-name-tag,
.row-level-10 .level-name-tag { background-color: rgba(52, 73, 94, 0.35); color: #a8b8c8; }
.row-level-9 .cell-stats,
.row-level-10 .cell-stats { background-color: var(--dash-box-bg); }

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
  font-size: 13px;
  color: rgba(255,255,255,0.7);
}
.single-stat-value {
  font-size: 22px;
  font-weight: 700;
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
  padding: 12px 16px;
}
.single-level-badge {
  font-size: 18px;
  font-weight: 700;
  color: #fff;
  padding: 4px 14px;
  border-radius: 6px;
}
.single-level-info {
  font-size: 14px;
  color: var(--text-color-regular);
}
.single-level-info b {
  color: var(--text-color-primary);
}

/* 给 badge 绑定各板级颜色（与矩阵页 type-N 色严格对齐） */
.row-level-3 .single-level-badge { background-color: #e6a23c; }  /* 3板→橙 */
.row-level-3 .single-level-bar { background-color: var(--dash-box-bg); }
.row-level-4 .single-level-badge { background-color: #3498db; }
.row-level-4 .single-level-bar { background-color: var(--dash-box-bg); }
.row-level-5 .single-level-badge { background-color: #2ecc71; }
.row-level-5 .single-level-bar { background-color: var(--dash-box-bg); }
.row-level-6 .single-level-badge { background-color: #1abc9c; }
.row-level-6 .single-level-bar { background-color: var(--dash-box-bg); }
.row-level-7 .single-level-badge { background-color: #1e3a5f; }
.row-level-7 .single-level-bar { background-color: var(--dash-box-bg); }
.row-level-8 .single-level-badge { background-color: #e91e63; }
.row-level-8 .single-level-bar { background-color: var(--dash-box-bg); }
.row-level-9 .single-level-badge,
.row-level-10 .single-level-badge { background-color: #34495e; }
.row-level-9 .single-level-bar,
.row-level-10 .single-level-bar { background-color: var(--dash-box-bg); }

.single-stock-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 12px;
  padding: 14px 16px;
  background: var(--capital-surface-bg);
}
.single-stock-card {
  border: 1px solid var(--border-color-lighter);
  border-radius: 6px;
  padding: 12px;
  transition: all 0.2s;
  background: var(--dash-box-bg);
}
.single-stock-card:hover {
  box-shadow: 0 2px 8px rgba(0,0,0,0.08);
  transform: translateY(-1px);
}
.single-card-top {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.single-card-name {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-color-primary);
}
.single-card-code {
  font-size: 11px;
  color: var(--text-color-secondary);
}
.single-card-days {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  font-size: 14px;
}
.days-text-single {
  color: #f56c6c;
  font-size: 15px;
  font-weight: 700;
}
.single-card-time {
  font-size: 13px;
}
.single-card-amounts {
  display: flex;
  gap: 16px;
  margin-bottom: 8px;
  font-size: 13px;
}
.single-flow-text {
  font-weight: 400;
}
.single-card-reason {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding-top: 8px;
  border-top: 1px solid var(--border-color-lighter);
}
.single-reason-title {
  font-size: 14px;
  font-weight: 500;
  color: var(--text-color-primary);
}
.single-reason-desc {
  font-size: 13px;
  color: var(--text-color-regular);
}

.single-level-empty {
  padding: 20px;
  text-align: center;
  background: var(--capital-surface-bg);
  color: var(--text-color-secondary);
}
</style>
