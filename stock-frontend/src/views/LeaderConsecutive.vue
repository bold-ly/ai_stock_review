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
      <div class="chart-wrapper">
        <div class="axis-label y-axis">连板数</div>
        <div class="chart-content" ref="chartRef" v-loading="loading"></div>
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
        <el-table-column prop="date" label="日期" width="120">
          <template #default="scope">
            <span class="date-text">{{ scope.row.date }}</span>
          </template>
        </el-table-column>
        
        <!-- 连板第一名 -->
        <el-table-column label="连板第一名" min-width="320">
          <template #default="scope">
            <div class="stocks-container">
              <StockCard 
                v-for="stock in getDisplayStocks(scope.row.first, scope.row.expandedFirst)" 
                :key="stock.code" 
                :stock="stock" 
              />
              <div 
                v-if="scope.row.first && scope.row.first.length > 1" 
                class="expand-btn"
                @click="scope.row.expandedFirst = !scope.row.expandedFirst"
              >
                <el-icon><ArrowDown v-if="!scope.row.expandedFirst"/><ArrowUp v-else/></el-icon>
                {{ scope.row.expandedFirst ? '收起' : `展开显示全部 (共${scope.row.first.length}只)` }}
              </div>
            </div>
          </template>
        </el-table-column>
        
        <!-- 连板第二名 -->
        <el-table-column label="连板第二名" min-width="320">
          <template #default="scope">
            <div class="stocks-container">
              <StockCard 
                v-for="stock in getDisplayStocks(scope.row.second, scope.row.expandedSecond)" 
                :key="stock.code" 
                :stock="stock" 
              />
              <div 
                v-if="scope.row.second && scope.row.second.length > 1" 
                class="expand-btn"
                @click="scope.row.expandedSecond = !scope.row.expandedSecond"
              >
                <el-icon><ArrowDown v-if="!scope.row.expandedSecond"/><ArrowUp v-else/></el-icon>
                {{ scope.row.expandedSecond ? '收起' : `展开显示全部 (共${scope.row.second.length}只)` }}
              </div>
            </div>
          </template>
        </el-table-column>

        <!-- 300/688最高板 -->
        <el-table-column label="300/688最高板" min-width="320">
          <template #default="scope">
            <div class="stocks-container">
              <StockCard 
                v-for="stock in getDisplayStocks(scope.row.highest300, scope.row.expandedHighest)" 
                :key="stock.code" 
                :stock="stock" 
              />
              <div 
                v-if="scope.row.highest300 && scope.row.highest300.length > 1" 
                class="expand-btn"
                @click="scope.row.expandedHighest = !scope.row.expandedHighest"
              >
                <el-icon><ArrowDown v-if="!scope.row.expandedHighest"/><ArrowUp v-else/></el-icon>
                {{ scope.row.expandedHighest ? '收起' : `展开显示全部 (共${scope.row.highest300.length}只)` }}
              </div>
            </div>
          </template>
        </el-table-column>

      </el-table>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { Refresh, Trophy, Document, ArrowDown, ArrowUp } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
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

const tableData = ref([])
let chartDataObj = null

const getDisplayStocks = (stocks, isExpanded) => {
  if (!stocks || stocks.length === 0) return []
  if (isExpanded) return stocks
  return [stocks[0]]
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
      renderChart()
    }

    if (tableRes && tableRes.success) {
      // 初始化展开状态
      tableData.value = tableRes.data.map(item => ({
        ...item,
        expandedFirst: false,
        expandedSecond: false,
        expandedHighest: false
      }))
    }
  } catch (error) {
    ElMessage.error('获取数据失败')
    console.error(error)
  } finally {
    if (!silent) loading.value = false
  }
}

const renderChart = () => {
  if (!chartRef.value) return
  if (!myChart) {
    myChart = echarts.init(chartRef.value)
  }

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
      backgroundColor: 'rgba(50, 50, 50, 0.9)',
      borderColor: '#333',
      textStyle: {
        color: '#fff',
        fontSize: 12
      },
      formatter: function (params) {
        if (!params.length) return '';
        const date = params[0].axisValue;
        const tooltips = chartDataObj.tooltips[date];
        let html = `<div style="padding: 4px; line-height: 1.6;">`;
        html += `<div style="font-weight: bold; margin-bottom: 8px;">📅 ${date}</div>`;
        
        const renderTooltipSection = (title, icon, color, list) => {
          if (!list || list.length === 0) return '';
          let sectionHtml = `<div style="margin-bottom: 6px;">`;
          sectionHtml += `<span style="color: ${color};">■ </span>`;
          sectionHtml += `<span style="color: ${color}; margin-right: 4px;">${icon}</span> ${title}:<br/>`;
          
          const names = list.map(item => `${item.name}(${item.boards})`).join(', ');
          sectionHtml += `<div style="padding-left: 14px; margin-bottom: 2px;">${names}</div>`;
          
          // unique reasons
          const reasons = [...new Set(list.map(item => item.reason))];
          if (reasons.length > 0) {
            sectionHtml += `<div style="padding-left: 14px; color: #aaa;">涨停原因:</div>`;
            reasons.forEach(r => {
              sectionHtml += `<div style="padding-left: 20px; color: #ddd;">· ${r}</div>`;
            });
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
      icon: 'circle'
    },
    xAxis: {
      type: 'category',
      data: chartDataObj.dates,
      axisLine: { lineStyle: { color: '#ddd' } },
      axisLabel: { color: '#666' }
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: 9,
      interval: 1,
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: '#f0f0f0' } },
      axisLabel: { color: '#666' }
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
          backgroundColor: 'rgba(255, 255, 255, 0.8)',
          padding: [2, 4],
          borderWidth: 1,
          borderColor: '#f56c6c',
          borderRadius: 4,
          fontSize: 10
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
          backgroundColor: 'rgba(255, 255, 255, 0.8)',
          padding: [2, 4],
          borderWidth: 1,
          borderColor: '#409eff',
          borderRadius: 4,
          fontSize: 10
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
          backgroundColor: 'rgba(255, 255, 255, 0.8)',
          padding: [2, 4],
          borderWidth: 1,
          borderColor: '#67c23a',
          borderRadius: 4,
          fontSize: 10
        }
      }
    ]
  }

  myChart.setOption(option)
}

onMounted(() => {
  fetchData()
  
  window.addEventListener('resize', () => {
    if (myChart) myChart.resize()
  })
})

onBeforeUnmount(() => {
  if (refreshTimer) clearInterval(refreshTimer)
  if (myChart) {
    window.removeEventListener('resize', myChart.resize)
    myChart.dispose()
  }
})
</script>

<style scoped>
.leader-consecutive-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
  background-color: #f5f7fa;
  min-height: 100%;
}

.header-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background-color: #fff;
  padding: 12px 20px;
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
}

.action-left {
  display: flex;
  align-items: center;
  gap: 16px;
}

.auto-refresh-wrapper {
  display: flex;
  align-items: center;
  gap: 8px;
  background: #f4f4f5;
  padding: 4px 12px;
  border-radius: 20px;
}

.chart-card, .table-card {
  background: #fff;
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
}

.card-header {
  display: flex;
  align-items: center;
  font-size: 16px;
  font-weight: bold;
  margin-bottom: 20px;
  padding-bottom: 16px;
}

.card-header.border-bottom {
  border-bottom: 1px solid #ebeef5;
}

.header-icon {
  font-size: 20px;
  margin-right: 8px;
}

.chart-wrapper {
  position: relative;
}

.axis-label {
  position: absolute;
  font-size: 12px;
  color: #909399;
}

.y-axis {
  top: 10px;
  left: 20px;
}

.chart-content {
  width: 100%;
  height: 400px;
}

.date-text {
  font-weight: bold;
  color: #409eff;
  font-size: 14px;
}

.stocks-container {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.expand-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  color: #409eff;
  font-size: 13px;
  cursor: pointer;
  padding: 8px 0;
  user-select: none;
}

.expand-btn:hover {
  color: #66b1ff;
}

/* 覆盖表格默认边框样式以贴合设计稿 */
:deep(.no-border-table) {
  border: none;
}
:deep(.no-border-table .el-table__inner-wrapper::before) {
  display: none;
}
:deep(.no-border-table th.el-table__cell) {
  background-color: #fcfcfc;
  border-bottom: 1px solid #f0f0f0;
}
:deep(.no-border-table td.el-table__cell) {
  border-bottom: 1px dashed #f0f0f0;
  vertical-align: top;
  padding: 16px 8px;
}
</style>
