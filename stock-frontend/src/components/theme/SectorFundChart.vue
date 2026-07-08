<template>
  <div class="chart-container" ref="chartRef"></div>
</template>

<script setup>
import { ref, onMounted, watch, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import { getChartTheme, onChartThemeChange } from '@/utils/chartTheme'

const props = defineProps({
  data: {
    type: Object,
    default: () => ({ times: [], seriesData: {}, sectors: [] })
  },
  yAxisName: {
    type: String,
    default: '强度'
  }
})

const chartRef = ref(null)
let chartInstance = null
let resizeObserver = null
let removeThemeListener = null

const resizeChart = () => {
  if (!chartInstance || !chartRef.value) return
  const { clientWidth, clientHeight } = chartRef.value
  if (clientWidth > 0 && clientHeight > 0) {
    chartInstance.resize({ width: clientWidth, height: clientHeight })
  }
}

const formatTooltipValue = (val) => {
  if (val == null || val === '') return '--'
  const n = Number(val)
  if (Number.isNaN(n)) return val
  const axis = props.yAxisName || ''
  if (axis.includes('%')) {
    const sign = n > 0 ? '+' : ''
    return `${sign}${n.toFixed(2)}%`
  }
  if (axis.includes('较首点')) {
    if (Math.abs(n) >= 1e8) return `${(n / 1e8).toFixed(2)}亿`
    if (Math.abs(n) >= 1e4) return `${(n / 1e4).toFixed(2)}万`
    return `${n >= 0 ? '+' : ''}${Number.isInteger(n) ? String(n) : n.toFixed(2)}`
  }
  if (Math.abs(n) >= 1e8) return `${(n / 1e8).toFixed(2)}亿`
  if (Math.abs(n) >= 1e4) return `${(n / 1e4).toFixed(2)}万`
  return Number.isInteger(n) ? String(n) : n.toFixed(2)
}

const buildTooltipRow = (p) => {
  const color = p.color
  const name = p.seriesName
  const value = formatTooltipValue(p.value)
  return `<div style="display:flex;align-items:center;gap:6px;line-height:1.4;white-space:nowrap;">
    <span style="flex-shrink:0;width:8px;height:8px;border-radius:50%;background:${color};"></span>
    <span style="flex:1;max-width:120px;overflow:hidden;text-overflow:ellipsis;" title="${name}">${name}</span>
    <span style="flex-shrink:0;font-weight:600;">${value}</span>
  </div>`
}

/** 横轴仅显示 10 分钟刻度（09:25 首点 + :00/:10/:20/:30/:40/:50） */
const shouldShowTimeLabel = (index, value, total) => {
  if (index === 0 || index === total - 1) return true
  const minute = parseInt(String(value).split(':')[1], 10)
  return !Number.isNaN(minute) && minute % 10 === 0
}

/** 根据可见序列数据计算 Y 轴范围，避免从 0 起算导致曲线被压扁 */
const calcYAxisRange = (seriesList) => {
  let minVal = Infinity
  let maxVal = -Infinity
  ;(seriesList || []).forEach(s => {
    const vals = (s.data || []).filter(v => v != null && !Number.isNaN(Number(v))).map(Number)
    if (vals.length > 0) {
      minVal = Math.min(minVal, ...vals)
      maxVal = Math.max(maxVal, ...vals)
    }
  })
  if (!Number.isFinite(minVal) || !Number.isFinite(maxVal)) {
    return { min: undefined, max: undefined }
  }
  const range = maxVal - minVal || Math.abs(maxVal) * 0.01 || 1
  const padding = Math.max(range * 0.1, range < 1 ? 0.01 : 1)
  return { min: minVal - padding, max: maxVal + padding }
}

const renderChart = async () => {
  await nextTick()
  if (!chartRef.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }

  const { times, seriesData, sectors } = props.data
  const t = getChartTheme()
  const timeList = times || []

  const series = (sectors || []).map(sector => ({
    name: sector,
    type: 'line',
    smooth: true,
    symbol: 'none',
    data: seriesData[sector]
  }))
  const yRange = calcYAxisRange(series)

  chartInstance.setOption({
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      backgroundColor: t.backgroundColor,
      borderColor: t.axisLineColor,
      textStyle: { color: t.textColor, fontSize: 12 },
      appendTo: document.body,
      confine: true,
      extraCssText: 'max-width: 520px; padding: 10px 12px; box-shadow: 0 4px 16px rgba(0,0,0,0.25);',
      position(point, _params, _dom, _rect, size) {
        const [x, y] = point
        const { contentSize, viewSize } = size
        const pad = 12
        let left = x + 16
        let top = y - contentSize[1] / 2
        if (left + contentSize[0] > viewSize[0] - pad) {
          left = x - contentSize[0] - 16
        }
        if (top < pad) top = pad
        if (top + contentSize[1] > viewSize[1] - pad) {
          top = viewSize[1] - contentSize[1] - pad
        }
        return [left, top]
      },
      formatter(params) {
        if (!params?.length) return ''
        const sorted = [...params].sort((a, b) => Number(b.value) - Number(a.value))
        const half = Math.ceil(sorted.length / 2)
        const col1 = sorted.slice(0, half).map(buildTooltipRow).join('')
        const col2 = sorted.slice(half).map(buildTooltipRow).join('')
        return `<div style="font-weight:700;margin-bottom:8px;font-size:13px;">${params[0].axisValue}</div>
          <div style="display:flex;gap:20px;">
            <div style="flex:1;display:flex;flex-direction:column;gap:4px;">${col1}</div>
            <div style="flex:1;display:flex;flex-direction:column;gap:4px;">${col2}</div>
          </div>`
      }
    },
    legend: {
      data: sectors,
      top: 10,
      icon: 'circle',
      itemWidth: 10,
      itemHeight: 10,
      textStyle: { color: t.textColor }
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '15%',
      top: '15%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: timeList,
      axisLabel: {
        color: t.textColor,
        interval: (index, value) => shouldShowTimeLabel(index, value, timeList.length),
        hideOverlap: true,
        showMinLabel: true,
        showMaxLabel: true
      },
      axisLine: { lineStyle: { color: t.axisLineColor } },
      splitLine: { show: true, lineStyle: { type: 'dashed', color: t.splitLineColor } }
    },
    yAxis: {
      type: 'value',
      scale: true,
      min: yRange.min,
      max: yRange.max,
      name: props.yAxisName,
      nameTextStyle: { color: t.textColor, padding: [0, 20, 0, 0] },
      axisLabel: {
        color: t.textColor,
        formatter: (val) => {
          if ((props.yAxisName || '').includes('%')) {
            return `${Number(val).toFixed(2)}%`
          }
          return val
        }
      },
      splitLine: { lineStyle: { type: 'dashed', color: t.splitLineColor } }
    },
    dataZoom: [{
      type: 'slider',
      show: true,
      xAxisIndex: [0],
      start: 0,
      end: 100,
      bottom: 0,
      height: 20
    }],
    series
  }, true)

  chartInstance.off('legendselectchanged')
  chartInstance.on('legendselectchanged', () => {
    const option = chartInstance.getOption()
    const visibleSeries = option.series.filter(s => {
      const name = typeof s.name === 'string' ? s.name : ''
      const legend = option.legend[0]
      const selected = legend && legend.selected ? legend.selected[name] : true
      return selected !== false && s.data && s.data.length > 0
    })
    if (visibleSeries.length === 0) return

    const range = calcYAxisRange(visibleSeries)
    if (range.min == null || range.max == null) return
    chartInstance.setOption({ yAxis: { min: range.min, max: range.max } })
  })

  requestAnimationFrame(() => {
    resizeChart()
    requestAnimationFrame(resizeChart)
  })
}

watch(() => props.data, renderChart, { deep: true })
watch(() => props.yAxisName, renderChart)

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
  min-height: 360px;
}
</style>
