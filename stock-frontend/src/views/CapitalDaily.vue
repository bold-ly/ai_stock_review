<template>
  <div class="capital-daily-page">
    <header class="page-header">
      <div class="page-header-inner">
        <div class="header-left">
          <h1 class="page-title">涨跌停资金</h1>
          <span class="page-subtitle">涨停 · 炸板 · 跌停板块追踪</span>
        </div>
        <div class="header-right">
          <el-radio-group v-model="activeTab" class="board-tabs">
            <el-radio-button label="limit-up">涨停板块</el-radio-button>
            <el-radio-button label="crack">炸板板块</el-radio-button>
            <el-radio-button label="limit-down">跌停板块</el-radio-button>
          </el-radio-group>
        </div>
      </div>
    </header>

    <!-- 非交易时段 / 错误 空状态 -->
    <EmptyState
      v-if="pageStatus === 'non-trading'"
      type="non-trading"
      :sub-message="pageStatusMsg"
    />
    <EmptyState
      v-else-if="pageStatus === 'error'"
      type="error"
      :message="pageStatusMsg"
      :show-refresh="true"
      @refresh="() => { fetchSectors(); fetchTableData(); }"
    />

    <template v-else>
    <section class="main-panel">
      <div class="main-grid">
        <div class="grid-col sector-col">
          <div class="panel-header">
            <span class="panel-title">板块统计</span>
          </div>
          <div class="col-body">
            <div v-if="sectorTags.length" class="tags-grid">
              <button
                v-for="tag in sectorTags"
                :key="tag.id"
                type="button"
                :class="['sector-tag', { active: activeSectorId === tag.id }]"
                @click="handleSectorClick(tag)"
              >
                <span class="tag-name">{{ tag.name }}</span>
                <span class="tag-count">{{ tag.count }}</span>
              </button>
            </div>
            <div v-else class="empty-band">暂无版块数据</div>
          </div>
        </div>

        <div class="grid-col stocks-col">
          <div class="panel-header">
            <div class="panel-heading">
              <span class="panel-title">
                {{ activeSectorName }}
                <span class="stocks-count">({{ stockCards.length }}只)</span>
              </span>
              <span class="panel-hint">成分股预览</span>
            </div>
          </div>
          <div class="col-body">
            <div v-if="stockCards.length" class="stocks-grid">
              <a href="javascript:void(0)" @click.prevent.stop="openStockDiagnosis?.(stock.code, stock.name)" v-for="stock in stockCards" :key="stock.id" class="stock-card stock-link" style="text-decoration: none; color: inherit; display: block; cursor: pointer;">
                <div class="card-head">
                  <div class="stock-code-sm">{{ stock.code }}</div>
                  <div class="stock-time">涨停时间 {{ stock.time }}</div>
                </div>
                <div class="stock-name-lg">{{ stock.name }}</div>
                <div class="card-info-row">
                  <span class="info-label">最新价</span>
                  <span class="info-val price-red">¥{{ stock.price }}</span>
                </div>
                <div class="card-info-row">
                  <span class="info-label">流通市值</span>
                  <span class="info-val value-blue">{{ stock.value }}</span>
                </div>
              </a>
            </div>
            <div v-else class="empty-band">请选择左侧版块查看成分股</div>
          </div>
        </div>
      </div>
    </section>

    <section class="content-panel table-panel">
      <div class="panel-header">
        <span class="panel-title">个股表现明细</span>
      </div>
      <div class="table-container">
        <el-table :data="tableData" style="width: 100%" v-loading="loading">
          <el-table-column prop="id" label="序号" width="60" />
          <el-table-column label="股票信息" width="200">
            <template #default="scope">
              <a href="javascript:void(0)" class="stock-info stock-link" @click.prevent.stop="openStockDiagnosis?.(scope.row.stockCode, scope.row.stockName)" style="text-decoration: none; cursor: pointer;">
                <span class="stock-name">{{ scope.row.stockName }}</span>
                <span class="stock-code">{{ scope.row.stockCode }}</span>
              </a>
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
    </section>
    </template>
  </div>
</template>

<script setup>
import { ref, onMounted, computed, watch, inject } from 'vue'
import { ElMessage } from 'element-plus'
import { getDailySectorTags, getDailySectorStocks, getDailyTableList } from '@/api/dailyData'
import EmptyState from '@/components/EmptyState.vue'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const activeTab = ref('limit-up')
import { getLatestDate } from '@/utils/dateDefaults'

const currentDate = ref(getLatestDate())

// Page status tracking
const pageStatus = ref('normal')  // 'normal' | 'non-trading' | 'error'
const pageStatusMsg = ref('')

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
      pageStatus.value = 'normal'
      if (res.data.length > 0) {
        handleSectorClick(res.data[0])
      } else {
        stockCards.value = []
        activeSectorId.value = ''
        // 非交易时段后端返回空数据 + errorCode
        if (res.errorCode === 'NON_TRADING_TIME') {
          pageStatus.value = 'non-trading'
          pageStatusMsg.value = res.message || ''
        }
      }
    } else {
      sectorTags.value = []
      stockCards.value = []
      activeSectorId.value = ''
      pageStatus.value = 'error'
      pageStatusMsg.value = res.message || ''
    }
  } catch (e) {
    console.error(e)
    sectorTags.value = []
    stockCards.value = []
    activeSectorId.value = ''
    pageStatus.value = 'error'
    pageStatusMsg.value = '数据加载失败，请稍后重试'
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
      stockCards.value = []
    }
  } catch (e) {
    console.error(e)
    stockCards.value = []
  }
}

const fetchTableData = async () => {
    loading.value = true
    try {
        const res = await getDailyTableList({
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
        }
    } catch(e) {
        console.error(e)
        tableData.value = []
        total.value = 0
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

let lastPageSize = pageSize.value
const handleSizeChange = (val) => {
  if (val === lastPageSize) return
  lastPageSize = val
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

<style scoped lang="scss">
.capital-daily-page {
  --daily-header-min-height: 84px;
  --daily-panel-min-height: 620px;
  --daily-scroll-height: 520px;

  flex-shrink: 0;
  width: 100%;
  min-height: auto;
  padding: 24px;
  padding-bottom: 32px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  display: flex;
  flex-direction: column;
  gap: 20px;
  box-sizing: border-box;
}

/* ====== 页面头部 ====== */
.page-header,
.main-panel,
.content-panel {
  flex-shrink: 0;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

.page-header {
  flex-shrink: 0;
  min-height: var(--daily-header-min-height);
}

.page-header-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: var(--daily-header-min-height);
  padding: 22px 24px;
  flex-wrap: wrap;
  gap: 12px;
  box-sizing: border-box;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.page-title {
  margin: 0;
  font-size: var(--dash-card-title);
  font-weight: 700;
  color: var(--text-color-primary);
  letter-spacing: 0.5px;
}

.page-subtitle {
  font-size: var(--dash-content);
  color: var(--dash-text-sub);
  padding-left: 12px;
  border-left: 2px solid var(--dash-grid-divider);
}

.header-right {
  display: flex;
  align-items: center;
  margin-left: auto;
}

.board-tabs {
  :deep(.el-radio-button__inner) {
    border-radius: 16px !important;
    border: 1px solid var(--dash-grid-border) !important;
    background: var(--dash-box-bg) !important;
    color: var(--dash-text-label) !important;
    margin-left: 8px;
    padding: 6px 16px;
    font-size: var(--dash-content-sm);
    box-shadow: none !important;
  }

  :deep(.el-radio-button:first-child .el-radio-button__inner) {
    margin-left: 0;
  }

  :deep(.el-radio-button__original-radio:checked + .el-radio-button__inner) {
    background-color: var(--dash-link) !important;
    border-color: var(--dash-link) !important;
    color: #fff !important;
  }
}

/* ====== 中部主面板 ====== */
.main-panel {
  overflow: hidden;
  flex-shrink: 0;
  min-height: var(--daily-panel-min-height);
}

.main-grid {
  display: grid;
  grid-template-columns: 300px 1fr;
  gap: 0;
  min-height: var(--daily-panel-min-height);
  align-items: stretch;
}

.grid-col {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: var(--daily-panel-min-height);
  padding: 0;
}

.sector-col {
  position: relative;
}

.stocks-col {
  min-width: 0;
}

.sector-col::after {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
  z-index: 2;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-shrink: 0;
  min-height: 60px;
  padding: 16px 20px 14px;
  margin-bottom: 0;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.col-body {
  flex: 1;
  min-height: 0;
  padding: 16px 16px 20px 20px;
}

.stocks-col .col-body {
  padding: 16px 20px 20px 16px;
}

.panel-heading {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  min-width: 0;
}

.panel-title {
  font-size: var(--dash-card-title);
  font-weight: 600;
  color: var(--text-color-primary);
}

.stocks-count {
  font-weight: 600;
  color: var(--dash-text-sub);
  margin-left: 4px;
  font-size: var(--dash-content);
}

.panel-hint {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-sub);
  padding-left: 10px;
  border-left: 2px solid var(--dash-grid-border);
}

.empty-band {
  display: flex;
  align-items: center;
  justify-content: center;
  height: var(--daily-scroll-height);
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
}

/* 版块标签 */
.tags-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 10px;
  height: var(--daily-scroll-height);
  overflow-x: hidden;
  overflow-y: auto;
  padding-right: 4px;
  align-content: start;
}

.sector-tag {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  border-radius: 8px;
  padding: 10px 12px;
  min-height: 42px;
  cursor: pointer;
  transition: all 0.2s;
  color: var(--dash-text-label);
  font: inherit;
  text-align: left;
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
  font-size: var(--dash-content-sm);
  font-weight: 600;
  word-break: keep-all;
  overflow-wrap: anywhere;
}

.tag-count {
  flex-shrink: 0;
  background: var(--dash-box-hover);
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
  border-radius: 10px;
  padding: 1px 8px;
  font-weight: 700;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

/* 成分股卡片 */
.stocks-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
  height: var(--daily-scroll-height);
  overflow-x: hidden;
  overflow-y: auto;
  padding: 2px 4px 2px 2px;
  align-content: start;
}

.stock-card {
  border: 2px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  padding: 0;
  min-height: 128px;
  transition: all 0.2s;
  background: var(--dash-box-bg);
  cursor: pointer;
  min-width: 0;
  overflow: hidden;
  box-shadow: inset 0 0 0 1px var(--dash-grid-border);
}

.stock-card:hover {
  border-color: #f56c6c;
  background-color: var(--news-negative-hover);
  box-shadow: 0 4px 12px rgba(245, 108, 108, 0.12);
}

.card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  min-width: 0;
  padding: 10px 12px 8px;
  border-bottom: 1px solid var(--dash-grid-border);
  background: var(--card-bg-color);
}

.stock-code-sm {
  color: var(--dash-text-code);
  font-size: var(--dash-content-sm);
  font-weight: 600;
  flex-shrink: 0;
}

.stock-time {
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
  padding: 2px 8px;
  border-radius: 4px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  white-space: nowrap;
  flex-shrink: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
}

.stock-name-lg {
  font-size: var(--dash-content);
  font-weight: 700;
  color: var(--dash-text-label);
  padding: 10px 12px 8px;
  border-bottom: 1px solid var(--dash-grid-border);
  word-break: break-all;
  line-height: 1.35;
}

.card-info-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  border-bottom: 1px solid var(--dash-grid-border);
}

.card-info-row:last-child {
  border-bottom: none;
  padding-bottom: 10px;
}

.info-label {
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
  flex-shrink: 0;
}

.info-val {
  font-size: var(--dash-content);
  font-weight: 700;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  text-align: right;
  min-width: 0;
}

.price-red { color: #f56c6c; }
.value-blue { color: var(--dash-link); }

/* ====== 底部表格 ====== */
.table-panel .panel-header {
  padding: 14px 20px 0;
  margin-bottom: 0;
}

.table-container {
  padding: 12px 20px 20px;
}

.stock-info {
  display: flex;
  align-items: center;
  gap: 8px;
}

.stock-name {
  color: var(--dash-link);
  font-weight: 600;
  font-size: var(--dash-content-sm);
}

.stock-code {
  color: var(--dash-text-code);
  font-size: var(--dash-content-sm);
}

.logic-analysis {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
}

.logic-tag {
  background: transparent;
  color: var(--dash-link);
  border-color: var(--dash-link);
  border-radius: 12px;
  flex-shrink: 0;
  font-size: var(--dash-content-sm);
}

.logic-desc {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.price-performance {
  display: flex;
  gap: 10px;
  align-items: center;
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

.text-red { color: #f56c6c; }
.text-green { color: #67c23a; }

.board-count {
  padding: 2px 8px;
  border-radius: 4px;
  font-size: var(--dash-content-sm);
  font-weight: 700;
  display: inline-block;
}

.purple-bg {
  background-color: #9c27b0;
  color: #fff;
}

.gray-bg {
  background-color: var(--dash-box-bg);
  color: var(--dash-text-sub);
  border: 1px solid var(--dash-grid-border);
}

.open-board-count {
  color: #f56c6c;
  font-weight: 700;
  font-size: var(--dash-content-sm);
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  margin-top: 16px;
}

.total-text {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  margin-right: 14px;
}

:deep(.el-table th.el-table__cell) {
  background-color: var(--dash-box-bg);
  color: var(--dash-text-label);
  font-weight: 700;
  font-size: var(--dash-content-sm);
}

:deep(.el-table td.el-table__cell) {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
}

:deep(.el-table--enable-row-hover .el-table__body tr:hover > td.el-table__cell) {
  background-color: var(--dash-box-hover);
}

:deep(.el-pagination.is-background .el-pager li.is-active) {
  background: var(--dash-link);
}

@media (max-width: 1200px) {
  .capital-daily-page {
    --daily-panel-min-height: 520px;
    --daily-scroll-height: 400px;
  }

  .main-grid {
    grid-template-columns: 1fr;
    min-height: var(--daily-panel-min-height);
  }

  .grid-col {
    min-height: auto;
  }

  .sector-col .col-body,
  .stocks-col .col-body {
    padding: 12px 16px 16px;
  }

  .tags-grid,
  .stocks-grid,
  .empty-band {
    height: var(--daily-scroll-height);
  }

  .sector-col::after {
    display: none;
  }

  .sector-col {
    border-bottom: 3px solid transparent;
    border-image: var(--dash-grid-h-line) 1;
  }

  .stocks-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 768px) {
  .capital-daily-page {
    padding: 12px;
  }

  .page-header-inner {
    flex-direction: column;
    align-items: flex-start;
  }

  .header-right {
    margin-left: 0;
    width: 100%;
  }

  .stocks-grid {
    grid-template-columns: 1fr;
  }

  .panel-heading {
    flex-direction: column;
    align-items: flex-start;
  }

  .panel-hint {
    padding-left: 0;
    border-left: none;
  }
}
</style>
