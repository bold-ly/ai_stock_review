<template>
  <div class="index-hot-money-page">
    <header class="page-header">
      <div class="page-header-inner">
        <div class="header-left">
          <h1 class="page-title">市场总涨幅</h1>
          <span class="page-subtitle">区间涨幅 · 板块明细 · 行业资金</span>
        </div>
        <div class="header-right">
          <el-radio-group v-model="activeView" class="view-radio-group" @change="handleViewChange">
            <el-radio-button label="market">市场总涨幅分析</el-radio-button>
            <el-radio-button label="industry">资金行业分析</el-radio-button>
          </el-radio-group>
        </div>
      </div>
      <div class="page-toolbar">
        <div class="toolbar-left">
          <span class="ctrl-label">结束日期</span>
          <el-date-picker
            v-model="currentDate"
            type="date"
            placeholder="选择日期"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            class="filter-date-picker"
            :clearable="false"
            @change="handleFilterChange"
          />
          <span class="ctrl-label">分析天数</span>
          <el-select
            v-model="statDays"
            class="days-select filter-days-select"
            @change="handleFilterChange"
          >
            <el-option label="5天" :value="5" />
            <el-option label="15天" :value="15" />
            <el-option label="10天" :value="10" />
            <el-option label="30天" :value="30" />
          </el-select>
          <button class="header-action-btn primary" :disabled="loading" @click="refreshData">
            <el-icon v-if="!loading"><Refresh /></el-icon>
            刷新
          </button>
        </div>
      </div>
    </header>

    <!-- 市场总涨幅分析 -->
    <section v-if="activeView === 'market'" class="content-panel" v-loading="loading">
      <div class="panel-header">
        <el-tabs v-model="activeSubTab" class="sub-tabs" @tab-change="handleSubTabChange">
          <el-tab-pane label="市场详情" name="details" />
          <el-tab-pane label="市场涨幅" name="increase" />
        </el-tabs>
        <div class="panel-extra">
          <span class="panel-hint" v-if="activeSubTab === 'increase'">显示市场总涨幅前 50 名个股</span>
          <button class="header-action-btn" @click="handleExport">
            <el-icon><Download /></el-icon>
            导出
          </button>
        </div>
      </div>

      <!-- 市场详情 Table (含有嵌套折叠表格) -->
      <div v-if="activeSubTab === 'details'" class="table-container">
        <el-table
          :data="pagedTableData"
          style="width: 100%"
          row-key="rank"
          class="expandable-table"
        >
          <!-- 展开列 -->
          <el-table-column type="expand">
            <template #default="props">
              <div class="nested-table-wrapper">
                <el-table :data="props.row.stocks" border class="inner-table">
                  <el-table-column prop="stockCode" label="股票代码" min-width="90">
                    <template #default="scope">
                      <a href="javascript:void(0)" class="stock-code-clickable stock-link" @click.prevent.stop="openStockDiagnosis?.(scope.row.stockCode, scope.row.stockName)" style="text-decoration: none; cursor: pointer;">{{ scope.row.stockCode }}</a>
                    </template>
                  </el-table-column>
                  <el-table-column prop="stockName" label="股票名称" min-width="100">
                    <template #default="scope">
                      <a href="javascript:void(0)" class="stock-link" @click.prevent.stop="openStockDiagnosis?.(scope.row.stockCode, scope.row.stockName)" style="text-decoration: none; color: inherit; cursor: pointer;">{{ scope.row.stockName }}</a>
                    </template>
                  </el-table-column>
                  <el-table-column prop="increasePct" label="区间涨幅" min-width="90">
                    <template #default="scope">
                      <span :class="getPriceColorClass(scope.row.increasePct)">{{ scope.row.increasePct }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column prop="mainBuy" label="主力买入" min-width="90" />
                  <el-table-column prop="mainSell" label="主力卖出" min-width="90" />
                  <el-table-column prop="netAmount" label="区间净额" min-width="90">
                    <template #default="scope">
                      <span :class="getPriceColorClass(scope.row.netAmount)">{{ scope.row.netAmount }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column prop="turnoverRate" label="实际换手%" min-width="100" />
                  <el-table-column prop="circulatingValue" label="实际流通" min-width="100" />
                  <el-table-column prop="appearances" label="上榜" min-width="80">
                    <template #default="scope">
                      <el-tag v-if="scope.row.appearances && scope.row.appearances !== '-'" type="danger" class="appear-tag">
                        {{ scope.row.appearances }}
                      </el-tag>
                      <span v-else>-</span>
                    </template>
                  </el-table-column>
                  <el-table-column prop="netInflowDays" label="净流入" min-width="70" align="center" />
                </el-table>
              </div>
            </template>
          </el-table-column>

          <!-- 主表主列 -->
          <el-table-column prop="rank" label="排名" width="80" align="center" />
          <el-table-column prop="sectorName" label="板块名称" min-width="150" />
          <el-table-column prop="increasePct" label="区间涨幅" width="120">
            <template #default="scope">
              <span :class="getPriceColorClass(scope.row.increasePct)">{{ scope.row.increasePct }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="mainBuy" label="主力买入" width="130" />
          <el-table-column prop="mainSell" label="主力卖出" width="130" />
          <el-table-column prop="netAmount" label="区间净额" width="130">
            <template #default="scope">
              <span :class="getPriceColorClass(scope.row.netAmount)">{{ scope.row.netAmount }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="volume" label="区间成交" width="140" />
          <el-table-column prop="circulatingValue" label="流通市值" width="140" />
          <el-table-column prop="netInflowDays" label="净流入天数" width="110" align="center" />
          <el-table-column prop="intensity" label="区间强度" width="120" align="right" />
        </el-table>
      </div>

      <!-- 市场涨幅 Table -->
      <div v-else class="table-container">
        <el-table :data="pagedTableData" style="width: 100%">
          <el-table-column prop="rank" label="排名" width="80" align="center" />
          <el-table-column prop="stockCode" label="股票代码" width="120">
            <template #default="scope">
              <a href="javascript:void(0)" class="stock-code-clickable stock-link" @click.prevent.stop="openStockDiagnosis?.(scope.row.stockCode, scope.row.stockName)" style="text-decoration: none; cursor: pointer;">{{ scope.row.stockCode }}</a>
            </template>
          </el-table-column>
          <el-table-column prop="stockName" label="股票名称" width="120">
            <template #default="scope">
              <a href="javascript:void(0)" class="stock-link" @click.prevent.stop="openStockDiagnosis?.(scope.row.stockCode, scope.row.stockName)" style="text-decoration: none; color: inherit; cursor: pointer;">{{ scope.row.stockName }}</a>
            </template>
          </el-table-column>
          <el-table-column prop="sectorName" label="所属板块" min-width="180" />
          <el-table-column prop="increasePct" label="区间涨幅" width="110">
            <template #default="scope">
              <span :class="getPriceColorClass(scope.row.increasePct)">{{ scope.row.increasePct }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="mainBuy" label="主力买入" width="120" />
          <el-table-column prop="mainSell" label="主力卖出" width="120" />
          <el-table-column prop="netAmount" label="区间净额" width="120">
            <template #default="scope">
              <span :class="getPriceColorClass(scope.row.netAmount)">{{ scope.row.netAmount }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="turnoverRate" label="实际换手" width="120" />
          <el-table-column prop="volume" label="区间成交" width="120" />
          <el-table-column prop="circulatingValue" label="实际流通" width="120" />
          <el-table-column prop="appearances" label="上榜" width="100" align="center">
            <template #default="scope">
              <el-tag v-if="scope.row.appearances && scope.row.appearances !== '-'" type="danger" class="appear-tag">
                {{ scope.row.appearances }}
              </el-tag>
              <span v-else>-</span>
            </template>
          </el-table-column>
          <el-table-column prop="netInflowDays" label="净流入天数" width="110" align="center" />
        </el-table>
      </div>

      <div class="pagination-wrapper">
        <span class="total-text">共 {{ total }} 条</span>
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
    </section>

    <!-- 资金行业分析 -->
    <section v-else class="content-panel industry-panel" v-loading="loading">
      <div class="panel-header industry-header">
        <div class="sort-selector-row">
          <el-radio-group v-model="sortBy" class="sort-btn-group" @change="handleSortChange">
            <el-radio-button label="turnover">按成交额</el-radio-button>
            <el-radio-button label="net_inflow">按主力净额</el-radio-button>
            <el-radio-button label="increase">按涨幅</el-radio-button>
          </el-radio-group>
          <span class="interact-tip" :class="{ active: highlightedSectorName }">
            <el-icon><InfoFilled /></el-icon>
            单击高亮同板块
            <em v-if="highlightedSectorName">· {{ highlightedSectorName }}</em>
          </span>
        </div>
      </div>

      <div
        class="industry-grid-container"
        :class="{ 'is-highlight-active': !!highlightedSectorName }"
        :style="{ gridTemplateColumns: `repeat(${industryColumnCount}, minmax(0, 1fr))` }"
      >
        <div v-for="col in industryData" :key="col.date" class="date-column">
          <div class="column-header">
            <span>{{ col.date }}</span>
            <span v-if="col.isLatest" class="latest-badge">最新</span>
          </div>

          <div class="column-cards-container">
            <div
              v-for="card in getSortedSectors(col.sectors)"
              :key="`${col.date}-${card.name}`"
              class="sector-card"
              :class="{ 'is-highlighted': highlightedSectorName === card.name }"
              @click="handleCardClick(card)"
            >
              <div
                class="card-icon-box"
                :class="{
                  'rank-gold': card.originalRank === 0,
                  'rank-silver': card.originalRank === 1,
                  'rank-bronze': card.originalRank === 2,
                  'rank-highlight': highlightedSectorName === card.name
                }"
              >{{ card.originalRank + 1 }}</div>
              <div class="card-body">
                <div class="card-title" :title="card.name">{{ card.name }}</div>
                <div class="card-metrics">
                  <div class="metric-item">
                    <span class="metric-label">成交</span>
                    <span class="metric-vol metric-value">{{ card.volume }}</span>
                  </div>
                  <div class="metric-item">
                    <span class="metric-label">涨幅</span>
                    <span class="metric-value" :class="getPriceColorClass(card.increasePct)">{{ card.increasePct }}</span>
                  </div>
                  <div class="metric-item">
                    <span class="metric-label">净额</span>
                    <span class="metric-value" :class="getPriceColorClass(card.netAmount)">{{ card.netAmount }}</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, inject } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, Download, InfoFilled } from '@element-plus/icons-vue'
import { getLatestDate, DEFAULT_QUERY_DAYS } from '@/utils/dateDefaults'
import {
  getMarketIncreaseData,
  getCapitalIndustryAnalysis
} from '@/api/indexHotMoney'

const openStockDiagnosis = inject('openStockDiagnosis', null)

// 日期和参数状态
const currentDate = ref(getLatestDate())
const statDays = ref(DEFAULT_QUERY_DAYS)
const activeView = ref('market') // market | industry
const activeSubTab = ref('increase') // details | increase
const sortBy = ref('turnover') // turnover | net_inflow | increase

// 全局/局部 Loading
const loading = ref(false)
const dateRangeText = ref('')

// 数据集
const fullTableData = ref([]) // 所有表格行
const industryData = ref([]) // 7日卡片数组

// 分页状态
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(10)

// 高亮板块状态 (单击高亮)
const highlightedSectorName = ref('')

// 计算分页后的表格切片
const pagedTableData = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  const end = start + pageSize.value
  return fullTableData.value.slice(start, end)
})

// 资金行业分析列数（与交易日数量一致，默认 5 列）
const industryColumnCount = computed(() => {
  if (industryData.value.length > 0) return industryData.value.length
  return statDays.value
})

const getSortedSectors = (sectors = []) => {
  const withRank = sectors.map((card, idx) => ({
    ...card,
    originalRank: idx
  }))

  if (!highlightedSectorName.value) {
    return withRank
  }

  return [...withRank].sort((a, b) => {
    const aMatch = a.name === highlightedSectorName.value
    const bMatch = b.name === highlightedSectorName.value
    if (aMatch && !bMatch) return -1
    if (!aMatch && bMatch) return 1
    return a.originalRank - b.originalRank
  })
}

// 统一数据拉取
const fetchData = async () => {
  loading.value = true
  try {
    if (activeView.value === 'market') {
      const res = await getMarketIncreaseData({
        date: currentDate.value,
        days: statDays.value,
        sub_tab: activeSubTab.value
      })
      if (res && res.success) {
        fullTableData.value = res.data.items || []
        total.value = fullTableData.value.length
        dateRangeText.value = res.data.dateRange || ''
      } else {
        ElMessage.warning(res?.message || '获取市场总涨幅数据失败')
        fullTableData.value = []
        total.value = 0
      }
    } else {
      const res = await getCapitalIndustryAnalysis({
        date: currentDate.value,
        days: statDays.value,
        sort_by: sortBy.value
      })
      if (res && res.success) {
        industryData.value = res.data || []
      } else {
        ElMessage.warning(res?.message || '获取资金行业分析数据失败')
        industryData.value = []
      }
    }
  } catch (error) {
    console.error(error)
    ElMessage.warning('网络请求失败，请稍后重试')
  } finally {
    loading.value = false
  }
}

// 刷新按钮
const refreshData = () => {
  currentPage.value = 1
  fetchData()
}

// 筛选变更
const handleFilterChange = () => {
  currentPage.value = 1
  fetchData()
}

// 主视图 Tab 切换
const handleViewChange = () => {
  highlightedSectorName.value = '' // 切换视图时清空高亮
  currentPage.value = 1
  fetchData()
}

// 子 Tab 切换 (市场详情 vs 市场涨幅)
const handleSubTabChange = () => {
  currentPage.value = 1
  fetchData()
}

// 资金行业分析排序切换
const handleSortChange = () => {
  fetchData()
}

// 分页条数
const handleSizeChange = (val) => {
  pageSize.value = val
}

// 分页跳转
const handleCurrentChange = (val) => {
  currentPage.value = val
}

// 单击板块卡片高亮交互
const handleCardClick = (card) => {
  if (highlightedSectorName.value === card.name) {
    // 再次点击取消高亮
    highlightedSectorName.value = ''
  } else {
    highlightedSectorName.value = card.name
  }
}

// 涨幅、净流入文字红绿配色辅助类
const getPriceColorClass = (val) => {
  if (!val) return 'text-gray'
  const valStr = String(val)
  if (valStr.startsWith('-')) return 'text-green'
  if (valStr.startsWith('+') || parseFloat(valStr) > 0) return 'text-red'
  return 'text-gray'
}

// 本地导出 Excel/CSV 功能
const handleExport = () => {
  if (!fullTableData.value || fullTableData.value.length === 0) {
    ElMessage.warning('暂无数据可导出')
    return
  }

  let headers = []
  let keys = []

  if (activeSubTab.value === 'increase') {
    headers = ['排名', '股票代码', '股票名称', '所属板块', '区间涨幅', '主力买入', '主力卖出', '区间净额', '实际换手', '区间成交', '实际流通', '上榜', '净流入天数']
    keys = ['rank', 'stockCode', 'stockName', 'sectorName', 'increasePct', 'mainBuy', 'mainSell', 'netAmount', 'turnoverRate', 'volume', 'circulatingValue', 'appearances', 'netInflowDays']
  } else {
    headers = ['排名', '板块名称', '区间涨幅', '主力买入', '主力卖出', '区间净额', '区间成交', '流通市值', '净流入天数', '区间强度']
    keys = ['rank', 'sectorName', 'increasePct', 'mainBuy', 'mainSell', 'netAmount', 'volume', 'circulatingValue', 'netInflowDays', 'intensity']
  }

  // 加 BOM 字符头，防止 Microsoft Excel 打开时中文乱码
  let csvContent = '\uFEFF'
  csvContent += headers.join(',') + '\n'

  fullTableData.value.forEach(row => {
    const values = keys.map(key => {
      const val = row[key]
      if (val === undefined || val === null) return ''
      // 清理字符串中的逗号防止打断 CSV 结构
      return `"${String(val).replace(/"/g, '""')}"`
    })
    csvContent += values.join(',') + '\n'
  })

  // 创建 blob 触发下载
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.setAttribute('href', url)
  link.setAttribute('download', `${activeSubTab.value === 'increase' ? '个股总涨幅排行' : '市场板块总详情'}_${currentDate.value}.csv`)
  link.style.visibility = 'hidden'
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)

  ElMessage.success('导出数据成功！')
}

// 页面加载自动获取
onMounted(() => {
  fetchData()
})
</script>

<style scoped lang="scss">
.index-hot-money-page {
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

.page-header,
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

.page-header-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  min-height: 64px;
  padding: 14px 20px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.page-toolbar {
  padding: 12px 20px 14px;
}

.header-left {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 14px;
}

.page-title {
  margin: 0;
  font-size: var(--dash-card-title);
  font-weight: 700;
  color: var(--text-color-primary);
}

.page-subtitle {
  font-size: calc(var(--dash-content) + 1px);
  color: var(--dash-link);
  padding-left: 12px;
  border-left: 2px solid var(--dash-grid-divider);
}

.header-right,
.toolbar-left {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.header-right {
  margin-left: auto;
}

.ctrl-label {
  font-size: var(--dash-content);
  font-weight: 600;
  color: var(--text-color-primary);
  white-space: nowrap;
}

.filter-date-picker {
  width: 148px;
}

.days-select {
  width: 108px;
}

.filter-date-picker :deep(.el-input__wrapper),
.days-select :deep(.el-input__wrapper) {
  background-color: var(--dash-box-bg);
  box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
}

.filter-date-picker :deep(.el-input__inner),
.filter-date-picker :deep(input),
.days-select :deep(.el-input__inner) {
  color: var(--text-color-primary) !important;
  font-size: var(--dash-content);
  font-weight: 600;
}

.header-action-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 36px;
  padding: 0 16px;
  border-radius: 8px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  color: var(--text-color-primary);
  font-size: var(--dash-content);
  font-weight: 600;
  cursor: pointer;
}

.header-action-btn.primary {
  border-color: var(--dash-link);
  background: var(--dash-link);
  color: #fff;
}

.header-action-btn:disabled {
  opacity: 0.65;
  cursor: not-allowed;
}

.view-radio-group {
  :deep(.el-radio-button__inner) {
    border-radius: 16px !important;
    border: 1px solid var(--dash-grid-border) !important;
    background: var(--dash-box-bg) !important;
    color: var(--text-color-primary) !important;
    margin-left: 8px;
    padding: 8px 18px;
    font-size: var(--dash-content);
    font-weight: 600;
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

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  min-height: 56px;
  padding: 8px 20px 0;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.industry-header {
  padding: 14px 20px;
  align-items: center;
}

.panel-extra {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-left: auto;
}

.panel-hint {
  font-size: var(--dash-content);
  font-weight: 600;
  color: var(--dash-link);
}

.sub-tabs {
  :deep(.el-tabs__header) {
    margin-bottom: 0;
  }

  :deep(.el-tabs__nav-wrap::after) {
    height: 0;
  }

  :deep(.el-tabs__item) {
    font-size: calc(var(--dash-content) + 1px);
    font-weight: 600;
    color: var(--text-color-primary);
  }

  :deep(.el-tabs__item.is-active) {
    color: var(--dash-link);
  }

  :deep(.el-tabs__active-bar) {
    background-color: var(--dash-link);
  }
}

.table-container {
  padding: 12px 20px 0;
}

.table-container :deep(.el-table th.el-table__cell) {
  background-color: var(--dash-box-bg);
  color: var(--text-color-primary);
  font-weight: 700;
  font-size: var(--dash-content);
}

.table-container :deep(.el-table td.el-table__cell) {
  color: var(--text-color-primary);
  font-size: var(--dash-content);
}

.table-container :deep(.el-table--enable-row-hover .el-table__body tr:hover > td.el-table__cell) {
  background-color: var(--dash-box-hover);
}

.stock-code-clickable {
  color: var(--dash-link);
  cursor: pointer;
  font-weight: 700;
  font-size: var(--dash-content);
}

.appear-tag {
  font-size: var(--dash-content-sm);
}

.nested-table-wrapper {
  padding: 8px 12px;
  background-color: var(--dash-box-bg);
  border-radius: 8px;
  border: 1px solid var(--dash-grid-border);
}

.inner-table :deep(.el-table th.el-table__cell) {
  font-size: var(--dash-content);
  background-color: var(--dash-box-hover);
  color: var(--text-color-primary);
  font-weight: 700;
}

.inner-table :deep(.el-table td.el-table__cell) {
  font-size: var(--dash-content);
  color: var(--text-color-primary);
}

.text-red {
  color: #f56c6c;
  font-weight: 700;
}

.text-green {
  color: #67c23a;
  font-weight: 700;
}

.text-gray {
  color: var(--text-color-primary);
  opacity: 0.85;
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  padding: 12px 20px 16px;
  border-top: 1px solid var(--dash-grid-border);
}

.total-text {
  font-size: var(--dash-content);
  font-weight: 600;
  color: var(--text-color-primary);
  margin-right: 14px;
}

:deep(.el-pagination.is-background .el-pager li.is-active) {
  background: var(--dash-link);
}

.sort-selector-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  width: 100%;
}

.sort-btn-group {
  :deep(.el-radio-button__inner) {
    font-size: var(--dash-content);
    font-weight: 600;
    padding: 8px 16px;
    background-color: var(--dash-box-bg);
    color: var(--text-color-primary);
    border-color: var(--dash-grid-border) !important;
  }

  :deep(.el-radio-button__original-radio:checked + .el-radio-button__inner) {
    background-color: var(--dash-link);
    color: #fff;
    border-color: var(--dash-link) !important;
  }
}

.interact-tip {
  font-size: var(--dash-content);
  font-weight: 600;
  color: var(--text-color-primary);
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 20px;
  border: 1px solid rgba(255, 71, 87, 0.35);
  background: rgba(255, 71, 87, 0.08);
  transition: all 0.2s;

  em {
    font-style: normal;
    color: #ff4757;
    font-weight: 700;
  }

  &.active {
    border-color: #ff4757;
    background: linear-gradient(90deg, rgba(255, 71, 87, 0.2), rgba(255, 165, 2, 0.14));
    color: #ff4757;
    box-shadow: 0 2px 10px rgba(255, 71, 87, 0.2);
  }
}

.industry-grid-container {
  display: grid;
  gap: 0;
  width: 100%;
  padding: 0;
}

.date-column {
  position: relative;
  min-width: 0;
  display: flex;
  flex-direction: column;
  background: transparent;
  min-height: 420px;
}

.date-column:not(:last-child)::after {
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

.column-header {
  padding: 14px 12px;
  text-align: center;
  font-weight: 700;
  font-size: var(--dash-content);
  color: var(--text-color-primary);
  border-bottom: 3px solid transparent;
  border-image: var(--dash-grid-h-line) 1;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  flex-shrink: 0;
}

.latest-badge {
  background-color: #f56c6c;
  color: #fff;
  font-size: 12px;
  padding: 2px 6px;
  border-radius: 4px;
  font-weight: 600;
}

.column-cards-container {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  flex: 1;
}

.sector-card {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 10px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  border-radius: 8px;
  cursor: pointer;
  transition: border-color 0.2s, background 0.2s, box-shadow 0.2s, opacity 0.2s, transform 0.2s;
  user-select: none;
}

.industry-grid-container.is-highlight-active .sector-card:not(.is-highlighted) {
  opacity: 0.42;
  filter: saturate(0.55);
}

.industry-grid-container.is-highlight-active .sector-card.is-highlighted {
  opacity: 1;
  filter: none;
}

.sector-card:hover {
  border-color: var(--dash-link);
  background: var(--dash-box-hover);
}

.sector-card.is-highlighted {
  border: 2px solid #ff4757;
  background: linear-gradient(
    135deg,
    rgba(255, 71, 87, 0.28) 0%,
    rgba(255, 165, 2, 0.22) 50%,
    rgba(255, 107, 129, 0.16) 100%
  );
  box-shadow:
    0 0 0 1px rgba(255, 71, 87, 0.55),
    0 4px 18px rgba(255, 71, 87, 0.38),
    inset 0 1px 0 rgba(255, 255, 255, 0.12);
  transform: scale(1.02);
  position: relative;
  z-index: 1;
}

.sector-card.is-highlighted .card-title {
  color: #ff4757;
  font-weight: 800;
}

.card-icon-box {
  width: 28px;
  height: 28px;
  border-radius: 6px;
  background: var(--dash-box-hover);
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-size: var(--dash-content);
  font-weight: 700;
}

.card-icon-box.rank-gold {
  background: rgba(230, 162, 60, 0.2);
  color: #e6a23c;
}

.card-icon-box.rank-silver {
  background: rgba(92, 122, 173, 0.2);
  color: #5c7aad;
}

.card-icon-box.rank-bronze {
  background: rgba(230, 162, 60, 0.15);
  color: #e6a23c;
}

.card-icon-box.rank-highlight,
.sector-card.is-highlighted .card-icon-box {
  background: linear-gradient(135deg, #ff4757, #ffa502);
  color: #fff;
  box-shadow: 0 2px 8px rgba(255, 71, 87, 0.55);
}

.card-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.card-title {
  font-size: var(--dash-content);
  color: var(--text-color-primary);
  font-weight: 700;
  line-height: 1.4;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.card-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px 4px;
}

.metric-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  min-width: 0;
  text-align: center;
}

.metric-label {
  font-size: var(--dash-content-sm);
  font-weight: 600;
  color: var(--dash-link);
  margin-bottom: 2px;
}

.metric-value {
  font-size: var(--dash-content);
  font-weight: 700;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
}

.metric-vol {
  color: var(--text-color-primary);
}

@media (max-width: 768px) {
  .index-hot-money-page {
    padding: 12px;
    padding-bottom: 24px;
  }

  .page-header-inner,
  .panel-header {
    flex-direction: column;
    align-items: flex-start;
  }

  .header-right,
  .panel-extra {
    margin-left: 0;
    width: 100%;
  }

  .page-subtitle {
    padding-left: 0;
    border-left: none;
  }

  .industry-grid-container {
    grid-template-columns: 1fr !important;
  }

  .date-column::after {
    display: none;
  }

  .date-column:not(:last-child) {
    border-bottom: 3px solid transparent;
    border-image: var(--dash-grid-h-line) 1;
  }
}
</style>
