<template>
  <section class="intraday-flow-panel">
    <div class="panel-header">
      <h2 class="panel-title">概念板块资金分时流向</h2>
      <div class="panel-controls">
        <span class="update-time" v-if="lastUpdateTime">最后更新: {{ lastUpdateTime }}</span>
        <el-button size="small" circle icon="Refresh" @click="fetchData" :loading="loading"></el-button>
      </div>
    </div>
    
    <div class="intraday-content" v-loading="loading && !hasData">
      <div v-if="!hasData && !loading" class="empty-state">
        暂无当天的分时数据，请等待开盘或确认服务已启动
      </div>
      
      <div v-else class="flow-layout">
        <div class="chart-container" ref="chartRef"></div>
        
        <div class="table-container">
          <div class="table-title">资金排序 (前50名)</div>
          <el-table 
            :data="rankingList" 
            height="100%" 
            size="small"
            class="custom-table"
            :row-class-name="tableRowClassName"
          >
            <el-table-column prop="sector_name" label="板块" width="90" fixed show-overflow-tooltip>
              <template #default="{ row }">
                <span class="sector-name clickable" @click="openSectorDialog(row)">{{ row.sector_name }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="change_pct" label="涨幅%" width="70" align="right">
              <template #default="{ row }">
                <span :class="valClass(row.change_pct)">{{ row.change_pct > 0 ? '+' : '' }}{{ row.change_pct.toFixed(2) }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="net_amount" label="净额(亿)" width="80" align="right">
              <template #default="{ row }">
                <span :class="valClass(row.net_amount)">{{ row.net_amount > 0 ? '+' : '' }}{{ row.net_amount.toFixed(2) }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="leader_stock" label="领涨股" min-width="80" show-overflow-tooltip>
              <template #default="{ row }">
                <span class="leader-name">{{ row.leader_stock || '--' }}</span>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </div>
    <SectorStockDialog
      v-model:visible="dialogVisible"
      :sector-name="selectedSectorName"
      :sector-code="selectedSectorCode"
    />
  </section>
</template>

<script setup>
import { ref, reactive, onMounted, onUnmounted, nextTick, watch } from 'vue'
import * as echarts from 'echarts'
import { getChartTheme, chartTooltip, chartXAxis, chartYAxis, onChartThemeChange } from '@/utils/chartTheme'
import request from '@/utils/request'
import SectorStockDialog from '@/components/SectorStockDialog.vue'

const dialogVisible = ref(false)
const selectedSectorName = ref('')
const selectedSectorCode = ref('')

const openSectorDialog = (row) => {
  selectedSectorName.value = row.sector_name
  selectedSectorCode.value = row.sector_code || ''
  dialogVisible.value = true
}

const props = defineProps({
  baseDate: {
    type: String,
    default: ''
  }
})

const chartRef = ref(null)
let chartInstance = null
const loading = ref(false)
const hasData = ref(false)
const lastUpdateTime = ref('')
let pollTimer = null

const rankingList = ref([])
const chartData = reactive({
  times: [],
  series: []
})

const valClass = (val) => {
  if (val > 0) return 'text-red'
  if (val < 0) return 'text-green'
  return ''
}

const tableRowClassName = ({ rowIndex }) => {
  return rowIndex % 2 === 0 ? '' : 'stripe-row'
}

let hoveredSeriesName = null;

const initChart = () => {
  if (!chartRef.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value, getChartTheme())
    
    chartInstance.on('mouseover', 'series', (params) => {
      hoveredSeriesName = params.seriesName;
    });
    chartInstance.on('mouseout', 'series', () => {
      hoveredSeriesName = null;
    });
  }
  
  const option = {
    tooltip: {
      ...chartTooltip,
      trigger: 'axis',
      formatter: (params) => {
        if (!params || !params.length) return '';
        let html = `<div style="font-size: 13px; color: #666; margin-bottom: 6px;">${params[0].axisValue}</div>`;
        
        let displayParams = params;
        if (hoveredSeriesName) {
           displayParams = params.filter(p => p.seriesName === hoveredSeriesName);
        } else {
           displayParams = [...params].sort((a, b) => Math.abs(b.value || 0) - Math.abs(a.value || 0)).slice(0, 10);
           html += `<div style="font-size: 11px; color: #999; margin-bottom: 6px;">(仅显示波动前10板块，悬浮曲线可查看对应板块)</div>`;
        }
        
        displayParams.forEach(p => {
           let valStr = p.value !== undefined && p.value !== null ? p.value.toFixed(2) + '亿' : '-';
           let valColor = p.value > 0 ? '#f56c6c' : (p.value < 0 ? '#5cb85c' : '#999');
           let sign = p.value > 0 ? '+' : '';
           html += `
             <div style="display:flex; justify-content:space-between; align-items:center; gap:24px; margin-top:4px; font-size:13px;">
               <div style="display:flex; align-items:center;">
                 ${p.marker} <span style="margin-left:4px; color:#333;">${p.seriesName}</span>
               </div>
               <div style="color: ${valColor}; font-weight: 600;">${sign}${valStr}</div>
             </div>
           `;
        });
        return html;
      }
    },
    grid: {
      top: 30,
      right: 120, // 增加右侧间距以容纳 endLabel
      bottom: 20,
      left: 60,
      containLabel: false
    },
    xAxis: {
      ...chartXAxis,
      type: 'category',
      boundaryGap: false,
      data: chartData.times
    },
    yAxis: {
      ...chartYAxis,
      type: 'value',
      name: '亿元',
      scale: true,
      min: 'dataMin',
      max: 'dataMax',
      nameTextStyle: {
        color: 'var(--text-secondary)',
        padding: [0, 25, 0, 0]
      },
      axisLabel: {
        ...chartYAxis.axisLabel,
        formatter: '{value}'
      }
    },
    series: chartData.series.map(item => ({
      name: item.name,
      type: 'line',
      triggerLineEvent: true,
      data: item.data,
      smooth: true,
      symbol: 'none',
      endLabel: {
        show: true,
        formatter: (p) => {
          let val = p.value;
          if (val === undefined || val === null) return '';
          return `${p.seriesName} ${val > 0 ? '+' : ''}${val.toFixed(1)}`;
        },
        fontSize: 10,
        distance: 8
      },
      lineStyle: {
        width: 1.5,
        opacity: 0.8
      },
      emphasis: {
        focus: 'series',
        blurScope: 'coordinateSystem',
        lineStyle: {
          width: 3,
          opacity: 1
        }
      }
    }))
  }
  
  chartInstance.setOption(option, true)
}

const fetchData = async () => {
  if (loading.value) return
  loading.value = true
  try {
    const params = {}
    if (props.baseDate) {
      params.date = props.baseDate
    }
    
    const res = await request.get('/api/v1/capital/sector-intraday-flow', { params })
    if (res && res.success && res.data) {
      const data = res.data
      if (data.times && data.times.length > 0) {
        chartData.times = data.times
        chartData.series = data.series || []
        rankingList.value = data.latest_ranking || []
        hasData.value = true
        
        const now = new Date()
        lastUpdateTime.value = `${now.getHours().toString().padStart(2, '0')}:${now.getMinutes().toString().padStart(2, '0')}:${now.getSeconds().toString().padStart(2, '0')}`
        
        await nextTick()
        initChart()
      } else {
        hasData.value = false
      }
    }
  } catch (err) {
    console.error('获取分时资金流向失败', err)
  } finally {
    loading.value = false
  }
}

onChartThemeChange(() => {
  if (chartInstance) {
    const options = chartInstance.getOption()
    chartInstance.dispose()
    chartInstance = echarts.init(chartRef.value, getChartTheme())
    chartInstance.setOption(options)
  }
})

const handleResize = () => {
  if (chartInstance) {
    chartInstance.resize()
  }
}

watch(() => props.baseDate, () => {
  fetchData()
})

onMounted(() => {
  fetchData()
  window.addEventListener('resize', handleResize)
  
  pollTimer = setInterval(() => {
    fetchData()
  }, 60000)
})

onUnmounted(() => {
  if (pollTimer) {
    clearInterval(pollTimer)
  }
  window.removeEventListener('resize', handleResize)
  if (chartInstance) {
    chartInstance.dispose()
  }
})
</script>

<style scoped>
.intraday-flow-panel {
  background: var(--bg-card);
  border-radius: 8px;
  padding: 16px;
  margin-top: 16px;
  box-shadow: 0 1px 3px rgba(0,0,0,0.05);
  display: flex;
  flex-direction: column;
  /* 使用 clamp 函数让高度自适应：最小450px，通常占屏幕一半，最大800px */
  height: clamp(450px, 55vh, 800px);
}

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.panel-title {
  font-size: 16px;
  font-weight: 600;
  margin: 0;
  color: var(--text-primary);
}

.panel-controls {
  display: flex;
  align-items: center;
  gap: 12px;
}

.update-time {
  font-size: 12px;
  color: var(--text-secondary);
}

.intraday-content {
  flex: 1;
  min-height: 0;
  position: relative;
}

.empty-state {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-secondary);
  font-size: 14px;
}

.flow-layout {
  display: flex;
  height: 100%;
  gap: 16px;
}

.chart-container {
  flex: 1;
  min-width: 0;
  height: 100%;
}

.table-container {
  width: 420px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  border-left: 1px solid var(--border-color);
  padding-left: 16px;
}

.table-title {
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 8px;
  color: var(--text-primary);
  text-align: right;
}

.custom-table {
  background: transparent;
  --el-table-border-color: var(--border-color);
  --el-table-header-bg-color: var(--bg-card);
  --el-table-tr-bg-color: var(--bg-card);
}

:deep(.stripe-row) {
  background-color: var(--bg-page) !important;
}

.text-red {
  color: #d91b3c;
  font-weight: 500;
}

.text-green {
  color: #61a60e;
  font-weight: 500;
}

.sector-name {
  font-weight: 600;
  color: var(--text-primary);
}

.sector-name.clickable {
  cursor: pointer;
  color: var(--el-color-primary);
}

.sector-name.clickable:hover {
  text-decoration: underline;
}

.leader-name {
  color: #086788;
}

:deep(.el-table__cell) {
  padding: 4px 0 !important;
}

html.dark .text-red {
  color: #f75c6f;
}
html.dark .text-green {
  color: #8be034;
}
html.dark .leader-name {
  color: #4da8da;
}
</style>
