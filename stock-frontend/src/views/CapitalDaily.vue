<template>
  <div class="custom-container">
    <!-- Top Nav / Action Bar -->
    <div class="top-nav-bar">
      <el-radio-group v-model="activeTab" class="board-tabs">
        <el-radio-button label="limit-up">涨停板块</el-radio-button>
        <el-radio-button label="crack">炸板板块</el-radio-button>
        <el-radio-button label="limit-down">跌停板块</el-radio-button>
      </el-radio-group>
    </div>

    <!-- Middle Section: Sector Stats & Stock Cards -->
    <div class="middle-section">
      <!-- Sector Tags -->
      <div class="sector-panel">
        <div class="panel-header">
          <div class="panel-title">
             <i class="icon-sector"></i> 版块统计
          </div>
        </div>
        <div class="tags-grid">
           <div 
             v-for="tag in sectorTags" 
             :key="tag.id"
             :class="['sector-tag', { active: activeSectorId === tag.id }]"
             @click="handleSectorClick(tag)"
           >
             <span class="tag-name">{{ tag.name }}</span>
             <span class="tag-count">{{ tag.count }}</span>
           </div>
        </div>
      </div>

      <!-- Stock Cards -->
      <div class="stocks-panel">
        <div class="panel-header">
          <div class="panel-title">
             <i class="icon-stocks"></i> 
             {{ activeSectorName }} <span class="stocks-count">({{ stockCards.length }}只)</span>
          </div>
          <div class="panel-extra">成分股预览</div>
        </div>
        <el-row :gutter="16" class="stocks-grid">
          <el-col :span="8" v-for="stock in stockCards" :key="stock.id">
            <div class="stock-card">
              <div class="card-head">
                 <div class="stock-code-sm">{{ stock.code }}</div>
                 <div class="stock-time">涨停时间 {{ stock.time }}</div>
              </div>
              <div class="stock-name-lg">{{ stock.name }}</div>
              <div class="card-info-row">
                 <span class="info-label">最新价:</span>
                 <span class="info-val price-red">¥{{ stock.price }}</span>
              </div>
              <div class="card-info-row">
                 <span class="info-label">流通市值:</span>
                 <span class="info-val value-blue">{{ stock.value }}</span>
              </div>
            </div>
          </el-col>
        </el-row>
      </div>
    </div>

    <!-- Bottom Data Table -->
    <div class="table-panel">
      <div class="panel-header" style="padding-left: 20px; padding-top: 20px;">
          <div class="panel-title">
             <i class="icon-list"></i> 个股表现明细
          </div>
      </div>
      <div class="table-container">
        <el-table :data="tableData" style="width: 100%" v-loading="loading">
          <el-table-column prop="id" label="序号" width="60" />
          <el-table-column label="股票信息" width="200">
            <template #default="scope">
              <div class="stock-info">
                <span class="stock-name">{{ scope.row.stockName }}</span>
                <span class="stock-code">{{ scope.row.stockCode }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="逻辑分析" min-width="500">
            <template #default="scope">
              <div class="logic-analysis">
                <el-tag size="small" class="logic-tag">{{ scope.row.logicTag }}</el-tag>
                <el-tooltip :content="scope.row.logicDesc" placement="bottom" effect="light" :show-after="200">
                  <span class="logic-desc">{{ scope.row.logicDesc }}</span>
                </el-tooltip>
              </div>
            </template>
          </el-table-column>
          <el-table-column label="价格表现" width="120">
            <template #default="scope">
              <div class="price-performance">
                <span class="price" :class="getPriceColorClass(scope.row.changePercent)">{{ scope.row.price }}</span>
                <span class="change" :class="getPriceColorClass(scope.row.changePercent)">{{ scope.row.changePercent }}</span>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="buyAmount" label="封单额" width="90" />
          <el-table-column label="连板" width="80" align="center">
            <template #default="scope">
                <div :class="['board-count', scope.row.continuousBoards !== '1板' ? 'purple-bg' : 'gray-bg']">
                  {{ scope.row.continuousBoards }}
                </div>
            </template>
          </el-table-column>
          <el-table-column label="开板" width="80" align="center">
              <template #default="scope">
                <span class="open-board-count">{{ scope.row.openBoards }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="boardTime" label="封板时间" width="160" />
          <el-table-column prop="turnoverRate" label="换手率" width="100" />
          <el-table-column prop="circulatingValue" label="流通值" width="100" />
        </el-table>
        
        <!-- Pagination -->
        <div class="pagination-wrapper">
          <span class="total-text">共{{ total }}条</span>
          <el-pagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :page-sizes="[10, 20, 50, 100]"
            layout="sizes, prev, pager, next, jumper"
            :total="total"
            @size-change="handleSizeChange"
            @current-change="handleCurrentChange"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { getDailySectorTags, getDailySectorStocks, getDailyTableList } from '@/api/dailyData'

const activeTab = ref('limit-up')
const getToday = () => {
  const date = new Date()
  date.setDate(date.getDate())
  return date.toISOString().split('T')[0]
}

const currentDate = ref(getToday())

// Middle section data
const sectorTags = ref([])
const activeSectorId = ref('')
const stockCards = ref([])

const activeSectorName = computed(() => {
  const t = sectorTags.value.find(x => x.id === activeSectorId.value)
  return t ? t.name : '--'
})

// Bottom table data
const loading = ref(false)
const tableData = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(10)

const fetchSectors = async () => {
  try {
    const res = await getDailySectorTags(currentDate.value, activeTab.value)
    if (res.code === 200) {
      sectorTags.value = res.data
      if (res.data.length > 0) {
        handleSectorClick(res.data[0]) // Select first by default
      } else {
        stockCards.value = []
        activeSectorId.value = ''
      }
    } else {
      ElMessage.error(res.message || '获取版块统计失败')
    }
  } catch (e) {
    console.error(e)
    sectorTags.value = []
    stockCards.value = []
    activeSectorId.value = ''
    ElMessage.error(e.response?.data?.detail || e.message || '获取版块统计失败')
  }
}

const handleSectorClick = async (tag) => {
  if (!tag) return
  activeSectorId.value = tag.id
  try {
    const res = await getDailySectorStocks(tag.id, currentDate.value)
    if (res.code === 200) {
      stockCards.value = res.data
    } else {
      ElMessage.error(res.message || '获取成分股失败')
    }
  } catch (e) {
    console.error(e)
    stockCards.value = []
    ElMessage.error(e.response?.data?.detail || e.message || '获取成分股失败')
  }
}

const fetchTableData = async () => {
    loading.value = true
    try {
        const res = await getDailyTableList({
            // date: currentDate.value,
            type: activeTab.value,
            page: currentPage.value,
            pageSize: pageSize.value
        })
        if (res.code === 200) {
            tableData.value = res.data.items
            total.value = res.data.total
        } else {
            tableData.value = []
            total.value = 0
            ElMessage.error(res.message || '获取个股明细失败')
        }
    } catch(e) {
        console.error(e)
        tableData.value = []
        total.value = 0
        ElMessage.error(e.response?.data?.detail || e.message || '获取个股明细失败')
    } finally {
        loading.value = false
    }
}

// 监听 Tab 或者 日期 切换，自动重新获取数据
watch([activeTab, currentDate], () => {
  currentPage.value = 1
  fetchSectors()
  fetchTableData()
})

const handleSizeChange = (val) => {
  pageSize.value = val
  fetchTableData()
}

const handleCurrentChange = (val) => {
  currentPage.value = val
  fetchTableData()
}

const getPriceColorClass = (change) => {
  if (!change) return ''
  return change.startsWith('-') ? 'text-green' : 'text-red'
}

onMounted(() => {
  fetchSectors()
  fetchTableData()
})
</script>

<style scoped>
.custom-container {
  padding: 20px;
  background-color: var(--page-bg-color);
  min-height: calc(100vh - 60px);
  display: flex;
  flex-direction: column;
  gap: 20px;
}

/* Icons via CSS drawn shapes or unicode for demo since we don't have SVGs */
.icon-sector::before { content: '⊞'; margin-right: 6px; color: #409EFF; font-weight: bold; }
.icon-stocks::before { content: '≡'; margin-right: 6px; color: #409EFF; font-weight: bold; }
.icon-list::before { content: '☰'; margin-right: 6px; color: #409EFF; font-weight: bold; }

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}
.panel-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
}
.stocks-count {
  font-weight: normal;
  color: var(--text-color-secondary);
  margin-left: 4px;
}
.panel-extra {
  font-size: 14px;
  color: var(--text-color-secondary);
}

/* Top Nav */
.top-nav-bar {
  background: transparent;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.right-actions {
  display: flex;
  align-items: center;
  gap: 12px;
}
.date-label {
  font-size: 15px;
  color: var(--text-color-regular);
}
.date-picker-daily {
  width: 140px;
}
:deep(.el-radio-button__inner) {
  border: none !important;
  border-radius: 4px !important;
  background-color: var(--dash-tab-bg);
  color: var(--text-color-regular);
  margin-right: 12px;
  box-shadow: 0 2px 4px rgba(0,0,0,0.02) !important;
}
:deep(.el-radio-button.is-active .el-radio-button__inner) {
  background-color: #409EFF;
  color: white;
  box-shadow: 0 2px 4px rgba(64,158,255,0.3) !important;
}

/* Middle Section */
.middle-section {
  display: flex;
  gap: 20px;
  align-items: stretch;
}
.sector-panel {
  width: 320px;
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 2px 12px 0 rgba(0,0,0,0.05);
  flex-shrink: 0;
}
.stocks-panel {
  flex: 1;
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 2px 12px 0 rgba(0,0,0,0.05);
}

/* Sector tags grid */
.tags-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
  max-height: 300px;
  overflow-y: auto;
  padding-right: 8px;
}
/* Custom scrollbar for tags grid */
.tags-grid::-webkit-scrollbar {
  width: 6px;
}
.tags-grid::-webkit-scrollbar-thumb {
  background-color: var(--border-color-lighter);
  border-radius: 4px;
}
.sector-tag {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: var(--dash-box-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  padding: 8px 12px;
  cursor: pointer;
  transition: all 0.2s;
  color: var(--text-color-regular);
}
.sector-tag:hover {
  border-color: #f56c6c;
  color: #f56c6c;
}
.sector-tag:hover .tag-count {
  background: #f56c6c;
  color: #fff;
}
.sector-tag.active {
  border-color: #f56c6c;
  color: #f56c6c;
  background-color: var(--news-negative-bg);
}
.sector-tag.active .tag-count {
  background: #f56c6c;
  color: #fff;
}
.tag-name {
  font-size: 15px;
  font-weight: 500;
}
.tag-count {
  background: var(--dash-box-hover);
  color: var(--text-color-secondary);
  font-size: 14px;
  border-radius: 10px;
  padding: 1px 8px;
  transition: all 0.2s;
}

/* Stock Cards Grid */
.stocks-grid {
  row-gap: 16px;
  max-height: 300px;
  overflow-y: auto;
  overflow-x: hidden;
  padding-right: 8px;
  align-content: start;
}
/* Custom scrollbar for stocks grid */
.stocks-grid::-webkit-scrollbar {
  width: 6px;
}
.stocks-grid::-webkit-scrollbar-thumb {
  background-color: var(--border-color-lighter);
  border-radius: 4px;
}
.stock-card {
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  padding: 16px;
  transition: all 0.3s;
  background: var(--dash-box-bg);
  cursor: pointer;
}
.stock-card:hover {
  border-color: #f56c6c;
  background-color: var(--news-negative-hover);
  box-shadow: 0 4px 12px rgba(245, 108, 108, 0.15);
}
.stock-card:hover .stock-name-lg,
.stock-card:hover .stock-code-sm {
  color: #c93b3b;
}
.stock-card:hover .stock-time {
  background-color: #c93b3b;
  color: #ffffff;
}
.card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
}
.stock-code-sm {
  color: var(--text-color-secondary);
  font-size: 14px;
  transition: color 0.3s;
}
.stock-time {
  color: var(--text-color-secondary);
  font-size: 14px;
  padding: 2px 8px;
  border-radius: 4px;
  transition: all 0.3s;
}
.stock-name-lg {
  font-size: 20px;
  font-weight: bold;
  color: var(--text-color-primary);
  margin-bottom: 12px;
  transition: color 0.3s;
}
.card-info-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 4px;
}
.card-info-row:last-child {
  margin-bottom: 0;
}
.info-label {
  color: var(--text-color-regular);
  font-size: 14px;
}
.info-val {
  font-size: 16px;
  font-weight: 500;
}
.price-red { color: #f56c6c; }
.value-blue { color: #409EFF; }


/* Bottom Table Panel */
.table-panel {
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0,0,0,0.05);
}
.table-container {
  padding: 0 20px 20px 20px;
}

/* Copied Table Styles from DragonTigerList */
.stock-info {
  display: flex;
  align-items: center;
  gap: 8px;
}
.stock-name {
  color: #409EFF;
  font-weight: 500;
}
.stock-code {
  color: var(--text-color-secondary);
  font-size: 14px;
}

.logic-analysis {
  display: flex;
  align-items: center;
  gap: 12px;
}
.logic-tag {
  background: transparent;
  color: #409EFF;
  border-color: #409EFF;
  border-radius: 12px;
  padding: 0 10px;
  flex-shrink: 0;
}
.logic-desc {
  color: var(--text-color-regular);
  font-size: 15px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.price-performance {
  display: flex;
  gap: 12px;
  align-items: center;
}
.text-red {
  color: #f56c6c;
}
.text-green {
  color: #67c23a;
}

.board-count {
    padding: 2px 8px;
    border-radius: 4px;
    font-size: 14px;
    font-weight: bold;
    display: inline-block;
}
.purple-bg {
    background-color: #9c27b0;
    color: white;
}
.gray-bg {
    background-color: var(--dash-box-bg);
    color: var(--text-color-secondary);
}
.open-board-count {
    color: #f56c6c;
    font-weight: bold;
}

/* Pagination */
.pagination-wrapper {
    display: flex;
    justify-content: flex-end;
    align-items: center;
    margin-top: 20px;
}
.total-text {
    color: var(--text-color-regular);
    font-size: 15px;
    margin-right: 16px;
}

:deep(.el-table th.el-table__cell) {
    background-color: var(--dash-box-bg);
    color: var(--text-color-regular);
    font-weight: 500;
}
:deep(.el-table--enable-row-hover .el-table__body tr:hover > td.el-table__cell) {
    background-color: var(--dash-box-hover);
}
</style>
