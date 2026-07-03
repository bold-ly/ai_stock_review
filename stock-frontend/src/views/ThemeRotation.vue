<template>
  <div class="theme-rotation-page custom-container">
    <!-- Header Actions -->
    <div class="header-actions">
      <div class="title-with-icon">
        <el-icon class="mr-2 text-blue"><Histogram /></el-icon>
        <span class="font-bold text-lg">精选板块轮动</span>
      </div>
      <el-button @click="handleRefresh" class="refresh-btn">
        <el-icon><Refresh /></el-icon> 刷新
      </el-button>
    </div>

    <!-- Date Range Selector -->
    <div class="filter-card">
      <div class="filter-row">
        <el-radio-group v-model="dateRange" @change="fetchData">
          <el-radio-button label="最新日期">最新日期</el-radio-button>
          <el-radio-button label="10日">10日</el-radio-button>
          <el-radio-button label="20日">20日</el-radio-button>
          <el-radio-button label="30日">30日</el-radio-button>
          <el-radio-button label="50日">50日</el-radio-button>
          <el-radio-button label="自定义">自定义</el-radio-button>
        </el-radio-group>
        <div class="filter-desc text-muted ml-4">
          <el-icon class="mr-1"><Calendar /></el-icon>
          选择日期范围 {{ dateRangeLabel }}
          <span class="ml-2">已选择 {{ isSingleDay ? 1 : parseInt(dateRange) }} 个交易日</span>
        </div>
      </div>
    </div>

    <!-- Top Chart: Sector Fund Game (Only in Single Day Mode) -->
    <div class="chart-card" v-if="isSingleDay">
      <div class="card-header">
        <div class="title">
          <span class="font-bold">板块资金博弈</span>
          <span class="subtitle text-muted ml-2">（固定时间轴: 9:25-11:30, 13:00-15:00，每个板块一条曲线）</span>
        </div>
        <div class="actions">
          <el-select v-model="fundGameType" class="type-select" @change="fetchFundGameData">
            <el-option label="强度" value="强度" />
            <el-option label="主力净额" value="主力净额" />
            <el-option label="成交额" value="成交额" />
            <el-option label="300W大单净额" value="300W大单净额" />
            <el-option label="涨幅" value="涨幅" />
          </el-select>
        </div>
      </div>
      <div class="chart-info">
        <span class="text-muted">板块数量: 10（按强度从大到小排序）</span>
        <span class="text-muted">数据点: 276</span>
        <span class="text-muted">时间范围: 09:25-15:00</span>
      </div>
      <div class="chart-wrapper">
        <div class="chart-inner" v-loading="fundGameLoading">
          <SectorFundChart :data="fundGameData" />
        </div>
      </div>
    </div>

    <!-- Middle Tables -->
    <div class="tables-container">
      
      <!-- Single Day Layout (Side by side, but flex row for leading stocks) -->
      <div class="tables-row single-day" v-if="isSingleDay">
        <div class="table-card flex-3">
          <div class="card-header border-bottom">
            <span class="font-bold">精选板块强度轮动</span>
            <span class="subtitle text-muted float-right text-sm">双击板块名称可展示涨幅前30个股</span>
          </div>
          <el-table 
            :data="rotationRankingData.list" 
            style="width: 100%" 
            v-loading="rankingLoading"
            @row-dblclick="handleRowDblclick"
            @row-click="handleRowClick"
            highlight-current-row
            class="custom-table"
          >
            <el-table-column prop="rank" label="排名" width="60" align="center" />
            <el-table-column label="2026-06-02">
              <template #default="scope">
                <div class="sector-name-cell">
                  <div>{{ scope.row.name }}</div>
                  <div class="text-muted text-xs">{{ scope.row.code }}</div>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="mainNetInflow" label="主力净额" align="center" class-name="text-red font-bold" />
            <el-table-column prop="turnover" label="成交额" align="center" class-name="font-bold" />
            <el-table-column prop="largeOrderNetInflow" label="300W大单净额" align="center" class-name="text-red font-bold" />
            <el-table-column prop="increase" label="涨幅" align="center" class-name="text-red font-bold" />
          </el-table>
        </div>

        <div class="table-card flex-1 leading-stocks-container">
          <div class="card-header border-bottom">
            <span class="font-bold">领涨股 - {{ selectedSectorName }}</span>
          </div>
          <!-- Use flex layout to spread the stocks wide -->
          <div class="leading-stocks-flex" v-loading="leadingLoading">
            <div class="stock-item" v-for="stock in leadingStocksData.list" :key="stock.rank">
              <div class="stock-rank">{{ stock.rank }}</div>
              <div class="stock-info">
                <div class="stock-name text-blue">{{ stock.name }}</div>
                <div class="stock-increase text-red">{{ stock.increase }}</div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- Multi Day Layout (Stacked) -->
      <div class="tables-stacked multi-day" v-else>
        <!-- Rotation Ranking Matrix -->
        <div class="table-card">
          <div class="card-header border-bottom">
            <span class="font-bold">精选板块强度轮动</span>
            <span class="subtitle text-muted float-right text-sm">点击板块名称查看领涨股，相同板块会高亮显示；双击板块名称可展示涨幅前30个股</span>
          </div>
          <el-table 
            :data="rotationRankingData.rows" 
            style="width: 100%" 
            v-loading="rankingLoading"
            @cell-click="handleCellClick"
            @cell-dblclick="handleCellDblclick"
            :cell-class-name="getCellClassName"
            class="custom-table multi-day-table"
          >
            <el-table-column prop="rank" label="排名" width="60" align="center" fixed="left" />
            <el-table-column 
              v-for="date in rotationRankingData.dates" 
              :key="date" 
              :label="date" 
              align="center"
              min-width="120"
            >
              <template #default="scope">
                <div class="sector-name-cell pointer" v-if="scope.row[date]">
                  <div>{{ scope.row[date].name }}</div>
                  <div class="text-muted text-xs">{{ scope.row[date].code }}</div>
                </div>
              </template>
            </el-table-column>
          </el-table>
        </div>

        <!-- Leading Stocks Matrix -->
        <div class="table-card mt-4">
          <div class="card-header border-bottom">
            <span class="font-bold">领涨股 - {{ selectedSectorName }}</span>
            <span class="subtitle text-muted float-right text-sm">点击领涨股，相同领涨股会高亮显示</span>
          </div>
          <el-table 
            :data="leadingStocksData.rows" 
            style="width: 100%" 
            v-loading="leadingLoading"
            class="custom-table multi-day-table"
          >
            <el-table-column prop="rank" label="排名" width="60" align="center" fixed="left" />
            <el-table-column 
              v-for="date in leadingStocksData.dates" 
              :key="date" 
              :label="date" 
              align="center"
              min-width="120"
            >
              <template #default="scope">
                <div class="stock-name-cell" v-if="scope.row[date]">
                  <span class="text-blue">{{ scope.row[date].name }}</span>
                  <span class="text-red ml-1">{{ scope.row[date].increase }}</span>
                </div>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>

    </div>

    <!-- Bottom Charts -->
    <div class="bottom-charts">
      <div class="chart-card">
        <div class="chart-wrapper">
          <div class="chart-inner" v-loading="strengthLoading">
            <SectorStrengthVolumeChart :data="strengthVolumeData" :is-single-day="isSingleDay" />
          </div>
        </div>
      </div>
      <div class="chart-card mt-4">
        <div class="chart-wrapper">
          <div class="chart-inner" v-loading="appearanceLoading">
            <SectorAppearanceChart :data="appearanceData" :is-single-day="isSingleDay" />
          </div>
        </div>
      </div>
    </div>

    <!-- Dialog -->
    <SectorStocksDialog ref="stocksDialogRef" />
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { Histogram, Refresh, Calendar } from '@element-plus/icons-vue'
import SectorFundChart from '@/components/theme/SectorFundChart.vue'
import SectorStrengthVolumeChart from '@/components/theme/SectorStrengthVolumeChart.vue'
import SectorAppearanceChart from '@/components/theme/SectorAppearanceChart.vue'
import SectorStocksDialog from '@/components/theme/SectorStocksDialog.vue'

import {
  getSectorFundGame,
  getSectorRotationRanking,
  getSectorLeadingStocks,
  getSectorStrengthVolume,
  getSectorAppearanceCount
} from '@/api/themeRotation'

// State
const dateRange = ref('最新日期')
const fundGameType = ref('强度')
const selectedSectorName = ref('ST板块')
const highlightedSector = ref('')

// Computed
const isSingleDay = computed(() => dateRange.value === '最新日期')
const dateRangeLabel = computed(() => {
  if (isSingleDay.value) return '2026-06-02 - 2026-06-02'
  return `前 ${dateRange.value}`
})

// Loading states
const fundGameLoading = ref(false)
const rankingLoading = ref(false)
const leadingLoading = ref(false)
const strengthLoading = ref(false)
const appearanceLoading = ref(false)

// Data
const fundGameData = ref({ times: [], seriesData: {}, sectors: [] })
const rotationRankingData = ref({ isSingleDay: true, list: [], dates: [], rows: [] })
const leadingStocksData = ref({ isSingleDay: true, list: [], dates: [], rows: [] })
const strengthVolumeData = ref({ dates: [], strengthData: [], volumeData: [], sectorName: '' })
const appearanceData = ref({ isSingleDay: true, list: [], dates: [], series: [] })

// Refs
const stocksDialogRef = ref(null)

// Methods
const handleRefresh = () => {
  fetchData()
}

const fetchFundGameData = async () => {
  if (!isSingleDay.value) return
  fundGameLoading.value = true
  try {
    const res = await getSectorFundGame({ dateRange: dateRange.value, type: fundGameType.value })
    if (res.code === 200) {
      fundGameData.value = res.data
    }
  } catch (error) {
    console.error(error)
  } finally {
    fundGameLoading.value = false
  }
}

const fetchRankingData = async () => {
  rankingLoading.value = true
  highlightedSector.value = '' // Reset highlight on range change
  try {
    const res = await getSectorRotationRanking({ dateRange: dateRange.value })
    if (res.code === 200) {
      rotationRankingData.value = res.data
      
      // Select default sector based on mode
      let defaultSector = 'ST板块'
      if (res.data.isSingleDay && res.data.list.length > 0) {
        defaultSector = res.data.list[0].name
      } else if (!res.data.isSingleDay && res.data.rows.length > 0 && res.data.dates.length > 0) {
        const firstDate = res.data.dates[0]
        if (res.data.rows[0][firstDate]) {
          defaultSector = res.data.rows[0][firstDate].name
        }
      }
      
      selectedSectorName.value = defaultSector
      fetchLeadingStocks(defaultSector)
      fetchStrengthVolume(defaultSector)
    }
  } catch (error) {
    console.error(error)
  } finally {
    rankingLoading.value = false
  }
}

const fetchLeadingStocks = async (sectorName) => {
  leadingLoading.value = true
  try {
    const res = await getSectorLeadingStocks({ sectorName, dateRange: dateRange.value })
    if (res.code === 200) {
      leadingStocksData.value = res.data
    }
  } catch (error) {
    console.error(error)
  } finally {
    leadingLoading.value = false
  }
}

const fetchStrengthVolume = async (sectorName) => {
  strengthLoading.value = true
  try {
    const res = await getSectorStrengthVolume({ sectorName, dateRange: dateRange.value })
    if (res.code === 200) {
      strengthVolumeData.value = res.data
    }
  } catch (error) {
    console.error(error)
  } finally {
    strengthLoading.value = false
  }
}

const fetchAppearanceCount = async () => {
  appearanceLoading.value = true
  try {
    const res = await getSectorAppearanceCount({ dateRange: dateRange.value })
    if (res.code === 200) {
      appearanceData.value = res.data
    }
  } catch (error) {
    console.error(error)
  } finally {
    appearanceLoading.value = false
  }
}

const fetchData = () => {
  if (isSingleDay.value) {
    fetchFundGameData()
  }
  fetchRankingData()
  fetchAppearanceCount()
}

// Single Day Events
const handleRowClick = (row) => {
  selectedSectorName.value = row.name
  fetchLeadingStocks(row.name)
  fetchStrengthVolume(row.name)
}

const handleRowDblclick = (row) => {
  if (stocksDialogRef.value) {
    stocksDialogRef.value.open(row.name)
  }
}

// Multi Day Events
const handleCellClick = (row, column, cell, event) => {
  if (column.property === 'rank') return
  
  const cellData = row[column.property]
  if (cellData && cellData.name) {
    const sectorName = cellData.name
    highlightedSector.value = sectorName
    selectedSectorName.value = sectorName
    fetchLeadingStocks(sectorName)
    fetchStrengthVolume(sectorName)
  }
}

const handleCellDblclick = (row, column, cell, event) => {
  if (column.property === 'rank') return
  
  const cellData = row[column.property]
  if (cellData && cellData.name && stocksDialogRef.value) {
    stocksDialogRef.value.open(cellData.name)
  }
}

const getCellClassName = ({ row, column }) => {
  if (column.property === 'rank') return ''
  const cellData = row[column.property]
  if (cellData && cellData.name === highlightedSector.value && highlightedSector.value !== '') {
    return 'highlight-cell'
  }
  return ''
}

onMounted(() => {
  fetchData()
})
</script>

<style scoped lang="scss">
.theme-rotation-page {
  padding: 16px;
  background-color: var(--page-bg-color);
  min-height: 100vh;
}

.header-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  padding: 16px 20px;
  border-radius: 8px;
  margin-bottom: 16px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.05);
  position: relative;

  .title-with-icon {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 100%;
    
    .text-lg {
      font-size: 22px;
    }
    .text-blue {
      color: #1890ff;
    }
  }

  .refresh-btn {
    position: absolute;
    right: 36px;
  }
}

.filter-card {
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  padding: 16px 20px;
  border-radius: 8px;
  margin-bottom: 16px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.05);

  .filter-row {
    display: flex;
    align-items: center;
  }

  .filter-desc {
    font-size: 15px;
    display: flex;
    align-items: center;
  }
}

.chart-card {
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  padding: 20px;
  border-radius: 8px;
  margin-bottom: 16px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.05);

  .card-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 10px;

      .title {
        font-size: 18px;
        color: var(--text-color-primary);
      }
      
      .type-select {
        width: 120px;
      }
  }

  .chart-info {
    display: flex;
    justify-content: space-between;
    font-size: 14px;
    margin-bottom: 10px;
    padding: 0 10px;
  }

  .chart-wrapper {
    height: 400px;
    min-height: 400px;
    width: 100%;
  }

  .chart-inner {
    width: 100%;
    height: 100%;
    min-height: 360px;
  }
}

.tables-container {
  margin-bottom: 16px;
}

.tables-row.single-day {
  display: flex;
  gap: 16px;

  .table-card {
    background: var(--capital-surface-bg);
    border: 1px solid var(--border-color-lighter);
    border-radius: 8px;
    padding: 20px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.05);

    &.flex-1 {
      flex: 1;
    }
    
    &.flex-3 {
      flex: 3;
    }

    .card-header {
      padding-bottom: 14px;
      margin-bottom: 18px;
      font-size: 17px;
      
      &.border-bottom {
        border-bottom: 1px solid var(--border-color-lighter);
      }
    }
  }
}

.tables-stacked.multi-day {
  display: flex;
  flex-direction: column;

  .table-card {
    background: var(--capital-surface-bg);
    border: 1px solid var(--border-color-lighter);
    border-radius: 8px;
    padding: 20px;
    box-shadow: 0 1px 4px rgba(0,0,0,0.05);

    .card-header {
      padding-bottom: 14px;
      margin-bottom: 18px;
      font-size: 17px;
      
      &.border-bottom {
        border-bottom: 1px solid var(--border-color-lighter);
      }
    }
  }
}

/* Leading Stocks Flex Layout for Single Day */
.leading-stocks-container {
  display: flex;
  flex-direction: column;
}

.leading-stocks-flex {
  display: flex;
  flex-direction: column;
  gap: 14px;
  flex: 1;

  .stock-item {
    display: flex;
    align-items: center;
    background-color: var(--dash-box-bg);
    border: 1px solid var(--border-color-lighter);
    border-radius: 6px;
    padding: 18px 24px;
    transition: all 0.3s;

    &:hover {
      background-color: var(--dash-box-hover);
      border-color: #409eff;
    }

    .stock-rank {
      font-size: 18px;
      font-weight: bold;
      color: var(--text-color-secondary);
      width: 64px;
      flex-shrink: 0;
    }

    .stock-info {
      display: flex;
      justify-content: space-between;
      flex: 1;
      font-size: 18px;

      .stock-name {
        font-weight: bold;
      }
    }
  }
}

.custom-table {
  font-size: 15px;

  :deep(.el-table__row) {
    cursor: pointer;
  }
  
  :deep(.el-table__cell) {
    padding: 14px 0;
  }

  :deep(.el-table__header th) {
    font-size: 15px;
    font-weight: 600;
    background-color: var(--dash-box-bg);
    color: var(--text-color-regular);
  }

  :deep(.el-table td.el-table__cell) {
    color: var(--text-color-primary);
  }

  :deep(.el-table--enable-row-hover .el-table__body tr:hover > td.el-table__cell) {
    background-color: var(--dash-box-hover);
  }
}

.multi-day-table {
  :deep(.el-table__cell) {
    transition: background-color 0.3s;
    
    &.highlight-cell {
      background-color: rgba(64, 158, 255, 0.15) !important;
    }
    
    &:hover {
      background-color: var(--dash-box-hover);
    }
  }
}

.pointer {
  cursor: pointer;
}

.sector-name-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  font-size: 15px;
}

.stock-name-cell {
  display: flex;
  justify-content: center;
  align-items: center;
  font-size: 15px;
}

.font-bold {
  font-weight: bold;
  font-size: 16px;
}
.text-red {
  color: #f56c6c;
  font-size: 15px;
}
.text-blue {
  color: #1890ff;
  font-size: 15px;
}
.text-muted {
  color: var(--text-color-secondary);
}
.text-sm {
  font-size: 16px;
}
.text-xs {
  font-size: 14px;
}
.ml-1 {
  margin-left: 4px;
}
.ml-2 {
  margin-left: 8px;
}
.ml-4 {
  margin-left: 16px;
}
.mr-1 {
  margin-right: 4px;
}
.mr-2 {
  margin-right: 8px;
}
.mt-4 {
  margin-top: 16px;
}
.bottom-charts {
  .chart-wrapper {
    height: 350px;
    min-height: 350px;
    width: 100%;
  }

  .chart-inner {
    width: 100%;
    height: 100%;
    min-height: 320px;
  }
}

.float-right {
  float: right;
}
</style>
