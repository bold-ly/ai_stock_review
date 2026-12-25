<template>
  <section class="intraday-flow-panel" :class="{ 'is-empty': !hasData }">
    <!-- 面板顶部标题与操作栏 -->
    <div class="panel-header">
      <div class="header-left">
        <h2 class="panel-title">概念板块资金分时流向</h2>
        <span class="active-time-badge" v-if="hasData && currentTimeStr">
          分时截面: <strong class="num">{{ currentTimeStr }}</strong>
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
        <span class="update-time num" v-if="lastUpdateTime">最后更新: {{ lastUpdateTime }}</span>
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
        暂无可用的分时资金数据，请等待开盘 (09:30) 或切换至有数据的基准日
      </div>

      <div v-else class="flow-layout">
        <!-- 左侧多折线走势图 -->
        <div class="chart-container" ref="chartRef"></div>

        <!-- 右侧板块资金排行榜 -->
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
            @row-mouse-enter="handleTableRowEnter"
            @row-mouse-leave="handleTableRowLeave"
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
import {
  getChartTheme,
  chartTooltip,
  chartXAxis,
  chartYAxis,
  onChartThemeChange,
  hasChartContainerSize,
  observeChartContainer
} from '@/utils/chartTheme'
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

const focusedSectorName = ref('')
const tableRowClassName = ({ row }) => {
  const cls = []
  if (row && row.sector_name === focusedSectorName.value) cls.push('focused-row')
  return cls.join(' ')
}

const handleTableRowEnter = (row) => {
  focusedSectorName.value = row?.sector_name || ''
  updateChartData()
}

const handleTableRowLeave = () => {
  focusedSectorName.value = ''
  updateChartData()
}

const escHtml = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]))
const cssVar = (name, fallback) => {
  if (typeof window === 'undefined') return fallback
  const val = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  return val || fallback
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

let playRaf = null
let playLastTs = 0
const playStep = (ts) => {
  if (!isPlaying.value) return
  if (ts - playLastTs >= 180) {
    playLastTs = ts
    if (currentTimeIndex.value < chartData.times.length - 1) {
      currentTimeIndex.value++
      updateChartData()
    } else {
      pausePlay()
      return
    }
  }
  playRaf = requestAnimationFrame(playStep)
}

const startPlay = () => {
  if (!chartData.times.length) return
  isPlaying.value = true
  if (currentTimeIndex.value >= chartData.times.length - 1) {
    currentTimeIndex.value = 0
  }
  playLastTs = 0
  cancelAnimationFrame(playRaf)
  playRaf = requestAnimationFrame(playStep)
}

const pausePlay = () => {
  isPlaying.value = false
  cancelAnimationFrame(playRaf)
  playRaf = null
}

// 绑定 ECharts 事件监听（包括主题切换重新创建时）
let tooltipDelegated = false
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

  // 4. tooltip 事件委托，避免内联拼接板块名造成 DOM 注入
  if (!tooltipDelegated) {
    document.addEventListener('click', (e) => {
      const row = e.target.closest('.tooltip-sector-row[data-sector]')
      if (row) openSectorDialog(row.dataset.sector)
    })
    tooltipDelegated = true
  }
}

let cleanupChartObserver = null
let observedChartEl = null

const mountChart = () => {
  if (!chartRef.value || !hasChartContainerSize(chartRef.value)) return false
  if (chartInstance && chartInstance.getDom() !== chartRef.value) {
    chartInstance.dispose()
    chartInstance = null
  }
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value, getChartTheme())
    bindChartEvents(chartInstance)
  }
  renderFullChart()
  return true
}

const ensureChartObserver = () => {
  const el = chartRef.value
  if (!el) return
  if (cleanupChartObserver && observedChartEl === el) return
  cleanupChartObserver?.()
  observedChartEl = el
  cleanupChartObserver = observeChartContainer(chartRef, {
    onEnsure: () => {
      if (!chartData.times.length || !hasChartContainerSize(chartRef.value)) return false
      if (!chartInstance || chartInstance.getDom() !== chartRef.value) {
        return mountChart()
      }
      return false
    },
    onResize: handleResize
  })
}

// ECharts 初始化与更新
const initChart = () => {
  if (!chartRef.value) return
  const hadInstance = Boolean(chartInstance && chartInstance.getDom() === chartRef.value)
  ensureChartObserver()
  if (hadInstance) {
    renderFullChart()
  } else if (!chartInstance || chartInstance.getDom() !== chartRef.value) {
    mountChart()
  }
}

const renderFullChart = () => {
  if (!chartInstance || !chartData.times.length) return

  const textColor = cssVar('--text-color-primary', '#e6edf3')
  const subTextColor = cssVar('--dash-text-sub', cssVar('--text-color-secondary', '#8fa3bd'))
  const linkColor = cssVar('--dash-link', cssVar('--el-color-primary', '#409eff'))
  const riseColor = cssVar('--color-rise', '#f2556a')
  const fallColor = cssVar('--color-fall', '#1eb980')
  const tooltipBg = cssVar('--card-bg-color', '#0e1626')
  const tooltipBorder = cssVar('--dash-panel-border-color', '#21314d')
  const splitLineColor = cssVar('--dash-panel-border-color', 'rgba(143,163,189,0.12)')
  const axisLineColor = cssVar('--dash-panel-border-color', '#21314d')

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
      },
      extraCssText: `box-shadow: var(--dash-panel-shadow); border-radius: 6px; z-index: 100;`,
      formatter: (params) => {
        if (!params || !params.length) return ''
        let html = `<div style="font-size: 13px; font-weight: 700; color: ${textColor}; margin-bottom: 4px;">时间: <span style="font-family: var(--font-family-sans); font-variant-numeric: tabular-nums; font-weight: 800; color: ${linkColor};">${escHtml(params[0].axisValue)}</span></div>`

        let displayParams = params
        if (hoveredSeriesName) {
          displayParams = params.filter(p => p.seriesName === hoveredSeriesName)
        } else {
          displayParams = [...params].sort((a, b) => Math.abs(b.value || 0) - Math.abs(a.value || 0)).slice(0, 10)
          html += `<div style="font-size: 11px; color: ${subTextColor}; margin-bottom: 8px;">按绝对净额取前 10 · 点击板块查看成分股</div>`
        }

        displayParams.forEach(p => {
          if (p.value === undefined || p.value === null || p.value === '-') return
          const valNum = Number(p.value)
          const valStr = Math.abs(valNum).toFixed(2) + '亿'
          const valColor = valNum > 0 ? riseColor : (valNum < 0 ? fallColor : subTextColor)
          const sign = valNum > 0 ? '+' : (valNum < 0 ? '-' : '')
          html += `
            <div
              class="tooltip-sector-row"
              data-sector="${escHtml(p.seriesName)}"
              style="display:flex; justify-content:space-between; align-items:center; gap:16px; margin-top:4px; padding: 3px 6px; border-radius: 4px; cursor: pointer; font-size:12px; transition: background 0.2s;"
            >
              <div style="display:flex; align-items:center; min-width: 0;">
                ${p.marker} <span style="margin-left:6px; color:${textColor}; font-weight:600; white-space:nowrap;">${escHtml(p.seriesName)}</span>
              </div>
              <div style="color: ${valColor}; font-weight: 700; font-family: var(--font-family-sans); font-variant-numeric: tabular-nums; text-align: right; margin-left: 12px;">${sign}${valStr}</div>
            </div>
          `
        })
        return html
      }
    },
    grid: {
      top: 20,
      right: 132,
      bottom: 26,
      left: 56,
      containLabel: false
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: chartData.times,
      axisLine: { lineStyle: { color: axisLineColor } },
      axisTick: { show: false },
      axisLabel: {
        color: subTextColor,
        fontSize: 11,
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
    series: computeSeriesStyles(maxIndex).map(item => ({
      name: item.name,
      type: 'line',
      triggerLineEvent: true,
      cursor: 'pointer',
      data: item.data,
      smooth: true,
      symbol: 'none',
      endLabel: { show: false },
      lineStyle: {
        color: item.color,
        width: item.width,
        opacity: item.opacity
      },
      emphasis: {
        focus: 'series',
        blurScope: 'coordinateSystem',
        lineStyle: {
          width: 3.2,
          opacity: 1
        }
      }
    }))
  }

  chartInstance.setOption(option, true)
  renderEndLabels(maxIndex)
}

// 按当前截面净额语义着色与分层：正红负绿，TOP5 加粗，其余低透明度
const computeSeriesStyles = (maxIndex) => {
  const riseColor = cssVar('--color-rise', '#f2556a')
  const fallColor = cssVar('--color-fall', '#1eb980')
  const snap = chartData.series.map(s => {
    const raw = s.data && s.data[maxIndex]
    const val = typeof raw === 'number' && isFinite(raw) ? raw : null
    return { name: s.name, val }
  })
  const sorted = snap.filter(s => s.val !== null).sort((a, b) => b.val - a.val)
  const topSet = new Set(sorted.slice(0, 5).map(s => s.name))
  const bottomSet = new Set(sorted.slice(-3).map(s => s.name))
  const focusName = focusedSectorName.value || hoveredSeriesName

  return chartData.series.map(s => {
    const snapItem = snap.find(x => x.name === s.name)
    const val = snapItem ? snapItem.val : null
    const isTop = topSet.has(s.name)
    const isBottom = bottomSet.has(s.name)
    const priority = s.name === focusName ? 3 : (isTop ? 2 : (val !== null && val > 0 ? 1 : 0))
    return {
      name: s.name,
      val,
      priority,
      color: (val !== null && val >= 0) ? riseColor : fallColor,
      width: (s.name === focusName || isTop) ? 2.2 : 1.0,
      opacity: focusName ? (s.name === focusName ? 1 : 0.12) : ((isTop || isBottom) ? 0.92 : 0.28),
      data: s.data.map((v, idx) => idx <= maxIndex ? v : '-')
    }
  }).sort((a, b) => a.priority - b.priority || Math.abs(b.val || 0) - Math.abs(a.val || 0))
}

// 末端标签仅展示 Top 5 / Bottom 3，并做垂直避让，避免重叠
const renderEndLabels = (maxIndex) => {
  if (!chartInstance || !chartData.times.length || !hasChartContainerSize(chartRef.value)) return
  const chartWidth = chartInstance.getWidth() || 0
  if (chartWidth <= 200) return

  const riseColor = cssVar('--color-rise', '#f2556a')
  const fallColor = cssVar('--color-fall', '#1eb980')
  const snap = chartData.series.map(s => {
    const raw = s.data && s.data[maxIndex]
    return { name: s.name, val: typeof raw === 'number' && isFinite(raw) ? raw : null }
  }).filter(s => s.val !== null).sort((a, b) => b.val - a.val)
  const labelRows = [...snap.slice(0, 5), ...snap.slice(-3)]
    .map(row => ({ ...row, py: chartInstance.convertToPixel({ yAxisIndex: 0 }, row.val) }))
    .filter(row => typeof row.py === 'number' && isFinite(row.py))
    .sort((a, b) => a.py - b.py)

  const height = chartInstance.getHeight() || 340
  const endPixelX = chartInstance.convertToPixel({ xAxisIndex: 0 }, chartData.times.length - 1)
  if (typeof endPixelX !== 'number' || !isFinite(endPixelX)) return
  // 当仅有单点（如 09:30 开盘首点）时跟随端点；多点时确保锚点稳定在右侧绘图边界外
  const anchorX = chartData.times.length > 1 ? Math.max(endPixelX, chartWidth - 132) : endPixelX
  const x = anchorX + 10
  let prevY = -999
  const elements = labelRows.map(row => {
    const y = Math.max(16, Math.min(height - 20, Math.max(row.py, prevY + 17)))
    prevY = y
    const color = row.val >= 0 ? riseColor : fallColor
    const short = row.name.length > 7 ? `${row.name.slice(0, 7)}…` : row.name
    const label = `${short} ${row.val > 0 ? '+' : ''}${row.val.toFixed(1)}`
    return {
      type: 'group',
      children: [
        { type: 'circle', shape: { cx: x, cy: row.py, r: 2 }, style: { fill: color }, silent: true },
        {
          type: 'line',
          shape: { x1: x, y1: row.py, x2: x + 4, y2: y },
          style: { stroke: color, opacity: 0.45, lineWidth: 1 },
          silent: true
        },
        {
          type: 'text',
          style: {
            x: x + 7,
            y: y - 6,
            text: label,
            fill: color,
            font: `11px ${cssVar('--font-family-sans', 'Microsoft YaHei, PingFang SC, Arial, sans-serif')}`
          },
          cursor: 'pointer',
          onclick: () => openSectorDialog(row.name)
        }
      ]
    }
  })
  chartInstance.setOption({ graphic: { $action: 'replace', elements } })
}

const updateChartData = () => {
  if (!chartInstance || !chartData.series.length) return

  const maxIndex = Math.min(currentTimeIndex.value, chartData.times.length - 1)
  const styles = computeSeriesStyles(maxIndex)

  chartInstance.setOption({
    series: styles.map(item => ({
      name: item.name,
      data: item.data,
      lineStyle: { color: item.color, width: item.width, opacity: item.opacity }
    }))
  })
  renderEndLabels(maxIndex)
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

const stopThemeListener = onChartThemeChange(() => {
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = null
    initChart()
  }
})

const handleResize = () => {
  if (!chartInstance || !hasChartContainerSize(chartRef.value)) return
  chartInstance.resize()
  if (chartData.times.length > 0) {
    const maxIndex = Math.min(currentTimeIndex.value, chartData.times.length - 1)
    renderEndLabels(maxIndex)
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
  ensureChartObserver()
  fetchData()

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
  cleanupChartObserver?.()
  cleanupChartObserver = null
  observedChartEl = null
  stopThemeListener?.()
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = null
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
  height: clamp(480px, 58vh, 780px);
  transition: height 0.2s;
}

.intraday-flow-panel.is-empty {
  height: auto;
}

html.dark .intraday-flow-panel {
  border-color: var(--dash-panel-border-color);
  box-shadow: var(--dash-panel-shadow);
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
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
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
  min-height: 72px;
  padding: 16px 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--dash-text-sub, var(--text-color-secondary, #909399));
  font-size: 12px;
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
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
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
  font-size: 12px;
  color: var(--dash-text-sub, var(--text-color-secondary, #909399));
}

:deep(.focused-row.el-table__row) {
  background-color: var(--dash-tab-bg, var(--dash-row-hover, rgba(64, 158, 255, 0.08))) !important;
}

:deep(.tooltip-sector-row:hover) {
  background-color: var(--dash-row-hover, rgba(64, 158, 255, 0.08));
}
</style>
