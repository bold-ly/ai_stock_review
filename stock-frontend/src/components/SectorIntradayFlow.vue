<template>
  <section class="intraday-flow-panel">
    <!-- 顶部状态栏与极值看板 -->
    <div class="panel-header">
      <div class="header-left">
        <h2 class="panel-title">{{ chartTitle }}</h2>
        <div class="summary-tags" v-if="hasData">
          <span class="tag-item tag-outflow" v-if="maxOutflow">
            净流出最多: <strong>{{ maxOutflow.name }}</strong> {{ maxOutflow.amount.toFixed(1) }}亿
          </span>
          <span class="tag-item tag-inflow" v-if="maxInflow">
            净流入最多: <strong>{{ maxInflow.name }}</strong> +{{ maxInflow.amount.toFixed(1) }}亿
          </span>
        </div>
      </div>
      
      <div class="header-right">
        <span class="time-badge" v-if="currentTimeStr">
          时间 {{ currentTimeStr }}
        </span>
        <el-button 
          size="small" 
          :type="isPlaying ? 'warning' : 'primary'" 
          :icon="isPlaying ? 'VideoPause' : 'VideoPlay'"
          @click="togglePlay"
          :disabled="!hasData"
        >
          {{ isPlaying ? '暂停' : '播放' }}
        </el-button>
        <el-button 
          size="small" 
          circle 
          icon="Refresh" 
          @click="fetchData" 
          :loading="loading"
        ></el-button>
      </div>
    </div>

    <!-- 分时时间轴滑块控制器 -->
    <div class="timeline-control-bar" v-if="hasData && chartData.times.length > 0">
      <div class="timeline-slider-wrapper">
        <div class="timeline-phase-labels">
          <span>上午 {{ morningStartTime }} - {{ morningEndTime }}</span>
          <span>下午 {{ afternoonStartTime }} - {{ afternoonEndTime }}</span>
        </div>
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
    </div>
    
    <!-- 图表展示区域 -->
    <div class="intraday-content" v-loading="loading && !hasData">
      <div v-if="!hasData && !loading" class="empty-state">
        暂无当天的分时资金数据，请等待开盘或确认抓取服务已启动
      </div>
      
      <div v-else class="chart-wrapper">
        <div class="chart-container" ref="chartRef"></div>
      </div>
    </div>

    <!-- 弹窗 -->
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
import { getChartTheme, chartTooltip, onChartThemeChange } from '@/utils/chartTheme'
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

const openSectorDialog = (sectorName) => {
  selectedSectorName.value = sectorName
  // 根据名称在最新列表中反查 sector_code
  const found = rankingList.value.find(r => r.sector_name === sectorName)
  selectedSectorCode.value = found ? (found.sector_code || '') : ''
  dialogVisible.value = true
}

const chartRef = ref(null)
let chartInstance = null
const loading = ref(false)
const hasData = ref(false)
let pollTimer = null

// 播放控制
const isPlaying = ref(false)
let playTimer = null
const currentTimeIndex = ref(0)

const rankingList = ref([])
const chartData = reactive({
  times: [],
  series: []
})

// 计算标题与当前选定时间
const chartTitle = computed(() => {
  const dateStr = props.baseDate || new Date().toISOString().slice(0, 10)
  const [year, month, day] = dateStr.split('-')
  const formattedDate = `${year}年${month}月${day}日`
  return `${formattedDate} 主力资金流向`
})

const currentTimeStr = computed(() => {
  if (!chartData.times || chartData.times.length === 0) return ''
  return chartData.times[currentTimeIndex.value] || ''
})

// 时间轴区间标签
const morningStartTime = computed(() => chartData.times[0] || '09:31')
const morningEndTime = computed(() => {
  const morningTimes = chartData.times.filter(t => t <= '11:30')
  return morningTimes.length > 0 ? morningTimes[morningTimes.length - 1] : '11:30'
})
const afternoonStartTime = computed(() => {
  const afternoonTimes = chartData.times.filter(t => t >= '13:00')
  return afternoonTimes.length > 0 ? afternoonTimes[0] : '13:00'
})
const afternoonEndTime = computed(() => {
  if (!chartData.times.length) return '15:00'
  return chartData.times[chartData.times.length - 1]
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

// 当前截面排名前 30 提取与计算
const currentSnapshotData = computed(() => {
  if (!chartData.series || chartData.series.length === 0 || !chartData.times.length) {
    return { list: [], maxInflow: null, maxOutflow: null }
  }

  const idx = Math.min(Math.max(currentTimeIndex.value, 0), chartData.times.length - 1)
  
  // 获取当前时间点所有板块的净额
  const allList = chartData.series.map(s => {
    const val = s.data && s.data[idx] !== undefined && s.data[idx] !== null ? s.data[idx] : 0
    return {
      name: s.name,
      amount: Number(val)
    }
  })

  // 按金额从大到小排序
  allList.sort((a, b) => b.amount - a.amount)

  // 提取极值
  const positives = allList.filter(item => item.amount > 0)
  const negatives = allList.filter(item => item.amount < 0)
  
  const maxInflow = positives.length > 0 ? positives[0] : null
  const maxOutflow = negatives.length > 0 ? negatives[negatives.length - 1] : null

  // 截取 Top 30（保证流入榜与流出榜都均衡展示）
  let displayList = []
  if (allList.length <= 30) {
    displayList = allList
  } else {
    // 若正数较多，最多取前 15 个正数，剩下名额给负数；反之亦然
    const posCount = Math.min(positives.length, 15)
    const negCount = Math.min(negatives.length, 30 - posCount)
    
    const topPos = positives.slice(0, posCount)
    const topNeg = negatives.slice(negatives.length - negCount)
    
    displayList = [...topPos, ...topNeg]
    displayList.sort((a, b) => b.amount - a.amount)
  }

  return {
    list: displayList,
    maxInflow,
    maxOutflow
  }
})

const maxInflow = computed(() => currentSnapshotData.value.maxInflow)
const maxOutflow = computed(() => currentSnapshotData.value.maxOutflow)

// 格式化滑块 Tooltip
const formatSliderTooltip = (val) => {
  if (!chartData.times || !chartData.times[val]) return ''
  return `时间: ${chartData.times[val]}`
}

const onSliderChange = () => {
  updateChartOption()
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
  
  // 如果已经在末尾，从头开始
  if (currentTimeIndex.value >= chartData.times.length - 1) {
    currentTimeIndex.value = 0
  }
  
  if (playTimer) clearInterval(playTimer)
  playTimer = setInterval(() => {
    if (currentTimeIndex.value < chartData.times.length - 1) {
      currentTimeIndex.value++
      updateChartOption()
    } else {
      pausePlay()
    }
  }, 200)
}

const pausePlay = () => {
  isPlaying.value = false
  if (playTimer) {
    clearInterval(playTimer)
    playTimer = null
  }
}

// ECharts 初始化与更新
const initChart = () => {
  if (!chartRef.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value, getChartTheme())
    
    // 点击条目打开板块详情
    chartInstance.on('click', (params) => {
      if (params && params.name) {
        openSectorDialog(params.name)
      }
    })
  }
  updateChartOption()
}

const updateChartOption = () => {
  if (!chartInstance) return
  
  const { list } = currentSnapshotData.value
  if (!list.length) {
    chartInstance.clear()
    return
  }

  const sectorNames = list.map(item => item.name)
  const sectorValues = list.map(item => item.amount)

  // 计算 X 轴对称范围，确保 0 轴居中
  let maxAbs = 10
  sectorValues.forEach(v => {
    if (Math.abs(v) > maxAbs) maxAbs = Math.abs(v)
  })
  maxAbs = Math.ceil(maxAbs * 1.1)

  const isDark = document.documentElement.classList.contains('dark')
  const textColor = isDark ? '#e0e0e0' : '#333333'
  const subTextColor = isDark ? '#a0a0a0' : '#666666'
  const splitLineColor = isDark ? 'rgba(255, 255, 255, 0.08)' : 'rgba(0, 0, 0, 0.06)'
  const zeroLineColor = isDark ? '#777777' : '#999999'

  const option = {
    tooltip: {
      ...chartTooltip,
      trigger: 'axis',
      axisPointer: {
        type: 'shadow'
      },
      formatter: (params) => {
        if (!params || !params.length) return ''
        const p = params[0]
        const val = p.value
        const sign = val > 0 ? '+' : ''
        const color = val > 0 ? '#e74c3c' : (val < 0 ? '#009966' : '#999')
        return `
          <div style="font-weight: 600; margin-bottom: 4px; color: ${textColor};">${p.name}</div>
          <div style="display: flex; justify-content: space-between; gap: 16px; font-size: 13px;">
            <span>主力净额:</span>
            <span style="color: ${color}; font-weight: bold;">${sign}${val.toFixed(2)} 亿元</span>
          </div>
          <div style="font-size: 11px; color: #999; margin-top: 4px;">点击可查看成分股及游资动向</div>
        `
      }
    },
    grid: {
      top: 20,
      bottom: 50,
      left: 100,
      right: 100,
      containLabel: false
    },
    xAxis: {
      type: 'value',
      min: -maxAbs,
      max: maxAbs,
      name: '主力资金净流入/流出 (亿元)',
      nameLocation: 'center',
      nameGap: 30,
      nameTextStyle: {
        color: subTextColor,
        fontSize: 12
      },
      axisLine: {
        show: true,
        lineStyle: {
          color: zeroLineColor
        }
      },
      axisLabel: {
        color: subTextColor,
        formatter: '{value}'
      },
      splitLine: {
        lineStyle: {
          color: splitLineColor,
          type: 'dashed'
        }
      }
    },
    yAxis: {
      type: 'category',
      inverse: true, // 降序自上而下
      data: sectorNames,
      axisLine: {
        show: true,
        lineStyle: {
          color: zeroLineColor
        }
      },
      axisTick: {
        show: false
      },
      axisLabel: {
        color: textColor,
        fontSize: 12,
        fontWeight: 500,
        margin: 12,
        cursor: 'pointer'
      }
    },
    series: [
      {
        name: '主力净流入/流出',
        type: 'bar',
        data: sectorValues,
        barMaxWidth: 16,
        itemStyle: {
          color: (params) => {
            return params.value >= 0 ? '#e74c3c' : '#009966'
          },
          borderRadius: (params) => {
            return params.value >= 0 ? [0, 3, 3, 0] : [3, 0, 0, 3]
          }
        },
        label: {
          show: true,
          position: (params) => params.value >= 0 ? 'right' : 'left',
          distance: 6,
          formatter: (params) => {
            const val = params.value
            if (val === undefined || val === null) return ''
            return `${val > 0 ? '+' : ''}${val.toFixed(1)}亿`
          },
          fontSize: 11,
          fontWeight: 600,
          color: (params) => params.value >= 0 ? '#e74c3c' : '#009966'
        }
      }
    ],
    // 右下角图例标识
    graphic: [
      {
        type: 'group',
        right: 20,
        bottom: 12,
        children: [
          {
            type: 'rect',
            shape: { width: 14, height: 10, r: 2 },
            style: { fill: '#e74c3c' },
            left: 0,
            top: 2
          },
          {
            type: 'text',
            style: { text: '主力净流入', fill: subTextColor, font: '12px sans-serif' },
            left: 18,
            top: 0
          },
          {
            type: 'rect',
            shape: { width: 14, height: 10, r: 2 },
            style: { fill: '#009966' },
            left: 96,
            top: 2
          },
          {
            type: 'text',
            style: { text: '主力净流出', fill: subTextColor, font: '12px sans-serif' },
            left: 114,
            top: 0
          }
        ]
      }
    ]
  }

  chartInstance.setOption(option, true)
}

// 请求分时数据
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
        
        // 默认定位到最新的时间节点
        if (!isPlaying.value) {
          currentTimeIndex.value = data.times.length - 1
        }
        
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
    chartInstance.dispose()
    chartInstance = echarts.init(chartRef.value, getChartTheme())
    updateChartOption()
  }
})

const handleResize = () => {
  if (chartInstance) {
    chartInstance.resize()
  }
}

watch(() => props.baseDate, () => {
  pausePlay()
  fetchData()
})

onMounted(() => {
  fetchData()
  window.addEventListener('resize', handleResize)
  
  // 盘中每分钟轮询最新快照
  pollTimer = setInterval(() => {
    fetchData()
  }, 60000)
})

onUnmounted(() => {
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
  background: var(--bg-card);
  border-radius: 8px;
  padding: 16px 20px;
  margin-top: 16px;
  box-shadow: 0 1px 3px rgba(0,0,0,0.05);
  display: flex;
  flex-direction: column;
  min-height: 720px;
}

.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 14px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 20px;
  flex-wrap: wrap;
}

.panel-title {
  font-size: 18px;
  font-weight: 700;
  margin: 0;
  color: var(--text-primary);
  letter-spacing: 0.5px;
}

.summary-tags {
  display: flex;
  align-items: center;
  gap: 16px;
}

.tag-item {
  font-size: 13px;
  padding: 3px 10px;
  border-radius: 4px;
  font-weight: 500;
}

.tag-outflow {
  background: rgba(0, 153, 102, 0.1);
  color: #009966;
  border: 1px solid rgba(0, 153, 102, 0.2);
}

.tag-inflow {
  background: rgba(231, 76, 60, 0.1);
  color: #e74c3c;
  border: 1px solid rgba(231, 76, 60, 0.2);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.time-badge {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-secondary);
  background: var(--bg-page);
  padding: 4px 10px;
  border-radius: 4px;
  border: 1px solid var(--border-color);
}

/* 时间轴控制条 */
.timeline-control-bar {
  background: var(--bg-page);
  border: 1px solid var(--border-color);
  border-radius: 6px;
  padding: 10px 24px 6px 24px;
  margin-bottom: 12px;
}

.timeline-phase-labels {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  font-weight: 500;
  color: var(--text-secondary);
  margin-bottom: 2px;
}

.custom-timeline-slider {
  margin: 0 4px;
}

:deep(.el-slider__marks-text) {
  font-size: 11px;
  color: var(--text-secondary);
  margin-top: 6px;
}

/* 图表容器 */
.intraday-content {
  flex: 1;
  min-height: 560px;
  position: relative;
  display: flex;
  flex-direction: column;
}

.chart-wrapper {
  flex: 1;
  width: 100%;
  height: 100%;
  min-height: 560px;
}

.chart-container {
  width: 100%;
  height: 100%;
  min-height: 560px;
}

.empty-state {
  height: 100%;
  min-height: 400px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-secondary);
  font-size: 14px;
}

/* 暗色主题微调 */
html.dark .tag-outflow {
  background: rgba(0, 153, 102, 0.2);
  color: #2ecc71;
  border-color: rgba(0, 153, 102, 0.3);
}

html.dark .tag-inflow {
  background: rgba(231, 76, 60, 0.2);
  color: #ff6b6b;
  border-color: rgba(231, 76, 60, 0.3);
}
</style>
