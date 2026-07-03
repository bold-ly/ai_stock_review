<template>
  <div class="custom-container">
    <!-- 顶部操作栏 -->
    <div class="header-actions">
      <div class="left-controls">
        <span class="control-label">结束日期</span>
        <el-date-picker
          v-model="currentDate"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          class="date-picker input-control"
          :clearable="false"
          @change="handleFilterChange"
        />
        <span class="control-label ml-16">分析天数</span>
        <el-select
          v-model="statDays"
          class="days-select input-control"
          @change="handleFilterChange"
        >
          <el-option label="5天" :value="5" />
          <el-option label="10天" :value="10" />
          <el-option label="30天" :value="30" />
        </el-select>

        <el-button
          type="primary"
          @click="refreshData"
          class="refresh-btn ml-16"
          :loading="loading"
        >
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
        
        <span class="range-display-text ml-16" v-if="dateRangeText">
          查询周期: <span class="highlight-text">{{ statDays }}天</span>, 分析日期: <span class="highlight-text">{{ dateRangeText }}</span>
        </span>
      </div>
      <div class="right-controls">
        <!-- 切换主模块视图 -->
        <el-radio-group v-model="activeView" class="view-radio-group" @change="handleViewChange">
          <el-radio-button label="market">市场总涨幅分析</el-radio-button>
          <el-radio-button label="industry">资金行业分析</el-radio-button>
        </el-radio-group>
      </div>
    </div>

    <!-- 视图1: 市场总涨幅分析 -->
    <div v-if="activeView === 'market'" class="content-panel" v-loading="loading">
      <div class="panel-sub-header">
        <el-tabs v-model="activeSubTab" class="sub-tabs" @tab-change="handleSubTabChange">
          <el-tab-pane label="市场详情" name="details" />
          <el-tab-pane label="市场涨幅" name="increase" />
        </el-tabs>
        <div class="panel-extra">
          <span class="tips-text" v-if="activeSubTab === 'increase'">显示市场总涨幅前 50 名个股</span>
          <el-button class="export-btn" plain type="primary" @click="handleExport">
            <el-icon class="mr-4"><Download /></el-icon>导出
          </el-button>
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
                      <span class="stock-code-clickable">{{ scope.row.stockCode }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column prop="stockName" label="股票名称" min-width="100" />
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
              <span class="stock-code-clickable">{{ scope.row.stockCode }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="stockName" label="股票名称" width="120" />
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

      <!-- 分页组件 -->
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
    </div>

    <!-- 视图2: 资金行业分析 -->
    <div v-else class="content-panel" v-loading="loading">
      <div class="panel-sub-header">
        <div class="sort-selector-row">
          <el-radio-group v-model="sortBy" class="sort-btn-group" @change="handleSortChange">
            <el-radio-button label="turnover">按成交额</el-radio-button>
            <el-radio-button label="net_inflow">按主力净额</el-radio-button>
            <el-radio-button label="increase">按涨幅</el-radio-button>
          </el-radio-group>
          <span class="interact-tip ml-16">
            <el-icon class="mr-4"><InfoFilled /></el-icon> 单击高亮同板块
          </span>
        </div>
        <div class="panel-extra">
          <span class="tips-text">
            显示从结束日期开始往前 {{ statDays }} 个交易日的行业资金流向 ({{ sortTypeText }}排序)
          </span>
        </div>
      </div>

      <!-- 5日流动分析格栅 -->
      <div
        class="industry-grid-container"
        :style="{ gridTemplateColumns: `repeat(${industryColumnCount}, minmax(0, 1fr))` }"
      >
        <div v-for="col in industryData" :key="col.date" class="date-column">
          <!-- 列头 -->
          <div class="column-header">
            <span>{{ col.date }}</span>
            <span v-if="col.isLatest" class="latest-badge">最新</span>
          </div>
          
          <!-- 列卡片容器 -->
          <div class="column-cards-container">
            <div
              v-for="(card, index) in col.sectors"
              :key="card.name"
              class="sector-card"
              :class="{ 'is-highlighted': highlightedSectorName === card.name }"
              @click="handleCardClick(card)"
            >
              <!-- 排名数字 -->
              <div
                class="card-icon-box"
                :class="{
                  'rank-gold': index === 0,
                  'rank-silver': index === 1,
                  'rank-bronze': index === 2
                }"
              >{{ index + 1 }}</div>
              <!-- 右侧详情 -->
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
    </div>

  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, Download, InfoFilled } from '@element-plus/icons-vue'
import {
  getMarketIncreaseData,
  getCapitalIndustryAnalysis
} from '@/api/indexHotMoney'

// 日期和参数状态
const currentDate = ref(new Date().toISOString().slice(0, 10))
const statDays = ref(5)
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

// 排序中文描述
const sortTypeText = computed(() => {
  const map = {
    turnover: '按成交额',
    net_inflow: '按主力净额',
    increase: '按涨幅'
  }
  return map[sortBy.value] || '按成交额'
})

// 资金行业分析列数（与交易日数量一致，默认 5 列）
const industryColumnCount = computed(() => {
  if (industryData.value.length > 0) return industryData.value.length
  return statDays.value
})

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
        ElMessage.error(res?.message || '获取市场总涨幅数据失败')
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
        ElMessage.error(res?.message || '获取资金行业分析数据失败')
        industryData.value = []
      }
    }
  } catch (error) {
    console.error(error)
    ElMessage.error('网络请求失败，请稍后重试')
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

<style scoped>
.custom-container {
  padding: 20px;
  background-color: var(--page-bg-color);
  min-height: calc(100vh - 60px);
  display: flex;
  flex-direction: column;
  gap: 16px;
  box-sizing: border-box;
}

/* 顶部操作栏 */
.header-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  padding: 14px 20px;
  border-radius: 12px;
  box-shadow: 0 2px 10px 0 rgba(0, 0, 0, 0.03);
}

.left-controls {
  display: flex;
  align-items: center;
}

.control-label {
  font-size: 15px;
  color: var(--text-color-regular);
  margin-right: 8px;
}

.input-control {
  width: 150px;
}

.input-control :deep(.el-input__inner),
.days-select :deep(.el-input__inner) {
  font-size: 15px;
}

.days-select {
  width: 100px;
}

.ml-16 {
  margin-left: 16px;
}

.mr-4 {
  margin-right: 4px;
}

.refresh-btn {
  background-color: #409eff;
  border-color: #409eff;
  font-size: 15px;
}

.range-display-text {
  font-size: 15px;
  color: var(--text-color-secondary);
}

.highlight-text {
  color: var(--text-color-primary);
  font-weight: 600;
  font-size: 16px;
}

/* 主视图单选切换组样式 */
.view-radio-group :deep(.el-radio-button__inner) {
  border: none !important;
  background-color: var(--dash-tab-bg);
  color: var(--text-color-regular);
  padding: 10px 18px;
  font-size: 15px;
  border-radius: 20px !important;
  margin: 0 4px;
  box-shadow: none !important;
  transition: all 0.2s;
}

.view-radio-group :deep(.el-radio-button.is-active .el-radio-button__inner) {
  background-color: #409eff;
  color: #ffffff;
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.3) !important;
}

/* 内容主背板 */
.content-panel {
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 12px;
  padding: 20px;
  box-shadow: 0 2px 10px 0 rgba(0, 0, 0, 0.03);
  display: flex;
  flex-direction: column;
  flex: 1;
}

/* 选项卡栏头部布局 */
.panel-sub-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-bottom: 1px solid var(--border-color-lighter);
  margin-bottom: 16px;
  padding-bottom: 2px;
}

.sub-tabs {
  height: 44px;
}

.sub-tabs :deep(.el-tabs__nav-wrap::after) {
  height: 0;
}

.sub-tabs :deep(.el-tabs__item) {
  font-size: 17px;
  font-weight: 600;
  color: var(--text-color-regular);
}

.sub-tabs :deep(.el-tabs__item.is-active) {
  color: #409eff;
}

.sub-tabs :deep(.el-tabs__active-bar) {
  background-color: #409eff;
}

.panel-extra {
  display: flex;
  align-items: center;
  gap: 16px;
}

.tips-text {
  font-size: 14px;
  color: var(--text-color-secondary);
}

.export-btn {
  border-radius: 6px;
  font-size: 15px;
}

/* 表格布局样式定制 */
.table-container {
  flex: 1;
}

.table-container :deep(.el-table) {
  font-size: 16px;
}

.table-container :deep(.el-table th.el-table__cell) {
  background-color: var(--dash-box-bg);
  color: var(--text-color-regular);
  font-weight: 600;
  font-size: 17px;
  height: 48px;
}

.table-container :deep(.el-table td.el-table__cell) {
  font-size: 16px;
  padding: 12px 0;
  color: var(--text-color-primary);
}

.table-container :deep(.el-table--enable-row-hover .el-table__body tr:hover > td.el-table__cell) {
  background-color: var(--dash-box-hover);
}

.stock-code-clickable {
  color: #409eff;
  cursor: pointer;
  font-weight: 600;
  font-size: 16px;
}

.appear-tag {
  font-size: 14px;
  padding: 4px 10px;
}

.stock-code-clickable:hover {
  text-decoration: underline;
}

/* 嵌套子表格背景样式 */
.nested-table-wrapper {
  padding: 8px 12px;
  background-color: var(--dash-box-bg);
  border-radius: 8px;
}

.inner-table {
  background-color: var(--capital-surface-bg);
}

.inner-table :deep(.el-table th.el-table__cell) {
  font-size: 15px;
  height: 44px;
  background-color: var(--dash-box-hover);
  color: var(--text-color-regular);
}

.inner-table :deep(.el-table td.el-table__cell) {
  font-size: 15px;
  color: var(--text-color-primary);
}

.inner-table :deep(.el-table--enable-row-hover .el-table__body tr:hover > td.el-table__cell) {
  background-color: var(--dash-box-hover);
}

/* 颜色配色 */
.text-red {
  color: #f56c6c;
  font-weight: 600;
  font-size: 16px;
}

.text-green {
  color: #67c23a;
  font-weight: 600;
  font-size: 16px;
}

.text-gray {
  color: var(--text-color-secondary);
  font-size: 16px;
}

/* 分页包裹器 */
.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  margin-top: 16px;
}

.total-text {
  font-size: 15px;
  color: var(--text-color-regular);
  margin-right: 12px;
}

.pagination-wrapper :deep(.el-pagination),
.pagination-wrapper :deep(.el-pagination__total),
.pagination-wrapper :deep(.el-pager li),
.pagination-wrapper :deep(.el-pagination__sizes),
.pagination-wrapper :deep(.el-pagination__jump) {
  font-size: 15px;
}

/* 资金行业分析 - 排序和说明栏 */
.sort-selector-row {
  display: flex;
  align-items: center;
  height: 40px;
}

.sort-btn-group :deep(.el-radio-button__inner) {
  font-size: 14px;
  padding: 8px 16px;
  background-color: var(--dash-tab-bg);
  color: var(--text-color-regular);
  border-color: var(--border-color-lighter) !important;
}

.sort-btn-group :deep(.el-radio-button.is-active .el-radio-button__inner) {
  background-color: #409eff;
  color: #ffffff;
  border-color: #409eff !important;
}

.interact-tip {
  font-size: 14px;
  color: var(--text-color-secondary);
  display: flex;
  align-items: center;
}

/* 5日流动分析排布列 */
.industry-grid-container {
  display: grid;
  gap: 12px;
  flex: 1;
  width: 100%;
  min-height: 0;
}

.date-column {
  min-width: 0;
  width: 100%;
  display: flex;
  flex-direction: column;
  background: var(--dash-box-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 10px;
  overflow: hidden;
  transition: all 0.2s;
}

.date-column:hover {
  border-color: var(--border-color);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.06);
}

.column-header {
  background: var(--capital-surface-bg);
  padding: 12px;
  text-align: center;
  font-weight: 600;
  font-size: 15px;
  color: var(--text-color-primary);
  border-bottom: 1px solid var(--border-color-lighter);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
}

.latest-badge {
  background-color: #f56c6c;
  color: #ffffff;
  font-size: 11px;
  padding: 2px 6px;
  border-radius: 4px;
  font-weight: normal;
}

.column-cards-container {
  padding: 10px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  overflow-y: auto;
  flex: 1;
  min-height: 0;
  max-height: calc(100vh - 280px);
}

/* 自定义卡片滚动条细化 */
.column-cards-container::-webkit-scrollbar {
  width: 4px;
}

.column-cards-container::-webkit-scrollbar-thumb {
  background-color: var(--border-color-lighter);
  border-radius: 2px;
}

/* 行业流动板块卡片 */
.sector-card {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 10px;
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  cursor: pointer;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
  user-select: none;
}

.sector-card:hover {
  border-color: #409eff;
  box-shadow: 0 4px 10px rgba(64, 158, 255, 0.08);
  transform: translateY(-1px);
}

/* 板块高亮样式 */
.sector-card.is-highlighted {
  border-color: #409eff;
  background-color: rgba(64, 158, 255, 0.12);
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.16);
}

.sector-card.is-highlighted .card-title {
  color: #409eff;
}

.card-icon-box {
  width: 28px;
  height: 28px;
  border-radius: 6px;
  background: var(--dash-box-hover);
  color: var(--text-color-secondary);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-size: 14px;
  font-weight: 700;
  transition: all 0.2s;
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

.sector-card.is-highlighted .card-icon-box {
  background: #409eff;
  color: #ffffff;
}

.card-body {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.card-title {
  font-size: 15px;
  color: var(--text-color-primary);
  font-weight: 600;
  line-height: 1.4;
  word-break: break-all;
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
  justify-content: flex-start;
  min-width: 0;
  text-align: center;
}

.metric-label {
  font-size: 11px;
  color: var(--text-color-secondary);
  line-height: 1.2;
  margin-bottom: 2px;
}

.metric-value {
  font-size: 13px;
  font-weight: 600;
  line-height: 1.3;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  max-width: 100%;
}

.metric-vol {
  color: var(--text-color-regular);
}

.card-metrics .text-red,
.card-metrics .text-green,
.card-metrics .text-gray {
  font-size: 13px;
}

</style>
