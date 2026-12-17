<template>
  <div class="nt-chart-wrap" :style="{ height: `${height}px` }">
    <div v-if="isEmpty" class="nt-chart-empty">
      <el-empty :description="emptyText" :image-size="56" />
    </div>
    <div v-show="!isEmpty" ref="chartEl" class="nt-chart-canvas" />
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import { useTheme } from '@/composables/useTheme'

const props = defineProps({
  labels: { type: Array, default: () => [] },
  series: { type: Array, default: () => [] },
  dualAxis: { type: Boolean, default: false },
  leftUnit: { type: String, default: '' },
  rightUnit: { type: String, default: '' },
  height: { type: Number, default: 235 },
  emptyText: { type: String, default: '当前条件下无趋势数据' },
})

const { currentTheme } = useTheme()
const chartEl = ref(null)
let instance = null
let resizeObserver = null

const isEmpty = computed(() => {
  if (!props.labels.length || !props.series.length) return true
  return !props.series.some((s) => Array.isArray(s.values) && s.values.some((v) => v != null))
})

const renderChart = async () => {
  await nextTick()
  if (!chartEl.value || isEmpty.value) return
  if (!instance) {
    instance = echarts.init(chartEl.value)
  }

  const cs = getComputedStyle(document.documentElement)
  const textColor = cs.getPropertyValue('--dash-text-sub').trim() || cs.getPropertyValue('--el-text-color-secondary').trim() || '#64748b'
  const isDark = currentTheme.value === 'tech'
  const borderColor = isDark
    ? 'rgba(148, 163, 184, 0.22)'
    : (cs.getPropertyValue('--dash-grid-divider').trim() || 'rgba(148, 163, 184, 0.22)')

  const shortLabels = props.labels.map((lbl) => (typeof lbl === 'string' && lbl.length === 10 ? lbl.slice(5) : lbl))

  const yAxes = [
    {
      type: 'value',
      scale: true,
      axisLabel: {
        color: textColor,
        fontSize: 11,
        formatter: (v) => `${Number(v).toFixed(Math.abs(v) < 10 ? 1 : 0)}${props.leftUnit}`,
      },
      splitLine: isDark ? { show: false } : { show: true, lineStyle: { color: borderColor, type: 'dashed' } },
    },
  ]

  if (props.dualAxis) {
    yAxes.push({
      type: 'value',
      scale: true,
      axisLabel: {
        color: isDark ? '#60a5fa' : '#2563d9',
        fontSize: 11,
        formatter: (v) => `${Number(v).toFixed(Math.abs(v) < 10 ? 1 : 0)}${props.rightUnit || props.leftUnit}`,
      },
      splitLine: { show: false },
    })
  }

  const option = {
    tooltip: {
      trigger: 'axis',
      backgroundColor: isDark ? 'rgba(13, 19, 36, 0.94)' : 'rgba(255, 255, 255, 0.96)',
      borderColor: borderColor,
      textStyle: { color: isDark ? '#f1f5f9' : '#17243a', fontSize: 12 },
      formatter: (params) => {
        if (!Array.isArray(params) || !params.length) return ''
        const idx = params[0].dataIndex
        const rawDate = props.labels[idx] || ''
        const lines = [`<div style="font-weight:700;margin-bottom:4px">${rawDate}</div>`]
        params.forEach((p) => {
          const s = props.series[p.seriesIndex] || {}
          const unit = s.axis === 'right' && props.dualAxis ? (props.rightUnit || props.leftUnit) : props.leftUnit
          const val = p.value == null ? '—' : `${s.type === 'bar' && p.value > 0 ? '+' : ''}${Number(p.value).toFixed(2)}${unit}`
          lines.push(`<div>${p.marker}${p.seriesName}：<b style="font-variant-numeric:tabular-nums">${val}</b></div>`)
        })
        return lines.join('')
      },
    },
    legend: {
      top: 0,
      left: 0,
      textStyle: { color: textColor, fontSize: 11.5 },
      itemWidth: 12,
      itemHeight: 8,
    },
    grid: {
      left: 52,
      right: props.dualAxis ? 54 : 16,
      top: 32,
      bottom: 24,
    },
    xAxis: {
      type: 'category',
      data: shortLabels,
      axisLabel: { color: textColor, fontSize: 11 },
      axisLine: { lineStyle: { color: borderColor } },
    },
    yAxis: yAxes,
    series: props.series.map((s) => {
      const isBar = s.type === 'bar'
      return {
        name: s.name,
        type: isBar ? 'bar' : 'line',
        yAxisIndex: s.axis === 'right' && props.dualAxis ? 1 : 0,
        data: s.values,
        smooth: !isBar,
        showSymbol: !isBar && props.labels.length <= 35,
        symbolSize: 5,
        barMaxWidth: 20,
        lineStyle: !isBar ? { width: 2.2, color: s.color || '#2563d9' } : undefined,
        itemStyle: isBar
          ? {
              borderRadius: [2, 2, 0, 0],
              color: (p) => (Number(p.value) >= 0 ? '#ef4444' : '#10b981'),
            }
          : { color: s.color || '#2563d9' },
      }
    }),
  }

  instance.setOption(option, true)
  instance.resize()
}

watch(currentTheme, renderChart)
watch(() => [props.labels, props.series, props.dualAxis], renderChart, { deep: true })

onMounted(() => {
  renderChart()
  if (chartEl.value && typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(() => instance?.resize())
    resizeObserver.observe(chartEl.value)
  }
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  instance?.dispose()
  instance = null
})
</script>

<style scoped>
.nt-chart-wrap {
  width: 100%;
  position: relative;
}
.nt-chart-canvas {
  width: 100%;
  height: 100%;
}
.nt-chart-empty {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>
