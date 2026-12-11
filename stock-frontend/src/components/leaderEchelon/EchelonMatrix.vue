<template>
  <div class="echelon-matrix-container">
    <!-- 标题区 -->
    <div class="matrix-title-row">
      <h2 class="matrix-title">涨停梯队分布矩阵</h2>
      <span class="matrix-subtitle">固定显示1-15板，颜色区分1-10板（11板及以上沿用10板色），点击单元格查看个股详情</span>
    </div>

    <div class="matrix-header">
      <div class="filter-group">
        <span class="filter-label"><el-icon><Filter /></el-icon> 选择日期</span>
        <el-date-picker
          v-model="queryParams.date"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          class="date-picker"
          :clearable="false"
        />
        <span class="filter-label ml-4">查询天数</span>
        <el-radio-group v-model="queryParams.days" class="days-group">
          <el-radio-button label="15">15天</el-radio-button>
          <el-radio-button label="30">30天</el-radio-button>
          <el-radio-button label="90">90日</el-radio-button>
          <el-radio-button label="120">120日</el-radio-button>
        </el-radio-group>
        <el-button type="primary" @click="fetchData" class="ml-4">查询</el-button>
        <span class="header-tip ml-4">表格显示以 {{ queryParams.date || '当前选择' }} 为结束日期的前{{ queryParams.days }}天的涨停梯队分布</span>
      </div>
    </div>

    <div class="legend-bar">
      <div class="legends">
        <div 
          v-for="i in 10" :key="i"
          class="legend-item"
          :class="{ 'is-disabled': !activeTypes.includes(i) }"
          @click="toggleType(i)"
        >
          <div class="color-box" :class="'type-' + i"></div>
          <span>{{ i }}板</span>
        </div>
      </div>
      <div class="legend-action">点击查看股票详情</div>
    </div>

    <div class="matrix-body" v-loading="loading">
      <div class="matrix-table-wrapper">
        <table class="matrix-table">
          <thead>
            <tr>
              <th class="sticky-col">日期</th>
              <template v-for="(row, rIndex) in matrixData.rows" :key="rIndex">
                <th v-if="isTypeActive(rIndex + 1)">{{ row.level }}</th>
                <th v-else class="collapsed-col">{{ row.level }} 已折叠</th>
              </template>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(date, dIndex) in matrixData.dates" :key="date">
              <td class="sticky-col font-bold">{{ date }}</td>
              <template v-for="(row, rIndex) in matrixData.rows" :key="rIndex">
                <td v-if="!isTypeActive(rIndex + 1)" class="collapsed-row-cell">
                  <div class="cell-dashed">—</div>
                </td>
                <td v-else>
                  <div 
                    v-if="row.cells[dIndex]" 
                    class="cell-box" 
                    :class="getCellClass(row.cells[dIndex], rIndex + 1)" 
                    :title="row.cells[dIndex].text"
                    @click="showStocksDialog(row.cells[dIndex].stocks, date, row.level)"
                  >
                    {{ row.cells[dIndex].text }}
                  </div>
                  <div v-else class="cell-empty"></div>
                </td>
              </template>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 股票详情弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="dialogTitle"
      width="850px"
      class="echelon-dialog"
      destroy-on-close
    >
      <div class="dialog-body-container" :style="{ '--theme-color': dialogThemeColor, '--theme-shadow': dialogThemeShadow }">
        <div class="dialog-total" :style="{ color: dialogThemeColor }">共 {{ dialogTotalStocks }} 只股票</div>
        <div class="dialog-content">
          <div v-for="(group, key) in dialogGroupedStocks" :key="key" class="stock-group">
            <div class="group-title">{{ key }} ({{ group.length }}只)</div>
            <div class="stock-cards">
              <a 
                v-for="stock in group" 
                :key="stock.code" 
                class="stock-card stock-link"
                href="javascript:void(0)"
                @click.prevent.stop="openStockDiagnosis?.(stock.code, stock.name)"
                style="text-decoration: none; color: inherit; display: block; cursor: pointer;"
              >
                <div class="card-header">
                  <span class="stock-info">{{ stock.code }} {{ stock.name }} ({{ stock.primaryConcept }})</span>
                  <div class="card-reason">
                    <span class="reason-text">{{ stock.reason }}</span>
                    <span class="zt-stat">[{{ stock.ztStat }}]</span>
                  </div>
                </div>
                <div class="card-footer">
                  <span class="time">{{ stock.firstSealTime }}</span>
                  <span class="price">¥{{ stock.latestPrice.toFixed(2) }}</span>
                  <span class="value">{{ (stock.circulatingValue / 100000000).toFixed(1) }}亿</span>
                </div>
              </a>
            </div>
          </div>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, inject } from 'vue'
import { Filter } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { getLatestDate, DEFAULT_QUERY_DAYS } from '@/utils/dateDefaults'
import { getEchelonMatrix } from '@/api/leaderEchelon'
const openStockDiagnosis = inject('openStockDiagnosis', null)

const queryParams = reactive({
  date: getLatestDate(),
  days: String(DEFAULT_QUERY_DAYS)
})

const loading = ref(false)
const matrixData = ref({ dates: [], rows: [] })
const activeTypes = ref([1, 2, 3, 4, 5, 6, 7, 8, 9, 10])

const dialogVisible = ref(false)
const dialogTitle = ref('')
const dialogGroupedStocks = ref({})
const dialogTotalStocks = ref(0)
const dialogThemeColor = ref('#f56c6c')
const dialogThemeShadow = ref('rgba(245,108,108,0.2)')

const themeColors = ['#f56c6c', '#8e44ad', '#e6a23c', '#3498db', '#2ecc71', '#1abc9c', '#1e3a5f', '#e91e63', '#34495e', '#e67e22']
const themeShadows = [
  'rgba(245,108,108,0.2)', 'rgba(142,68,173,0.2)', 'rgba(230,162,60,0.2)', 
  'rgba(52,152,219,0.2)', 'rgba(46,204,113,0.2)', 'rgba(26,188,156,0.2)', 
  'rgba(30,58,95,0.2)', 'rgba(233,30,99,0.2)', 'rgba(52,73,94,0.2)', 'rgba(230,126,34,0.2)'
]

const showStocksDialog = (stocks, date, level) => {
  if (!stocks || stocks.length === 0) return
  dialogTitle.value = `${date} ${level} 股票详情`
  dialogTotalStocks.value = stocks.length
  
  const levelNum = Math.min(parseInt(level) || 1, 10)
  dialogThemeColor.value = themeColors[levelNum - 1] || themeColors[0]
  dialogThemeShadow.value = themeShadows[levelNum - 1] || themeShadows[0]
  
  // Group by primaryConcept
  const groups = {}
  stocks.forEach(stock => {
    const concept = stock.primaryConcept || '未分类'
    if (!groups[concept]) groups[concept] = []
    groups[concept].push(stock)
  })
  dialogGroupedStocks.value = groups
  dialogVisible.value = true
}

const jumpToEastMoney = (code, name = '') => {
  if (!code) return
  openStockDiagnosis?.(code, name)
}

const toggleType = (type) => {
  const index = activeTypes.value.indexOf(type)
  if (index > -1) {
    activeTypes.value.splice(index, 1)
  } else {
    activeTypes.value.push(type)
  }
}

const getCellClass = (cell, boardLevel) => {
  // 1~10板各自对应独立颜色，11板及以上沿用10板颜色
  const type = Math.min(boardLevel, 10)
  return `type-${type}-bg`
}

const isTypeActive = (boardLevel) => {
  const type = Math.min(boardLevel, 10)
  return activeTypes.value.includes(type)
}

const fetchData = async (silent = false) => {
  if (!queryParams.date) {
    if (!silent) ElMessage.warning('请选择日期')
    return
  }
  if (!silent) loading.value = true
  try {
    const res = await getEchelonMatrix(queryParams)
    if (res.success) {
      matrixData.value = res.data
    }
  } catch (error) {
    console.error('获取矩阵数据失败', error)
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
.echelon-matrix-container {
  flex-shrink: 0;
  background: var(--card-bg-color);
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  padding: 0;
  margin-bottom: 0;
  overflow: hidden;
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

.matrix-title-row {
  display: flex;
  align-items: baseline;
  gap: 16px;
  flex-wrap: wrap;
  margin-bottom: 0;
  padding: 16px 22px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.matrix-title {
  font-size: var(--dash-card-title);
  font-weight: 700;
  color: var(--text-color-primary);
  margin: 0;
}

.matrix-subtitle {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
}

.matrix-header {
  margin-bottom: 0;
  padding: 16px 22px;
  border-bottom: 1px dashed var(--dash-link);
}

.filter-group {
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
.date-picker { width: 150px; }
.days-group { margin-left: 8px; }

.days-group :deep(.el-radio-button__inner) {
  font-size: var(--dash-content-sm);
  font-weight: 700;
  color: var(--text-color-primary) !important;
  border-color: var(--dash-grid-border);
  background: var(--dash-box-bg);
}

.days-group :deep(.el-radio-button__original-radio:checked + .el-radio-button__inner) {
  background-color: var(--dash-link) !important;
  border-color: var(--dash-link) !important;
  color: #fff !important;
}

.header-tip {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
}

.legend-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  padding: 14px 22px;
  border-top: 1px dashed var(--dash-link);
  border-bottom: 1px dashed var(--dash-link);
  margin-bottom: 0;
}

.legends {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: var(--dash-content-sm);
  font-weight: 700;
  cursor: pointer;
  user-select: none;
  color: var(--text-color-primary);
}

.color-box {
  width: 18px;
  height: 18px;
  border-radius: 3px;
}

.legend-action {
  font-size: var(--dash-content-sm);
  color: var(--dash-link);
  font-weight: 700;
}

/* Color definitions */
.type-1, .type-1-bg { background-color: #f56c6c; color: #fff; }
.type-2, .type-2-bg { background-color: #8e44ad; color: #fff; }
.type-3, .type-3-bg { background-color: #e6a23c; color: #fff; }
.type-4, .type-4-bg { background-color: #3498db; color: #fff; }
.type-5, .type-5-bg { background-color: #2ecc71; color: #fff; }
.type-6, .type-6-bg { background-color: #1abc9c; color: #fff; }
.type-7, .type-7-bg { background-color: #1e3a5f; color: #fff; }
.type-8, .type-8-bg { background-color: #e91e63; color: #fff; }
.type-9, .type-9-bg { background-color: #34495e; color: #fff; }
.type-10, .type-10-bg { background-color: #e67e22; color: #fff; }

.legend-item.is-disabled .color-box {
  background-color: var(--dash-tab-bg) !important;
  border: 1px solid var(--border-color-lighter);
}

.matrix-body {
  padding: 16px 22px 22px;
}

.matrix-table-wrapper {
  width: 100%;
  overflow-x: auto;
}

.matrix-table {
  width: 100%;
  border-collapse: collapse;
  text-align: center;
  font-size: var(--dash-content-sm);
  font-weight: 600;
  white-space: nowrap;
}

.matrix-table th {
  padding: 14px 10px;
  color: var(--text-color-primary);
  font-weight: 700;
  font-size: var(--dash-content);
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
  background-color: var(--dash-box-bg);
}

.matrix-table td {
  padding: 10px;
  border-bottom: 1px dashed var(--dash-link);
  min-width: 80px;
  vertical-align: middle;
  background-color: var(--card-bg-color);
  color: var(--text-color-primary);
}

.matrix-table tbody tr:last-child td {
  border-bottom: none;
}

.sticky-col {
  position: sticky;
  left: 0;
  background-color: var(--dash-box-bg);
  z-index: 1;
  text-align: left;
  padding-left: 16px !important;
  width: 70px;
  color: var(--text-color-primary);
  font-size: var(--dash-content);
  font-weight: 700;
}

.font-bold {
  font-weight: 700;
}

.cell-box {
  padding: 6px 4px;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.2s;
  font-weight: 700;
  font-size: var(--dash-content-sm);
  word-wrap: break-word;
  white-space: normal;
  max-width: 100px;
  margin: 0 auto;
  line-height: 1.3;
}

.cell-box:hover {
  opacity: 0.85;
  transform: scale(1.02);
}

.collapsed-row td {
  padding: 6px 8px !important;
  border-bottom: 2px dashed var(--dash-link);
}

.collapsed-row .sticky-col {
  background-color: var(--dash-box-bg);
}

.collapsed-label {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
  font-style: italic;
}

.cell-dashed {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  text-align: center;
}

.cell-empty {
  min-height: 36px;
}

/* Dialog Styles */
.collapsed-col {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-style: italic;
  font-weight: 600;
  width: 60px;
}

.collapsed-row-cell {
  background-color: var(--card-bg-color);
}

.echelon-dialog :deep(.el-dialog__body) {
  padding: 10px 20px 20px;
}
.dialog-total {
  font-size: 18px;
  font-weight: bold;
  margin-bottom: 16px;
  color: var(--text-color-primary);
}
.dialog-content {
  max-height: 60vh;
  overflow-y: auto;
  padding-right: 8px;
}
/* 自定义滚动条 */
.dialog-content::-webkit-scrollbar {
  width: 6px;
}
.dialog-content::-webkit-scrollbar-thumb {
  background: var(--dash-grid-border);
  border-radius: 4px;
}
.dialog-content::-webkit-scrollbar-track {
  background: transparent;
}

.stock-group {
  margin-bottom: 20px;
}
.group-title {
  background-color: var(--theme-color, #f56c6c);
  color: white;
  display: inline-block;
  padding: 6px 12px;
  border-radius: 6px;
  font-size: 16px;
  font-weight: bold;
  margin-bottom: 12px;
}
.stock-cards {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.stock-card {
  border: 1px solid var(--theme-color, #f56c6c);
  border-radius: 6px;
  padding: 12px 16px;
  cursor: pointer;
  transition: all 0.2s;
  background-color: var(--card-bg-color);
}
.stock-card:hover {
  background-color: var(--dash-tab-bg);
  box-shadow: 0 2px 8px var(--theme-shadow, rgba(245, 108, 108, 0.2));
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
}
.card-header .stock-info {
  font-size: 18px;
  font-weight: bold;
  color: var(--theme-color, #f56c6c);
  flex: 1;
}
.card-reason {
  margin: 0;
  font-size: 16px;
  line-height: 1.4;
  text-align: right;
  flex-shrink: 0;
}
.reason-text {
  color: var(--dash-link);
}
.zt-stat {
  color: var(--theme-color, #f56c6c);
  font-weight: bold;
  margin-left: 4px;
}
.card-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 15px;
  color: var(--dash-text-label);
  margin-top: 14px;
}
.card-footer .time { color: var(--text-color-primary); }
.card-footer .price { font-weight: bold; color: var(--text-color-primary); }
.card-footer .value { color: var(--text-color-primary); }
</style>
