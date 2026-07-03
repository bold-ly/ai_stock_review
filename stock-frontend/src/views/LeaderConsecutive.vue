<template>
  <div class="leader-consecutive-page custom-container">
    <!-- 顶部操作栏 -->
    <div class="header-actions">
      <div class="action-left">
        <span class="label text-muted">选择日期范围</span>
        <el-date-picker
          v-model="dateRange"
          type="daterange"
          range-separator="-"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          class="date-picker"
          @change="fetchData"
        />
        <div class="auto-refresh-wrapper">
          <span class="label" :class="autoRefresh ? 'text-primary' : ''">自动刷新</span>
          <el-switch v-model="autoRefresh" @change="handleAutoRefresh" />
        </div>
        <el-button type="primary" @click="fetchData" class="refresh-btn" :loading="loading" round>
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
      </div>
    </div>

    <!-- 图表区 -->
    <div class="chart-card">
      <div class="card-header border-bottom">
        <el-icon class="header-icon text-warning"><Trophy /></el-icon>
        <span class="title">连板龙头股票</span>
      </div>
      <div class="chart-wrapper" v-loading="loading">
        <div class="axis-label y-axis">连板数</div>
        <div class="chart-content" ref="chartRef"></div>
      </div>
    </div>

    <!-- 数据表格区 -->
    <div class="table-card">
      <div class="card-header border-bottom">
        <el-icon class="header-icon text-primary"><Document /></el-icon>
        <span class="title">连板龙头详细数据</span>
      </div>
      
      <el-table 
        :data="tableData" 
        style="width: 100%" 
        v-loading="loading" 
        class="custom-table no-border-table"
      >
        <el-table-column prop="date" label="日期" width="140" header-align="center" align="center">
          <template #default="scope">
            <span class="date-text">{{ scope.row.date }}</span>
          </template>
        </el-table-column>
        
        <!-- 连板第一名 -->
        <el-table-column label="连板第一名" min-width="280" header-align="center">
          <template #default="scope">
            <div class="stocks-container">
              <StockCard 
                v-if="scope.row.first && scope.row.first.length > 0"
                :key="scope.row.first[0].code" 
                :stock="scope.row.first[0]" 
              />
              <div 
                v-if="scope.row.first && scope.row.first.length > 1" 
                class="expand-link"
                @click="openDrawer(scope.row, 'first')"
              >
                查看全部 ({{ scope.row.first.length }}只)
              </div>
              <div v-if="!scope.row.first || scope.row.first.length === 0" class="no-data">--</div>
            </div>
          </template>
        </el-table-column>
        
        <!-- 连板第二名 -->
        <el-table-column label="连板第二名" min-width="280" header-align="center">
          <template #default="scope">
            <div class="stocks-container">
              <StockCard 
                v-if="scope.row.second && scope.row.second.length > 0"
                :key="scope.row.second[0].code" 
                :stock="scope.row.second[0]" 
              />
              <div 
                v-if="scope.row.second && scope.row.second.length > 1" 
                class="expand-link"
                @click="openDrawer(scope.row, 'second')"
              >
                查看全部 ({{ scope.row.second.length }}只)
              </div>
              <div v-if="!scope.row.second || scope.row.second.length === 0" class="no-data">--</div>
            </div>
          </template>
        </el-table-column>

        <!-- 300/688最高板 -->
        <el-table-column label="300/688最高板" min-width="280" header-align="center">
          <template #default="scope">
            <div class="stocks-container">
              <StockCard 
                v-if="scope.row.highest300 && scope.row.highest300.length > 0"
                :key="scope.row.highest300[0].code" 
                :stock="scope.row.highest300[0]" 
              />
              <div 
                v-if="scope.row.highest300 && scope.row.highest300.length > 1" 
                class="expand-link"
                @click="openDrawer(scope.row, 'highest')"
              >
                查看全部 ({{ scope.row.highest300.length }}只)
              </div>
              <div v-if="!scope.row.highest300 || scope.row.highest300.length === 0" class="no-data">--</div>
            </div>
          </template>
        </el-table-column>

      </el-table>
    </div>

    <!-- 详情抽屉 -->
    <el-drawer
      v-model="drawerVisible"
      :title="drawerTitle"
      direction="rtl"
      size="520px"
      destroy-on-close
    >
      <div class="drawer-body">
        <div class="drawer-group">
          <h3 class="drawer-section-title" :style="{ color: drawerColor }">{{ drawerIcon }} {{ drawerLabel }} ({{ drawerStocks.length }}只)</h3>
          <StockCard 
            v-for="stock in drawerStocks" 
            :key="stock.code" 
            :stock="stock" 
          />
        </div>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, nextTick, computed } from 'vue'
import { Refresh, Trophy, Document } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import { getChartTheme, onChartThemeChange } from '@/utils/chartTheme'
import StockCard from '@/components/LeaderConsecutive/StockCard.vue'
import { getLeaderConsecutiveChart, getLeaderConsecutiveTable } from '@/api/leaderConsecutive'

// 默认时间范围：结束日期=今天，开始日期=今天往前推 30 天
const _formatDate = (d) => {
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}
const _today = new Date()
const _start = new Date()
_start.setDate(_start.getDate() - 30)
const dateRange = ref([_formatDate(_start), _formatDate(_today)])
const autoRefresh = ref(false)
const loading = ref(false)

const chartRef = ref(null)
let myChart = null
let refreshTimer = null
let resizeObserver = null
let removeThemeListener = null

const handleResize = () => {
  if (myChart) myChart.resize()
}

const resizeChart = () => {
  requestAnimationFrame(() => {
    handleResize()
    requestAnimationFrame(handleResize)
  })
}

const tableData = ref([])
let chartDataObj = null

// 抽屉状态
const drawerVisible = ref(false)
const drawerTitle = ref('')
const drawerRow = ref(null)
const drawerType = ref('')

const COLORS = { first: '#f56c6c', second: '#409eff', highest: '#67c23a' }
const LABELS = { first: '👑 连板第一名', second: '🥈 连板第二名', highest: '🚀 300/688最高板' }
const FIELD_MAP = { first: 'first', second: 'second', highest: 'highest300' }

const drawerColor = computed(() => COLORS[drawerType.value] || '#303133')
const drawerLabel = computed(() => LABELS[drawerType.value] || '')
const drawerIcon = computed(() => LABELS[drawerType.value]?.split(' ')[0] || '')
const drawerStocks = computed(() => {
  if (!drawerRow.value || !drawerType.value) return []
  const field = FIELD_MAP[drawerType.value]
  return drawerRow.value[field] || []
})

function openDrawer(row, type) {
  drawerRow.value = row
  drawerType.value = type
  const label = LABELS[type]?.replace(/^[^\s]+\s/, '') || ''
  drawerTitle.value = `${row.date} — ${label}`
  drawerVisible.value = true
}

function closeDrawer() {
  drawerVisible.value = false
  drawerRow.value = null
  drawerType.value = ''
}

const handleAutoRefresh = (val) => {
  if (val) {
    refreshTimer = setInterval(() => {
      fetchData(true)
    }, 10000)
    ElMessage.success('已开启自动刷新(10秒)')
  } else {
    if (refreshTimer) clearInterval(refreshTimer)
    ElMessage.info('已关闭自动刷新')
  }
}

const fetchData = async (silent = false) => {
  if (!silent) loading.value = true
  try {
    const [chartRes, tableRes] = await Promise.all([
      getLeaderConsecutiveChart({ start: dateRange.value[0], end: dateRange.value[1] }),
      getLeaderConsecutiveTable({ start: dateRange.value[0], end: dateRange.value[1] })
    ])

    if (chartRes && chartRes.success) {
      chartDataObj = chartRes.data
    }

    if (tableRes && tableRes.success) {
      tableData.value = tableRes.data || []
    }
  } catch (error) {
    ElMessage.error('获取数据失败')
    console.error(error)
  } finally {
    if (!silent) loading.value = false
    await nextTick()
    if (chartDataObj) {
      renderChart()
      resizeChart()
    }
  }
}

const renderChart = () => {
  if (!chartRef.value || !chartDataObj?.dates?.length) {
    if (myChart) myChart.clear()
    return
  }
  if (!myChart) {
    myChart = echarts.init(chartRef.value)
  }

  const t = getChartTheme()

  const option = {
    grid: {
      top: 40,
      right: 40,
      bottom: 60,
      left: 60,
      containLabel: false
    },
    tooltip: {
      trigger: 'axis',
      confine: true,
      backgroundColor: 'rgba(50, 50, 50, 0.92)',
      borderColor: '#555',
      padding: [10, 14],
      extraCssText: 'white-space: normal; word-break: break-all;',
      textStyle: {
        color: '#fff',
        fontSize: 13
      },
      position: function (point, params, dom, rect, size) {
        const tooltipHeight = size.contentSize[1];
        const y = point[1];
        if (y < tooltipHeight + 15) {
          return [point[0] - size.contentSize[0] / 2, y + 15];
        }
        return [point[0] - size.contentSize[0] / 2, y - tooltipHeight - 10];
      },
      formatter: function (params) {
        if (!params.length) return '';
        const date = params[0].axisValue;
        const tooltips = chartDataObj.tooltips[date];
        let html = `<div style="font-size:13px;">`;
        html += `<div style="font-weight: bold; margin-bottom: 4px; font-size:13px;">${date}</div>`;
        
        const renderTooltipSection = (title, icon, color, list) => {
          if (!list || list.length === 0) return '';
          const names = list.map(item => `${item.name}(${item.boards})`).join(', ');
          const reasons = [...new Set(list.map(item => item.reason).filter(Boolean))];
          let sectionHtml = `<div style="margin-bottom: 3px; line-height:1.6;">`;
          sectionHtml += `<span style="color:${color};">${icon} ${title}:</span> <span style="color:#ddd;">${names}</span>`;
          if (reasons.length) {
            sectionHtml += ` <span style="color:#aaa;font-size:12px;">(${reasons.join(' / ')})</span>`;
          }
          sectionHtml += `</div>`;
          return sectionHtml;
        };

        if (tooltips) {
          html += renderTooltipSection('第一名', '👑', '#f56c6c', tooltips.first);
          html += renderTooltipSection('第二名', '🥈', '#409eff', tooltips.second);
          html += renderTooltipSection('300/688', '🚀', '#67c23a', tooltips.highest300);
        }

        html += `</div>`;
        return html;
      }
    },
    legend: {
      data: ['连板第一名', '连板第二名', '300/688最高板'],
      bottom: 0,
      icon: 'circle',
      textStyle: { color: t.textColor, fontSize: 12 }
    },
    xAxis: {
      type: 'category',
      data: chartDataObj.dates,
      axisLine: { lineStyle: { color: t.axisLineColor } },
      axisLabel: { color: t.textColor }
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: 9,
      interval: 1,
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: t.splitLineColor, type: 'dashed' } },
      axisLabel: { color: t.textColor }
    },
    series: [
      {
        name: '连板第一名',
        type: 'line',
        smooth: true,
        data: chartDataObj.series.first,
        symbol: 'circle',
        symbolSize: 8,
        itemStyle: { color: '#f56c6c' },
        label: {
          show: true,
          formatter: (p) => {
            return chartDataObj.labels.first[p.dataIndex]
          },
          position: 'top',
          color: '#f56c6c',
          backgroundColor: t.backgroundColor,
          padding: [2, 4],
          borderWidth: 1,
          borderColor: '#f56c6c',
          borderRadius: 4,
          fontSize: 11
        }
      },
      {
        name: '连板第二名',
        type: 'line',
        smooth: true,
        data: chartDataObj.series.second,
        symbol: 'circle',
        symbolSize: 8,
        itemStyle: { color: '#409eff' },
        label: {
          show: true,
          formatter: (p) => {
            return chartDataObj.labels.second[p.dataIndex]
          },
          position: 'bottom',
          color: '#409eff',
          backgroundColor: t.backgroundColor,
          padding: [2, 4],
          borderWidth: 1,
          borderColor: '#409eff',
          borderRadius: 4,
          fontSize: 11
        }
      },
      {
        name: '300/688最高板',
        type: 'line',
        smooth: true,
        data: chartDataObj.series.highest300,
        symbol: 'circle',
        symbolSize: 8,
        lineStyle: { type: 'dashed' },
        itemStyle: { color: '#67c23a' },
        label: {
          show: true,
          formatter: (p) => {
            return chartDataObj.labels.highest300[p.dataIndex]
          },
          position: 'bottom',
          color: '#67c23a',
          backgroundColor: t.backgroundColor,
          padding: [2, 4],
          borderWidth: 1,
          borderColor: '#67c23a',
          borderRadius: 4,
          fontSize: 11
        }
      }
    ]
  }

  myChart.setOption(option, true)
  resizeChart()
}

onMounted(() => {
  fetchData()
  window.addEventListener('resize', handleResize)
  removeThemeListener = onChartThemeChange(() => {
    if (chartDataObj) renderChart()
  })
  resizeObserver = new ResizeObserver(handleResize)
  nextTick(() => {
    if (chartRef.value) resizeObserver.observe(chartRef.value)
  })
})

onBeforeUnmount(() => {
  if (refreshTimer) clearInterval(refreshTimer)
  removeThemeListener?.()
  resizeObserver?.disconnect()
  window.removeEventListener('resize', handleResize)
  if (myChart) {
    myChart.dispose()
    myChart = null
  }
})
</script>

<style scoped>
.leader-consecutive-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
  background-color: var(--page-bg-color);
  min-height: 100%;
}

.header-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background-color: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  padding: 14px 20px;
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
}

.action-left {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}

.auto-refresh-wrapper {
  display: flex;
  align-items: center;
  gap: 8px;
  background: var(--dash-tab-bg);
  border: 1px solid var(--border-color-lighter);
  padding: 6px 14px;
  border-radius: 20px;
}

.chart-card, .table-card {
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
}

.card-header {
  display: flex;
  align-items: center;
  font-size: 17px;
  font-weight: 700;
  margin-bottom: 20px;
  padding-bottom: 16px;
  color: var(--text-color-primary);
}

.card-header.border-bottom {
  border-bottom: 2px solid var(--border-color-lighter);
}

.header-icon {
  font-size: 22px;
  margin-right: 10px;
}

.chart-wrapper {
  position: relative;
  min-height: 400px;
}

.axis-label {
  position: absolute;
  font-size: 13px;
  color: var(--text-color-regular);
  z-index: 1;
}

.y-axis {
  top: 10px;
  left: 20px;
}

.chart-content {
  width: 100%;
  min-width: 0;
  height: 400px;
  min-height: 400px;
}

.date-text {
  font-weight: 700;
  color: #409eff;
  font-size: 15px;
}

.stocks-container {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.expand-link {
  color: #409eff;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  text-align: center;
  padding: 4px 0;
  user-select: none;
  transition: color 0.2s;
}

.expand-link:hover {
  color: #66b1ff;
  text-decoration: underline;
}

.no-data {
  text-align: center;
  color: var(--text-color-secondary);
  font-size: 14px;
  padding: 12px 0;
}

/* 抽屉样式 */
.drawer-body {
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding: 0 4px;
}

.drawer-group {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.drawer-section-title {
  font-size: 16px;
  font-weight: 700;
  margin: 0;
  padding-bottom: 8px;
  border-bottom: 2px solid var(--border-color-lighter);
  color: var(--text-color-primary);
}

/* 覆盖表格默认边框样式以贴合设计稿 */
:deep(.no-border-table) {
  border: none;
  --el-table-bg-color: var(--capital-surface-bg);
  --el-table-tr-bg-color: var(--capital-surface-bg);
  --el-table-header-bg-color: var(--dash-box-bg);
  --el-table-row-hover-bg-color: var(--dash-box-hover);
  --el-table-border-color: var(--border-color-lighter);
  --el-table-text-color: var(--text-color-regular);
  --el-table-header-text-color: var(--text-color-primary);
}
:deep(.no-border-table .el-table__inner-wrapper::before) {
  display: none;
}
:deep(.no-border-table th.el-table__cell) {
  background-color: var(--dash-box-bg) !important;
  color: var(--text-color-primary) !important;
  font-weight: 700;
  font-size: 14px;
  border-bottom: 2px solid var(--border-color-lighter);
  padding: 14px 10px;
}
:deep(.no-border-table td.el-table__cell) {
  border-bottom: 1px solid var(--border-color-lighter);
  vertical-align: top;
  padding: 18px 10px;
  background-color: var(--capital-surface-bg);
  color: var(--text-color-regular);
}
:deep(.no-border-table .el-table__body tr:hover > td) {
  background-color: var(--dash-box-hover) !important;
}
</style>
