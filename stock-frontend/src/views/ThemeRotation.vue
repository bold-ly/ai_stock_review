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
          <span v-if="fundGameData.isMock" class="subtitle text-muted ml-2">（演示数据）</span>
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
        <span class="text-muted">板块数量: {{ fundGameData.sectors?.length || 0 }}（按强度从大到小排序）</span>
        <span class="text-muted">数据点: {{ fundGameData.pointCount || 0 }}</span>
        <span class="text-muted">交易日: {{ fundGameData.tradeDate || latestTradeDate || '--' }}</span>
      </div>
      <div class="chart-wrapper">
        <div class="chart-inner" v-loading="fundGameLoading">
          <SectorFundChart :data="fundGameData" :y-axis-name="fundGameData.yAxisName || '强度'" />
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
            <span class="subtitle text-muted float-right text-sm">点击板块名称查看领涨股，相同板块会高亮显示；双击板块名称可展示涨幅前30个股</span>
          </div>
          <el-table 
            ref="singleDayRankingTableRef"
            :data="rotationRankingData.list" 
            style="width: 100%" 
            v-loading="rankingLoading"
            @cell-click="handleRankingCellClick"
            @cell-dblclick="handleRankingCellDblclick"
            highlight-current-row
            :cell-class-name="getRankingCellClassName"
            class="custom-table"
          >
            <el-table-column prop="rank" label="排名" width="64" align="center" />
            <el-table-column prop="name" :label="singleDayColumnLabel" min-width="150">
              <template #default="scope">
                <div class="sector-name-cell pointer">
                  <div class="sector-name-text">{{ scope.row.name }}</div>
                  <div class="text-muted text-xs">{{ scope.row.code }}</div>
                </div>
              </template>
            </el-table-column>
            <el-table-column prop="mainNetInflow" label="主力净额" align="center" min-width="112" class-name="text-red font-bold" />
            <el-table-column prop="turnover" label="成交额" align="center" min-width="100" class-name="font-bold" />
            <el-table-column prop="largeOrderNetInflow" label="300W大单净额" align="center" min-width="128" class-name="text-red font-bold" />
            <el-table-column prop="increase" label="涨幅" align="center" min-width="96" class-name="text-red font-bold" />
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
            :key="tableHighlightKey"
            :data="rotationRankingData.rows" 
            style="width: 100%" 
            v-loading="rankingLoading"
            @cell-click="handleRankingCellClick"
            @cell-dblclick="handleRankingCellDblclick"
            :cell-class-name="getRankingCellClassName"
            class="custom-table multi-day-table"
          >
            <el-table-column prop="rank" label="排名" width="60" align="center" fixed="left" />
            <el-table-column 
              v-for="date in rotationRankingData.dates" 
              :key="date" 
              :prop="date"
              :label="formatDateLabel(date)" 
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
            :key="`leading-${tableHighlightKey}`"
            :data="leadingStocksData.rows" 
            style="width: 100%" 
            v-loading="leadingLoading"
            @cell-click="handleLeadingCellClick"
            :cell-class-name="getLeadingCellClassName"
            class="custom-table multi-day-table"
          >
            <el-table-column prop="rank" label="排名" width="60" align="center" fixed="left" />
            <el-table-column 
              v-for="date in leadingStocksData.dates" 
              :key="date" 
              :prop="date"
              :label="formatDateLabel(date)" 
              align="center"
              min-width="120"
            >
              <template #default="scope">
                <div class="stock-name-cell pointer" v-if="scope.row[date]">
                  <span class="text-blue">{{ scope.row[date].name }}</span>
                  <span class="text-red ml-1">{{ scope.row[date].increase }}</span>
                </div>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>

    </div>

    <!-- Bottom Charts（仅多日模式展示） -->
    <div class="bottom-charts" v-if="!isSingleDay">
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
  getSectorAppearanceCount,
  getThemeRotationMeta
} from '@/api/themeRotation'

// State
const dateRange = ref('最新日期')
const fundGameType = ref('强度')
const selectedSectorName = ref('')
const highlightedSector = ref('')
const highlightedStock = ref('')
const latestTradeDate = ref('')
const dateRangeLabelText = ref('')

let rankingClickTimer = null

// Computed
const isSingleDay = computed(() => dateRange.value === '最新日期')
const dateRangeLabel = computed(() => {
  if (dateRangeLabelText.value) return dateRangeLabelText.value
  if (isSingleDay.value && latestTradeDate.value) {
    return `${latestTradeDate.value} - ${latestTradeDate.value}`
  }
  if (!isSingleDay.value) return `前 ${dateRange.value}`
  return ''
})
const todayLocalStr = () => {
  const d = new Date()
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}
const singleDayColumnLabel = computed(() => {
  if (!latestTradeDate.value) return '最新'
  if (latestTradeDate.value < todayLocalStr()) {
    return `${latestTradeDate.value}（库内最新）`
  }
  return latestTradeDate.value
})
const tableHighlightKey = computed(() => `${highlightedSector.value}|${highlightedStock.value}`)

// Loading states
const fundGameLoading = ref(false)
const rankingLoading = ref(false)
const leadingLoading = ref(false)
const strengthLoading = ref(false)
const appearanceLoading = ref(false)

// Data
const fundGameData = ref({ times: [], seriesData: {}, sectors: [], pointCount: 0, tradeDate: '', yAxisName: '强度' })
const rotationRankingData = ref({ isSingleDay: true, list: [], dates: [], rows: [] })
const leadingStocksData = ref({ isSingleDay: true, list: [], dates: [], rows: [] })
const strengthVolumeData = ref({ dates: [], strengthData: [], volumeData: [], sectorName: '' })
const appearanceData = ref({ isSingleDay: true, list: [], dates: [], series: [] })

// Refs
const stocksDialogRef = ref(null)
const singleDayRankingTableRef = ref(null)

const formatDateLabel = (dateStr) => {
  if (!dateStr) return ''
  return dateStr.length > 5 ? dateStr.slice(5) : dateStr
}

const resolveSectorFromCell = (row, column) => {
  if (!row || !column?.property || column.property === 'rank') return null
  if (isSingleDay.value && column.property === 'name') {
    return row.name || null
  }
  const cellData = row[column.property]
  return cellData?.name || null
}

const selectSector = async (sectorName, row = null) => {
  if (!sectorName) return
  highlightedSector.value = sectorName
  highlightedStock.value = ''
  selectedSectorName.value = sectorName
  if (isSingleDay.value && row && singleDayRankingTableRef.value) {
    singleDayRankingTableRef.value.setCurrentRow(row)
  }
  const tasks = [fetchLeadingStocks(sectorName)]
  if (!isSingleDay.value) {
    tasks.push(fetchStrengthVolume(sectorName))
  }
  await Promise.all(tasks)
}

// Methods
const handleRefresh = () => {
  fetchData()
}

const fetchFundGameData = async () => {
  if (!isSingleDay.value) return
  fundGameLoading.value = true
  try {
    const res = await getSectorFundGame({
      dateRange: dateRange.value,
      type: fundGameType.value,
      tradeDate: latestTradeDate.value
    })
    if (res.success && res.data) {
      fundGameData.value = res.data
    }
  } catch (error) {
    console.error(error)
  } finally {
    fundGameLoading.value = false
  }
}

const fetchMeta = async () => {
  try {
    const res = await getThemeRotationMeta()
    if (res.success && res.data) {
      latestTradeDate.value = res.data.latestTradeDate || ''
    }
  } catch (error) {
    console.error(error)
  }
}

const fetchRankingData = async () => {
  rankingLoading.value = true
  highlightedSector.value = ''
  highlightedStock.value = ''
  try {
    const res = await getSectorRotationRanking({ dateRange: dateRange.value })
    if (res.success && res.data) {
      rotationRankingData.value = res.data
      if (res.data.dateRangeLabel) {
        dateRangeLabelText.value = res.data.dateRangeLabel
      }
      if (res.data.tradeDate) {
        latestTradeDate.value = res.data.tradeDate
      }

      let defaultSector = ''
      if (res.data.isSingleDay && res.data.list?.length > 0) {
        defaultSector = res.data.list[0].name
      } else if (!res.data.isSingleDay && res.data.rows?.length > 0 && res.data.dates?.length > 0) {
        const firstDate = res.data.dates[0]
        if (res.data.rows[0][firstDate]) {
          defaultSector = res.data.rows[0][firstDate].name
        }
      }

      if (defaultSector) {
        await selectSector(defaultSector, res.data.isSingleDay ? res.data.list?.[0] : null)
      }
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
    if (res.success && res.data) {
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
    if (res.success && res.data) {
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
    if (res.success && res.data) {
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
  } else {
    fetchAppearanceCount()
  }
  fetchRankingData()
}

// 轮动表：单击板块查看领涨股，双击展示涨幅前30个股
const handleRankingCellClick = (row, column) => {
  const sectorName = resolveSectorFromCell(row, column)
  if (!sectorName) return

  if (rankingClickTimer) clearTimeout(rankingClickTimer)
  rankingClickTimer = setTimeout(() => {
    rankingClickTimer = null
    selectSector(sectorName, row)
  }, 220)
}

const handleRankingCellDblclick = (row, column) => {
  if (rankingClickTimer) {
    clearTimeout(rankingClickTimer)
    rankingClickTimer = null
  }
  const sectorName = resolveSectorFromCell(row, column)
  if (sectorName && stocksDialogRef.value) {
    stocksDialogRef.value.open(sectorName)
  }
}

const getRankingCellClassName = ({ row, column }) => {
  if (column.property === 'rank') return ''
  const sectorName = resolveSectorFromCell(row, column)
  if (!sectorName || !highlightedSector.value) return ''
  if (sectorName === highlightedSector.value) {
    return 'highlight-cell'
  }
  return ''
}

// 领涨股表：单击高亮相同个股
const handleLeadingCellClick = (row, column) => {
  if (column.property === 'rank') return
  const cellData = row[column.property]
  if (cellData?.name) {
    highlightedStock.value = cellData.name
  }
}

const getLeadingCellClassName = ({ row, column }) => {
  if (column.property === 'rank') return ''
  const cellData = row[column.property]
  if (cellData?.name && cellData.name === highlightedStock.value && highlightedStock.value) {
    return 'highlight-cell highlight-stock'
  }
  return ''
}

onMounted(async () => {
  await fetchMeta()
  fetchData()
})
</script>

<style scoped lang="scss">
.theme-rotation-page {
  flex-shrink: 0;
  min-height: auto;
  padding: 24px;
  padding-bottom: 32px;
  background-color: var(--page-bg-color);
  display: flex;
  flex-direction: column;
  gap: 20px;
  box-sizing: border-box;
}

.header-actions,
.filter-card,
.chart-card {
  flex-shrink: 0;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

.header-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 18px 22px;
  margin-bottom: 0;
  position: relative;

  .title-with-icon {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 100%;
    
    .text-lg {
      font-size: var(--dash-card-title);
      font-weight: 700;
      color: var(--text-color-primary);
    }
    .text-blue {
      color: var(--dash-link);
    }
  }

  .refresh-btn {
    position: absolute;
    right: 22px;
    background: var(--dash-link);
    border-color: var(--dash-link);
    color: #fff;
    font-weight: 600;
    font-size: var(--dash-content-sm);
  }
}

.filter-card {
  padding: 16px 22px;
  margin-bottom: 0;

  .filter-row {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px;
  }

  .filter-desc {
    font-size: var(--dash-content-sm);
    font-weight: 600;
    color: var(--dash-text-label);
    display: flex;
    align-items: center;
  }

  :deep(.el-radio-button__inner) {
    font-size: var(--dash-content-sm);
    font-weight: 600;
    color: var(--text-color-primary);
  }
}

.chart-card {
  padding: 18px 22px;
  margin-bottom: 0;
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.25),
    0 2px 16px rgba(59, 113, 255, 0.18);

  .card-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 12px;
      padding-bottom: 12px;
      border-bottom: 3px solid transparent;
      border-image: var(--dash-section-header-line) 1;

      .title {
        font-size: var(--dash-card-title);
        font-weight: 700;
        color: var(--text-color-primary);
      }
      
      .type-select {
        width: 140px;
      }
  }

  .chart-info {
    display: flex;
    justify-content: space-between;
    font-size: var(--dash-content-sm);
    font-weight: 600;
    margin-bottom: 10px;
    padding: 0 10px;
    color: var(--dash-text-label);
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
  margin-bottom: 0;
  padding: 20px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.tables-row.single-day {
  display: flex;
  gap: 20px;

  .table-card {
    flex-shrink: 0;
    border: 3px solid var(--dash-grid-border-accent);
    border-radius: 8px;
    padding: 0;
    box-shadow:
      0 0 0 1px rgba(59, 113, 255, 0.25),
      0 2px 16px rgba(59, 113, 255, 0.18);
    background: var(--card-bg-color);
    overflow: hidden;
    position: relative;

    &.flex-1 {
      flex: 1;
    }
    
    &.flex-3 {
      flex: 3;
    }

    &.flex-3::after {
      content: none;
    }

    .card-header {
      padding: 16px 22px;
      margin-bottom: 0;
      font-size: var(--dash-content);
      font-weight: 700;
      color: var(--text-color-primary);
      
      &.border-bottom {
        border-bottom: 3px solid transparent;
        border-image: var(--dash-section-header-line) 1;
      }
    }

    :deep(.el-table) {
      padding: 0 12px 12px;
    }
  }

  .table-card.flex-3 + .table-card.flex-1 {
    position: relative;

    &::before {
      content: '';
      position: absolute;
      top: 16px;
      left: -11px;
      bottom: 16px;
      width: 3px;
      background: var(--dash-grid-v-line);
      border-radius: 2px;
      pointer-events: none;
      z-index: 2;
    }
  }
}

.tables-stacked.multi-day {
  display: flex;
  flex-direction: column;
  gap: 20px;

  .table-card {
    border: 3px solid var(--dash-grid-border-accent);
    border-radius: 8px;
    padding: 0;
    box-shadow:
      0 0 0 1px rgba(59, 113, 255, 0.25),
      0 2px 16px rgba(59, 113, 255, 0.18);
    background: var(--card-bg-color);
    overflow: hidden;

    .card-header {
      padding: 16px 22px;
      margin-bottom: 0;
      font-size: var(--dash-content);
      font-weight: 700;
      color: var(--text-color-primary);
      
      &.border-bottom {
        border-bottom: 3px solid transparent;
        border-image: var(--dash-section-header-line) 1;
      }
    }

    :deep(.el-table) {
      padding: 0 12px 12px;
    }
  }
}

.leading-stocks-container {
  display: flex;
  flex-direction: column;
}

.leading-stocks-flex {
  display: flex;
  flex-direction: column;
  gap: 14px;
  flex: 1;
  padding: 12px 16px 16px;

  .stock-item {
    display: flex;
    align-items: center;
    background-color: var(--dash-box-bg);
    border: 1px solid var(--dash-grid-border);
    border-radius: 8px;
    padding: 18px 24px;
    transition: all 0.2s;

    &:hover {
      background-color: var(--dash-box-hover);
      border-color: var(--dash-link);
    }

    .stock-rank {
      font-size: var(--dash-content);
      font-weight: 700;
      color: var(--text-color-primary);
      width: 64px;
      flex-shrink: 0;
    }

    .stock-info {
      display: flex;
      justify-content: space-between;
      flex: 1;
      font-size: var(--dash-content);

      .stock-name {
        font-weight: 700;
      }
    }
  }
}

.custom-table {
  font-size: var(--dash-content);

  :deep(.el-table) {
    --el-table-bg-color: var(--card-bg-color);
    --el-table-tr-bg-color: var(--card-bg-color);
    --el-table-header-bg-color: var(--dash-box-bg);
    --el-table-row-hover-bg-color: var(--dash-box-hover);
    --el-table-current-row-bg-color: rgba(59, 113, 255, 0.28);
    --el-table-text-color: var(--text-color-primary);
    --el-table-header-text-color: var(--text-color-primary);
  }

  :deep(.el-table__row) {
    cursor: pointer;
  }
  
  :deep(.el-table__cell) {
    padding: 14px 0;
  }

  :deep(.el-table__header th) {
    font-size: var(--dash-content);
    font-weight: 700;
    background-color: var(--dash-box-bg) !important;
    color: var(--text-color-primary) !important;
  }

  :deep(.el-table td.el-table__cell) {
    color: var(--text-color-primary);
    font-weight: 600;
    background-color: var(--card-bg-color);
  }

  :deep(.el-table--enable-row-hover .el-table__body tr:hover > td.el-table__cell) {
    background-color: var(--dash-box-hover) !important;
    color: var(--text-color-primary) !important;
  }

  :deep(.el-table__body tr.current-row > td.el-table__cell) {
    background-color: rgba(59, 113, 255, 0.28) !important;
    color: var(--text-color-primary) !important;
  }

  :deep(.el-table__body tr:hover > td.el-table__cell .text-red),
  :deep(.el-table__body tr.current-row > td.el-table__cell .text-red) {
    color: #f56c6c !important;
  }

  :deep(.el-table__body tr:hover > td.el-table__cell .text-blue),
  :deep(.el-table__body tr.current-row > td.el-table__cell .text-blue) {
    color: var(--dash-link) !important;
  }

  :deep(.el-table__body tr:hover > td.el-table__cell .text-muted),
  :deep(.el-table__body tr.current-row > td.el-table__cell .text-muted) {
    color: var(--dash-text-label) !important;
  }

  :deep(.el-table__body td.el-table__cell.highlight-cell) {
    background-color: rgba(255, 71, 87, 0.22) !important;
    box-shadow: inset 0 0 0 1px rgba(255, 71, 87, 0.45);
  }
}

.multi-day-table {
  :deep(.el-table__body td.el-table__cell.highlight-cell) {
    background-color: rgba(255, 71, 87, 0.22) !important;
    box-shadow: inset 0 0 0 1px rgba(255, 71, 87, 0.45);
  }

  :deep(.el-table__body td.el-table__cell.highlight-stock) {
    background-color: rgba(59, 113, 255, 0.22) !important;
    box-shadow: inset 0 0 0 1px rgba(59, 113, 255, 0.4);
  }

  :deep(.el-table__cell) {
    transition: background-color 0.2s;
    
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
  font-size: var(--dash-content);
  font-weight: 600;

  .sector-name-text {
    max-width: 100%;
    word-break: break-all;
    line-height: 1.35;
    text-align: center;
  }
}

.stock-name-cell {
  display: flex;
  justify-content: center;
  align-items: center;
  font-size: var(--dash-content);
  font-weight: 600;
}

.font-bold {
  font-weight: 700;
  font-size: var(--dash-content);
}
.text-red {
  color: #f56c6c;
  font-size: var(--dash-content);
  font-weight: 700;
}
.text-blue {
  color: var(--dash-link);
  font-size: var(--dash-content);
  font-weight: 700;
}
.text-muted {
  color: var(--dash-text-label);
  font-weight: 600;
}
.text-sm {
  font-size: var(--dash-content-sm);
}
.text-xs {
  font-size: var(--dash-content-sm);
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
  margin-top: 0;
}
.bottom-charts {
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding: 0;

  .chart-card {
    flex-shrink: 0;
    border: 3px solid var(--dash-grid-border-accent);
    border-radius: 8px;
    padding: 18px 22px;
    margin-bottom: 0;
    background: var(--card-bg-color);
    box-shadow:
      0 0 0 1px rgba(59, 113, 255, 0.25),
      0 2px 16px rgba(59, 113, 255, 0.18);
    overflow: hidden;
  }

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
