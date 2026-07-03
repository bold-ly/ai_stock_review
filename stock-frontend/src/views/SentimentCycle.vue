<template>
  <div class="sentiment-cycle-page">
    <!-- 顶部控制栏 -->
    <div class="control-bar">
      <div class="control-left">
        <div class="control-pill date-pill">
          <el-icon class="muted"><Filter /></el-icon>
          <span class="muted">选择日期范围</span>
          <el-date-picker
            v-model="dateRange"
            type="daterange"
            range-separator="-"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            value-format="YYYY-MM-DD"
            format="YYYY-MM-DD"
            :clearable="false"
            class="custom-date-picker"
          />
        </div>

        <el-button type="primary" round :loading="loading" class="action-btn" @click="handleRefresh">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
        
        <span class="data-hint">数据提示: {{ chartData.length }}个交易日</span>
      </div>
    </div>

    <!-- 图表容器区 -->
    <div class="chart-panel">
      <div class="chart-header">
        <div class="chart-title-area">
          <span class="chart-title">情绪周期图</span>
          <span class="chart-subtitle">涨停/跌停/连板/炸板/晋级率/市场涨跌 综合监控</span>
        </div>
        <el-dropdown trigger="click" @command="handleLegendControl">
          <el-button class="control-dropdown-btn">
            显示控制 <el-icon class="el-icon--right"><ArrowDown /></el-icon>
          </el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="all">显示全部</el-dropdown-item>
              <el-dropdown-item command="basic">仅显示基础指标</el-dropdown-item>
              <el-dropdown-item command="rate">仅显示比率指标</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
      
      <div v-loading="loading" class="chart-wrapper">
        <div ref="chartRef" class="echarts-container"></div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch, shallowRef } from 'vue'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})
import { Filter, Refresh, ArrowDown } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getSentimentCycleData } from '@/api/sentiment'
import { getChartTheme, onChartThemeChange } from '@/utils/chartTheme'

// 日期范围，默认取最近 90 天（约 60 个交易日），结束日期=今天
const _formatDate = (d) => {
  const y = d.getFullYear()
  const m = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${y}-${m}-${day}`
}
const _today = new Date()
const _start = new Date()
_start.setDate(_start.getDate() - 90)
const dateRange = ref([_formatDate(_start), _formatDate(_today)])
const loading = ref(false)
const chartData = ref([])

const chartRef = ref(null)
const chartInstance = shallowRef(null)
/** 渲染时写入，图例切换时复用，防止 Y 轴随可见系列重算 */
const axisBounds = ref(null)

// 颜色定义 — 线条尽量用深色，面积层可略浅
const colors = {
  upCount: '#DC2626',           // 涨停数 红
  downCount: '#059669',         // 跌停数 绿
  streakCount: '#1E40AF',       // 连板数 蓝 (柱)
  heightCount: '#7C3AED',       // 高度板高度 紫 (柱)
  brokenCount: '#D97706',       // 炸板数 橙
  marketUpCount: '#C2410C',     // 市场上涨数 深橙 (线+浅面积)
  marketDownCount: '#047857',   // 市场下跌数 深绿 (线+浅面积)
  sma5MarketUp: '#B91C1C',      // SMA5 上涨数
  xma5MarketDown: '#0F766E',    // XMA5 下跌数
  streakSuccessRate: '#CA8A04', // 连板晋级率 金
  brokenRate: '#DB2777',        // 炸板率 玫红
  marketUpRate: '#6D28D9',      // 市场涨幅 紫
  volume: '#64748B'             // 成交量 灰 (柱)
}

// 轴刻度色（与指标族对应，便于对照读数）
const axisColors = {
  count: '#334155',
  percent: '#6D28D9',
  volume: '#475569',
  market: '#C2410C'
}

/** 从数据数组取有效最大值 */
function _maxOf(arrays) {
  let m = 0
  for (const arr of arrays) {
    for (const v of arr) {
      const n = Number(v)
      if (Number.isFinite(n)) m = Math.max(m, n)
    }
  }
  return m
}

/** 从数据数组取有效最小值 */
function _minOf(arrays) {
  let m = null
  for (const arr of arrays) {
    for (const v of arr) {
      const n = Number(v)
      if (Number.isFinite(n)) m = m === null ? n : Math.min(m, n)
    }
  }
  return m ?? 0
}

/** 向上取整到「好看」的刻度 */
function _niceCeil(val, minVal = 5) {
  if (!val || val <= 0) return minVal
  const exp = Math.pow(10, Math.floor(Math.log10(val)))
  const step = val / exp <= 2 ? exp : val / exp <= 5 ? 2 * exp : 5 * exp
  return Math.ceil(val / step) * step
}

/** 向下取整到「好看」的刻度（支持负数） */
function _niceFloor(val) {
  if (val >= 0) return 0
  const abs = Math.abs(val)
  const exp = Math.pow(10, Math.floor(Math.log10(abs)))
  const step = abs / exp <= 2 ? exp : abs / exp <= 5 ? 2 * exp : 5 * exp
  return -Math.ceil(abs / step) * step
}

/** 构建 4 条 Y 轴配置（固定 min/max，图例切换时不跳动） */
function buildYAxis(bounds) {
  if (!bounds) return []
  const t = getChartTheme()
  const { countAxisMax, pctMin, pctMax, volMax, marketMax } = bounds
  const pctSpan = Math.max(pctMax - pctMin, 1)
  return [
    {
      type: 'value',
      name: '数量/高度',
      min: 0,
      max: countAxisMax,
      interval: countAxisMax / 5,
      nameTextStyle: { color: axisColors.count, fontSize: 11, fontWeight: 600 },
      position: 'left',
      splitLine: { lineStyle: { type: 'dashed', color: t.splitLineColor } },
      axisLine: { show: true, lineStyle: { color: axisColors.count, width: 1.5 } },
      axisTick: { show: true, lineStyle: { color: axisColors.count } },
      axisLabel: { color: axisColors.count, fontSize: 11 }
    },
    {
      type: 'value',
      name: '比率(%)',
      min: pctMin,
      max: pctMax,
      interval: pctSpan / 4,
      nameTextStyle: { color: axisColors.percent, fontSize: 11, fontWeight: 600 },
      position: 'right',
      splitLine: { show: false },
      axisLine: { show: true, lineStyle: { color: axisColors.percent, width: 1.5 } },
      axisTick: { show: true, lineStyle: { color: axisColors.percent } },
      axisLabel: { color: axisColors.percent, fontSize: 11, formatter: '{value}%' }
    },
    {
      type: 'value',
      name: '成交(千亿)',
      min: 0,
      max: volMax,
      interval: volMax / 4,
      nameTextStyle: { color: axisColors.volume, fontSize: 10, fontWeight: 600 },
      position: 'right',
      offset: 52,
      splitLine: { show: false },
      axisLine: { show: true, lineStyle: { color: axisColors.volume, width: 1 } },
      axisTick: { show: true, lineStyle: { color: axisColors.volume } },
      axisLabel: { color: axisColors.volume, fontSize: 10, formatter: '{value}' }
    },
    {
      type: 'value',
      name: '涨跌家数',
      min: 0,
      max: marketMax,
      interval: marketMax / 4,
      nameTextStyle: { color: axisColors.market, fontSize: 10, fontWeight: 600 },
      position: 'right',
      offset: 104,
      splitLine: { show: false },
      axisLine: { show: true, lineStyle: { color: axisColors.market, width: 1 } },
      axisTick: { show: true, lineStyle: { color: axisColors.market } },
      axisLabel: {
        color: axisColors.market,
        fontSize: 10,
        formatter: (v) => (v >= 1000 ? `${(v / 1000).toFixed(1)}k` : String(v))
      }
    }
  ]
}

// 获取数据
const fetchData = async () => {
  loading.value = true
  try {
    const res = await getSentimentCycleData({
      startDate: dateRange.value[0],
      endDate: dateRange.value[1]
    })
    
    if (res && res.success) {
      chartData.value = res.data || []
      renderChart()
    }
  } catch (error) {
    console.error('获取情绪周期数据失败:', error)
  } finally {
    loading.value = false
  }
}

const handleRefresh = () => {
  fetchData()
}

// 监听日期变化
watch(dateRange, () => {
  fetchData()
})

// 图表显示控制
const handleLegendControl = (command) => {
  if (!chartInstance.value) return
  
  const allLegends = [
    '涨停数', '跌停数', '连板数', '高度板高度', '炸板数',
    '市场上涨数', '市场下跌数', 'SMA(5)市场上涨数', 'XMA(5)市场下跌数',
    '连板晋级率', '炸板率', '市场涨幅', '成交量'
  ]
  
  let selected = {}
  
  if (command === 'all') {
    allLegends.forEach(l => selected[l] = true)
  } else if (command === 'basic') {
    allLegends.forEach(l => selected[l] = false)
    selected['涨停数'] = true
    selected['跌停数'] = true
    selected['连板数'] = true
    selected['高度板高度'] = true
    selected['成交量'] = true
  } else if (command === 'rate') {
    allLegends.forEach(l => selected[l] = false)
    selected['连板晋级率'] = true
    selected['炸板率'] = true
    selected['市场涨幅'] = true
  }
  
  chartInstance.value.setOption({
    legend: { selected },
    yAxis: buildYAxis(axisBounds.value)
  })
}

// 渲染图表
const renderChart = () => {
  if (!chartRef.value) return
  
  if (!chartInstance.value) {
    chartInstance.value = echarts.init(chartRef.value)
    chartInstance.value.on('legendselectchanged', () => {
      if (axisBounds.value) {
        chartInstance.value.setOption({ yAxis: buildYAxis(axisBounds.value) })
      }
    })
  }
  
  const xAxisData = chartData.value.map(item => item.date)
  const d = chartData.value

  // 预计算各轴固定范围：图例隐藏/显示时不再重算刻度，避免线条「跳动」
  const countAxisMax = _niceCeil(_maxOf([
    d.map(i => i.upCount), d.map(i => i.downCount), d.map(i => i.streakCount),
    d.map(i => i.heightCount), d.map(i => i.brokenCount)
  ]), 10)

  const pctMin = _niceFloor(_minOf([d.map(i => i.streakSuccessRate), d.map(i => i.brokenRate), d.map(i => i.marketUpRate)]))
  const pctMax = _niceCeil(_maxOf([
    d.map(i => i.streakSuccessRate), d.map(i => i.brokenRate), d.map(i => i.marketUpRate)
  ]), 10)

  const volMax = _niceCeil(d.map(i => i.volume), 5)
  const marketMax = _niceCeil(_maxOf([
    d.map(i => i.marketUpCount), d.map(i => i.marketDownCount),
    d.map(i => i.sma5MarketUp), d.map(i => i.xma5MarketDown)
  ]), 500)

  axisBounds.value = { countAxisMax, pctMin, pctMax, volMax, marketMax }

  const t = getChartTheme()

  const option = {
    title: {
      text: '情绪周期图',
      subtext: '涨停 · 跌停 · 连板 · 炸板 · 晋级率 · 市场涨跌 综合监控',
      left: 'center',
      top: 8,
      textStyle: { fontSize: 16, fontWeight: 600, color: t.textColor },
      subtextStyle: { fontSize: 11, color: t.subTextColor }
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross', crossStyle: { color: t.axisLineColor } },
      backgroundColor: t.backgroundColor,
      borderColor: t.axisLineColor,
      borderWidth: 1,
      padding: [10, 15],
      textStyle: { color: t.textColor, fontSize: 12 },
      formatter: function (params) {
        let date = params[0].axisValue
        let html = `<div style="font-weight:bold;margin-bottom:8px;text-align:center;border-bottom:1px solid ${t.axisLineColor};padding-bottom:5px;">📅 ${date}</div>`
        
        // 按照特定的顺序和颜色渲染 tooltip
        const labelMap = {
          '涨停数': { color: colors.upCount, suffix: '个' },
          '跌停数': { color: colors.downCount, suffix: '个' },
          '连板数': { color: colors.streakCount, suffix: '个' },
          '高度板高度': { color: colors.heightCount, suffix: '板' },
          '炸板数': { color: colors.brokenCount, suffix: '个' },
          '市场上涨数': { color: colors.marketUpCount, suffix: '个' },
          '市场下跌数': { color: colors.marketDownCount, suffix: '个' },
          'SMA(5)市场上涨数': { color: colors.sma5MarketUp, suffix: '个' },
          'XMA(5)市场下跌数': { color: colors.xma5MarketDown, suffix: '个' },
          '连板晋级率': { color: colors.streakSuccessRate, suffix: '%' },
          '炸板率': { color: colors.brokenRate, suffix: '%' },
          '市场涨幅': { color: colors.marketUpRate, suffix: '%' },
          '成交量': { color: colors.volume, suffix: '千亿' }
        }
        
        params.forEach(param => {
          const config = labelMap[param.seriesName]
          if (config) {
            html += `<div style="display:flex;justify-content:space-between;line-height:20px;min-width:180px;">
              <span style="color:${config.color};">${param.seriesName}:</span>
              <span style="color:${config.color};font-weight:600;margin-left:16px;">${param.value}${config.suffix}</span>
            </div>`
          }
        })
        
        return html
      }
    },
    legend: {
      type: 'scroll',
      bottom: 0,
      icon: 'roundRect',
      itemWidth: 14,
      itemHeight: 8,
      itemGap: 12,
      textStyle: { fontSize: 11, color: t.textColor }
    },
    grid: {
      top: 72,
      left: 58,
      right: 118, // 右侧 3 条刻度轴：百分比 / 成交量 / 市场家数
      bottom: 62,
      containLabel: true
    },
    dataZoom: [
      {
        type: 'inside',
        start: 0,
        end: 100
      }
    ],
    xAxis: {
      type: 'category',
      data: xAxisData,
      axisLabel: {
        rotate: 35,
        color: t.textColor,
        fontSize: 11
      },
      axisLine: { lineStyle: { color: t.axisLineColor } },
      axisTick: { alignWithLabel: true, lineStyle: { color: t.axisLineColor } }
    },
    yAxis: buildYAxis(axisBounds.value),
    series: [
      // === 柱状图类 ===
      {
        name: '连板数',
        type: 'bar',
        yAxisIndex: 0,
        itemStyle: { color: colors.streakCount, borderRadius: [2, 2, 0, 0] },
        data: chartData.value.map(item => item.streakCount),
        barMaxWidth: 12
      },
      {
        name: '高度板高度',
        type: 'bar',
        yAxisIndex: 0,
        itemStyle: { color: colors.heightCount, borderRadius: [2, 2, 0, 0] },
        data: chartData.value.map(item => item.heightCount),
        barMaxWidth: 12
      },
      // === 主轴折线图类 (左Y轴) ===
      {
        name: '涨停数',
        type: 'line',
        yAxisIndex: 0,
        symbol: 'circle',
        symbolSize: 5,
        itemStyle: { color: colors.upCount },
        lineStyle: { width: 2.5 },
        data: chartData.value.map(item => item.upCount),
        label: { show: true, position: 'top', color: colors.upCount, fontSize: 10, fontWeight: 600 }
      },
      {
        name: '跌停数',
        type: 'line',
        yAxisIndex: 0,
        symbol: 'triangle',
        symbolSize: 5,
        itemStyle: { color: colors.downCount },
        lineStyle: { width: 1.5, type: 'dashed' },
        data: chartData.value.map(item => item.downCount)
      },
      {
        name: '炸板数',
        type: 'line',
        yAxisIndex: 0,
        symbol: 'diamond',
        symbolSize: 4,
        itemStyle: { color: colors.brokenCount },
        lineStyle: { width: 1.5, type: 'dashed' },
        data: chartData.value.map(item => item.brokenCount)
      },
      // === 百分比轴折线图 (右Y轴1) ===
      {
        name: '连板晋级率',
        type: 'line',
        yAxisIndex: 1,
        symbol: 'none',
        itemStyle: { color: colors.streakSuccessRate },
        lineStyle: { width: 2, type: 'dotted', color: colors.streakSuccessRate },
        data: d.map(item => item.streakSuccessRate)
      },
      {
        name: '炸板率',
        type: 'line',
        yAxisIndex: 1,
        symbol: 'none',
        itemStyle: { color: colors.brokenRate },
        lineStyle: { width: 2, type: 'dotted', color: colors.brokenRate },
        data: d.map(item => item.brokenRate)
      },
      {
        name: '市场涨幅',
        type: 'line',
        yAxisIndex: 1,
        symbol: 'none',
        itemStyle: { color: colors.marketUpRate },
        lineStyle: { width: 2, type: 'dashed', color: colors.marketUpRate },
        data: d.map(item => item.marketUpRate)
      },
      // === 市场家数 (右Y轴3，固定刻度) ===
      {
        name: '市场上涨数',
        type: 'line',
        yAxisIndex: 3,
        symbol: 'none',
        itemStyle: { color: colors.marketUpCount },
        lineStyle: { width: 1.5, color: colors.marketUpCount },
        areaStyle: { color: colors.marketUpCount, opacity: 0.12 },
        data: d.map(item => item.marketUpCount)
      },
      {
        name: '市场下跌数',
        type: 'line',
        yAxisIndex: 3,
        symbol: 'none',
        itemStyle: { color: colors.marketDownCount },
        lineStyle: { width: 1.5, color: colors.marketDownCount },
        areaStyle: { color: colors.marketDownCount, opacity: 0.12 },
        data: d.map(item => item.marketDownCount)
      },
      {
        name: 'SMA(5)市场上涨数',
        type: 'line',
        yAxisIndex: 3,
        symbol: 'none',
        itemStyle: { color: colors.sma5MarketUp },
        lineStyle: { width: 2, color: colors.sma5MarketUp },
        data: d.map(item => item.sma5MarketUp)
      },
      {
        name: 'XMA(5)市场下跌数',
        type: 'line',
        yAxisIndex: 3,
        symbol: 'none',
        itemStyle: { color: colors.xma5MarketDown },
        lineStyle: { width: 2, color: colors.xma5MarketDown },
        data: d.map(item => item.xma5MarketDown)
      },
      // === 成交量 (右Y轴2，固定刻度) ===
      {
        name: '成交量',
        type: 'bar',
        yAxisIndex: 2,
        itemStyle: { color: colors.volume, opacity: 0.35 },
        barWidth: 2,
        data: d.map(item => item.volume)
      }
    ]
  }
  
  chartInstance.value.setOption(option, true)
}

// 处理窗口大小变化
const handleResize = () => {
  if (chartInstance.value) {
    chartInstance.value.resize()
  }
}

let removeThemeListener = null

onMounted(() => {
  if (props.isPreview) return
  fetchData()
  window.addEventListener('resize', handleResize)
  removeThemeListener = onChartThemeChange(() => {
    if (chartData.value.length) renderChart()
  })
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  if (removeThemeListener) removeThemeListener()
  if (chartInstance.value) {
    chartInstance.value.dispose()
    chartInstance.value = null
  }
})
</script>

<style scoped>
.sentiment-cycle-page {
  padding: 18px;
  background: var(--page-bg-color);
  min-height: 100%;
  display: flex;
  flex-direction: column;
  gap: 18px;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
}

/* ===== 控制栏 ===== */
.control-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  padding: 14px 20px;
  border-radius: 8px;
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
}

.control-left {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.control-pill {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 16px;
  border-radius: 18px;
  background: var(--dash-tab-bg);
  border: 1px solid var(--border-color-lighter);
}

.muted {
  color: var(--text-color-secondary);
  font-size: 13px;
  white-space: nowrap;
}

.custom-date-picker {
  width: 260px !important;
}

.custom-date-picker :deep(.el-range-input) {
  font-weight: 600;
  color: var(--text-color-primary);
}

.custom-date-picker :deep(.el-input__wrapper) {
  background: transparent;
  box-shadow: none;
  padding: 0;
}

.action-btn {
  height: 36px;
  border-radius: 18px;
  font-weight: 600;
  padding: 0 20px;
}

.data-hint {
  color: var(--text-color-secondary);
  font-size: 13px;
  margin-left: 10px;
}

/* ===== 图表容器 ===== */
.chart-panel {
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
  flex: 1;
  display: flex;
  flex-direction: column;
}

.chart-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}

.chart-title-area {
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
}

.chart-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-color-primary);
}

.chart-subtitle {
  font-size: 12px;
  color: var(--text-color-secondary);
}

.control-dropdown-btn {
  color: #409eff;
  border-color: var(--border-color-lighter);
  background-color: var(--dash-tab-bg);
  border-radius: 4px;
}

.chart-wrapper {
  flex: 1;
  min-height: 600px;
  width: 100%;
}

.echarts-container {
  width: 100%;
  height: 100%;
  min-height: 600px;
}
</style>
