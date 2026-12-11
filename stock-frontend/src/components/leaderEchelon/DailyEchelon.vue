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
          :clearable="false"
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
                  <a
                    v-for="stock in cell.stocks" :key="stock.code"
                    href="javascript:void(0)"
                    @click.prevent.stop="openStockDiagnosis?.(stock.code, stock.name)"
                    class="echelon-stock-row stock-link"
                    style="text-decoration: none; color: inherit; cursor: pointer;"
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
                  </a>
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
                <a 
                  v-for="stock in row.cells[0].stocks" 
                  :key="stock.code"
                  href="javascript:void(0)"
                  @click.prevent.stop="openStockDiagnosis?.(stock.code, stock.name)"
                  class="single-stock-card stock-link"
                  style="text-decoration: none; color: inherit; display: block; cursor: pointer;"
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
                </a>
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
import { ref, reactive, onMounted, inject } from 'vue'
import { Filter, CaretBottom } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { getDailyEchelon } from '@/api/leaderEchelon'
import { getLatestDate } from '@/utils/dateDefaults'
const openStockDiagnosis = inject('openStockDiagnosis', null)

const queryParams = reactive({
  date: getLatestDate(),
  sort: 'seal'
})

const viewMode = ref('multi')
const loading = ref(false)
const dailyData = ref({ columns: [], rows: [] })

const getBoardNum = (level) => {
  const match = String(level).match(/(\d+)/)
  return match ? parseInt(match[1]) : 0
}

const fetchData = async (silent = false) => {
  if (!queryParams.date) {
    if (!silent) ElMessage.warning('请选择日期')
    return
  }
  if (!silent) loading.value = true
  try {
    const res = await getDailyEchelon(queryParams)
    if (res.success) {
      dailyData.value = res.data
    }
  } catch (error) {
    console.error('获取每日梯队数据失败', error)
  } finally {
    if (!silent) loading.value = false
  }
}

onMounted(() => {
  fetchData()
})
defineExpose({ fetchData })
</script>

<style scoped>
.daily-echelon-container {
  flex-shrink: 0;
  background: var(--card-bg-color);
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  padding: 0;
  overflow: hidden;
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

.header {
  margin-bottom: 0;
  padding: 16px 22px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.title {
  font-size: var(--dash-card-title);
  font-weight: 700;
  color: var(--text-color-primary);
  margin: 0;
}

.filter-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0;
  border-bottom: 1px dashed var(--dash-link);
  padding: 16px 22px;
}

.left-filters {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.filter-label {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
  margin-right: 4px;
  display: flex;
  align-items: center;
  gap: 4px;
}

.ml-4 { margin-left: 16px; }
.ml-2 { margin-left: 8px; }
.mr-4 { margin-right: 16px; }
.date-picker { width: 150px; }
.sort-select { width: 130px; }

.view-group :deep(.el-radio-button__inner) {
  font-size: var(--dash-content-sm);
  font-weight: 700;
  color: var(--text-color-primary) !important;
  border-color: var(--dash-grid-border);
  background: var(--dash-box-bg);
}

.view-group :deep(.el-radio-button__original-radio:checked + .el-radio-button__inner) {
  background-color: var(--dash-link) !important;
  border-color: var(--dash-link) !important;
  color: #fff !important;
}

.sort-select :deep(.el-select__wrapper) {
  min-height: 40px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
}

.sort-select :deep(.el-select__selected-item) {
  color: var(--text-color-primary);
  font-size: var(--dash-content-sm);
  font-weight: 700;
}

.daily-body {
  padding: 16px 22px 22px;
}

.multi-view {
  width: 100%;
  overflow-x: auto;
}

.daily-table {
  width: 100%;
  border-collapse: collapse;
  font-size: calc(var(--dash-content) + 2px);
}

.daily-table th,
.daily-table td {
  border: 1px solid var(--dash-grid-border);
  padding: 0;
  vertical-align: top;
}

.daily-table th {
  background-color: var(--dash-box-bg);
  font-weight: 700;
  text-align: center;
}

.daily-table th,
.daily-table td {
  border: 1px solid var(--dash-grid-border);
  padding: 0;
  vertical-align: top;
}

.daily-table tbody td.sticky-col.level-label {
  width: 72px;
  min-width: 72px;
  padding: 0;
  vertical-align: top;
  color: #fff;
  border-right: 2px solid var(--dash-grid-border);
}

.sticky-col {
  position: sticky;
  left: 0;
  z-index: 2;
  width: 72px;
  min-width: 72px;
  vertical-align: middle !important;
  text-align: center !important;
}

.daily-table thead .sticky-col {
  background-color: var(--dash-box-bg);
  z-index: 3;
}

.level-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 100%;
  padding: 16px 8px;
  box-sizing: border-box;
  color: inherit;
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
  background: transparent;
}

.level-label .caret-icon {
  margin-top: 4px;
  color: rgba(255, 255, 255, 0.85);
}

.col-header-date {
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
  color: var(--text-color-primary);
  padding: 14px 0 6px;
}

.col-header-stats {
  font-size: var(--dash-content);
  padding-bottom: 10px;
}

.header-stat-text {
  color: var(--dash-text-label);
  font-weight: 600;
}

.col-header-sub {
  display: flex;
  background-color: var(--dash-tab-bg);
  padding: 10px 12px;
  color: var(--text-color-primary);
  font-weight: 700;
  font-size: var(--dash-content-sm);
  border-top: 1px dashed var(--dash-link);
}

.col-header-sub span:nth-child(1) { width: 110px; text-align: left; }
.col-header-sub span:nth-child(2) { flex: 1; text-align: left; padding-left: 8px; }
.col-header-sub span:nth-child(3) { width: 90px; text-align: left; }

.text-blue { color: var(--dash-link); font-weight: 700; }
.text-red { color: #f56c6c; font-weight: 700; }
.text-muted { color: var(--dash-text-label); font-weight: 600; }

.daily-table thead .font-bold {
  font-weight: 700;
  color: var(--text-color-primary);
}

.stock-name-col {
  width: 110px;
  flex-shrink: 0;
}

.data-cell {
  min-width: 280px;
  background: var(--card-bg-color);
}

/* 板级行之间：明显分割线 */
.daily-table tbody tr + tr td {
  border-top: 3px solid var(--dash-grid-border-accent);
}

.daily-table tbody tr + tr .level-label {
  border-top: 3px solid var(--dash-grid-border-accent);
}

.cell-stats {
  display: flex;
  justify-content: space-between;
  padding: 10px 12px;
  background-color: var(--dash-box-bg);
  border-bottom: 1px dashed var(--dash-link);
  font-size: var(--dash-content);
}

.cell-stat-text {
  color: var(--text-color-primary);
  font-weight: 700;
}

.stock-list {
  padding: 0;
}

.echelon-stock-row {
  display: flex;
  padding: 12px;
  transition: background-color 0.2s;
  background: var(--card-bg-color);
}

.stock-list .echelon-stock-row + .echelon-stock-row {
  border-top: 1px dashed var(--dash-link);
}

.echelon-stock-row:hover {
  background-color: var(--dash-box-hover);
}

.stock-name {
  font-size: calc(var(--dash-content) + 2px);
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
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
}

.stock-amount-col {
  flex: 1;
  padding-left: 8px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  font-size: var(--dash-content);
  line-height: 1.6;
}

.seal-amount {
  font-size: calc(var(--dash-content) + 1px);
  font-weight: 700;
}

.flow-amount {
  font-size: var(--dash-content);
  font-weight: 600;
}

.stock-time {
  font-size: var(--dash-content);
  font-weight: 600;
}

.days-text {
  font-size: calc(var(--dash-content) + 1px);
  font-weight: 700;
  margin-left: 2px;
}

.stock-reason-col {
  width: 90px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  font-size: var(--dash-content);
  line-height: 1.5;
}

.reason-title {
  font-weight: 700;
  color: var(--text-color-primary);
  margin-bottom: 4px;
}

.reason-desc {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.level-name-tag {
  border-radius: 4px;
  padding: 2px 6px;
}

/* ── 各板级颜色：直接涂在 td 上，随整行高度拉伸 ── */
.row-level-1 .sticky-col.level-label { background-color: #f56c6c !important; }
.row-level-2 .sticky-col.level-label { background-color: #8e44ad !important; }
.row-level-3 .sticky-col.level-label { background-color: #e6a23c !important; }
.row-level-4 .sticky-col.level-label { background-color: #3498db !important; }
.row-level-5 .sticky-col.level-label { background-color: #2ecc71 !important; }
.row-level-6 .sticky-col.level-label { background-color: #1abc9c !important; }
.row-level-7 .sticky-col.level-label { background-color: #1e3a5f !important; }
.row-level-8 .sticky-col.level-label { background-color: #e91e63 !important; }
.row-level-9 .sticky-col.level-label,
.row-level-10 .sticky-col.level-label { background-color: #34495e !important; }
.row-level-11 .sticky-col.level-label,
.row-level-12 .sticky-col.level-label,
.row-level-13 .sticky-col.level-label,
.row-level-14 .sticky-col.level-label,
.row-level-15 .sticky-col.level-label { background-color: #e67e22 !important; }

.row-level-1 .level-name-tag { background-color: rgba(245, 108, 108, 0.18); color: #f56c6c; }
.row-level-2 .level-name-tag { background-color: rgba(142, 68, 173, 0.18); color: #8e44ad; }
.row-level-3 .level-name-tag { background-color: rgba(230, 162, 60, 0.2); color: #e6a23c; }
.row-level-4 .level-name-tag { background-color: rgba(52, 152, 219, 0.2); color: #3498db; }
.row-level-5 .level-name-tag { background-color: rgba(46, 204, 113, 0.2); color: #2ecc71; }
.row-level-6 .level-name-tag { background-color: rgba(26, 188, 156, 0.2); color: #1abc9c; }
.row-level-7 .level-name-tag { background-color: rgba(30, 58, 95, 0.35); color: #7eb3e8; }
.row-level-8 .level-name-tag { background-color: rgba(233, 30, 99, 0.2); color: #e91e63; }
.row-level-9 .level-name-tag,
.row-level-10 .level-name-tag { background-color: rgba(52, 73, 94, 0.35); color: #a8b8c8; }
.row-level-11 .level-name-tag,
.row-level-12 .level-name-tag,
.row-level-13 .level-name-tag,
.row-level-14 .level-name-tag,
.row-level-15 .level-name-tag { background-color: rgba(230, 126, 34, 0.2); color: #e67e22; }

.row-level-1 .cell-stats,
.row-level-2 .cell-stats,
.row-level-3 .cell-stats,
.row-level-4 .cell-stats,
.row-level-5 .cell-stats,
.row-level-6 .cell-stats,
.row-level-7 .cell-stats,
.row-level-8 .cell-stats,
.row-level-9 .cell-stats,
.row-level-10 .cell-stats,
.row-level-11 .cell-stats,
.row-level-12 .cell-stats,
.row-level-13 .cell-stats,
.row-level-14 .cell-stats,
.row-level-15 .cell-stats { background-color: var(--dash-box-bg); }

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
  border: 2px solid var(--dash-grid-border);
}

.single-level-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 16px;
}

.single-level-badge {
  font-size: calc(var(--dash-content) + 3px);
  font-weight: 700;
  color: #fff;
  padding: 4px 14px;
  border-radius: 6px;
}

.single-level-info {
  font-size: var(--dash-content);
  color: var(--text-color-primary);
  font-weight: 600;
}

.single-level-info b {
  color: var(--text-color-primary);
  font-weight: 700;
}

/* 给 badge 绑定各板级颜色（与矩阵页 type-N 色严格对齐） */
.row-level-1 .single-level-badge { background-color: #f56c6c; }
.row-level-2 .single-level-badge { background-color: #8e44ad; }
.row-level-3 .single-level-badge { background-color: #e6a23c; }
.row-level-4 .single-level-badge { background-color: #3498db; }
.row-level-5 .single-level-badge { background-color: #2ecc71; }
.row-level-6 .single-level-badge { background-color: #1abc9c; }
.row-level-7 .single-level-badge { background-color: #1e3a5f; }
.row-level-8 .single-level-badge { background-color: #e91e63; }
.row-level-9 .single-level-badge,
.row-level-10 .single-level-badge { background-color: #34495e; }
.row-level-11 .single-level-badge,
.row-level-12 .single-level-badge,
.row-level-13 .single-level-badge,
.row-level-14 .single-level-badge,
.row-level-15 .single-level-badge { background-color: #e67e22; }

.row-level-1 .single-level-bar,
.row-level-2 .single-level-bar,
.row-level-3 .single-level-bar,
.row-level-4 .single-level-bar,
.row-level-5 .single-level-bar,
.row-level-6 .single-level-bar,
.row-level-7 .single-level-bar,
.row-level-8 .single-level-bar,
.row-level-9 .single-level-bar,
.row-level-10 .single-level-bar,
.row-level-11 .single-level-bar,
.row-level-12 .single-level-bar,
.row-level-13 .single-level-bar,
.row-level-14 .single-level-bar,
.row-level-15 .single-level-bar { background-color: var(--dash-box-bg); }

.single-level-section + .single-level-section {
  margin-top: 4px;
  border-top: 3px solid var(--dash-grid-border-accent);
}

.single-stock-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 12px;
  padding: 14px 16px;
  background: var(--card-bg-color);
}

.single-card-top {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.single-flow-text {
  font-weight: 600;
}

.single-stock-card {
  border: 2px solid var(--dash-grid-border);
  border-radius: 6px;
  padding: 12px;
  transition: all 0.2s;
  background: var(--dash-box-bg);
}

.single-stock-card:hover {
  border-color: var(--dash-grid-border-accent);
  box-shadow: 0 2px 10px rgba(59, 113, 255, 0.12);
  transform: translateY(-1px);
}

.single-card-name {
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
  color: var(--text-color-primary);
}

.single-card-code {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
}

.single-card-days {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
  font-size: var(--dash-content);
  font-weight: 600;
}

.days-text-single {
  color: #f56c6c;
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
}

.single-card-time {
  font-size: var(--dash-content);
  font-weight: 600;
}

.single-card-amounts {
  display: flex;
  gap: 16px;
  margin-bottom: 8px;
  font-size: var(--dash-content);
  font-weight: 600;
}

.single-card-reason {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding-top: 8px;
  border-top: 1px dashed var(--dash-link);
}

.single-reason-title {
  font-size: var(--dash-content);
  font-weight: 700;
  color: var(--text-color-primary);
}

.single-reason-desc {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
}

.single-level-empty {
  padding: 20px;
  text-align: center;
  background: var(--card-bg-color);
  color: var(--dash-text-label);
  font-size: var(--dash-content);
  font-weight: 600;
}
</style>
