<template>
  <div class="dark-pool-page">
    <header class="page-header">
      <div class="page-header-inner">
        <div class="header-left">
          <h1 class="page-title"><el-icon><TrendCharts /></el-icon>暗盘资金</h1>
          <div class="header-filters">
            <span class="ctrl-label">年份</span>
            <el-input v-model="filters.year" style="width: 80px" size="small" />
            <span class="ctrl-label" style="margin-left: 12px">截止交易日</span>
            <el-date-picker
              v-model="filters.endDate"
              type="date"
              value-format="YYYY-MM-DD"
              format="YYYY-MM-DD"
              size="small"
              :clearable="false"
              class="date-picker-mini"
            />
            <span class="ctrl-label" style="margin-left: 12px">统计天数</span>
            <el-input v-model="filters.days" style="width: 60px" size="small" />
            <span class="ctrl-label">天</span>
            <el-button class="refresh-btn" size="small" @click="() => fetchData(false)" :loading="loading">
              <el-icon><Refresh /></el-icon>刷新
            </el-button>
          </div>
        </div>
      </div>
    </header>

    <div class="main-content">
      <div class="tabs-bar">
        <div 
          class="tab-item" 
          :class="{ active: activeTab === 'stock' }" 
          @click="handleTabChange('stock')"
        >个股</div>
        <div 
          class="tab-item" 
          :class="{ active: activeTab === 'industry' }" 
          @click="handleTabChange('industry')"
        >行业板块</div>
        <div 
          class="tab-item" 
          :class="{ active: activeTab === 'concept' }" 
          @click="handleTabChange('concept')"
        >概念板块</div>
      </div>

      <div class="filter-bar">
        <el-select v-model="filters.type" size="small" style="width: 100px;">
          <el-option label="全部" value="all" />
        </el-select>
        <el-input 
          v-model="filters.keyword" 
          placeholder="代码、名称或题材" 
          size="small" 
          style="width: 200px; margin: 0 10px;"
          @keyup.enter="fetchData"
        />
        <el-button type="primary" size="small" @click="fetchData">
          <el-icon><Search /></el-icon> 筛选
        </el-button>
        <span class="filter-hint">点击表头可排序；筛选请输入关键词后回车或点按钮 占比/TOP15 与下方排行同一交易日</span>
      </div>

      <div class="kpi-panel">
        <div class="kpi-row top-row">
          <div class="kpi-item">
            <div class="kpi-label">累计暗盘资金</div>
            <div class="kpi-value">{{ kpiData.accumulated }}</div>
          </div>
          <div class="kpi-item">
            <div class="kpi-label">{{ kpiData.targetCountLabel }}</div>
            <div class="kpi-value">{{ kpiData.targetCount }}</div>
          </div>
          <div class="kpi-item">
            <div class="kpi-label">TOP3 集中度</div>
            <div class="kpi-value">{{ kpiData.top3Concentration }}</div>
          </div>
          <div class="kpi-item">
            <div class="kpi-label">HHI(分散)</div>
            <div class="kpi-value">{{ kpiData.hhi }}</div>
          </div>
          <div class="kpi-item">
            <div class="kpi-label">{{ kpiData.scannedCountLabel }}</div>
            <div class="kpi-value">{{ kpiData.scannedCount }}</div>
          </div>
          <div class="kpi-item">
            <div class="kpi-label">异动信号(累计)</div>
            <div class="kpi-value">{{ kpiData.abnormalSignal }}</div>
          </div>
        </div>
        <div class="kpi-row bottom-row">
          <div class="kpi-item center">
            <div class="kpi-label">当前页条数</div>
            <div class="kpi-value">{{ kpiData.pageCount }}</div>
          </div>
          <div class="kpi-item center">
            <div class="kpi-label">当前页暗盘资金合计</div>
            <div class="kpi-value">{{ kpiData.pageAccumulated }}</div>
          </div>
          <div class="kpi-item center">
            <div class="kpi-label">当前页主力净流入合计</div>
            <div class="kpi-value">{{ kpiData.pageMainNet }}</div>
          </div>
        </div>
      </div>

      <section class="chart-section full-width">
        <div class="chart-header">
          <h3>{{ timeSeriesTitle }}</h3>
          <div class="header-tag">最新 11:30 · 41 节点 · 共 50 条</div>
        </div>
        <div class="chart-hint">设定: 用户自选>0+早盘流入>5+昨日流入>5 (走弱=较开盘下降最大/涨幅最弱); 其余按最新暗盘资金滚动补齐至50; 搜索命中个股会强制显示曲线 (含排名50开外)</div>
        <div class="chart-controls">
          <el-select v-model="filters.watchList" size="small" placeholder="自选跟踪 (最多 10 个，本地保存)" style="width: 300px">
            <!-- Mock options -->
          </el-select>
        </div>
        <div ref="lineChartRef" class="line-chart"></div>
      </section>

      <div class="charts-row">
        <section class="chart-section half-width">
          <div class="chart-header">
            <h3>{{ pieChartTitle }}</h3>
            <div class="header-tag">{{ filters.endDate }} 与排行同日</div>
          </div>
          <div ref="pieChartRef" class="pie-chart"></div>
        </section>
        
        <section class="chart-section half-width">
          <div class="chart-header">
            <h3>{{ barChartTitle }}</h3>
            <div class="header-tag">{{ filters.endDate }} 与排行同日</div>
          </div>
          <div ref="barChartRef" class="bar-chart"></div>
        </section>
      </div>

      <section class="table-section">
        <div class="chart-header">
          <h3>{{ tableTitle }}</h3>
          <div class="header-tag">{{ filters.endDate }}</div>
        </div>
        
        <!-- 个股表格 -->
        <el-table 
          v-if="activeTab === 'stock'" 
          :data="tableData" 
          style="width: 100%" 
          v-loading="loading"
          class="custom-table"
        >
          <el-table-column prop="rank" label="排名" width="80" align="center" />
          <el-table-column prop="code" label="代码" width="100" />
          <el-table-column label="名称" min-width="250">
            <template #default="scope">
              <div class="name-col">
                <span class="stock-name">{{ scope.row.name }}</span>
                <div class="tags">
                  <span v-for="(tag, idx) in scope.row.tags" :key="idx" class="theme-tag" :class="getThemeTagClass(idx)">
                    {{ tag }}
                  </span>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="price" label="股价" width="100" sortable />
          <el-table-column prop="change" label="涨幅" width="100" sortable>
            <template #default="scope">
              <span :class="getColorClass(scope.row.change)">{{ scope.row.change }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="darkFund" label="暗盘资金" width="120" sortable>
            <template #default="scope">
              <span :class="getColorClass(scope.row.darkFund)">{{ scope.row.darkFund }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="brightFund" label="明盘资金" width="120" sortable>
            <template #default="scope">
              <span :class="getColorClass(scope.row.brightFund)">{{ scope.row.brightFund }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="mainNet" label="主力净流入(含暗盘)" width="160" sortable>
            <template #default="scope">
              <span :class="getColorClass(scope.row.mainNet)">{{ scope.row.mainNet }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="activity" label="暗盘活跃度" width="120" sortable>
            <template #default="scope">
              <span :class="getColorClass(scope.row.activity)">{{ scope.row.activity }}</span>
            </template>
          </el-table-column>
          <el-table-column label="信号" width="100" align="center">
            <template #default="scope">
              <span v-if="scope.row.signal" class="signal-tag">{{ scope.row.signal }}</span>
              <span v-else>-</span>
            </template>
          </el-table-column>
        </el-table>

        <!-- 板块表格 -->
        <el-table 
          v-else 
          :data="tableData" 
          style="width: 100%" 
          v-loading="loading"
          class="custom-table"
        >
          <el-table-column prop="rank" label="排名" width="80" align="center" />
          <el-table-column prop="name" :label="activeTab === 'industry' ? '行业板块' : '概念板块'" min-width="120">
            <template #default="scope">
              <span class="theme-tag type-0">{{ scope.row.name }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="darkFund" label="暗盘资金" width="120" sortable />
          <el-table-column label="占当日暗盘比" width="150" sortable>
            <template #default="scope">
              <div class="ratio-cell">
                <span class="ratio-text">{{ scope.row.darkRatio }}</span>
                <div class="ratio-bar-bg">
                  <div class="ratio-bar-fill" :style="{ width: scope.row.darkRatio }"></div>
                </div>
              </div>
            </template>
          </el-table-column>
          <el-table-column prop="index" label="板块指数" width="120" sortable />
          <el-table-column prop="change" label="涨幅" width="100" sortable>
            <template #default="scope">
              <span :class="getColorClass(scope.row.change)">{{ scope.row.change }}</span>
            </template>
          </el-table-column>
          <el-table-column label="领涨股" min-width="150">
            <template #default="scope">
              <span class="leader-tag">{{ scope.row.leaderName }} {{ scope.row.leaderCode }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="count" label="成分股数" width="100" sortable align="center" />
          <el-table-column prop="leaderRatio" label="龙头占比" width="100" sortable align="center" />
          <el-table-column prop="avgActivity" label="平均活跃度" width="120" sortable align="center" />
          <el-table-column label="异动" width="100" align="center">
            <template #default="scope">
              <span v-if="scope.row.signal !== '-'" class="signal-tag">{{ scope.row.signal }}</span>
              <span v-else>-</span>
            </template>
          </el-table-column>
        </el-table>
      </section>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { TrendCharts, Refresh, Search, Money } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getDarkPoolKpi, getDarkPoolTimeseries, getDarkPoolDistribution, getDarkPoolRankList } from '@/api/darkPool'
import { onChartThemeChange } from '@/utils/chartTheme'
import { useAutoRefresh } from '@/composables/useAutoRefresh'

const activeTab = ref('stock')
const loading = ref(false)

const filters = reactive({
  year: '2026',
  endDate: '2026-08-11',
  days: 1,
  type: 'all',
  keyword: '',
  watchList: ''
})

const kpiData = ref({})
const tableData = ref([])

const lineChartRef = ref(null)
const pieChartRef = ref(null)
const barChartRef = ref(null)
let lineChart = null
let pieChart = null
let barChart = null

// Titles
const timeSeriesTitle = computed(() => {
  if (activeTab.value === 'stock') return '个股暗盘资金分时趋势'
  if (activeTab.value === 'industry') return '行业板块暗盘资金分时趋势'
  return '概念板块暗盘资金分时趋势'
})

const pieChartTitle = computed(() => {
  if (activeTab.value === 'stock') return '个股暗盘占比'
  if (activeTab.value === 'industry') return '行业板块暗盘占比'
  return '概念板块暗盘占比'
})

const barChartTitle = computed(() => {
  if (activeTab.value === 'stock') return '个股暗盘 TOP15'
  if (activeTab.value === 'industry') return '行业板块暗盘 TOP15'
  return '概念板块暗盘 TOP15'
})

const tableTitle = computed(() => {
  if (activeTab.value === 'stock') return '个股暗盘排行'
  if (activeTab.value === 'industry') return '行业板块暗盘统计 (含成分股聚合)'
  return '概念板块暗盘统计 (含成分股聚合)'
})

const handleTabChange = (tab) => {
  if (activeTab.value === tab) return
  activeTab.value = tab
  fetchData()
}

const getColorClass = (valStr) => {
  if (!valStr) return ''
  if (valStr.includes('-')) return 'fall'
  return 'rise'
}

const getThemeTagClass = (idx) => {
  return `type-${idx % 5}`
}

const renderCharts = async (timeseriesData, distributionData) => {
  const isDark = document.documentElement.getAttribute('data-theme') === 'dark'
  const textColor = isDark ? '#E5EAF3' : '#303133'
  const subTextColor = isDark ? '#A3A6AD' : '#909399'
  const splitLineColor = isDark ? '#363637' : '#EBEEF5'
  
  // Line Chart
  if (lineChartRef.value) {
    lineChart = lineChart || echarts.init(lineChartRef.value)
    const seriesOptions = timeseriesData.series.map(s => ({
      name: s.name,
      type: 'line',
      smooth: true,
      showSymbol: false,
      data: s.data,
      endLabel: {
        show: true,
        formatter: '{a} {c}',
        distance: 20
      }
    }))
    
    lineChart.setOption({
      tooltip: { trigger: 'axis' },
      grid: { left: '3%', right: '12%', bottom: '8%', top: '5%', containLabel: true },
      xAxis: { 
        type: 'category', 
        data: timeseriesData.times,
        axisLine: { lineStyle: { color: splitLineColor } },
        axisLabel: { color: subTextColor },
        axisTick: { show: false, alignWithLabel: true, interval: 20 },
      },
      yAxis: { 
        type: 'value',
        splitLine: { lineStyle: { color: splitLineColor, type: 'dashed' } },
        axisLabel: { color: subTextColor }
      },
      series: seriesOptions
    }, true)
  }

  // Pie Chart
  if (pieChartRef.value) {
    pieChart = pieChart || echarts.init(pieChartRef.value)
    pieChart.setOption({
      tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
      legend: { bottom: '5%', left: 'center', textStyle: { color: textColor } },
      series: [
        {
          name: '占比',
          type: 'pie',
          radius: ['40%', '70%'],
          avoidLabelOverlap: false,
          itemStyle: {
            borderRadius: 10,
            borderColor: isDark ? '#141414' : '#fff',
            borderWidth: 2
          },
          label: { show: true, formatter: '{b}' },
          labelLine: { show: true },
          data: distributionData.pieData
        }
      ]
    }, true)
  }

  // Bar Chart
  if (barChartRef.value) {
    barChart = barChart || echarts.init(barChartRef.value)
    barChart.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      grid: { left: '3%', right: '4%', bottom: '5%', top: '5%', containLabel: true },
      xAxis: { 
        type: 'value',
        splitLine: { show: false },
        axisLabel: { color: subTextColor }
      },
      yAxis: { 
        type: 'category', 
        data: distributionData.barData.map(d => d.name),
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { color: textColor }
      },
      series: [
        {
          name: '资金',
          type: 'bar',
          barWidth: '60%',
          itemStyle: { color: '#3B82F6', borderRadius: [0, 4, 4, 0] },
          label: { show: true, position: 'right', color: textColor, formatter: '{c}亿' },
          data: distributionData.barData.map(d => d.value)
        }
      ]
    }, true)
  }
}

const fetchData = async (silent = false) => {
  if (!silent) loading.value = true
  try {
    const params = { type: activeTab.value, date: filters.endDate }
    const [kpi, ts, dist, list] = await Promise.all([
      getDarkPoolKpi(params),
      getDarkPoolTimeseries(params),
      getDarkPoolDistribution(params),
      getDarkPoolRankList(params)
    ])
    
    kpiData.value = kpi
    tableData.value = list
    
    await nextTick()
    renderCharts(ts, dist)
  } catch (e) {
    console.error(e)
  } finally {
    if (!silent) loading.value = false
  }
}

// 接入全局自动刷新心跳调度器
useAutoRefresh('CapitalDarkPool', fetchData)

const resizeCharts = () => {
  lineChart?.resize()
  pieChart?.resize()
  barChart?.resize()
}

onMounted(() => {
  fetchData()
  window.addEventListener('resize', resizeCharts)
  onChartThemeChange(() => {
    fetchData()
  })
})

onUnmounted(() => {
  window.removeEventListener('resize', resizeCharts)
  lineChart?.dispose()
  pieChart?.dispose()
  barChart?.dispose()
})
</script>

<style scoped>
.dark-pool-page {
  display: flex;
  flex-direction: column;
  height: 100%;
  background-color: var(--bg-color-page);
  overflow-y: auto;
}

.page-header {
  background-color: var(--dash-card-bg);
  padding: 16px 24px;
  border-bottom: 1px solid var(--border-color-light);
}

.page-header-inner {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 24px;
}

.page-title {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 8px;
}

.header-filters {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
}

.ctrl-label {
  color: var(--text-color-regular);
}

.main-content {
  padding: 16px 24px;
  flex: 1;
}

.tabs-bar {
  display: flex;
  background-color: var(--dash-box-bg);
  border-radius: 4px;
  overflow: hidden;
  margin-bottom: 16px;
  border: 1px solid var(--border-color-light);
}

.tab-item {
  flex: 1;
  text-align: center;
  padding: 12px 0;
  cursor: pointer;
  color: var(--text-color-regular);
  font-weight: 500;
  border-right: 1px solid var(--border-color-light);
  transition: all 0.3s;
}

.tab-item:last-child {
  border-right: none;
}

.tab-item.active {
  background-color: var(--bg-color-page);
  color: var(--text-color-primary);
  font-weight: 600;
  border-bottom: 2px solid var(--el-color-primary);
}

.filter-bar {
  display: flex;
  align-items: center;
  margin-bottom: 16px;
}

.filter-hint {
  margin-left: 16px;
  font-size: 12px;
  color: var(--text-color-secondary);
}

.kpi-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
  margin-bottom: 24px;
}

.kpi-row {
  display: flex;
  gap: 16px;
}

.kpi-item {
  flex: 1;
  background-color: var(--dash-box-bg);
  padding: 24px;
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  align-items: center;
  border: 1px solid var(--border-color-light);
}

.kpi-item.center {
  justify-content: center;
}

.kpi-label {
  font-size: 13px;
  color: var(--text-color-secondary);
  margin-bottom: 12px;
}

.kpi-value {
  font-size: 24px;
  font-weight: bold;
  color: var(--text-color-primary);
}

.chart-section {
  background-color: var(--dash-box-bg);
  border-radius: 8px;
  padding: 16px;
  margin-bottom: 24px;
  border: 1px solid var(--border-color-light);
}

.chart-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.chart-header h3 {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: var(--text-color-primary);
}

.header-tag {
  font-size: 12px;
  padding: 4px 12px;
  background-color: var(--bg-color-page);
  border: 1px solid var(--el-color-primary-light-5);
  color: var(--el-color-primary);
  border-radius: 4px;
}

.chart-hint {
  font-size: 12px;
  color: var(--text-color-secondary);
  text-align: center;
  margin-bottom: 12px;
}

.chart-controls {
  display: flex;
  justify-content: center;
  margin-bottom: 16px;
}

.line-chart {
  height: 350px;
  width: 100%;
}

.charts-row {
  display: flex;
  gap: 24px;
  margin-bottom: 24px;
}

.half-width {
  flex: 1;
  min-width: 0;
}

.pie-chart, .bar-chart {
  height: 350px;
  width: 100%;
}

.table-section {
  background-color: var(--dash-box-bg);
  border-radius: 8px;
  padding: 16px;
  border: 1px solid var(--border-color-light);
}

.name-col {
  display: flex;
  align-items: center;
  gap: 8px;
}

.stock-name {
  font-weight: 500;
  color: var(--el-color-primary);
}

.tags {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
}

.theme-tag {
  font-size: 12px;
  padding: 2px 6px;
  border-radius: 4px;
}

.theme-tag.type-0 { background-color: #e8f4ff; color: #1890ff; border: 1px solid #91caff; }
.theme-tag.type-1 { background-color: #f6ffed; color: #52c41a; border: 1px solid #b7eb8f; }
.theme-tag.type-2 { background-color: #fff2e8; color: #fa541c; border: 1px solid #ffbb96; }
.theme-tag.type-3 { background-color: #f9f0ff; color: #722ed1; border: 1px solid #d3adf7; }
.theme-tag.type-4 { background-color: #e6fffb; color: #13c2c2; border: 1px solid #87e8de; }

.signal-tag {
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 4px;
  background-color: #fff1f0;
  color: #f5222d;
  border: 1px solid #ffa39e;
}

.leader-tag {
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 4px;
  background-color: #fff7e6;
  color: #fa8c16;
  border: 1px solid #ffd591;
}

.rise { color: #f56c6c; font-weight: bold; }
.fall { color: #67c23a; font-weight: bold; }

.ratio-cell {
  display: flex;
  align-items: center;
  gap: 8px;
}

.ratio-text {
  width: 40px;
  font-weight: bold;
}

.ratio-bar-bg {
  flex: 1;
  height: 6px;
  background-color: var(--border-color-lighter);
  border-radius: 3px;
  overflow: hidden;
}

.ratio-bar-fill {
  height: 100%;
  background-color: #f56c6c;
  border-radius: 3px;
}
</style>
