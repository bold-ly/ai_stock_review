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
                <div class="nested-title">构成个股表现明细 ({{ props.row.sectorName }})</div>
                <el-table :data="props.row.stocks" size="small" border class="inner-table">
                  <el-table-column prop="stockCode" label="股票代码" width="100">
                    <template #default="scope">
                      <span class="stock-code-clickable">{{ scope.row.stockCode }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column prop="stockName" label="股票名称" width="120" />
                  <el-table-column prop="increasePct" label="区间涨幅" width="100">
                    <template #default="scope">
                      <span :class="getPriceColorClass(scope.row.increasePct)">{{ scope.row.increasePct }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column prop="mainBuy" label="主力买入" width="100" />
                  <el-table-column prop="mainSell" label="主力卖出" width="100" />
                  <el-table-column prop="netAmount" label="区间净额" width="100">
                    <template #default="scope">
                      <span :class="getPriceColorClass(scope.row.netAmount)">{{ scope.row.netAmount }}</span>
                    </template>
                  </el-table-column>
                  <el-table-column prop="turnoverRate" label="实际换手%" width="120" />
                  <el-table-column prop="circulatingValue" label="实际流通" width="120" />
                  <el-table-column prop="appearances" label="上榜" width="100">
                    <template #default="scope">
                      <el-tag v-if="scope.row.appearances && scope.row.appearances !== '-'" size="small" type="danger">
                        {{ scope.row.appearances }}
                      </el-tag>
                      <span v-else>-</span>
                    </template>
                  </el-table-column>
                  <el-table-column prop="netInflowDays" label="净流入" width="80" align="center" />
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
              <el-tag v-if="scope.row.appearances && scope.row.appearances !== '-'" size="small" type="danger">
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
          <el-radio-group v-model="sortBy" size="small" class="sort-btn-group" @change="handleSortChange">
            <el-radio-button label="turnover">按成交额</el-radio-button>
            <el-radio-button label="net_inflow">按主力净额</el-radio-button>
            <el-radio-button label="increase">按涨幅</el-radio-button>
          </el-radio-group>
          <span class="interact-tip ml-16">
            <el-icon class="mr-4"><InfoFilled /></el-icon> 单击高亮同板块，双击板块查看资金详情
          </span>
        </div>
        <div class="panel-extra">
          <span class="tips-text">
            显示从结束日期开始往前 7 个交易日的行业资金流向 ({{ sortTypeText }}排序)
          </span>
        </div>
      </div>

      <!-- 7日流动分析格栅 -->
      <div class="industry-grid-container">
        <div v-for="col in industryData" :key="col.date" class="date-column">
          <!-- 列头 -->
          <div class="column-header">
            <span>{{ col.date }}</span>
            <span v-if="col.isLatest" class="latest-badge">最新</span>
          </div>
          
          <!-- 列卡片容器 -->
          <div class="column-cards-container">
            <div
              v-for="card in col.sectors"
              :key="card.name"
              class="sector-card"
              :class="{ 'is-highlighted': highlightedSectorName === card.name }"
              @click="handleCardClick(card)"
              @dblclick="handleCardDoubleClick(card)"
            >
              <!-- 左侧小图标框 -->
              <div class="card-icon-box">
                <el-icon :size="14"><FolderOpened /></el-icon>
              </div>
              <!-- 右侧详情 -->
              <div class="card-body">
                <div class="card-title">{{ card.name }}</div>
                <div class="card-metrics">
                  <span class="metric-vol">{{ card.volume }}</span>
                  <span :class="getPriceColorClass(card.increasePct)">{{ card.increasePct }}</span>
                  <span :class="getPriceColorClass(card.netAmount)">{{ card.netAmount }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- 板块成分股弹窗 (双击卡片触发) -->
    <el-dialog
      v-model="dialogVisible"
      :title="`板块成分股资金详情 - ${selectedSectorName}`"
      width="850px"
      destroy-on-close
      class="constituent-dialog"
    >
      <el-table
        :data="dialogTableData"
        v-loading="dialogLoading"
        style="width: 100%"
        max-height="450"
      >
        <el-table-column prop="stockCode" label="股票代码" width="110">
          <template #default="scope">
            <span class="stock-code-clickable">{{ scope.row.stockCode }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="stockName" label="股票名称" width="120" />
        <el-table-column prop="increasePct" label="区间涨幅" width="110">
          <template #default="scope">
            <span :class="getPriceColorClass(scope.row.increasePct)">{{ scope.row.increasePct }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="mainBuy" label="主力买入" width="110" />
        <el-table-column prop="mainSell" label="主力卖出" width="110" />
        <el-table-column prop="netAmount" label="区间净额" width="110">
          <template #default="scope">
            <span :class="getPriceColorClass(scope.row.netAmount)">{{ scope.row.netAmount }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="turnoverRate" label="实际换手%" width="120" />
        <el-table-column prop="circulatingValue" label="实际流通" width="120" />
        <el-table-column prop="appearances" label="上榜" width="90" align="center">
          <template #default="scope">
            <el-tag v-if="scope.row.appearances && scope.row.appearances !== '-'" size="small" type="danger">
              {{ scope.row.appearances }}
            </el-tag>
            <span v-else>-</span>
          </template>
        </el-table-column>
        <el-table-column prop="netInflowDays" label="净流入" width="80" align="center" />
      </el-table>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Refresh, Download, FolderOpened, InfoFilled } from '@element-plus/icons-vue'
import {
  getMarketIncreaseData,
  getCapitalIndustryAnalysis,
  getSectorConstituentStocks
} from '@/api/indexHotMoney'

// 日期和参数状态
const currentDate = ref('2026-04-22') // 原型默认基准日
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

// 板块成分股 Dialog 状态
const dialogVisible = ref(false)
const selectedSectorName = ref('')
const dialogTableData = ref([])
const dialogLoading = ref(false)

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

// 双击板块卡片弹窗成分股详情
const handleCardDoubleClick = async (card) => {
  selectedSectorName.value = card.name
  dialogVisible.value = true
  dialogLoading.value = true
  dialogTableData.value = []
  
  try {
    const res = await getSectorConstituentStocks({
      sector_name: card.name,
      date: currentDate.value
    })
    if (res && res.success) {
      dialogTableData.value = res.data || []
    } else {
      ElMessage.error(res?.message || '获取成分股明细失败')
    }
  } catch (error) {
    console.error(error)
    ElMessage.error('无法获取该板块成分股明细')
  } finally {
    dialogLoading.value = false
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
  background-color: #f5f7f9;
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
  background: #ffffff;
  padding: 14px 20px;
  border-radius: 12px;
  box-shadow: 0 2px 10px 0 rgba(0, 0, 0, 0.03);
}

.left-controls {
  display: flex;
  align-items: center;
}

.control-label {
  font-size: 13px;
  color: #606266;
  margin-right: 8px;
}

.input-control {
  width: 140px;
}

.days-select {
  width: 90px;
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
}

.range-display-text {
  font-size: 13px;
  color: #909399;
}

.highlight-text {
  color: #303133;
  font-weight: 600;
}

/* 主视图单选切换组样式 */
.view-radio-group :deep(.el-radio-button__inner) {
  border: none !important;
  background-color: #f4f4f5;
  color: #606266;
  padding: 8px 16px;
  font-size: 13px;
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
  background: #ffffff;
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
  border-bottom: 1px solid #f0f2f5;
  margin-bottom: 16px;
  padding-bottom: 2px;
}

.sub-tabs {
  height: 40px;
}

.sub-tabs :deep(.el-tabs__nav-wrap::after) {
  height: 0; /* 去除原本 Element 的底部横线 */
}

.sub-tabs :deep(.el-tabs__item) {
  font-size: 15px;
  font-weight: 500;
}

.panel-extra {
  display: flex;
  align-items: center;
  gap: 16px;
}

.tips-text {
  font-size: 12px;
  color: #909399;
}

.export-btn {
  border-radius: 6px;
  font-size: 13px;
}

/* 表格布局样式定制 */
.table-container {
  flex: 1;
}

:deep(.el-table th.el-table__cell) {
  background-color: #f8f9fa;
  color: #475669;
  font-weight: 600;
  height: 40px;
}

.stock-code-clickable {
  color: #409eff;
  cursor: pointer;
  font-weight: 500;
}

.stock-code-clickable:hover {
  text-decoration: underline;
}

/* 嵌套子表格背景样式 */
.nested-table-wrapper {
  padding: 12px 20px;
  background-color: #fafbfd;
  border-radius: 8px;
}

.nested-title {
  font-size: 13px;
  font-weight: 600;
  color: #5e6d82;
  margin-bottom: 10px;
}

.inner-table {
  background-color: #ffffff;
}

/* 颜色配色 */
.text-red {
  color: #f56c6c;
  font-weight: 500;
}

.text-green {
  color: #67c23a;
  font-weight: 500;
}

.text-gray {
  color: #909399;
}

/* 分页包裹器 */
.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  margin-top: 16px;
}

.total-text {
  font-size: 13px;
  color: #606266;
  margin-right: 12px;
}

/* 资金行业分析 - 排序和说明栏 */
.sort-selector-row {
  display: flex;
  align-items: center;
  height: 40px;
}

.sort-btn-group :deep(.el-radio-button__inner) {
  font-size: 12px;
  padding: 6px 14px;
}

.interact-tip {
  font-size: 12px;
  color: #909399;
  display: flex;
  align-items: center;
}

/* 7日流动分析排布列 */
.industry-grid-container {
  display: flex;
  gap: 12px;
  overflow-x: auto;
  flex: 1;
  padding-bottom: 8px;
}

.date-column {
  flex: 1;
  min-width: 170px;
  display: flex;
  flex-direction: column;
  background: #f8f9fc;
  border: 1px solid #eaedf3;
  border-radius: 10px;
  overflow: hidden;
  transition: all 0.2s;
}

.date-column:hover {
  border-color: #dcdfe6;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.02);
}

.column-header {
  background: #ffffff;
  padding: 10px;
  text-align: center;
  font-weight: 600;
  font-size: 13px;
  color: #303133;
  border-bottom: 1px solid #eaedf3;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
}

.latest-badge {
  background-color: #f56c6c;
  color: #ffffff;
  font-size: 9px;
  padding: 1px 4px;
  border-radius: 4px;
  font-weight: normal;
  transform: scale(0.95);
}

.column-cards-container {
  padding: 10px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  overflow-y: auto;
  flex: 1;
  max-height: calc(100vh - 280px);
}

/* 自定义卡片滚动条细化 */
.column-cards-container::-webkit-scrollbar {
  width: 4px;
}

.column-cards-container::-webkit-scrollbar-thumb {
  background-color: #e2e5ec;
  border-radius: 2px;
}

/* 行业流动板块卡片 */
.sector-card {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  background: #ffffff;
  border: 1px solid #e4e7ed;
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
  background-color: #ecf5ff;
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.16);
}

.sector-card.is-highlighted .card-title {
  color: #409eff;
}

.card-icon-box {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  background: #f0f2f5;
  color: #909399;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  transition: all 0.2s;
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
  gap: 2px;
}

.card-title {
  font-size: 13px;
  color: #303133;
  font-weight: bold;
}

.card-metrics {
  display: flex;
  gap: 6px;
  font-size: 10px;
  white-space: nowrap;
}

.metric-vol {
  color: #909399;
}

/* 成分股 Dialog 样式微调 */
.constituent-dialog :deep(.el-dialog__header) {
  padding-bottom: 12px;
  border-bottom: 1px solid #f0f2f5;
}

.constituent-dialog :deep(.el-dialog__body) {
  padding-top: 16px;
}
</style>
