<template>
  <section class="intraday-flow-panel">
    <!-- 面板顶部标题与操作栏 -->
    <div class="panel-header">
      <div class="header-left">
        <h2 class="panel-title">概念板块资金分时流向</h2>
        <span class="active-time-badge" v-if="hasData && currentTimeStr">
          分时截面: <strong>{{ currentTimeStr }}</strong>
        </span>
      </div>
      
      <div class="panel-controls">
        <el-button 
          size="small" 
          :type="isPlaying ? 'warning' : 'primary'" 
          :icon="isPlaying ? 'VideoPause' : 'VideoPlay'"
          @click="togglePlay"
          :disabled="!hasData"
        >
          {{ isPlaying ? '暂停回放' : '动态播放' }}
        </el-button>
        <span class="update-time" v-if="lastUpdateTime">最后更新: {{ lastUpdateTime }}</span>
        <el-button size="small" circle icon="Refresh" @click="fetchData" :loading="loading"></el-button>
      </div>
    </div>

    <!-- 顶部时间轴进度条控制器 -->
    <div class="timeline-control-bar" v-if="hasData && chartData.times.length > 0">
      <el-slider
        v-model="currentTimeIndex"
        :min="0"
        :max="chartData.times.length - 1"
        :format-tooltip="formatSliderTooltip"
        :marks="timelineMarks"
        @input="onSliderChange"
        class="custom-timeline-slider"
      />
    </div>
    
    <div class="intraday-content" v-loading="loading && !hasData">
      <div v-if="!hasData && !loading" class="empty-state">
        暂无当天的分时资金数据，请等待开盘 (09:30) 或确认服务已启动
      </div>
      
      <div v-else class="flow-layout">
        <!-- 左侧多折线走势图 -->
        <div class="chart-container" ref="chartRef"></div>
        
        <!-- 右侧板块资金排行榜 (加宽 + 字体放大) -->
        <div class="table-container">
          <div class="table-title">
            <span>主力资金排序 (前 50 名)</span>
            <span class="table-tip">点击板块或走势线查看成分股</span>
          </div>
          <el-table 
            :data="currentRankingList" 
            height="100%" 
            size="default"
            class="custom-table"
            :row-class-name="tableRowClassName"
            @row-click="(row) => openSectorDialog(row.sector_name, row.sector_code)"
          >
            <el-table-column prop="sector_name" label="板块名称" width="120" show-overflow-tooltip>
              <template #default="{ row }">
                <span class="sector-name clickable">{{ row.sector_name }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="change_pct" label="涨幅%" width="80" align="right">
              <template #default="{ row }">
                <span :class="valClass(row.change_pct)">
                  {{ row.change_pct > 0 ? '+' : '' }}{{ (row.change_pct || 0).toFixed(2) }}%
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="net_amount" label="净额(亿)" width="95" align="right">
              <template #default="{ row }">
                <span :class="valClass(row.net_amount)" class="font-mono-num font-bold">
                  {{ row.net_amount > 0 ? '+' : '' }}{{ (row.net_amount || 0).toFixed(2) }}
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="leader_stock" label="领涨龙头" min-width="95" show-overflow-tooltip>
              <template #default="{ row }">
                <span class="leader-name">{{ row.leader_stock || '--' }}</span>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>
    </div>

    <!-- 板块成分股弹窗 -->
    <SectorStockDialog
      v-model:visible="dialogVisible"
      :sector-name="selectedSectorName"
      :sector-code="selectedSectorCode"
    />
  </section>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onUnmounted, nextTick, watch } from 'vue'
import * as echarts from 'echarts'
import { getChartTheme, chartTooltip, chartXAxis, chartYAxis, onChartThemeChange } from '@/utils/chartTheme'
import request from '@/utils/request'
import SectorStockDialog from '@/components/SectorStockDialog.vue'
import { VideoPlay, VideoPause, Refresh } from '@element-plus/icons-vue'

const props = defineProps({
  baseDate: {
    type: String,
    default: ''
  }
})

const dialogVisible = ref(false)
const selectedSectorName = ref('')
const selectedSectorCode = ref('')

const openSectorDialog = (sectorName, sectorCode) => {
  if (!sectorName) return
  selectedSectorName.value = sectorName
  if (sectorCode) {
    selectedSectorCode.value = sectorCode
  } else {
    const found = rankingList.value.find(r => r.sector_name === sectorName)
    selectedSectorCode.value = found ? (found.sector_code || '') : ''
  }
  dialogVisible.value = true
}

const chartRef = ref(null)
let chartInstance = null
const loading = ref(false)
const hasData = ref(false)
const lastUpdateTime = ref('')
let pollTimer = null

// 播放回放控制
const isPlaying = ref(false)
let playTimer = null
const currentTimeIndex = ref(0)

const rankingList = ref([])
const chartData = reactive({
  times: [],
  series: []
})

const currentTimeStr = computed(() => {
  if (!chartData.times || chartData.times.length === 0) return ''
  return chartData.times[currentTimeIndex.value] || ''
})

// 时间轴刻度标记
const timelineMarks = computed(() => {
  if (!chartData.times || chartData.times.length === 0) return {}
  const marks = {}
  marks[0] = chartData.times[0]
  
  const midIndex = chartData.times.findIndex(t => t >= '11:30')
  if (midIndex !== -1) {
    marks[midIndex] = '11:30'
  }
  
  const afternoonIndex = chartData.times.findIndex(t => t >= '13:00')
  if (afternoonIndex !== -1 && afternoonIndex !== midIndex) {
    marks[afternoonIndex] = '13:00'
  }
  
  marks[chartData.times.length - 1] = chartData.times[chartData.times.length - 1]
  return marks
})

// 当前时间索引下的动态排行榜
const currentRankingList = computed(() => {
  if (!chartData.series || chartData.series.length === 0 || !chartData.times.length) {
    return rankingList.value
  }

  // 若处于末尾，直接返回原始排行榜
  if (currentTimeIndex.value >= chartData.times.length - 1) {
    return rankingList.value
  }

  const idx = Math.min(Math.max(currentTimeIndex.value, 0), chartData.times.length - 1)
  const rankingMap = new Map(rankingList.value.map(r => [r.sector_name, r]))

  const dynamicList = chartData.series.map(s => {
    const orig = rankingMap.get(s.name) || {}
    const netVal = s.data && s.data[idx] !== undefined && s.data[idx] !== null ? s.data[idx] : 0
    return {
      sector_name: s.name,
      sector_code: orig.sector_code || '',
      change_pct: orig.change_pct || 0,
      net_amount: Number(netVal),
      leader_stock: orig.leader_stock || '--'
    }
  })

  // 按当前时刻的净额降序排列，取前 50
  dynamicList.sort((a, b) => b.net_amount - a.net_amount)
  return dynamicList.slice(0, 50)
})

const valClass = (val) => {
  if (val > 0) return 'text-red'
  if (val < 0) return 'text-green'
  return ''
}

const tableRowClassName = ({ rowIndex }) => {
  return rowIndex % 2 === 0 ? '' : 'stripe-row'
}

let hoveredSeriesName = null

// 格式化滑块 Tooltip
const formatSliderTooltip = (val) => {
  if (!chartData.times || !chartData.times[val]) return ''
  return `分时: ${chartData.times[val]}`
}

const onSliderChange = () => {
  updateChartData()
}

// 播放控制
const togglePlay = () => {
  if (isPlaying.value) {
    pausePlay()
  } else {
    startPlay()
  }
}

const startPlay = () => {
  if (!chartData.times.length) return
  isPlaying.value = true
  
  if (currentTimeIndex.value >= chartData.times.length - 1) {
    currentTimeIndex.value = 0
  }
  
  if (playTimer) clearInterval(playTimer)
  playTimer = setInterval(() => {
    if (currentTimeIndex.value < chartData.times.length - 1) {
      currentTimeIndex.value++
      updateChartData()
    } else {
      pausePlay()
    }
  }, 180)
}

const pausePlay = () => {
  isPlaying.value = false
  if (playTimer) {
    clearInterval(playTimer)
    playTimer = null
  }
}

// 绑定 ECharts 事件监听（包括主题切换重新创建时）
const bindChartEvents = (instance) => {
  if (!instance) return

  // 1. 点击曲线元素或末端标签
  instance.on('click', (params) => {
    if (params.seriesName) {
      openSectorDialog(params.seriesName)
    } else if (params.name && rankingList.value.some(r => r.sector_name === params.name)) {
      openSectorDialog(params.name)
    }
  })

  // 2. 悬浮记录当前聚焦的系列
  instance.on('mouseover', 'series', (params) => {
    hoveredSeriesName = params.seriesName
  })
  instance.on('mouseout', 'series', () => {
    hoveredSeriesName = null
  })

  // 3. 画布级别点击兜底（即便未精准点在 1px 细线上，只要当前有高亮悬浮板块即可触发）
  instance.getZr().on('click', () => {
    if (hoveredSeriesName) {
      openSectorDialog(hoveredSeriesName)
    }
  })
}

// ECharts 初始化与更新
const initChart = () => {
  if (!chartRef.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value, getChartTheme())
    bindChartEvents(chartInstance)
  }
  
  renderFullChart()
}

const renderFullChart = () => {
  if (!chartInstance || !chartData.times.length) return

  const isDark = document.documentElement.classList.contains('dark') || document.documentElement.getAttribute('data-theme') !== 'minimal'
  const textColor = isDark ? '#ffffff' : '#0f172a'
  const sectorNameColor = isDark ? '#f1f5f9' : '#1e293b'
  const subTextColor = isDark ? '#94a3b8' : '#64748b'
  const tooltipBg = isDark ? 'rgba(10, 15, 30, 0.94)' : 'rgba(255, 255, 255, 0.96)'
  const tooltipBorder = isDark ? 'rgba(0, 240, 255, 0.35)' : 'rgba(203, 213, 225, 0.9)'
  const tooltipShadow = isDark ? '0 8px 32px rgba(0, 240, 255, 0.2)' : '0 4px 16px rgba(0, 0, 0, 0.1)'
  const rowHoverBg = isDark ? 'rgba(0, 240, 255, 0.15)' : 'rgba(37, 99, 235, 0.08)'
  const splitLineColor = isDark ? 'rgba(56, 189, 248, 0.08)' : 'rgba(0, 0, 0, 0.06)'

  const maxIndex = Math.min(currentTimeIndex.value, chartData.times.length - 1)

  const option = {
    tooltip: {
      trigger: 'axis',
      enterable: true,
      confine: true,
      backgroundColor: tooltipBg,
      borderColor: tooltipBorder,
      borderWidth: 1,
      padding: [10, 14],
      textStyle: {
        color: textColor,
        fontSize: 12,
        fontFamily: "'DIN Alternate', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
      },
      extraCssText: `backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px); box-shadow: ${tooltipShadow}; border-radius: 8px; z-index: 100;`,
      formatter: (params) => {
        if (!params || !params.length) return ''
        let html = `<div style="font-size: 13px; font-weight: 700; color: ${textColor}; margin-bottom: 4px;">时间: <span style="font-family: 'DIN Alternate', monospace; font-weight: 800; color: ${isDark ? '#00f0ff' : '#2563eb'};">${params[0].axisValue}</span></div>`
        
        let displayParams = params
        if (hoveredSeriesName) {
          displayParams = params.filter(p => p.seriesName === hoveredSeriesName)
        } else {
          displayParams = [...params].sort((a, b) => Math.abs(b.value || 0) - Math.abs(a.value || 0)).slice(0, 10)
          html += `<div style="font-size: 11px; color: ${subTextColor}; margin-bottom: 8px;">(点击任意板块直接查看成分股)</div>`
        }
        
        displayParams.forEach(p => {
          if (p.value === undefined || p.value === null || p.value === '-') return
          const valNum = Number(p.value)
          const valStr = Math.abs(valNum).toFixed(2) + '亿'
          const valColor = valNum > 0 ? (isDark ? '#ff4d4f' : '#dc2626') : (valNum < 0 ? (isDark ? '#00e599' : '#16a34a') : (isDark ? '#94a3b8' : '#64748b'))
          const sign = valNum > 0 ? '+' : (valNum < 0 ? '-' : '')
          html += `
            <div 
              class="tooltip-sector-row" 
              onclick="window.__openSectorFromFlow && window.__openSectorFromFlow('${p.seriesName}')" 
              style="display:flex; justify-content:space-between; align-items:center; gap:16px; margin-top:4px; padding: 3px 6px; border-radius: 4px; cursor: pointer; font-size:12px; transition: background 0.2s;"
              onmouseover="this.style.background='${rowHoverBg}'"
              onmouseout="this.style.background='transparent'"
            >
              <div style="display:flex; align-items:center; min-width: 0;">
                ${p.marker} <span style="margin-left:6px; color:${sectorNameColor}; font-weight:600; white-space:nowrap;">${p.seriesName}</span>
              </div>
              <div style="color: ${valColor}; font-weight: 700; font-family: 'DIN Alternate', monospace; text-align: right; margin-left: 12px;">${sign}${valStr}</div>
            </div>
          `
        })
        return html
      }
    },
    grid: {
      top: 30,
      right: 120, // 容纳 endLabel
      bottom: 25,
      left: 60,
      containLabel: false
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: chartData.times,
      axisLine: { lineStyle: { color: isDark ? 'rgba(0, 240, 255, 0.2)' : '#e2e8f0' } },
      axisTick: { show: false },
      axisLabel: {
        color: subTextColor,
        fontSize: 11,
        fontFamily: "'DIN Alternate', monospace"
      },
      splitLine: {
        show: true,
        lineStyle: {
          color: splitLineColor,
          type: 'dashed'
        }
      }
    },
    yAxis: {
      type: 'value',
      name: '主力净额(亿元)',
      scale: true,
      nameTextStyle: {
        color: subTextColor,
        fontSize: 11,
        padding: [0, 0, 4, 30]
      },
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: {
        color: subTextColor,
        fontSize: 11,
        fontFamily: "'DIN Alternate', monospace",
        formatter: '{value}'
      },
      splitLine: {
        show: true,
        lineStyle: {
          color: splitLineColor,
          type: 'dashed'
        }
      }
    },
    series: chartData.series.map(item => {
      // 如果处于回放状态，截取前 maxIndex 长度的数据，其余填充 '-'
      const slicedData = item.data.map((val, idx) => idx <= maxIndex ? val : '-')
      return {
        name: item.name,
        type: 'line',
        triggerLineEvent: true, // 开启曲线点击事件
        cursor: 'pointer',
        data: slicedData,
        smooth: true,
        symbol: 'none',
        endLabel: {
          show: true,
          formatter: (p) => {
            const val = p.value
            if (val === undefined || val === null || val === '-') return ''
            const num = Number(val)
            return `${p.seriesName} ${num > 0 ? '+' : ''}${num.toFixed(1)}`
          },
          fontSize: 11,
          distance: 8,
          color: subTextColor
        },
        lineStyle: {
          width: 1.8,
          opacity: 0.85
        },
        emphasis: {
          focus: 'series',
          blurScope: 'coordinateSystem',
          lineStyle: {
            width: 3.6,
            opacity: 1
          }
        }
      }
    })
  }
  
  chartInstance.setOption(option, true)
}

const updateChartData = () => {
  if (!chartInstance || !chartData.series.length) return

  const maxIndex = Math.min(currentTimeIndex.value, chartData.times.length - 1)
  
  const seriesUpdate = chartData.series.map(item => ({
    name: item.name,
    data: item.data.map((val, idx) => idx <= maxIndex ? val : '-')
  }))

  chartInstance.setOption({
    series: seriesUpdate
  })
}

let lastRenderedDate = null

const fetchData = async (silent = false) => {
  if (loading.value) return
  if (!silent) loading.value = true
  const queryDate = props.baseDate || ''
  try {
    const params = {}
    if (queryDate) {
      params.date = queryDate
    }
    
    const res = await request.get('/api/v1/capital/sector-intraday-flow', { params })
    if (res && res.success && res.data) {
      const data = res.data
      if (data.times && data.times.length > 0) {
        lastRenderedDate = queryDate
        chartData.times = data.times
        chartData.series = data.series || []
        rankingList.value = data.latest_ranking || []
        hasData.value = true
        
        // 默认定位到最新时间节点
        if (!isPlaying.value) {
          currentTimeIndex.value = data.times.length - 1
        }

        const now = new Date()
        lastUpdateTime.value = `${now.getHours().toString().padStart(2, '0')}:${now.getMinutes().toString().padStart(2, '0')}:${now.getSeconds().toString().padStart(2, '0')}`
        
        await nextTick()
        initChart()
      } else {
        // 防归零与防闪烁守卫：如果当前已持有有效图表数据且处于同日期刷新状态，拦截空数据覆写
        if (hasData.value && chartData.times.length > 0 && queryDate === lastRenderedDate) {
          console.warn('[SectorIntradayFlow] 静默刷新收到空分时流向数据，保持当前图表避免闪烁清空')
        } else {
          hasData.value = false
        }
      }
    }
  } catch (err) {
    console.error('获取分时资金流向失败', err)
  } finally {
    if (!silent) loading.value = false
  }
}

defineExpose({
  fetchData
})

onChartThemeChange(() => {
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = echarts.init(chartRef.value, getChartTheme())
    bindChartEvents(chartInstance)
    renderFullChart()
  }
})

const handleResize = () => {
  if (chartInstance) {
    chartInstance.resize()
  }
}

watch(() => props.baseDate, (newDate, oldDate) => {
  pausePlay()
  // 主动切换基准日时，重置渲染标识，允许展示新日期的空状态
  if (newDate !== oldDate) {
    lastRenderedDate = null
  }
  fetchData()
})

onMounted(() => {
  window.__openSectorFromFlow = (name) => {
    openSectorDialog(name)
  }
  fetchData()
  window.addEventListener('resize', handleResize)
  
  pollTimer = setInterval(() => {
    fetchData()
  }, 60000)
})

onUnmounted(() => {
  if (window.__openSectorFromFlow) {
    delete window.__openSectorFromFlow
  }
  pausePlay()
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
  background: var(--card-bg-color, #ffffff);
  border: 1px solid var(--border-color-light, #ebeef5);
  border-radius: 8px;
  padding: 16px 20px;
  margin-top: 16px;
  box-shadow: var(--dash-panel-shadow, 0 1px 4px rgba(0, 21, 41, 0.06));
  display: flex;
  flex-direction: column;
  height: clamp(520px, 62vh, 860px);
  transition: all 0.3s;
}

html.dark .intraday-flow-panel {
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border-color: rgba(56, 189, 248, 0.16);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
}

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
  flex-wrap: wrap;
  gap: 12px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 16px;
}

.panel-title {
  font-size: 17px;
  font-weight: 700;
  margin: 0;
  color: var(--text-color-primary, #303133);
}

.active-time-badge {
  font-size: 12px;
  color: var(--el-color-primary, #409eff);
  background: var(--el-color-primary-light-9, #ecf5ff);
  padding: 2px 8px;
  border-radius: 4px;
  border: 1px solid var(--el-color-primary-light-7, #c6e2ff);
}

html.dark .active-time-badge {
  color: #00f0ff;
  background: rgba(0, 240, 255, 0.1);
  border-color: rgba(0, 240, 255, 0.2);
}

.panel-controls {
  display: flex;
  align-items: center;
  gap: 12px;
}

.update-time {
  font-size: 12px;
  color: var(--text-color-secondary, #909399);
  font-family: var(--font-family-mono, monospace);
}

/* 时间轴控制器：自适应简约/科技风 */
.timeline-control-bar {
  background: var(--surface-muted-bg, #f5f7fa);
  border: 1px solid var(--border-color-light, #e4e7ed);
  border-radius: 6px;
  padding: 4px 20px;
  margin-bottom: 10px;
  transition: all 0.3s;
}

html.dark .timeline-control-bar {
  background: rgba(10, 15, 30, 0.6);
  border-color: rgba(56, 189, 248, 0.12);
}

.custom-timeline-slider {
  margin: 0 4px;
}

:deep(.el-slider__marks-text) {
  font-size: 11px;
  color: var(--text-color-secondary, #909399);
  margin-top: 4px;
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
  color: var(--text-color-secondary, #909399);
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

/* 右侧排行榜加宽到 480px，字阶放大 */
.table-container {
  width: 480px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  border-left: 1px solid var(--border-color-light, #ebeef5);
  padding-left: 16px;
  transition: all 0.3s;
}

html.dark .table-container {
  border-left-color: rgba(56, 189, 248, 0.14);
}

.table-title {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 8px;
  font-size: 14px;
  font-weight: 700;
  color: var(--text-color-primary, #303133);
}

.table-tip {
  font-size: 11px;
  font-weight: normal;
  color: var(--text-color-secondary, #909399);
}

.custom-table {
  background: transparent !important;
  font-size: 13px !important;
  --el-table-border-color: var(--border-color-lighter, #f0f2f5);
  --el-table-header-bg-color: var(--surface-muted-bg, #f5f7fa);
  --el-table-tr-bg-color: transparent;
  --el-table-row-hover-bg-color: var(--dash-row-hover, rgba(64, 158, 255, 0.08));
}

html.dark .custom-table {
  --el-table-border-color: rgba(56, 189, 248, 0.1);
  --el-table-header-bg-color: rgba(10, 15, 30, 0.7);
  --el-table-row-hover-bg-color: rgba(0, 240, 255, 0.08);
}

:deep(.stripe-row) {
  background-color: rgba(0, 0, 0, 0.015) !important;
}

html.dark :deep(.stripe-row) {
  background-color: rgba(255, 255, 255, 0.02) !important;
}

.text-red {
  color: var(--color-rise, #ff3358);
}

.text-green {
  color: var(--color-fall, #00e676);
}

.font-mono-num {
  font-family: var(--font-family-mono, monospace);
}

.sector-name {
  font-weight: 600;
  font-size: 13px;
  color: var(--text-color-primary, #303133);
}

.sector-name.clickable {
  cursor: pointer;
  color: var(--el-color-primary, #409eff);
  transition: all 0.2s;
}

.sector-name.clickable:hover {
  text-decoration: underline;
}

html.dark .sector-name.clickable {
  color: #00f0ff;
}

html.dark .sector-name.clickable:hover {
  text-shadow: 0 0 8px rgba(0, 240, 255, 0.4);
}

.leader-name {
  color: var(--text-color-regular, #606266);
  font-size: 12px;
}

html.dark .leader-name {
  color: #38bdf8;
}

:deep(.el-table__cell) {
  padding: 6px 0 !important;
}

:deep(.el-table th.el-table__cell) {
  font-weight: 600;
  font-size: 13px;
  color: var(--text-color-secondary, #909399);
}
</style>
