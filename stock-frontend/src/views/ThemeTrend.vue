<template>
  <div class="theme-trend-page custom-container">
    <!-- 顶部操作栏 -->
    <div class="header-actions">
      <div class="action-left">
        <span class="label">截止日期</span>
        <el-date-picker
          v-model="currentDate"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          class="date-picker"
          @change="fetchData"
        />
        <el-button type="primary" @click="fetchData" class="refresh-btn" :loading="scatterLoading || tableLoading">
          <el-icon><Refresh /></el-icon> 拉取排行并分析
        </el-button>
        <span class="query-date text-muted">查询日期: {{ currentDate }}</span>
      </div>
    </div>

    <!-- 图表区 -->
    <div class="charts-row">
      <!-- 左侧散点图 -->
      <div class="chart-card scatter-card">
        <div class="card-header">
          板块波动率散点图（20日涨幅 × 年化波动率）
          <el-tooltip content="X轴为20日总涨幅，Y轴为年化波动率" placement="top">
            <el-icon class="info-icon"><InfoFilled /></el-icon>
          </el-tooltip>
        </div>
        <div class="axis-label y-axis">年化波动率(%)</div>
        <div class="chart-content-wrap" v-loading="scatterLoading">
          <div ref="scatterChartRef" class="echart-canvas"></div>
        </div>
        <div class="axis-label x-axis">20日总涨幅(%)</div>
      </div>

      <!-- 右侧折线图 -->
      <div class="chart-card line-card">
        <div class="card-header center">
          板块指数走势对比（归一化到起点=100）
        </div>
        <div class="multi-select-container">
          <el-select
            v-model="selectedSectors"
            multiple
            collapse-tags
            collapse-tags-tooltip
            placeholder="选择要对比的模块（最多10个）"
            :max-collapse-tags="4"
            @change="handleSectorSelect"
            class="sector-select"
            :loading="sectorsLoading"
          >
            <el-option
              v-for="item in availableSectors"
              :key="item"
              :label="item"
              :value="item"
              :disabled="selectedSectors.length >= 10 && !selectedSectors.includes(item)"
            />
          </el-select>
        </div>
        <div class="axis-label y-axis">归一化指数</div>
        <div class="chart-content-wrap" v-loading="lineLoading">
          <div ref="lineChartRef" class="echart-canvas"></div>
          <div v-if="selectedSectors.length === 0 && !lineLoading" class="empty-hint">
            分析完成后，在此多选板块即可绘制走势（各线独立以第一根 K 线为 100 归一化）。
          </div>
        </div>
      </div>
    </div>

    <!-- 数据表格区 -->
    <div class="table-card">
      <div class="table-toolbar">
        <el-input v-model="searchKeyword" placeholder="输入搜索板块" class="search-input" clearable @input="handleSearch" />
        <el-button type="primary" @click="handleSearch">搜索</el-button>
        <span class="table-count text-muted">当前 {{ filteredTableData.length }} / {{ tableData.length }}</span>
      </div>
      
      <el-table 
        :data="pagedTableData" 
        style="width: 100%" 
        row-key="sectorCode" 
        v-loading="tableLoading" 
        border
        @expand-change="handleExpandChange"
      >
        <el-table-column type="expand">
          <template #default="props">
            <div class="sub-table-container" v-loading="props.row._stocksLoading">
              <el-table :data="props.row.stocks || []" :border="false" style="width: 100%" class="inner-table">
                <el-table-column prop="code" label="股票代码" width="100" class-name="text-blue" />
                <el-table-column prop="name" label="股票名称" width="120" class-name="text-blue" />
                <el-table-column prop="price" label="最新价" width="100" />
                <el-table-column prop="turnoverRate" label="换手率" width="100" />
                <el-table-column prop="floatMarketCap" label="流通市值" width="120" />
                <el-table-column prop="totalMarketCap" label="总市值" width="120" />
                <el-table-column prop="twentyDayIncrease" label="20日涨幅%" width="120" />
                <el-table-column prop="annualVolatility" label="年化波动率%" width="120" />
                <el-table-column prop="dailyChange" label="当日涨跌" width="100" />
                <el-table-column prop="desc" label="个股描述" show-overflow-tooltip />
              </el-table>
              <div v-if="!props.row.stocks || props.row.stocks.length === 0" class="empty-hint" style="padding: 20px; text-align: center;">
                点击展开后加载成分股数据...
              </div>
            </div>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="板块名称" class-name="text-blue font-bold" />
        <el-table-column prop="coreIncrease" label="核心涨幅%" align="center" />
        <el-table-column prop="twentyDayIncrease" label="20日总涨幅%" align="center" />
        <el-table-column prop="annualVolatility" label="年化波动率%" align="center" />
        <el-table-column prop="rangeIncrease" label="区间总涨幅%" align="center" />
        <el-table-column prop="rangeVolatility" label="区间年化波动率%" align="center" />
        <el-table-column prop="rangeDays" label="区间天数" align="center" />
      </el-table>

      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          :total="filteredTableData.length"
          @size-change="handleSizeChange"
          @current-change="handlePageChange"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick, computed, onBeforeUnmount, watch } from 'vue'
import { Refresh, InfoFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import { getChartTheme, chartXAxis, chartYAxis, chartTooltip, chartLegend, onChartThemeChange } from '@/utils/chartTheme'
import { 
  getThemeTrendScatter, 
  getThemeTrendLine, 
  getThemeTrendTable, 
  getThemeTrendStocks, 
  getThemeTrendSectors 
} from '@/api/themeTrend'

const currentDate = ref(new Date().toISOString().split('T')[0])
const searchKeyword = ref('')
const tableData = ref([])
const tableLoading = ref(false)
const scatterLoading = ref(false)
const lineLoading = ref(false)
const sectorsLoading = ref(false)

// 分页状态
const currentPage = ref(1)
const pageSize = ref(10)

const scatterChartRef = ref(null)
const lineChartRef = ref(null)
let scatterChart = null
let lineChart = null
let resizeObserver = null
let removeThemeListener = null
let scatterDataCache = []

const availableSectors = ref([])
const selectedSectors = ref([])
const lineData = ref({ dates: [], seriesData: {} })

// 记录已加载成分股的板块代码
const loadedStocksMap = ref({})

const filteredTableData = computed(() => {
  if (!searchKeyword.value) return tableData.value
  return tableData.value.filter(item =>
    item.name.includes(searchKeyword.value)
  )
})

// 分页后的表格数据
const pagedTableData = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  const end = start + pageSize.value
  return filteredTableData.value.slice(start, end)
})

const handleSearch = () => {
  currentPage.value = 1
}

const handlePageChange = (page) => {
  currentPage.value = page
}

const handleSizeChange = (size) => {
  pageSize.value = size
  currentPage.value = 1
}

const fetchData = async () => {
  scatterLoading.value = true
  tableLoading.value = true
  
  try {
    // 并行获取散点图和表格数据（两者数据源相同，后端会并发拉取）
    const [scatterRes, tableRes] = await Promise.all([
      getThemeTrendScatter(currentDate.value),
      getThemeTrendTable(currentDate.value)
    ])

    // 处理散点图数据
    if (scatterRes.success && scatterRes.data) {
      scatterDataCache = scatterRes.data.data || []
      await renderScatterChart(scatterDataCache)
    }

    // 处理表格数据
    if (tableRes.success && tableRes.data) {
      tableData.value = (tableRes.data.data || []).map(item => ({
        ...item,
        stocks: [],
        _stocksLoading: false
      }))
    }

    // 获取可用板块列表（供折线图多选框使用）
    sectorsLoading.value = true
    const sectorsRes = await getThemeTrendSectors()
    if (sectorsRes.success && sectorsRes.data) {
      availableSectors.value = sectorsRes.data
    }
    sectorsLoading.value = false

  } catch (error) {
    console.error('Fetch data failed:', error)
    ElMessage.error('数据加载失败，请稍后重试')
  } finally {
    scatterLoading.value = false
    tableLoading.value = false
  }
}

// 折线图板块选择变化时，按需加载数据
const handleSectorSelect = async () => {
  if (selectedSectors.value.length === 0) {
    if (lineChart) {
      lineChart.clear()
    }
    return
  }

  lineLoading.value = true
  try {
    // 计算日期范围：最近6个月
    const endDate = currentDate.value
    const startDate = new Date(new Date(endDate).getTime() - 180 * 24 * 3600 * 1000)
      .toISOString().split('T')[0]

    const lineRes = await getThemeTrendLine(selectedSectors.value, startDate, endDate)
    if (lineRes.success && lineRes.data) {
      lineData.value = lineRes.data
      await renderLineChart()
    }
  } catch (error) {
    console.error('Fetch line data failed:', error)
    ElMessage.error('折线图数据加载失败')
  } finally {
    lineLoading.value = false
  }
}

// 表格展开行：懒加载成分股
const handleExpandChange = async (row, expandedRows) => {
  // 如果已加载过，不再重复请求
  if (loadedStocksMap.value[row.sectorCode]) return
  if (!expandedRows.includes(row)) return

  row._stocksLoading = true
  try {
    const stocksRes = await getThemeTrendStocks(row.sectorCode)
    if (stocksRes.success && stocksRes.data) {
      row.stocks = stocksRes.data.data || []
      loadedStocksMap.value[row.sectorCode] = true
    }
  } catch (error) {
    console.error(`Fetch stocks for ${row.sectorCode} failed:`, error)
  } finally {
    row._stocksLoading = false
  }
}

const ensureScatterChart = () => {
  if (!scatterChartRef.value) return false
  if (!scatterChart) {
    scatterChart = echarts.init(scatterChartRef.value)
  }
  return true
}

const ensureLineChart = () => {
  if (!lineChartRef.value) return false
  if (!lineChart) {
    lineChart = echarts.init(lineChartRef.value)
  }
  return true
}

const resizeCharts = () => {
  if (scatterChart && scatterChartRef.value) {
    const { clientWidth, clientHeight } = scatterChartRef.value
    if (clientWidth > 0 && clientHeight > 0) {
      scatterChart.resize({ width: clientWidth, height: clientHeight })
    }
  }
  if (lineChart && lineChartRef.value) {
    const { clientWidth, clientHeight } = lineChartRef.value
    if (clientWidth > 0 && clientHeight > 0) {
      lineChart.resize({ width: clientWidth, height: clientHeight })
    }
  }
}

const renderScatterChart = async (data) => {
  await nextTick()
  if (!ensureScatterChart()) return

  if (!data || data.length === 0) {
    scatterChart.clear()
    return
  }

  const t = getChartTheme()
  const xValues = data.map(d => Number(d.x)).filter(Number.isFinite)
  const yValues = data.map(d => Number(d.y)).filter(Number.isFinite)
  if (!xValues.length || !yValues.length) {
    scatterChart.clear()
    return
  }

  const xMin = Math.floor(Math.min(...xValues) / 10) * 10 - 10
  const xMax = Math.ceil(Math.max(...xValues) / 10) * 10 + 10
  const yMax = Math.ceil(Math.max(...yValues) / 20) * 20 + 20

  const seriesData = data.map(item => ({
    name: item.name,
    value: [item.x, item.y],
    itemStyle: {
      color: item.isPositive ? '#f56c6c' : '#20c997'
    }
  }))

  scatterChart.setOption({
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'item',
      backgroundColor: t.backgroundColor,
      borderColor: t.axisLineColor,
      textStyle: { color: t.textColor },
      formatter: (params) => `${params.data.name}<br/>20日总涨幅: ${params.value[0]}%<br/>年化波动率: ${params.value[1]}%`
    },
    grid: {
      left: '8%',
      right: '5%',
      bottom: '12%',
      top: '12%',
      containLabel: true
    },
    xAxis: {
      type: 'value',
      min: xMin,
      max: xMax,
      axisLabel: { formatter: '{value}%', fontSize: 13, color: t.textColor },
      splitLine: { lineStyle: { type: 'dashed', color: t.splitLineColor } },
      axisLine: { show: false },
      axisTick: { show: false }
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: yMax,
      axisLabel: { formatter: '{value}%', fontSize: 13, color: t.textColor },
      splitLine: { lineStyle: { type: 'dashed', color: t.splitLineColor } },
      axisLine: { show: false },
      axisTick: { show: false }
    },
    series: [{
      type: 'scatter',
      symbolSize: 14,
      data: seriesData,
      label: {
        show: true,
        formatter: (params) => {
          if (Math.abs(params.value[0]) > 15 || params.value[1] > 50) {
            return params.data.name
          }
          return ''
        },
        position: 'top',
        color: t.textColor,
        fontSize: 12
      }
    }]
  }, true)

  await nextTick()
  requestAnimationFrame(() => {
    resizeCharts()
    requestAnimationFrame(resizeCharts)
  })
}

const renderLineChart = async () => {
  await nextTick()
  if (!ensureLineChart()) return

  const sectors = lineData.value.sectors || []
  const seriesData = lineData.value.seriesData || {}
  const dates = lineData.value.dates || []

  if (sectors.length === 0 || dates.length === 0) {
    lineChart.clear()
    return
  }

  const t = getChartTheme()
  const allValues = sectors.flatMap(s => seriesData[s] || [])
  const yMin = allValues.length > 0 ? Math.floor(Math.min(...allValues) / 20) * 20 - 10 : 0
  const yMax = allValues.length > 0 ? Math.ceil(Math.max(...allValues) / 20) * 20 + 10 : 200
  const colors = ['#5470c6', '#91cc75', '#fac858', '#ee6666', '#73c0de', '#3ba272', '#fc8452', '#9a60b4', '#ea7ccc', '#48b8d0']

  const series = sectors.map((sector, idx) => ({
    name: sector,
    type: 'line',
    smooth: true,
    symbol: 'none',
    data: seriesData[sector] || [],
    lineStyle: { width: 2 },
    itemStyle: { color: colors[idx % colors.length] }
  }))

  lineChart.setOption({
    tooltip: chartTooltip({ trigger: 'axis' }),
    legend: chartLegend(sectors, { bottom: 0, icon: 'rect', itemWidth: 14, itemHeight: 14 }),
    grid: {
      left: '3%',
      right: '4%',
      bottom: '12%',
      top: '5%',
      containLabel: true
    },
    xAxis: {
      ...chartXAxis({
        type: 'category',
        boundaryGap: false,
        data: dates,
        axisLabel: {
          fontSize: 14,
          formatter: (value) => value.substring(5)
        },
        splitLine: { show: true, lineStyle: { type: 'dashed', color: t.splitLineColor } }
      })
    },
    yAxis: {
      ...chartYAxis({
        type: 'value',
        min: yMin,
        max: yMax
      })
    },
    series
  }, true)

  lineChart.off('legendselectchanged')
  lineChart.on('legendselectchanged', () => {
    const opt = lineChart.getOption()
    const visibleSeries = (opt.series || []).filter(s => {
      const name = s.name
      const legend = opt.legend && opt.legend[0]
      const selected = legend && legend.selected ? legend.selected[name] : true
      return selected !== false && s.data && s.data.length > 0
    })
    if (visibleSeries.length === 0) return

    let minVal = Infinity
    let maxVal = -Infinity
    visibleSeries.forEach(s => {
      const vals = (s.data || []).filter(v => v != null && !isNaN(Number(v))).map(Number)
      if (vals.length > 0) {
        minVal = Math.min(minVal, ...vals)
        maxVal = Math.max(maxVal, ...vals)
      }
    })
    if (!isFinite(minVal) || !isFinite(maxVal)) return

    const range = maxVal - minVal || 1
    const padding = range * 0.08
    lineChart.setOption({ yAxis: { min: minVal - padding, max: maxVal + padding } })
  })

  requestAnimationFrame(() => {
    resizeCharts()
    requestAnimationFrame(resizeCharts)
  })
}

watch(() => scatterLoading.value, async (loading) => {
  if (!loading && scatterDataCache.length > 0) {
    await renderScatterChart(scatterDataCache)
  }
})

watch(() => lineLoading.value, async (loading) => {
  if (!loading && selectedSectors.value.length > 0) {
    await renderLineChart()
  }
})

onMounted(() => {
  fetchData()
  window.addEventListener('resize', handleResize)
  removeThemeListener = onChartThemeChange(async () => {
    await renderScatterChart(scatterDataCache)
    if (selectedSectors.value.length > 0) {
      await renderLineChart()
    }
  })

  resizeObserver = new ResizeObserver(() => {
    resizeCharts()
  })
  nextTick(() => {
    if (scatterChartRef.value) resizeObserver.observe(scatterChartRef.value)
    if (lineChartRef.value) resizeObserver.observe(lineChartRef.value)
  })
})

onBeforeUnmount(() => {
  removeThemeListener?.()
  resizeObserver?.disconnect()
  window.removeEventListener('resize', handleResize)
  if (scatterChart) {
    scatterChart.dispose()
    scatterChart = null
  }
  if (lineChart) {
    lineChart.dispose()
    lineChart = null
  }
})

const handleResize = () => {
  resizeCharts()
}
</script>

<style scoped lang="scss">
.theme-trend-page {
  padding: 16px;
  background-color: var(--page-bg-color);
  min-height: 100vh;
}

.header-actions {
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  padding: 16px 20px;
  border-radius: 8px;
  margin-bottom: 16px;
  display: flex;
  align-items: center;
  box-shadow: 0 1px 4px rgba(0,0,0,0.05);

  .action-left {
    display: flex;
    align-items: center;
    gap: 12px;

    .label {
      font-size: 16px;
      color: var(--text-color-regular);
      font-weight: 500;
    }

    .date-picker {
      width: 140px;
    }

    .refresh-btn {
      background-color: #1890ff;
      border-color: #1890ff;
    }

    .query-date {
      font-size: 15px;
      margin-left: 16px;
    }
  }
}

.charts-row {
  display: flex;
  gap: 16px;
  margin-bottom: 16px;
  height: 420px;

  .chart-card {
    background: var(--capital-surface-bg);
    border: 1px solid var(--border-color-lighter);
    border-radius: 8px;
    padding: 16px;
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    position: relative;
    box-shadow: 0 1px 4px rgba(0,0,0,0.05);

    .card-header {
      font-size: 18px;
      font-weight: 600;
      color: var(--text-color-primary);
      margin-bottom: 16px;
      display: flex;
      align-items: center;
      justify-content: center;
      
      &.center {
        text-align: center;
      }

      .info-icon {
        margin-left: 6px;
        color: var(--text-color-secondary);
        cursor: pointer;
        font-size: 16px;
      }
    }

    .multi-select-container {
      display: flex;
      justify-content: center;
      margin-bottom: 10px;
      z-index: 10;
      
      .sector-select {
        width: 60%;
      }
    }

    .chart-content-wrap {
      flex: 1;
      width: 100%;
      position: relative;
      min-height: 300px;
    }

    .echart-canvas {
      width: 100%;
      height: 300px;
      min-height: 300px;
    }

    .empty-hint {
      position: absolute;
      top: 50%;
      left: 50%;
      transform: translate(-50%, -50%);
      color: var(--text-color-secondary);
      font-size: 16px;
      pointer-events: none;
      z-index: 1;
    }

    .axis-label {
      position: absolute;
      font-size: 14px;
      color: var(--text-color-secondary);
      
      &.y-axis {
        top: 52px;
        left: 20px;
      }
      
      &.x-axis {
        bottom: 10px;
        left: 50%;
        transform: translateX(-50%);
      }
    }
  }
}

.table-card {
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.05);

  .table-toolbar {
    display: flex;
    align-items: center;
    margin-bottom: 16px;
    gap: 12px;

    .search-input {
      width: 200px;
    }

    .table-count {
      margin-left: 12px;
      font-size: 16px;
    }
  }

  .text-blue {
    color: #1890ff;
  }
  
  .font-bold {
    font-weight: bold;
  }

  :deep(.el-table) {
    font-size: 15px;
  }

  :deep(.el-table th.el-table__cell) {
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

  :deep(.el-table--border .el-table__cell) {
    padding: 14px 0;
  }

  .sub-table-container {
    padding: 10px 20px;
    background-color: var(--dash-box-bg);
    
    .inner-table {
      background-color: transparent;
      
      :deep(th.el-table__cell) {
        background-color: var(--dash-box-hover);
        color: var(--text-color-regular);
      }

      :deep(td.el-table__cell) {
        color: var(--text-color-primary);
      }
    }
  }
}

.pagination-wrapper {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
}

.text-muted {
  color: var(--text-color-secondary);
}
</style>
