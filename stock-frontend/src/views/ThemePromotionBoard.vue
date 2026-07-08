<template>
  <div class="theme-promotion-board-page">
    <header class="page-header">
      <div class="header-left">
        <h1 class="page-title">多题材连板晋级分析看板</h1>
      </div>
      <div class="header-actions">
        <span class="filter-label">截止交易日</span>
        <el-date-picker
          v-model="queryDate"
          type="date"
          value-format="YYYY-MM-DD"
          format="YYYY-MM-DD"
          :clearable="false"
          :editable="false"
          class="date-picker"
        />
        <span class="filter-label">区间</span>
        <el-select v-model="queryDays" class="days-select" @change="fetchData(false)">
          <el-option label="1日" :value="1" />
          <el-option label="5日" :value="5" />
          <el-option label="10日" :value="10" />
          <el-option label="15日" :value="15" />
          <el-option label="20日" :value="20" />
          <el-option label="30日" :value="30" />
        </el-select>
        <el-button type="primary" round :loading="loading" @click="fetchData(false)">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
      </div>
    </header>

    <div class="main-grid" v-loading="loading">
      <section class="panel left-panel">
        <template v-if="isMultiDay">
          <div class="panel-title">题材强度趋势</div>
          <div ref="primaryChartRef" class="chart-box chart-box--md" />

          <div class="panel-subtitle">题材排名演变</div>
          <div ref="rankChartRef" class="chart-box chart-box--md" />
        </template>
        <template v-else>
          <div class="panel-title">题材强度排名构成</div>
          <div class="chart-hint">固定 10 个行业题材 · 堆叠条展示末日强度构成</div>
          <div ref="primaryChartRef" class="chart-box chart-box--lg" />
        </template>
      </section>

      <section class="panel right-panel">
        <div class="panel-title-row">
          <div class="panel-title-left">
            当前题材 · {{ radarThemeName || '--' }}
            <span v-if="selectedTrendDate" class="meta-date">({{ selectedTrendDate.slice(5) }})</span>
          </div>
          <div class="radar-toolbar" v-if="fixedThemes.length">
            <span class="filter-label">切换</span>
            <el-select v-model="radarThemeName" class="theme-select" @change="onRadarThemeChange" :disabled="!radarThemeName">
              <el-option v-for="t in fixedThemes" :key="t" :label="t" :value="t" />
            </el-select>
          </div>
        </div>
        <div v-if="!radarThemeData" class="empty-block">请从左侧图表选择题材或从上方下拉选择</div>
        <div class="panel-subtitle">题材画像雷达</div>
        <div ref="radarChartRef" class="chart-box chart-box--md" />

        <div class="panel-subtitle">代表股结构</div>
        <div ref="roleChartRef" class="chart-box chart-box--md" />
      </section>
    </div>

    <section class="panel heatmap-panel" v-loading="loading">
      <div class="panel-title">强度对比热力图</div>
      <div v-if="!isMultiDay" class="chart-hint">固定 10 个行业题材 · 行=题材 · 列=指标维度 · 按列归一化</div>
      <div ref="heatmapChartRef" class="chart-box chart-box--heatmap" />
    </section>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getThemePromotionDashboard } from '@/api/themePromotionBoard'
import { getLatestDate } from '@/utils/dateDefaults'
import { getChartTheme, chartGrid, chartTooltip, onChartThemeChange } from '@/utils/chartTheme'

const THEME_COLORS = [
  '#ff6b81', '#5eb3ff', '#ffc048', '#6ee7a0', '#a78bfa',
  '#f472b6', '#38bdf8', '#fbbf24', '#34d399', '#fb923c',
  '#c084fc', '#22d3ee'
]

const STACK_COLORS = {
  limitUp: '#ff6b81',
  change: '#ffc048',
  boards: '#5eb3ff',
  heat: '#9ca3af'
}

const queryDate = ref(getLatestDate())
const queryDays = ref(10)
const loading = ref(false)
const dashboard = ref({
  rankings: [],
  trend: {},
  stackedRanking: [],
  metricHeatmap: {},
  tradeDate: '',
  dateRange: {},
  days: 10,
  updatedAt: '',
  dailyRankings: {}
})
const radarThemeName = ref('')
const selectedTrendDate = ref('')

const primaryChartRef = ref(null)
const heatmapChartRef = ref(null)
const radarChartRef = ref(null)
const roleChartRef = ref(null)
const rankChartRef = ref(null)

let primaryChart = null
let heatmapChart = null
let radarChart = null
let roleChart = null
let rankChart = null
let removeThemeListener = null

const rankings = computed(() => dashboard.value.rankings || [])
const fixedThemes = computed(() => dashboard.value.fixedThemes || dashboard.value.trend?.fixedThemes || [])
const dailyRankings = computed(() => dashboard.value.dailyRankings || {})

const radarThemeData = computed(() => {
  if (!radarThemeName.value) return null
  const trend = dashboard.value.trend || {}
  const dates = trend.dates || []
  const date = selectedTrendDate.value || dates[dates.length - 1] || dashboard.value.tradeDate || ''
  const dayMap = dailyRankings.value[date] || {}
  return dayMap[radarThemeName.value] || null
})

function pickDefaultTheme(list) {
  if (!list.length) return null
  const fixed = fixedThemes.value
  if (fixed.length) {
    const hit = fixed.map(name => list.find(i => i.themeName === name)).find(Boolean)
    if (hit) return hit
  }
  return list[0]
}

const isMultiDay = computed(() => (dashboard.value.days || queryDays.value) > 1)

function getChartFont() {
  return 24
}

function initChart(refEl, instance) {
  if (!refEl.value) return instance
  if (!instance) return echarts.init(refEl.value)
  return instance
}

function selectThemeByName(name) {
  selectThemeByDateAndName('', name)
}

function selectThemeByDateAndName(shortDate, name) {
  const trend = dashboard.value.trend || {}
  const shortDates = trend.shortDates || []
  const fullDates = trend.dates || []
  const idx = shortDate ? shortDates.indexOf(shortDate) : -1
  const fullDate = idx >= 0 ? fullDates[idx] : ''

  radarThemeName.value = name
  selectedTrendDate.value = (fullDate && fullDate !== fullDates[fullDates.length - 1]) ? fullDate : ''

  renderRadarChart()
  renderRoleChart()
}

function onRadarThemeChange() {
  selectedTrendDate.value = ''
  renderRadarChart()
  renderRoleChart()
}

async function fetchData(forceRefresh = false) {
  loading.value = true
  try {
    const res = await getThemePromotionDashboard({
      date: queryDate.value,
      days: queryDays.value,
      forceRefresh
    })
    if (res.success && res.data) {
      dashboard.value = res.data
      const list = res.data.rankings || []
      const daily = res.data.dailyRankings || {}
      if (list.length) {
        const current = radarThemeName.value
        const found = list.find(i => i.themeName === current)
        if (found) {
          radarThemeName.value = found.themeName
        } else if (current && Object.keys(daily).some(d => daily[d] && daily[d][current])) {
          radarThemeName.value = current
        } else {
          const fallback = pickDefaultTheme(list)
          radarThemeName.value = fallback?.themeName || fixedThemes.value[0] || ''
        }
        selectedTrendDate.value = ''
      } else {
        radarThemeName.value = ''
        selectedTrendDate.value = ''
      }
      await nextTick()
      renderAllCharts()
    }
  } catch (e) {
    console.error(e)
  } finally {
    loading.value = false
  }
}

function renderAllCharts() {
  if (isMultiDay.value) {
    renderTrendLineChart()
  } else {
    renderStackedBarChart()
  }
  renderHeatmapChart()
  renderRadarChart()
  renderRoleChart()
  if (isMultiDay.value) renderRankChart()
}

function categoryXAxis(dates, theme) {
  return {
    type: 'category',
    data: dates,
    boundaryGap: false,
    axisTick: { alignWithLabel: true },
    axisLine: { lineStyle: { color: theme.axisLineColor } },
    axisLabel: { color: theme.textColor, fontSize: getChartFont() - 2 }
  }
}

function renderTrendLineChart() {
  primaryChart = initChart(primaryChartRef, primaryChart)
  if (!primaryChart) return
  const theme = getChartTheme()
  const trend = dashboard.value.trend || {}
  const dates = trend.shortDates || []
  const series = (trend.series || []).map((item, idx) => ({
    name: item.themeName,
    type: 'line',
    smooth: true,
    symbol: 'circle',
    symbolSize: 10,
    connectNulls: false,
    lineStyle: { width: 3 },
    itemStyle: { color: THEME_COLORS[idx % THEME_COLORS.length] },
    data: (item.scores || []).map(v => (v == null ? 0 : v))
  }))

  primaryChart.setOption({
    backgroundColor: 'transparent',
    color: THEME_COLORS,
    grid: { left: '4%', right: '6%', bottom: '10%', top: '18%', containLabel: true },
    tooltip: chartTooltip({
      trigger: 'axis',
      formatter: (params) => {
        const lines = [params[0]?.axisValue || '']
        params.forEach(p => {
          if (p.value == null || p.value === '' || Number(p.value) === 0) return
          lines.push(`${p.marker}${p.seriesName}: ${Number(p.value).toFixed(2)}`)
        })
        return lines.join('<br/>')
      }
    }),
    legend: {
      left: 'center',
      top: 0,
      itemWidth: 10,
      itemHeight: 8,
      itemGap: 5,
      textStyle: { color: theme.textColor, fontSize: 16 }
    },
    xAxis: categoryXAxis(dates, theme),
    yAxis: {
      type: 'value',
      name: '强度分',
      nameTextStyle: { color: theme.textColor, fontSize: getChartFont() - 2 },
      axisLabel: { color: theme.textColor, fontSize: getChartFont() - 2 },
      splitLine: { lineStyle: { color: theme.splitLineColor } }
    },
    series
  }, true)

  primaryChart.off('click')
  primaryChart.on('click', (params) => {
    if (params.seriesName && params.dataIndex != null) {
      const d = dates[params.dataIndex] || ''
      selectThemeByDateAndName(d, params.seriesName)
    }
  })
  primaryChart.resize()
}

function renderStackedBarChart() {
  primaryChart = initChart(primaryChartRef, primaryChart)
  if (!primaryChart) return
  const theme = getChartTheme()
  const items = dashboard.value.stackedRanking || []
  const names = items.map(i => i.themeName).reverse()
  const components = names.map(name => {
    const item = items.find(i => i.themeName === name)
    return item?.components || {}
  })

  primaryChart.setOption({
    backgroundColor: 'transparent',
    grid: { left: '2%', right: '8%', bottom: '4%', top: '6%', containLabel: true },
    tooltip: chartTooltip({
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: (params) => {
        const total = params.reduce((s, p) => s + (Number(p.value) || 0), 0)
        const lines = [`${params[0]?.name}<br/>强度分 ${total.toFixed(2)}`]
        params.forEach(p => lines.push(`${p.marker}${p.seriesName}: ${Number(p.value).toFixed(2)}`))
        return lines.join('<br/>')
      }
    }),
    legend: {
      top: 0,
      data: ['涨停贡献', '涨幅贡献', '连板贡献', '热度贡献'],
      textStyle: { color: theme.textColor, fontSize: getChartFont() - 2 }
    },
    xAxis: {
      type: 'value',
      axisLabel: { color: theme.textColor, fontSize: getChartFont() - 2 },
      splitLine: { lineStyle: { color: theme.splitLineColor } }
    },
    yAxis: {
      type: 'category',
      data: names,
      axisLabel: { color: theme.textColor, fontSize: getChartFont() - 2 },
      axisLine: { lineStyle: { color: theme.axisLineColor } }
    },
    series: [
      { name: '涨停贡献', type: 'bar', stack: 'total', data: components.map(c => c.limitUp || 0), itemStyle: { color: STACK_COLORS.limitUp } },
      { name: '涨幅贡献', type: 'bar', stack: 'total', data: components.map(c => c.change || 0), itemStyle: { color: STACK_COLORS.change } },
      { name: '连板贡献', type: 'bar', stack: 'total', data: components.map(c => c.boards || 0), itemStyle: { color: STACK_COLORS.boards } },
      { name: '热度贡献', type: 'bar', stack: 'total', data: components.map(c => c.heat || 0), itemStyle: { color: STACK_COLORS.heat } }
    ]
  }, true)

  primaryChart.off('click')
  primaryChart.on('click', (params) => {
    if (params.name) selectThemeByName(params.name)
  })
  primaryChart.resize()
}

function renderHeatmapChart() {
  heatmapChart = initChart(heatmapChartRef, heatmapChart)
  if (!heatmapChart) return
  const theme = getChartTheme()

  if (isMultiDay.value) {
    const heat = dashboard.value.trend?.heatmap || {}
    const yData = heat.themes || []
    const xData = heat.dates || []
    const values = []
    ;(heat.values || []).forEach((row, y) => {
      row.forEach((val, x) => {
        values.push([x, y, val != null ? val : '-'])
      })
    })
    const activeVals = values.filter(v => v[2] !== '-').map(v => v[2])
    const maxVal = Math.max(...activeVals, 1)

    heatmapChart.setOption({
      backgroundColor: 'transparent',
      grid: { left: '2%', right: '6%', bottom: '12%', top: '4%', containLabel: true },
      tooltip: {
        position: 'top',
        backgroundColor: theme.backgroundColor,
        borderColor: theme.axisLineColor,
        textStyle: { color: theme.textColor, fontSize: getChartFont() },
        formatter: (p) => {
          const [x, y, val] = p.data
          if (val === '-' || val == null) {
            return `${yData[y]}<br/>${xData[x]}<br/>当日无涨停`
          }
          return `${yData[y]}<br/>${xData[x]}<br/>强度分 ${Number(val).toFixed(2)}`
        }
      },
      xAxis: {
        type: 'category',
        data: xData,
        boundaryGap: true,
        splitArea: { show: true },
        axisLabel: { color: theme.textColor, fontSize: getChartFont() - 2 }
      },
      yAxis: {
        type: 'category',
        data: yData,
        splitArea: { show: true },
        axisLabel: { color: theme.textColor, fontSize: getChartFont() - 2 }
      },
      visualMap: {
        min: 0,
        max: maxVal,
        calculable: false,
        orient: 'horizontal',
        left: 'center',
        bottom: 0,
        textStyle: { color: theme.textColor },
        inRange: { color: ['#0d1f35', '#06d6a0', '#f48fb1'] }
      },
      series: [{
        type: 'heatmap',
        data: values,
        label: { show: false },
        emphasis: { itemStyle: { shadowBlur: 8, shadowColor: 'rgba(0,0,0,0.4)' } },
        itemStyle: {
          borderColor: 'rgba(255,255,255,0.06)',
          borderWidth: 1
        }
      }]
    }, true)

    heatmapChart.off('click')
    heatmapChart.on('click', (params) => {
      const y = params.data?.[1]
      if (yData[y]) selectThemeByName(yData[y])
    })
  } else {
    const heat = dashboard.value.metricHeatmap || {}
    const yData = heat.themes || []
    const xData = heat.metrics || []
    const values = []
    ;(heat.values || []).forEach((row, y) => {
      row.forEach((val, x) => values.push([x, y, val]))
    })

    heatmapChart.setOption({
      backgroundColor: 'transparent',
      grid: { left: '2%', right: '6%', bottom: '8%', top: '4%', containLabel: true },
      tooltip: {
        position: 'top',
        backgroundColor: theme.backgroundColor,
        borderColor: theme.axisLineColor,
        textStyle: { color: theme.textColor, fontSize: getChartFont() },
        formatter: (p) => `${yData[p.data[1]]}<br/>${xData[p.data[0]]}<br/>相对强度 ${p.data[2]}%`
      },
      xAxis: {
        type: 'category',
        data: xData,
        splitArea: { show: true },
        axisLabel: { color: theme.textColor, fontSize: getChartFont() - 2 }
      },
      yAxis: {
        type: 'category',
        data: yData,
        splitArea: { show: true },
        axisLabel: { color: theme.textColor, fontSize: getChartFont() - 2 }
      },
      visualMap: {
        min: 0,
        max: 100,
        calculable: false,
        orient: 'horizontal',
        left: 'center',
        bottom: 0,
        textStyle: { color: theme.textColor },
        inRange: { color: ['#0d1f35', '#00e5ff', '#9c27b0'] }
      },
      series: [{ type: 'heatmap', data: values, label: { show: false } }]
    }, true)

    heatmapChart.off('click')
    heatmapChart.on('click', (params) => {
      const y = params.data?.[1]
      if (yData[y]) selectThemeByName(yData[y])
    })
  }
  heatmapChart.resize()
}

function renderRadarChart() {
  radarChart = initChart(radarChartRef, radarChart)
  if (!radarChart) return
  if (!radarThemeData.value) {
    radarChart.setOption({ backgroundColor: 'transparent', series: [] }, true)
    return
  }
  const theme = getChartTheme()
  const cur = radarThemeData.value
  const bench = dashboard.value.trend?.benchmark || {}

  const normalize = (val, max) => Math.min(100, (Number(val) / Math.max(max, 1)) * 100)
  const maxMap = {
    limitUp: Math.max(cur.limitUpCount, bench.limitUpCount, 1),
    change: Math.max(Math.max(0, cur.sectorChangePct), Math.max(0, bench.sectorChangePct), 1),
    boards: Math.max(cur.leaderBoards, bench.leaderBoards, 1),
    seal: Math.max(cur.leaderSealAmountYi, bench.leaderSealAmountYi, 0.01),
    heat: Math.max(cur.heatDays, bench.heatDays, 1)
  }

  const currentVals = [
    normalize(cur.limitUpCount, maxMap.limitUp),
    normalize(Math.max(0, cur.sectorChangePct), maxMap.change),
    normalize(cur.leaderBoards, maxMap.boards),
    normalize(cur.leaderSealAmountYi, maxMap.seal),
    normalize(cur.heatDays, maxMap.heat)
  ]
  const benchVals = [
    normalize(bench.limitUpCount, maxMap.limitUp),
    normalize(Math.max(0, bench.sectorChangePct), maxMap.change),
    normalize(bench.leaderBoards, maxMap.boards),
    normalize(bench.leaderSealAmountYi, maxMap.seal),
    normalize(bench.heatDays, maxMap.heat)
  ]

  radarChart.setOption({
    backgroundColor: 'transparent',
    tooltip: {
      backgroundColor: theme.backgroundColor,
      borderColor: theme.axisLineColor,
      textStyle: { color: theme.textColor, fontSize: getChartFont() },
      formatter: (params) => {
        const lines = []
        if (params.componentType === 'radar') {
          lines.push(params.name)
        }
        if (params.value && params.value.length) {
          const labels = ['涨停家数', '板块涨幅', '龙头连板', '龙头封单', '热度天数']
          params.value.forEach((v, i) => {
            lines.push(`${labels[i] || ''}: ${Number(v).toFixed(2)}`)
          })
        }
        return lines.join('<br/>')
      }
    },
    legend: {
      bottom: 0,
      data: [cur.themeName, 'Top3均值'],
      textStyle: { color: theme.textColor, fontSize: getChartFont() - 2 }
    },
    radar: {
      center: ['50%', '48%'],
      radius: '62%',
      indicator: [
        { name: '涨停家数', max: 100 },
        { name: '板块涨幅', max: 100 },
        { name: '龙头连板', max: 100 },
        { name: '龙头封单', max: 100 },
        { name: '热度天数', max: 100 }
      ],
      axisName: { color: theme.textColor, fontSize: getChartFont() - 2 },
      splitLine: { lineStyle: { color: theme.splitLineColor } },
      splitArea: { areaStyle: { color: ['transparent', 'rgba(255,255,255,0.02)'] } },
      axisLine: { lineStyle: { color: theme.axisLineColor } }
    },
    series: [{
      type: 'radar',
      data: [
        {
          name: cur.themeName,
          value: currentVals,
          areaStyle: { color: 'rgba(255, 107, 129, 0.25)' },
          lineStyle: { color: '#ff6b81', width: 2 },
          itemStyle: { color: '#ff6b81' }
        },
        {
          name: 'Top3均值',
          value: benchVals,
          areaStyle: { color: 'rgba(94, 179, 255, 0.12)' },
          lineStyle: { color: '#5eb3ff', type: 'dashed', width: 2 },
          itemStyle: { color: '#5eb3ff' }
        }
      ]
    }]
  }, true)
  radarChart.resize()
}

function renderRoleChart() {
  roleChart = initChart(roleChartRef, roleChart)
  if (!roleChart) return
  if (!radarThemeData.value) {
    roleChart.setOption({ backgroundColor: 'transparent', series: [] }, true)
    return
  }
  const theme = getChartTheme()
  const roles = radarThemeData.value.roles || []
  const names = roles.map(r => r.role)
  const boards = roles.map(r => r.boardCount || 0)
  const seals = roles.map(r => r.sealAmountYi || 0)
  const turnovers = roles.map(r => r.turnoverRate || 0)

  roleChart.setOption({
    backgroundColor: 'transparent',
    grid: chartGrid('compact'),
    tooltip: chartTooltip({ trigger: 'axis', axisPointer: { type: 'shadow' } }),
    legend: {
      top: 0,
      data: ['连板数', '封单(亿)', '换手(%)'],
      textStyle: { color: theme.textColor, fontSize: getChartFont() - 2 }
    },
    xAxis: {
      type: 'category',
      data: names,
      axisLabel: { color: theme.textColor, fontSize: getChartFont() - 2 },
      axisLine: { lineStyle: { color: theme.axisLineColor } }
    },
    yAxis: {
      type: 'value',
      axisLabel: { color: theme.textColor, fontSize: getChartFont() - 2 },
      splitLine: { lineStyle: { color: theme.splitLineColor } }
    },
    series: [
      { name: '连板数', type: 'bar', data: boards, itemStyle: { color: '#ff6b81' }, barGap: '20%' },
      { name: '封单(亿)', type: 'bar', data: seals, itemStyle: { color: '#6ee7a0' } },
      { name: '换手(%)', type: 'bar', data: turnovers, itemStyle: { color: '#5eb3ff' } }
    ]
  }, true)
  roleChart.resize()
}

function renderRankChart() {
  rankChart = initChart(rankChartRef, rankChart)
  if (!rankChart) return
  const theme = getChartTheme()
  const trend = dashboard.value.trend || {}
  const dates = trend.shortDates || []
  const allRanks = (trend.series || [])
    .flatMap(item => (item.ranks || []).filter(r => r != null))
  const yMax = Math.max(...allRanks, 10)
  const fallbackRank = yMax + 1
  const series = (trend.series || []).map((item, idx) => {
    const ranks = (item.ranks || []).map(r => (r != null && r > 0 ? r : fallbackRank))
    return {
      name: item.themeName,
      type: 'line',
      smooth: false,
      symbol: 'circle',
      symbolSize: 9,
      connectNulls: false,
      lineStyle: { width: 2 },
      itemStyle: { color: THEME_COLORS[idx % THEME_COLORS.length] },
      data: ranks
    }
  })

  rankChart.setOption({
    backgroundColor: 'transparent',
    color: THEME_COLORS,
    grid: { left: '4%', right: '6%', bottom: '10%', top: '18%', containLabel: true },
    tooltip: chartTooltip({
      trigger: 'axis',
      formatter: (params) => {
        const lines = [params[0]?.axisValue || '']
        params.forEach(p => {
          if (p.value == null || p.value === '' || Number(p.value) >= fallbackRank) return
          lines.push(`${p.marker}${p.seriesName}: 第${p.value}名`)
        })
        return lines.join('<br/>')
      }
    }),
    legend: {
      left: 'center',
      top: 0,
      itemWidth: 10,
      itemHeight: 8,
      itemGap: 5,
      textStyle: { color: theme.textColor, fontSize: 16 }
    },
    xAxis: categoryXAxis(dates, theme),
    yAxis: {
      type: 'value',
      name: '排名',
      nameLocation: 'start',
      inverse: true,
      min: 1,
      max: yMax,
      nameTextStyle: { color: theme.textColor, fontSize: getChartFont() - 2 },
      axisLabel: { color: theme.textColor, fontSize: getChartFont() - 2 },
      splitLine: { lineStyle: { color: theme.splitLineColor } }
    },
    series
  }, true)

  rankChart.off('click')
  rankChart.on('click', (params) => {
    if (params.seriesName && params.dataIndex != null) {
      const d = dates[params.dataIndex] || ''
      selectThemeByDateAndName(d, params.seriesName)
    }
  })
  rankChart.resize()
}

function handleResize() {
  primaryChart?.resize()
  heatmapChart?.resize()
  radarChart?.resize()
  roleChart?.resize()
  rankChart?.resize()
}

watch(queryDate, () => fetchData(false))

onMounted(() => {
  fetchData(false)
  window.addEventListener('resize', handleResize)
  removeThemeListener = onChartThemeChange(() => renderAllCharts())
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  removeThemeListener?.()
  primaryChart?.dispose()
  heatmapChart?.dispose()
  radarChart?.dispose()
  roleChart?.dispose()
  rankChart?.dispose()
})
</script>

<style scoped lang="scss">
.theme-promotion-board-page {
  padding: 24px 28px 36px;
  min-height: 100%;
  font-size: 28px;

  :deep(.el-button) {
    font-size: 22px;
    padding: 10px 18px;
  }

  :deep(.el-date-editor .el-input__inner),
  :deep(.el-select .el-input__inner) {
    font-size: 22px;
    height: 40px;
  }
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 20px;
  flex-wrap: wrap;
  margin-bottom: 20px;
}

.header-left {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 12px;
}

.page-title {
  margin: 0;
  font-size: 38px;
  font-weight: 700;
  color: var(--text-color-primary, #fff);
}

.meta-text {
  font-size: 26px;
  color: var(--dash-text-label, #909399);
}

.meta-date {
  font-size: 24px;
  color: var(--dash-text-label, #909399);
  margin-left: 8px;
}

.radar-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
}

.theme-select {
  width: 200px;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.filter-label {
  font-size: 24px;
  color: var(--dash-text-label, #909399);
}

.days-select {
  width: 140px;
}

.heatmap-panel {
  margin-bottom: 16px;
}

.chart-box--heatmap {
  height: 480px;
}

.main-grid {
  display: grid;
  grid-template-columns: minmax(520px, 1.15fr) minmax(440px, 0.85fr);
  gap: 20px;
  margin-bottom: 20px;
}

.panel {
  background: var(--dash-panel-bg, rgba(255, 255, 255, 0.03));
  border: 1px solid var(--dash-grid-border, rgba(255, 255, 255, 0.08));
  border-radius: 14px;
  padding: 18px 20px;
}

.panel-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
  flex-wrap: wrap;
}

.panel-title-left {
  font-size: 32px;
  font-weight: 700;
  color: var(--text-color-primary, #fff);
}

.panel-title {
  font-size: 32px;
  font-weight: 700;
  margin-bottom: 10px;
  color: var(--text-color-primary, #fff);
}

.panel-subtitle {
  margin-top: 22px;
  margin-bottom: 8px;
  font-size: 28px;
  font-weight: 700;
  color: var(--text-color-primary, #fff);
}

.radar-toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
}

.theme-select {
  width: 180px;
}

.chart-hint {
  font-size: 22px;
  color: var(--dash-text-label, #909399);
  margin: 0 0 12px;
  line-height: 1.55;
}

.chart-box {
  width: 100%;
}

.chart-box--lg {
  height: 500px;
}

.chart-box--md {
  height: 420px;
}

@media (max-width: 1100px) {
  .main-grid {
    grid-template-columns: 1fr;
  }
}

.empty-block {
  padding: 48px 20px;
  text-align: center;
  font-size: 26px;
  color: var(--dash-text-label, #909399);
}
</style>
