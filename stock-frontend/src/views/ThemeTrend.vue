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
        <el-button type="primary" @click="fetchData" class="refresh-btn">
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
        <div class="chart-content" ref="scatterChartRef"></div>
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
        <div class="chart-content" ref="lineChartRef">
          <div v-if="selectedSectors.length === 0" class="empty-hint">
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
      
      <el-table :data="filteredTableData" style="width: 100%" row-key="id" v-loading="tableLoading" border>
        <el-table-column type="expand">
          <template #default="props">
            <div class="sub-table-container">
              <el-table :data="props.row.stocks" :border="false" style="width: 100%" class="inner-table">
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
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick, computed, watch } from 'vue'
import { Refresh, InfoFilled } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getThemeTrendScatter, getThemeTrendLine, getThemeTrendTable } from '@/api/themeTrend'

const currentDate = ref('2026-05-06')
const searchKeyword = ref('')
const tableData = ref([])
const tableLoading = ref(false)

const scatterChartRef = ref(null)
const lineChartRef = ref(null)
let scatterChart = null
let lineChart = null

const availableSectors = ref([])
const selectedSectors = ref(['养鸡', '制冷剂', '煤炭', '甲醇'])
const lineData = ref({ dates: [], seriesData: {} })

const filteredTableData = computed(() => {
  if (!searchKeyword.value) return tableData.value
  return tableData.value.filter(item => 
    item.name.includes(searchKeyword.value)
  )
})

const handleSearch = () => {
  // handled by computed property
}

const fetchData = async () => {
  tableLoading.value = true
  try {
    const [scatterRes, lineRes, tableRes] = await Promise.all([
      getThemeTrendScatter(currentDate.value),
      getThemeTrendLine(),
      getThemeTrendTable(currentDate.value)
    ])

    if (scatterRes.code === 200) {
      renderScatterChart(scatterRes.data)
    }

    if (lineRes.code === 200) {
      lineData.value = lineRes.data
      availableSectors.value = lineRes.data.sectors
      renderLineChart()
    }

    if (tableRes.code === 200) {
      tableData.value = tableRes.data
    }
  } catch (error) {
    console.error('Fetch data failed:', error)
  } finally {
    tableLoading.value = false
  }
}

const handleSectorSelect = () => {
  renderLineChart()
}

const renderScatterChart = (data) => {
  if (!scatterChartRef.value) return
  if (!scatterChart) {
    scatterChart = echarts.init(scatterChartRef.value)
  }

  const seriesData = data.map(item => ({
    name: item.name,
    value: [item.x, item.y],
    itemStyle: {
      color: item.isPositive ? '#f56c6c' : '#20c997' // Red for positive, Green for negative based on requirements
    }
  }))

  const option = {
    tooltip: {
      trigger: 'item',
      formatter: function (params) {
        return `${params.data.name}<br/>20日总涨幅: ${params.value[0]}%<br/>年化波动率: ${params.value[1]}%`
      }
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '10%',
      top: '10%',
      containLabel: true
    },
    xAxis: {
      type: 'value',
      min: -40,
      max: 40,
      interval: 20,
      axisLabel: {
        formatter: '{value}%',
        color: '#666',
        fontSize: 14
      },
      splitLine: {
        lineStyle: {
          type: 'dashed',
          color: '#eee'
        }
      },
      axisLine: { show: false },
      axisTick: { show: false }
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: 80,
      interval: 20,
      axisLabel: {
        formatter: '{value}%',
        color: '#666',
        fontSize: 14
      },
      splitLine: {
        lineStyle: {
          type: 'dashed',
          color: '#eee'
        }
      },
      axisLine: { show: false },
      axisTick: { show: false }
    },
    series: [
      {
        type: 'scatter',
        symbolSize: 12,
        data: seriesData,
        label: {
          show: true,
          formatter: function(params) {
            // Show label for specific items based on their names to match the screenshot
            if (['黄金', '白银'].includes(params.data.name)) {
              return params.data.name
            }
            return ''
          },
          position: 'top',
          color: '#666'
        }
      }
    ]
  }

  scatterChart.setOption(option)
}

const renderLineChart = () => {
  if (!lineChartRef.value) return
  if (selectedSectors.value.length === 0) {
    if (lineChart) {
      lineChart.clear()
    }
    return
  }
  
  if (!lineChart) {
    lineChart = echarts.init(lineChartRef.value)
  }

  const series = selectedSectors.value.map(sector => ({
    name: sector,
    type: 'line',
    smooth: true,
    symbol: 'none',
    data: lineData.value.seriesData[sector]
  }))

  const option = {
    tooltip: {
      trigger: 'axis'
    },
    legend: {
      data: selectedSectors.value,
      bottom: 0,
      icon: 'rect',
      itemWidth: 12,
      itemHeight: 12
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '10%',
      top: '5%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: lineData.value.dates,
      axisLabel: {
        color: '#999',
        formatter: (value) => {
          // just show month-day
          return value.substring(5)
        }
      },
      axisLine: {
        lineStyle: {
          color: '#eee'
        }
      },
      splitLine: {
        show: true,
        lineStyle: {
          type: 'dashed',
          color: '#eee'
        }
      }
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: 140,
      interval: 35,
      axisLabel: {
        color: '#999'
      },
      splitLine: {
        lineStyle: {
          type: 'dashed',
          color: '#eee'
        }
      }
    },
    series: series
  }

  lineChart.setOption(option)
}

onMounted(() => {
  fetchData()
  window.addEventListener('resize', handleResize)
})

const handleResize = () => {
  if (scatterChart) scatterChart.resize()
  if (lineChart) lineChart.resize()
}
</script>

<style scoped lang="scss">
.theme-trend-page {
  padding: 16px;
  background-color: #f5f7fa;
  min-height: 100vh;
}

.header-actions {
  background: #fff;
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
      font-size: 14px;
      color: #606266;
    }

    .date-picker {
      width: 140px;
    }

    .refresh-btn {
      background-color: #1890ff;
      border-color: #1890ff;
    }

    .query-date {
      font-size: 13px;
      margin-left: 16px;
    }
  }
}

.charts-row {
  display: flex;
  gap: 16px;
  margin-bottom: 16px;
  height: 400px;

  .chart-card {
    background: #fff;
    border-radius: 8px;
    padding: 16px;
    flex: 1;
    display: flex;
    flex-direction: column;
    position: relative;
    box-shadow: 0 1px 4px rgba(0,0,0,0.05);
    width: 0; // Fix flex bug with echarts

    .card-header {
      font-size: 15px;
      font-weight: 500;
      color: #333;
      margin-bottom: 16px;
      display: flex;
      align-items: center;
      justify-content: center;
      
      &.center {
        text-align: center;
      }

      .info-icon {
        margin-left: 4px;
        color: #909399;
        cursor: pointer;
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

    .chart-content {
      flex: 1;
      width: 100%;
      position: relative;

      .empty-hint {
        position: absolute;
        top: 50%;
        left: 50%;
        transform: translate(-50%, -50%);
        color: #909399;
        font-size: 14px;
      }
    }

    .axis-label {
      position: absolute;
      font-size: 12px;
      color: #909399;
      
      &.y-axis {
        top: 50px;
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
  background: #fff;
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
      font-size: 14px;
    }
  }

  .text-blue {
    color: #1890ff;
  }
  
  .font-bold {
    font-weight: bold;
  }

  .sub-table-container {
    padding: 10px 20px;
    background-color: #fafafa;
    
    .inner-table {
      background-color: transparent;
      
      :deep(th.el-table__cell) {
        background-color: transparent;
      }
    }
  }
}

.text-muted {
  color: #909399;
}
</style>
