<template>
  <div class="chart-container" ref="chartRef"></div>
</template>

<script setup>
import { ref, onMounted, watch, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import { getChartTheme, getChartFontSize, onChartThemeChange } from '@/utils/chartTheme'

const props = defineProps({
  data: {
    type: Object,
    default: () => ({ isSingleDay: true, list: [], dates: [], series: [] })
  },
  isSingleDay: {
    type: Boolean,
    default: true
  }
})

const chartRef = ref(null)
let chartInstance = null
let resizeObserver = null
let removeThemeListener = null

const colors = ['#d32f2f', '#f57c00', '#1976d2', '#7b1fa2', '#388e3c', '#009688', '#795548', '#ff9800']

const DEFAULT_MAX_RANK = 10

const resolveMaxRank = (seriesData, list, isSingleDay) => {
  let maxRank = 1
  if (isSingleDay) {
    for (const item of list || []) {
      maxRank = Math.max(maxRank, Number(item.rank) || 0)
    }
  } else {
    for (const item of seriesData || []) {
      for (const rank of item.data || []) {
        maxRank = Math.max(maxRank, Number(rank) || 0)
      }
    }
  }
  return Math.min(Math.max(maxRank, 7), DEFAULT_MAX_RANK)
}

const mapRankValue = (rank) => {
  const n = Number(rank)
  return n > 0 ? n : null
}

const resizeChart = () => {
  if (!chartInstance || !chartRef.value) return
  const { clientWidth, clientHeight } = chartRef.value
  if (clientWidth > 0 && clientHeight > 0) {
    chartInstance.resize({ width: clientWidth, height: clientHeight })
  }
}

const buildLegend = (names, countMap, t) => ({
  data: names,
  bottom: 28,
  left: 'center',
  icon: 'circle',
  itemWidth: 10,
  itemHeight: 10,
  itemGap: 16,
  formatter(name) {
    return `{name|${name}}\n{count|上榜${countMap[name] ?? 0}次}`
  },
  textStyle: {
    rich: {
      name: {
        fontSize: getChartFontSize('label'),
        color: t.textColor,
        fontWeight: 700,
        align: 'center',
      },
      count: {
        fontSize: getChartFontSize('label') - 1,
        color: t.textColor,
        fontWeight: 600,
        align: 'center',
        opacity: 0.85,
      },
    },
  },
})

const buildRankYAxis = (t, maxRank) => ({
  type: 'value',
  name: '排\n名',
  nameLocation: 'middle',
  nameGap: 36,
  nameRotate: 0,
  nameTextStyle: {
    color: t.textColor,
    fontSize: getChartFontSize('axis'),
    fontWeight: 700,
    lineHeight: 18,
  },
  inverse: true,
  min: 1,
  max: maxRank,
  interval: 1,
  minInterval: 1,
  axisLabel: {
    color: t.textColor,
    fontSize: getChartFontSize('axis'),
    fontWeight: 600,
    formatter(value) {
      const n = Math.round(Number(value))
      if (n < 1 || n > maxRank) return ''
      return String(n)
    },
  },
  splitLine: { lineStyle: { type: 'dashed', color: t.splitLineColor } },
})

const buildXAxis = (dates, t) => ({
  type: 'category',
  data: dates,
  axisLabel: {
    color: t.textColor,
    fontSize: getChartFontSize('axis'),
    fontWeight: 600,
  },
  axisLine: { lineStyle: { color: t.axisLineColor } },
})

const buildDataZoom = (t) => [
  { type: 'inside', xAxisIndex: 0, start: 0, end: 100 },
  {
    type: 'slider',
    show: true,
    xAxisIndex: 0,
    bottom: 0,
    height: 18,
    borderColor: t.axisLineColor,
    backgroundColor: t.backgroundColor,
    fillerColor: 'rgba(59, 113, 255, 0.25)',
    handleStyle: { color: t.textColor, borderColor: t.axisLineColor },
    textStyle: { color: t.textColor, fontSize: getChartFontSize('axis') },
  },
]

const renderSingleDay = (list, t) => {
  const dates = [...new Set(list.map(item => item.date))]
  const countMap = Object.fromEntries(list.map(item => [item.name, item.count]))
  const maxRank = resolveMaxRank(null, list, true)

  const series = list.map((item, index) => ({
    name: item.name,
    type: 'scatter',
    symbolSize: 15,
    data: [[item.date, mapRankValue(item.rank)]],
    itemStyle: { color: colors[index % colors.length] },
  }))

  return {
    backgroundColor: 'transparent',
    title: {
      text: '上榜次数',
      left: 'center',
      textStyle: {
        fontSize: getChartFontSize('legend'),
        fontWeight: 700,
        color: t.textColor,
      },
    },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'line' },
      backgroundColor: t.backgroundColor,
      borderColor: t.axisLineColor,
      textStyle: { color: t.textColor, fontSize: getChartFontSize('tooltip') },
      formatter(params) {
        let res = `<div style="text-align:center;margin-bottom:5px;font-weight:700;color:${t.textColor};">${params[0].axisValue}</div>`
        params.forEach(p => {
          const rank = Array.isArray(p.value) ? p.value[1] : p.value
          res += `<div style="color:${p.color};font-weight:700;">${p.seriesName}: 第${rank}名</div>`
        })
        return res
      },
    },
    legend: buildLegend(list.map(item => item.name), countMap, t),
    grid: {
      left: '10%',
      right: '5%',
      bottom: '28%',
      top: '12%',
      containLabel: true,
    },
    xAxis: buildXAxis(dates, t),
    yAxis: buildRankYAxis(t, maxRank),
    dataZoom: buildDataZoom(t),
    series,
  }
}

const renderMultiDay = (seriesData, dates, t) => {
  const countMap = Object.fromEntries(seriesData.map(item => [item.name, item.count]))
  const maxRank = resolveMaxRank(seriesData, null, false)

  const series = seriesData.map((item, index) => ({
    name: item.name,
    type: 'line',
    symbol: 'circle',
    symbolSize: 8,
    data: item.data.map(rank => mapRankValue(rank)),
    itemStyle: { color: colors[index % colors.length] },
    lineStyle: { width: 2, color: colors[index % colors.length] },
    connectNulls: true,
    label: { show: false },
  }))

  return {
    backgroundColor: 'transparent',
    title: {
      text: '上榜次数',
      left: 'center',
      textStyle: {
        fontSize: getChartFontSize('legend'),
        fontWeight: 700,
        color: t.textColor,
      },
    },
    tooltip: {
      trigger: 'axis',
      backgroundColor: t.backgroundColor,
      borderColor: t.axisLineColor,
      textStyle: { color: t.textColor, fontSize: getChartFontSize('tooltip') },
      formatter(params) {
        let res = `<div style="font-weight:700;margin-bottom:5px;color:${t.textColor};">${params[0].axisValue}</div>`
        params
          .filter(p => p.value != null && p.value !== '')
          .sort((a, b) => Number(a.value) - Number(b.value))
          .forEach(p => {
            res += `<div style="display:flex;align-items:center;margin-bottom:3px;color:${t.textColor};">
                      <span style="display:inline-block;margin-right:5px;border-radius:10px;width:10px;height:10px;background-color:${p.color};"></span>
                      <span style="flex:1;">${p.seriesName}:</span>
                      <span style="margin-left:10px;font-weight:700;">第${p.value}名</span>
                    </div>`
          })
        if (params.every(p => p.value == null || p.value === '')) {
          res += `<div style="color:${t.textColor};opacity:0.85;">无上榜</div>`
        }
        return res
      },
    },
    legend: buildLegend(seriesData.map(item => item.name), countMap, t),
    grid: {
      left: '10%',
      right: '5%',
      bottom: '28%',
      top: '12%',
      containLabel: true,
    },
    xAxis: { ...buildXAxis(dates, t), boundaryGap: false },
    yAxis: buildRankYAxis(t, maxRank),
    dataZoom: buildDataZoom(t),
    series,
  }
}

const renderChart = async () => {
  await nextTick()
  if (!chartRef.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }

  const t = getChartTheme()
  const { isSingleDay, list, dates, series } = props.data
  const option = isSingleDay
    ? renderSingleDay(list || [], t)
    : renderMultiDay(series || [], dates || [], t)

  chartInstance.setOption(option, true)
  requestAnimationFrame(() => {
    resizeChart()
    requestAnimationFrame(resizeChart)
  })
}

watch([() => props.data, () => props.isSingleDay], renderChart, { deep: true })

onMounted(() => {
  renderChart()
  window.addEventListener('resize', resizeChart)
  removeThemeListener = onChartThemeChange(renderChart)
  resizeObserver = new ResizeObserver(resizeChart)
  if (chartRef.value) resizeObserver.observe(chartRef.value)
})

onBeforeUnmount(() => {
  removeThemeListener?.()
  resizeObserver?.disconnect()
  window.removeEventListener('resize', resizeChart)
  if (chartInstance) {
    chartInstance.dispose()
    chartInstance = null
  }
})
</script>

<style scoped>
.chart-container {
  width: 100%;
  height: 100%;
  min-height: 320px;
}
</style>
