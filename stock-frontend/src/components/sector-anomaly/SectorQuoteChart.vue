<template>
  <section class="sa-card sa-quote-card">
    <!-- 头部指标栏 -->
    <div class="sq-header">
      <div class="sq-title-group">
        <h2 class="sq-name">{{ overview?.sector_name || '请选择左侧板块' }}</h2>
        <el-tooltip v-if="overview?.anomaly_label" placement="bottom">
          <template #content>
            <div class="sq-tag-tip">
              <div class="sq-tip-head">
                {{ overview.anomaly_label_source === 'eastmoney' ? '东财盘口真实统计（非系统编造）' : '系统规则综合归因' }}
                <span v-if="overview.total_changes != null"> · 累计 {{ overview.total_changes }} 次</span>
              </div>
              <div v-if="overview.top_types?.length" class="sq-tip-list">
                <span v-for="(t, i) in overview.top_types.slice(0, 5)" :key="i" class="sq-tip-chip">
                  {{ t.name }} {{ t.count }}次
                </span>
              </div>
              <div v-else-if="overview.anomaly_label_source !== 'eastmoney'" class="sq-tip-sub">
                由板块实时涨跌幅与异动频次规则归纳
              </div>
            </div>
          </template>
          <el-tag size="small" :type="overview.change_pct >= 0 ? 'danger' : 'success'" effect="dark" class="sq-anomaly-tag">
            {{ overview.anomaly_label }}<template v-if="overview.anomaly_label_count"> {{ overview.anomaly_label_count }}次</template>
          </el-tag>
        </el-tooltip>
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
    <p v-else-if="activeChartTab === 'intraday' && quotes?.sources?.intraday && lastPoint" class="sq-source">
      {{ quotes.sources.intraday }} · {{ lastPoint.date }} {{ lastPoint.time }}
    </p>
    <p v-else-if="quotes?.sources?.[activeChartTab] && lastPoint" class="sq-source">
      {{ quotes.sources[activeChartTab] }} · {{ lastPoint.date }}
    </p>
    <p v-else-if="degraded && isEmptyChart" class="sq-source">部分数据不可用，保留已获取的数据</p>
    <!-- ECharts 图表画布 -->
    <div v-loading="loading" class="sq-chart-box">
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
const lastPoint = computed(() => currentSeriesData.value.at(-1))
const isEmptyChart = computed(() => !currentSeriesData.value || currentSeriesData.value.length === 0)

const renderChart = async () => {
  await nextTick()
  if (!chartRef.value?.clientWidth || !chartRef.value.clientHeight || isEmptyChart.value) return
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }

  const cs = getComputedStyle(document.documentElement)
  const textColor = cs.getPropertyValue('--dash-text-secondary').trim() || '#64748b'
  const gridLine = cs.getPropertyValue('--dash-border').trim() || 'rgba(148,163,184,0.2)'
  const rows = currentSeriesData.value

  const fmtTurnover = (val) => {
    const n = Number(val)
    if (!Number.isFinite(n) || n < 0) return '--'
    return n >= 1e8 ? `${(n / 1e8).toFixed(2)}亿` : `${(n / 1e4).toFixed(0)}万`
  }

  const buildPriceVolumeOption = ({
    xData,
    boundaryGap = true,
    leftMargin = 52,
    yLabelFormatter,
    tooltipCfg,
    mainSeries,
    vols,
    barColor,
  }) => {
    const hasVolume = vols.some((v) => v != null && v > 0)
    const yAxisMain = {
      type: 'value',
      scale: true,
      axisLabel: { color: textColor, fontSize: 11, ...(yLabelFormatter ? { formatter: yLabelFormatter } : {}) },
      splitLine: { lineStyle: { color: gridLine, type: 'dashed' } },
    }
    if (!hasVolume) {
      return {
        tooltip: tooltipCfg,
        grid: { left: leftMargin, right: 18, top: 16, bottom: 26 },
        xAxis: { type: 'category', data: xData, boundaryGap, axisLabel: { color: textColor, fontSize: 11 } },
        yAxis: yAxisMain,
        series: [mainSeries],
      }
    }
    return {
      tooltip: tooltipCfg,
      grid: [
        { left: leftMargin, right: 18, top: 16, height: '62%' },
        { left: leftMargin, right: 18, top: '82%', height: '13%' },
      ],
      xAxis: [
        { type: 'category', data: xData, boundaryGap, axisLabel: { color: textColor, fontSize: 11 } },
        { type: 'category', gridIndex: 1, data: xData, boundaryGap, axisLabel: { show: false } },
      ],
      yAxis: [
        yAxisMain,
        { type: 'value', gridIndex: 1, splitLine: { show: false }, axisLabel: { show: false } },
      ],
      series: [
        mainSeries,
        {
          name: '成交额',
          type: 'bar',
          xAxisIndex: 1,
          yAxisIndex: 1,
          data: vols,
          itemStyle: { color: barColor },
        },
      ],
    }
  }

  let option = {}
  if (activeChartTab.value === 'intraday') {
    const times = rows.map((r) => r.time)
    const percentageAvailable = rows.some((row) => row.pct != null)
    const pcts = rows.map((r) => (percentageAvailable ? r.pct : r.close))
    const vols = rows.map((r) => (r.amount != null && Number(r.amount) > 0 ? Number(r.amount) : null))
    option = buildPriceVolumeOption({
      xData: times,
      boundaryGap: false,
      leftMargin: 50,
      yLabelFormatter: (v) => (percentageAvailable ? `${v >= 0 ? '+' : ''}${v.toFixed(1)}%` : v.toFixed(1)),
      tooltipCfg: {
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
          if (row.amount != null && Number(row.amount) >= 0) {
            lines.push(`分时成交: ${fmtTurnover(row.amount)}`)
          }
          return lines.join('<br/>')
        },
      },
      mainSeries: {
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
      },
      vols,
      barColor: (p) => ((pcts[p.dataIndex] ?? 0) >= (pcts[p.dataIndex - 1] ?? 0) ? '#ef4444' : '#10b981'),
    })
  } else if (isArchiveClose.value) {
    const dates = rows.map((row) => row.date)
    const vols = rows.map((r) => (r.amount != null && Number(r.amount) > 0 ? Number(r.amount) : null))
    option = buildPriceVolumeOption({
      xData: dates,
      leftMargin: 56,
      tooltipCfg: {
        trigger: 'axis',
        formatter: (params) => {
          const idx = params?.[0]?.dataIndex ?? 0
          const row = rows[idx]
          if (!row) return ''
          const lines = [row.date, `收盘点位: <b>${Number(row.close).toFixed(2)}</b>`]
          if (row.amount != null && Number(row.amount) > 0) {
            lines.push(`成交额: <b>${fmtTurnover(row.amount)}</b>`)
          }
          return lines.join('<br/>')
        },
      },
      mainSeries: {
        name: '收盘点位',
        type: 'line',
        data: rows.map((row) => row.close),
        showSymbol: rows.length < 3,
        lineStyle: { width: 2, color: '#2563eb' },
      },
      vols,
      barColor: (p) => ((rows[p.dataIndex]?.close ?? 0) >= (rows[p.dataIndex - 1]?.close ?? rows[p.dataIndex]?.close ?? 0) ? '#ef4444' : '#10b981'),
    })
  } else if (activeChartTab.value === 'daily' || activeChartTab.value === 'weekly') {
    const dates = rows.map((r) => r.date)
    const ohlc = rows.map((r) => [r.open, r.close, r.low, r.high])
    const vols = rows.map((r) => (r.amount != null && Number(r.amount) > 0 ? Number(r.amount) : null))
    option = buildPriceVolumeOption({
      xData: dates,
      leftMargin: 52,
      tooltipCfg: {
        trigger: 'axis',
        axisPointer: { type: 'cross' },
        formatter: (params) => {
          const idx = params?.[0]?.dataIndex ?? 0
          const row = rows[idx]
          if (!row) return ''
          const lines = [
            row.date,
            `开: ${Number(row.open).toFixed(2)} · 收: <b>${Number(row.close).toFixed(2)}</b>`,
            `高: ${Number(row.high).toFixed(2)} · 低: ${Number(row.low).toFixed(2)}`,
          ]
          if (row.amount != null && Number(row.amount) > 0) {
            lines.push(`成交额: <b>${fmtTurnover(row.amount)}</b>`)
          }
          return lines.join('<br/>')
        },
      },
      mainSeries: {
        name: activeChartTab.value === 'daily' ? '日K' : '周K',
        type: 'candlestick',
        data: ohlc,
        itemStyle: { color: '#ef4444', color0: '#10b981', borderColor: '#ef4444', borderColor0: '#10b981' },
      },
      vols,
      barColor: (p) => (rows[p.dataIndex].close >= rows[p.dataIndex].open ? '#ef4444' : '#10b981'),
    })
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
    resizeObserver = new ResizeObserver(() => {
      if (!chartRef.value?.clientWidth || !chartRef.value.clientHeight) return
      if (chartInstance) chartInstance.resize()
      else renderChart()
    })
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
  min-height: 0;
  overflow: hidden;
  box-sizing: border-box;
}
.sq-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 10px;
  flex-wrap: nowrap;
}
.sq-title-group {
  flex: 1;
  min-width: 0;
  display: flex;
  align-items: baseline;
  gap: 8px 10px;
  flex-wrap: wrap;
}
.sq-name {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--dash-text-primary, var(--el-text-color-primary));
}
.sq-pct {
  font-size: 18px;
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
  min-height: 0;
  position: relative;
  overflow: hidden;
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
  margin: 0;
  color: var(--dash-text-secondary, var(--el-text-color-regular));
  font-size: 12px;
}
.sq-anomaly-tag {
  cursor: help;
}
.sq-tag-tip {
  max-width: 280px;
  line-height: 1.5;
}
.sq-tip-head {
  font-weight: 600;
  margin-bottom: 4px;
}
.sq-tip-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.sq-tip-chip {
  font-size: 11.5px;
  opacity: 0.92;
}
.sq-tip-sub {
  font-size: 11.5px;
  opacity: 0.85;
}
</style>
