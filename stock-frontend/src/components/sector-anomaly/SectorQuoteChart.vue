<template>
  <section class="sa-card sa-quote-card" v-loading="loading">
    <!-- 头部指标栏 -->
    <div class="sq-header">
      <div class="sq-title-group">
        <h2 class="sq-name">{{ overview?.sector_name || '请选择左侧板块' }}</h2>
        <el-tag v-if="overview?.anomaly_label" size="small" :type="overview.change_pct >= 0 ? 'danger' : 'success'" effect="dark">
          {{ overview.anomaly_label }}
        </el-tag>
        <span v-if="overview?.change_pct != null" class="sq-pct" :class="overview.change_pct >= 0 ? 'rise' : 'fall'">
          {{ overview.change_pct >= 0 ? '+' : '' }}{{ Number(overview.change_pct).toFixed(2) }}%
        </span>
        <span class="sq-metric">
          成交额 <b>{{ overview?.turnover_yi != null ? `${Number(overview.turnover_yi).toFixed(2)}亿` : '--' }}</b>
        </span>
        <span class="sq-metric">
          较前日
          <b :class="(overview?.turnover_change_pct || 0) >= 0 ? 'rise' : 'fall'">
            {{ overview?.turnover_change_pct != null ? `${overview.turnover_change_pct >= 0 ? '+' : ''}${overview.turnover_change_pct}%` : '暂无基准' }}
          </b>
        </span>
        <span v-if="overview?.volume_ratio != null" class="sq-metric">
          量比 <b>{{ overview.volume_ratio }}x</b>
        </span>
      </div>

      <el-button
        v-if="overview?.sector_code"
        :disabled="overview.is_watchlisted == null"
        size="small"
        :type="overview.is_watchlisted ? 'primary' : 'default'"
        :plain="!overview.is_watchlisted"
        :loading="watchlistLoading"
        @click="$emit('toggle-watchlist')"
      >
        <el-icon><StarFilled v-if="overview.is_watchlisted" /><Star v-else /></el-icon>
        {{ overview.is_watchlisted == null ? '自选状态未知' : overview.is_watchlisted ? '已自选' : '加自选' }}
      </el-button>
    </div>

    <!-- 图表 Tab 与时间范围 -->
    <div class="sq-toolbar">
      <div class="sq-tabs">
        <button
          v-for="t in chartTabs"
          :key="t.key"
          type="button"
          class="sq-tab"
          :class="{ active: activeChartTab === t.key }"
          @click="activeChartTab = t.key"
        >
          {{ t.label }}
        </button>
      </div>
      <el-select
        v-if="activeChartTab === 'daily'"
        :model-value="rangeDays"
        size="small"
        style="width: 100px"
        @update:model-value="$emit('update:rangeDays', $event)"
      >
        <el-option label="近30日" :value="30" />
        <el-option label="近60日" :value="60" />
        <el-option label="近120日" :value="120" />
      </el-select>
    </div>

    <p v-if="isArchiveClose" class="sq-source">{{ activeChartTab === 'weekly' ? '历史周收盘走势' : '历史日终收盘走势' }} · 当前无完整 K 线</p>
    <p v-else-if="activeChartTab === 'intraday' && quotes?.sources?.intraday && quotes.sources.intraday !== '东方财富'" class="sq-source">{{ quotes.sources.intraday }} · {{ currentSeriesData[0]?.date || '' }}</p>
    <p v-else-if="degraded && isEmptyChart" class="sq-source">部分数据不可用，保留已获取的数据</p>
    <!-- ECharts 图表画布 -->
    <div class="sq-chart-box">
      <div v-if="isEmptyChart" class="sq-empty">
        <el-empty
          :description="activeChartTab === 'fund_flow' ? '暂无可用板块资金历史序列' : '暂无可用行情图表数据'"
          :image-size="68"
        />
      </div>
      <div v-show="!isEmptyChart" ref="chartRef" class="sq-chart" />
    </div>
  </section>
</template>

<script setup>
import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import { useTheme } from '@/composables/useTheme'
import { Star, StarFilled } from '@element-plus/icons-vue'

const props = defineProps({
  overview: { type: Object, default: null },
  quotes: { type: Object, default: () => ({ intraday: [], daily: [], weekly: [], fund_flow: [] }) },
  loading: { type: Boolean, default: false },
  degraded: { type: Boolean, default: false },
  watchlistLoading: { type: Boolean, default: false },
  rangeDays: { type: Number, default: 60 },
})

defineEmits(['toggle-watchlist', 'update:rangeDays'])

const { currentTheme } = useTheme()
const activeChartTab = ref('intraday')
const chartRef = ref(null)
let chartInstance = null
let resizeObserver = null

const chartTabs = [
  { key: 'intraday', label: '分时走势' },
  { key: 'daily', label: '日K' },
  { key: 'weekly', label: '周K' },
  { key: 'fund_flow', label: '板块资金' },
]

const primarySeries = computed(() => props.quotes?.[activeChartTab.value] || [])
const archiveSeries = computed(() => props.quotes?.[activeChartTab.value + '_close'] || [])
const isArchiveClose = computed(() => !primarySeries.value.length && archiveSeries.value.length > 0)
const currentSeriesData = computed(() => isArchiveClose.value ? archiveSeries.value : primarySeries.value)
const isEmptyChart = computed(() => !currentSeriesData.value || currentSeriesData.value.length === 0)

const renderChart = async () => {
  await nextTick()
  if (!chartRef.value || isEmptyChart.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }

  const cs = getComputedStyle(document.documentElement)
  const textColor = cs.getPropertyValue('--dash-text-secondary').trim() || '#64748b'
  const gridLine = cs.getPropertyValue('--dash-border').trim() || 'rgba(148,163,184,0.2)'
  const rows = currentSeriesData.value

  let option = {}
  if (activeChartTab.value === 'intraday') {
    const times = rows.map((r) => r.time)
    const percentageAvailable = rows.some((row) => row.pct != null)
    const pcts = rows.map((r) => percentageAvailable ? r.pct : r.close)
    const hasVolume = rows.some((r) => r.amount != null && Number(r.amount) > 0)
    const vols = rows.map((r) => (r.amount != null && Number(r.amount) > 0 ? Number(r.amount) : null))
    const tooltipCfg = {
      trigger: 'axis',
      formatter: (params) => {
        const idx = params?.[0]?.dataIndex ?? 0
        const row = rows[idx]
        if (!row) return ''
        const lines = [row.date ? `${row.date} ${row.time}` : row.time]
        if (row.pct != null) {
          const pctVal = Number(row.pct)
          lines.push(`涨跌幅: <b>${pctVal >= 0 ? '+' : ''}${pctVal.toFixed(2)}%</b>`)
        }
        if (row.close != null) {
          lines.push(`点位: ${Number(row.close).toFixed(2)}`)
        }
        if (row.amount != null && Number(row.amount) > 0) {
          lines.push(`成交额: ${(Number(row.amount) / 1e8).toFixed(2)}亿`)
        }
        return lines.join('<br/>')
      },
    }
    const lineSeries = {
      name: percentageAvailable ? '分时涨跌幅' : '分时点位',
      type: 'line',
      data: pcts,
      smooth: true,
      showSymbol: rows.length <= 6,
      lineStyle: { width: 2, color: '#2563eb' },
      areaStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: 'rgba(37, 99, 235, 0.25)' },
          { offset: 1, color: 'rgba(37, 99, 235, 0.02)' },
        ]),
      },
    }
    if (hasVolume) {
      option = {
        tooltip: tooltipCfg,
        grid: [
          { left: 50, right: 18, top: 16, height: '62%' },
          { left: 50, right: 18, top: '82%', height: '13%' },
        ],
        xAxis: [
          { type: 'category', data: times, boundaryGap: false, axisLabel: { color: textColor, fontSize: 11 } },
          { type: 'category', gridIndex: 1, data: times, axisLabel: { show: false } },
        ],
        yAxis: [
          {
            type: 'value',
            scale: true,
            axisLabel: { color: textColor, fontSize: 11, formatter: (v) => percentageAvailable ? (v >= 0 ? '+' : '') + v.toFixed(1) + '%' : v.toFixed(1) },
            splitLine: { lineStyle: { color: gridLine, type: 'dashed' } },
          },
          { type: 'value', gridIndex: 1, splitLine: { show: false }, axisLabel: { show: false } },
        ],
        series: [
          lineSeries,
          {
            name: '成交额',
            type: 'bar',
            xAxisIndex: 1,
            yAxisIndex: 1,
            data: vols,
            itemStyle: {
              color: (p) => (pcts[p.dataIndex] >= (pcts[p.dataIndex - 1] ?? 0) ? '#ef4444' : '#10b981'),
            },
          },
        ],
      }
    } else {
      option = {
        tooltip: tooltipCfg,
        grid: { left: 50, right: 18, top: 16, bottom: 26 },
        xAxis: { type: 'category', data: times, boundaryGap: false, axisLabel: { color: textColor, fontSize: 11 } },
        yAxis: {
          type: 'value',
          scale: true,
          axisLabel: { color: textColor, fontSize: 11, formatter: (v) => percentageAvailable ? (v >= 0 ? '+' : '') + v.toFixed(1) + '%' : v.toFixed(1) },
          splitLine: { lineStyle: { color: gridLine, type: 'dashed' } },
        },
        series: [lineSeries],
      }
    }
  } else if (isArchiveClose.value) {
    option = {
      tooltip: { trigger: 'axis' },
      grid: { left: 56, right: 20, top: 18, bottom: 26 },
      xAxis: { type: 'category', data: rows.map((row) => row.date), axisLabel: { color: textColor, fontSize: 11 } },
      yAxis: { type: 'value', scale: true, axisLabel: { color: textColor, fontSize: 11 }, splitLine: { lineStyle: { color: gridLine, type: 'dashed' } } },
      series: [{ name: '收盘点位', type: 'line', data: rows.map((row) => row.close), showSymbol: rows.length < 3, lineStyle: { width: 2, color: '#2563eb' } }],
    }
  } else if (activeChartTab.value === 'daily' || activeChartTab.value === 'weekly') {
    const dates = rows.map((r) => r.date)
    const ohlc = rows.map((r) => [r.open, r.close, r.low, r.high])
    const hasVolume = rows.some((r) => r.amount != null && Number(r.amount) > 0)
    const amts = rows.map((r) => (r.amount != null && Number(r.amount) > 0 ? Number(r.amount) : null))
    const klineSeries = {
      name: activeChartTab.value === 'daily' ? '日K' : '周K',
      type: 'candlestick',
      data: ohlc,
      itemStyle: { color: '#ef4444', color0: '#10b981', borderColor: '#ef4444', borderColor0: '#10b981' },
    }
    if (hasVolume) {
      option = {
        tooltip: {
          trigger: 'axis',
          axisPointer: { type: 'cross' },
        },
        grid: [
          { left: 52, right: 18, top: 16, height: '62%' },
          { left: 52, right: 18, top: '82%', height: '13%' },
        ],
        xAxis: [
          { type: 'category', data: dates, axisLabel: { color: textColor, fontSize: 11 } },
          { type: 'category', gridIndex: 1, data: dates, axisLabel: { show: false } },
        ],
        yAxis: [
          { scale: true, axisLabel: { color: textColor, fontSize: 11 }, splitLine: { lineStyle: { color: gridLine, type: 'dashed' } } },
          { gridIndex: 1, splitLine: { show: false }, axisLabel: { show: false } },
        ],
        series: [
          klineSeries,
          {
            name: '成交额',
            type: 'bar',
            xAxisIndex: 1,
            yAxisIndex: 1,
            data: amts,
            itemStyle: { color: (p) => (rows[p.dataIndex].close >= rows[p.dataIndex].open ? '#ef4444' : '#10b981') },
          },
        ],
      }
    } else {
      option = {
        tooltip: {
          trigger: 'axis',
          axisPointer: { type: 'cross' },
        },
        grid: { left: 52, right: 18, top: 16, bottom: 26 },
        xAxis: { type: 'category', data: dates, axisLabel: { color: textColor, fontSize: 11 } },
        yAxis: { scale: true, axisLabel: { color: textColor, fontSize: 11 }, splitLine: { lineStyle: { color: gridLine, type: 'dashed' } } },
        series: [klineSeries],
      }
    }
  } else {
    const dates = rows.map((r) => r.date)
    const flows = rows.map((r) => r.main_net_flow ?? null)
    const chgs = rows.map((r) => r.change_pct ?? null)
    option = {
      tooltip: { trigger: 'axis' },
      legend: { data: ['主力净流入(万元)', '涨跌幅(%)'], textStyle: { color: textColor, fontSize: 11 }, top: 0 },
      grid: { left: 56, right: 48, top: 30, bottom: 26 },
      xAxis: { type: 'category', data: dates, axisLabel: { color: textColor, fontSize: 11 } },
      yAxis: [
        { type: 'value', axisLabel: { color: textColor, fontSize: 11 }, splitLine: { lineStyle: { color: gridLine, type: 'dashed' } } },
        { type: 'value', axisLabel: { color: textColor, fontSize: 11, formatter: '{value}%' }, splitLine: { show: false } },
      ],
      series: [
        {
          name: '主力净流入(万元)',
          type: 'bar',
          data: flows,
          itemStyle: { color: (p) => (p.value >= 0 ? '#ef4444' : '#10b981') },
        },
        {
          name: '涨跌幅(%)',
          type: 'line',
          yAxisIndex: 1,
          data: chgs,
          smooth: true,
          lineStyle: { color: '#2563eb', width: 2 },
        },
      ],
    }
  }

  chartInstance.setOption(option, true)
  chartInstance.resize()
}

watch(currentTheme, renderChart)
watch([() => props.quotes, activeChartTab], () => renderChart(), { deep: true })

onMounted(() => {
  renderChart()
  if (chartRef.value && typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(() => chartInstance?.resize())
    resizeObserver.observe(chartRef.value)
  }
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  chartInstance?.dispose()
  chartInstance = null
})
</script>

<style scoped>
.sa-card {
  background: var(--dash-surface-card, var(--el-bg-color));
  border: 1px solid var(--dash-border, var(--el-border-color-lighter));
  border-radius: 12px;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.sa-quote-card {
  flex: 1;
  height: 100%;
  box-sizing: border-box;
}
.sq-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.sq-title-group {
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
}
.sq-name {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
  color: var(--dash-text-primary, var(--el-text-color-primary));
}
.sq-pct {
  font-size: 20px;
  font-weight: 700;
}
.sq-metric {
  font-size: 13px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}
.sq-metric b {
  color: var(--dash-text-primary, var(--el-text-color-primary));
}
.rise { color: #ef4444 !important; }
.fall { color: #10b981 !important; }
.sq-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.sq-tabs {
  display: flex;
  gap: 8px;
}
.sq-tab {
  border: none;
  background: transparent;
  padding: 5px 12px;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 500;
  color: var(--dash-text-secondary, var(--el-text-color-regular));
  cursor: pointer;
}
.sq-tab.active {
  background: rgba(37, 99, 235, 0.14);
  color: #2563eb;
  font-weight: 600;
}
.sq-chart-box {
  flex: 1;
  width: 100%;
  min-height: 310px;
  position: relative;
}
.sq-chart {
  width: 100%;
  height: 100%;
}
.sq-empty {
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
}
.sq-source {
  margin: 4px 14px;
  color: var(--dash-text-secondary, var(--el-text-color-regular));
  font-size: 12px;
}
</style>
