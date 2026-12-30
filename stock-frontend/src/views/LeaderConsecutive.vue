<template>
  <div class="leader-consecutive-page custom-container">
    <!-- 顶部操作栏 -->
    <div class="header-actions page-header">
      <div class="action-left">
        <span class="label field-label">选择日期范围</span>
        <el-date-picker
          v-model="dateRange"
          type="daterange"
          range-separator="-"
          start-placeholder="开始日期"
          end-placeholder="结束日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          class="date-picker"
          @change="() => fetchData(false)"
        />
        <div class="auto-refresh-wrapper" v-show="false">
          <span class="label field-label" :class="{ 'label-active': autoRefresh }">自动刷新</span>
          <el-switch v-model="autoRefresh" @change="handleAutoRefresh" />
        </div>
        <el-button type="primary" @click="() => fetchData(false)" class="refresh-btn" :loading="loading" round>
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
      </div>
    </div>

    <!-- 图表区 -->
    <div class="chart-card">
      <div class="card-header panel-header border-bottom">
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
      <div class="card-header panel-header border-bottom">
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
      :size="lcDrawerSize"
      :class="{ 'is-resizing-drawer': isLcResizing }"
      destroy-on-close
    >
      <DrawerResizeHandle
        side="right"
        :active="isLcResizing"
        :value="lcDrawerWidth"
        :min="lcMinWidth"
        :max="lcMaxWidth"
        label="拖拽调整连板龙头侧栏宽度"
        @resize-start="startLcResize"
        @reset="resetLcWidth"
        @keydown="handleLcResizeKeydown"
      />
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
import DrawerResizeHandle from '@/components/DrawerResizeHandle.vue'
import { useResizableDrawer } from '@/composables/useResizableDrawer'

const {
  drawerWidth: lcDrawerWidth,
  drawerSize: lcDrawerSize,
  isResizing: isLcResizing,
  minWidth: lcMinWidth,
  maxWidth: lcMaxWidth,
  startResize: startLcResize,
  resetWidth: resetLcWidth,
  handleResizeKeydown: handleLcResizeKeydown,
} = useResizableDrawer({
  storageKey: 'kepple_drawer_width_leader_consecutive',
  defaultWidth: 520,
  minWidth: 400,
  maxWidth: 1040,
  side: 'right',
})
import * as echarts from 'echarts'
import { getChartTheme, onChartThemeChange } from '@/utils/chartTheme'
import StockCard from '@/components/LeaderConsecutive/StockCard.vue'
import { getLeaderConsecutiveChart, getLeaderConsecutiveTable } from '@/api/leaderConsecutive'
import { useAutoRefresh } from '@/composables/useAutoRefresh'

import { getDefaultDateRange } from '@/utils/dateDefaults'

const dateRange = ref(getDefaultDateRange(30))
const autoRefresh = ref(false)
const loading = ref(false)

const chartRef = ref(null)
let myChart = null
let refreshTimer = null

// 接入全局自动刷新调度器
const { store: refreshStore } = useAutoRefresh('LeaderConsecutive', async (silent = true) => {
  await fetchData(silent)
})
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
  refreshStore.setEnabled(val)
}

async function fetchData(silent = false) {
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
    if (!silent) ElMessage.warning('获取数据失败')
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
          fontSize: 12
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
          fontSize: 12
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
          fontSize: 12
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
  flex-shrink: 0;
  min-height: auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding: 24px;
  box-sizing: border-box;
  background-color: var(--page-bg-color);
}

.page-header,
.chart-card,
.table-card {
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
}

.action-left {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.field-label {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 600;
  white-space: nowrap;
}

.field-label.label-active {
  color: var(--dash-link);
}

.auto-refresh-wrapper {
  display: flex;
  align-items: center;
  gap: 8px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  padding: 6px 14px;
  border-radius: 20px;
}

.refresh-btn {
  height: 42px;
  border-radius: 20px;
  font-weight: 700;
  font-size: var(--dash-content-sm);
}

.chart-card,
.table-card {
  padding: 0;
}

.panel-header {
  display: flex;
  align-items: center;
  font-size: var(--dash-card-title);
  font-weight: 700;
  margin-bottom: 0;
  padding: 16px 22px;
  color: var(--text-color-primary);
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.header-icon {
  font-size: calc(var(--dash-card-title) - 2px);
  margin-right: 10px;
}

.chart-wrapper {
  position: relative;
  min-height: 400px;
  padding: 0 22px 22px;
}

.axis-label {
  position: absolute;
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
  z-index: 1;
}

.y-axis {
  top: 10px;
  left: 28px;
}

.chart-content {
  width: 100%;
  min-width: 0;
  height: 400px;
  min-height: 400px;
}

.table-card :deep(.el-table) {
  padding: 0 12px 12px;
}

.date-text {
  font-weight: 700;
  color: var(--dash-link);
  font-size: calc(var(--dash-content) + 2px);
}

.stocks-container {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.expand-link {
  color: var(--dash-link);
  font-size: var(--dash-content);
  font-weight: 700;
  cursor: pointer;
  text-align: center;
  padding: 6px 0;
  user-select: none;
  transition: color 0.2s;
}

.expand-link:hover {
  color: var(--text-color-primary);
  text-decoration: underline;
}

.no-data {
  text-align: center;
  color: var(--dash-text-label);
  font-size: var(--dash-content);
  font-weight: 600;
  padding: 14px 0;
}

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
  font-size: var(--dash-card-title);
  font-weight: 700;
  margin: 0;
  padding-bottom: 10px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
  color: var(--text-color-primary);
}

:deep(.no-border-table) {
  border: none;
  --el-table-bg-color: var(--card-bg-color);
  --el-table-tr-bg-color: var(--card-bg-color);
  --el-table-header-bg-color: var(--dash-box-bg);
  --el-table-row-hover-bg-color: var(--dash-box-hover);
  --el-table-border-color: transparent;
  --el-table-text-color: var(--text-color-primary);
  --el-table-header-text-color: var(--text-color-primary);
}

:deep(.no-border-table .el-table__inner-wrapper::before) {
  display: none;
}

:deep(.no-border-table th.el-table__cell) {
  background-color: var(--dash-box-bg) !important;
  color: var(--text-color-primary) !important;
  font-weight: 700;
  font-size: calc(var(--dash-content) + 2px);
  border-bottom: 3px solid transparent !important;
  border-image: var(--dash-section-header-line) 1 !important;
  padding: 16px 12px;
  height: 60px;
}

:deep(.no-border-table td.el-table__cell) {
  border-bottom: 1px dashed var(--dash-link) !important;
  vertical-align: top;
  padding: 18px 12px;
  background-color: var(--card-bg-color);
  color: var(--text-color-primary);
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 600;
}

:deep(.no-border-table .el-table__body tr:last-child td) {
  border-bottom: none !important;
}

:deep(.no-border-table .el-table__body tr:hover > td) {
  background-color: var(--dash-box-hover) !important;
  border-bottom-color: var(--dash-grid-border-accent) !important;
}
</style>
