<template>
  <section class="intraday-flow-panel" :class="{ 'is-empty': !hasData }">
    <!-- 面板头部 -->
    <div class="panel-head">
      <div class="head-left">
        <span class="title-bar" aria-hidden="true"></span>
        <h2 class="panel-title">概念板块资金分时流向</h2>
        <span v-if="hasData && currentTimeStr" class="pill pill-time num">
          截面 {{ currentTimeStr }}
        </span>
        <span v-if="fallbackNotice" class="pill pill-warn num">
          休市回退 · {{ fallbackNotice.requestedDate }} → {{ fallbackNotice.tradeDate }}
        </span>
      </div>

      <div class="head-right">
        <div class="segmented" role="group" aria-label="视图模式">
          <button
            type="button"
            class="seg-btn"
            :class="{ active: laneMode === 'dual' }"
            @click="setLaneMode('dual')"
          >
            双泳道对比
          </button>
          <button
            type="button"
            class="seg-btn"
            :class="{ active: laneMode === 'inflow' }"
            @click="setLaneMode('inflow')"
          >
            仅净流入
          </button>
          <button
            type="button"
            class="seg-btn"
            :class="{ active: laneMode === 'outflow' }"
            @click="setLaneMode('outflow')"
          >
            仅净流出
          </button>
        </div>

        <div class="segmented" role="group" aria-label="展示条数">
          <button
            v-for="n in [5, 8, 10]"
            :key="n"
            type="button"
            class="seg-btn"
            :class="{ active: topN === n }"
            @click="setTopN(n)"
          >
            Top {{ n }}
          </button>
        </div>

        <span v-if="lastUpdateTime" class="update-time num">更新 {{ lastUpdateTime }}</span>

        <el-button
          class="refresh-btn"
          :loading="loading"
          circle
          title="刷新分时数据"
          @click="fetchData(false)"
        >
          <el-icon v-if="!loading"><Refresh /></el-icon>
        </el-button>
      </div>
    </div>

    <!-- 无重叠极简时间轴回放条 -->
    <div v-if="hasData && chartData.times.length > 0" class="scrubber-bar">
      <button type="button" class="play-btn" @click="togglePlay">
        <el-icon :size="14">
          <VideoPause v-if="isPlaying" />
          <VideoPlay v-else />
        </el-icon>
        <span>{{ isPlaying ? '暂停' : '回放' }}</span>
      </button>

      <div class="scrubber-track-wrap">
        <input
          type="range"
          class="range-input"
          :min="0"
          :max="Math.max(0, chartData.times.length - 1)"
          :value="currentTimeIndex"
          aria-label="分时时间轴"
          @input="onScrubberInput"
        />
        <div class="range-ticks num">
          <span>{{ tickLabels[0] }}</span>
          <span>{{ tickLabels[1] }}</span>
          <span class="lunch">{{ tickLabels[2] }}</span>
          <span>{{ tickLabels[3] }}</span>
          <span>{{ tickLabels[4] }}</span>
        </div>
      </div>

      <span class="snap-count num">{{ effectiveDateText }} · {{ chartData.times.length }} 帧</span>
    </div>

    <!-- 主内容区 -->
    <div class="intraday-body" v-loading="loading && !hasData">
      <div v-if="!hasData && !loading" class="empty-state">
        暂无可用的板块资金分时数据，请等待交易日开盘 (09:30) 或切换至有归档数据的日期
      </div>

      <div v-else class="body-grid">
        <!-- 左侧双泳道图表舞台 -->
        <div class="chart-stage">
          <!-- 净流入泳道 -->
          <div v-show="laneMode !== 'outflow'" class="lane-card">
            <div class="lane-head">
              <span class="lane-title">
                <span class="lane-dot rise-dot"></span>
                主力净流入板块（亿元）
              </span>
              <span class="scale-badge num">{{ inflowScaleText }}</span>
            </div>
            <div
              ref="inflowChartRef"
              class="lane-chart"
              :class="{ 'lane-chart--tall': laneMode === 'inflow' }"
            ></div>
            <div v-if="inflowSeriesFull.length === 0" class="lane-empty">
              当前截面暂无净流入板块
            </div>
          </div>

          <!-- 净流出泳道 -->
          <div v-show="laneMode !== 'inflow'" class="lane-card">
            <div class="lane-head">
              <span class="lane-title">
                <span class="lane-dot fall-dot"></span>
                主力净流出板块（亿元）
              </span>
              <span class="scale-badge num">{{ outflowScaleText }}</span>
            </div>
            <div
              ref="outflowChartRef"
              class="lane-chart"
              :class="{ 'lane-chart--tall': laneMode === 'outflow' }"
            ></div>
            <div v-if="outflowSeriesFull.length === 0" class="lane-empty">
              当前截面暂无净流出板块
            </div>
          </div>

          <!-- 底部固定单行聚焦栏（不遮挡走势线） -->
          <div class="chart-hint-row">
            <div class="focus-banner">
              <template v-if="focusedInfo">
                <span class="focus-swatch" :style="{ background: focusedInfo.color }"></span>
                <strong class="focus-name">{{ focusedInfo.name }}</strong>
                <span v-if="focusedInfo.code" class="muted num">{{ focusedInfo.code }}</span>
                <span class="num">{{ currentTimeStr }}</span>
                <strong class="num" :class="valClass(focusedInfo.curVal)">
                  {{ fmtFlow(focusedInfo.curVal) }}
                </strong>
                <span class="muted num">
                  涨跌 {{ fmtPct(focusedInfo.changePct) }} · {{ focusedInfo.leader || '--' }}
                </span>
              </template>
              <span v-else class="muted">
                悬浮任意曲线或右侧行高亮单条走势 · 点击查看成分股 · 拖动时间轴同步回放
              </span>
            </div>
            <span class="muted scale-note">上下泳道采用独立纵轴，避免极端幅值差压扁曲线</span>
          </div>
        </div>

        <!-- 右侧排行榜 -->
        <aside class="side-rank">
          <div class="rank-head">
            <div class="rank-title-row">
              <span class="rank-title">当前截面排行</span>
              <span class="muted num">{{ currentTimeStr || '--' }}</span>
            </div>
            <div class="segmented rank-seg" role="group" aria-label="排行方向">
              <button
                type="button"
                class="seg-btn"
                :class="{ active: rankTab === 'in' }"
                @click="rankTab = 'in'"
              >
                净流入榜 ({{ inflowSeriesFull.length }})
              </button>
              <button
                type="button"
                class="seg-btn"
                :class="{ active: rankTab === 'out' }"
                @click="rankTab = 'out'"
              >
                净流出榜 ({{ outflowSeriesFull.length }})
              </button>
            </div>
          </div>

          <div class="rank-list">
            <div v-if="displayedRankRows.length === 0" class="rank-empty">
              暂无对应方向板块数据
            </div>
            <div
              v-for="row in displayedRankRows"
              :key="row.name"
              class="rank-row"
              :class="{
                active: focusedSectorName === row.name,
                dimmed: focusedSectorName && focusedSectorName !== row.name,
              }"
              @mouseenter="setFocusedSector(row.name)"
              @mouseleave="setFocusedSector('')"
              @click="openSectorDialog(row.name, row.code)"
            >
              <div
                class="rank-row-bar"
                :class="row.curVal >= 0 ? 'rise-bar' : 'fall-bar'"
                :style="{ width: `${row.barPct}%` }"
              ></div>
              <span class="r-swatch" :style="{ background: row.color, opacity: row.inChart ? 1 : 0.35 }"></span>
              <div class="r-main">
                <span class="r-name">{{ row.name }}</span>
                <span class="r-meta num">涨跌 {{ fmtPct(row.changePct) }} · {{ row.leader || '--' }}</span>
              </div>
              <span class="r-flow num" :class="valClass(row.curVal)">
                {{ fmtFlow(row.curVal) }}
              </span>
            </div>
          </div>
        </aside>
      </div>
    </div>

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
import { Refresh, VideoPlay, VideoPause } from '@element-plus/icons-vue'
import request from '@/utils/request'
import {
  getChartTheme,
  onChartThemeChange,
  hasChartContainerSize,
  observeChartContainer,
} from '@/utils/chartTheme'
import SectorStockDialog from '@/components/SectorStockDialog.vue'

const props = defineProps({
  baseDate: {
    type: String,
    default: '',
  },
})

// 暖色系 → 净流入；冷色系 → 净流出，区分度高且不撞色
const IN_COLORS = [
  '#f43f5e', '#fb923c', '#f59e0b', '#ec4899', '#d946ef',
  '#a855f7', '#fb7185', '#f97316', '#eab308', '#f472b6',
]
const OUT_COLORS = [
  '#10b981', '#14b8a6', '#06b6d4', '#38bdf8', '#3b82f6',
  '#6366f1', '#34d399', '#2dd4bf', '#22d3ee', '#60a5fa',
]

const dialogVisible = ref(false)
const selectedSectorName = ref('')
const selectedSectorCode = ref('')

const inflowChartRef = ref(null)
const outflowChartRef = ref(null)
let inflowInstance = null
let outflowInstance = null
let cleanupInflowObserver = null
let cleanupOutflowObserver = null
let observedInflowEl = null
let observedOutflowEl = null

const loading = ref(false)
const hasData = ref(false)
const lastUpdateTime = ref('')
const fallbackNotice = ref(null)
const effectiveTradeDate = ref('')

const laneMode = ref('dual') // 'dual' | 'inflow' | 'outflow'
const topN = ref(5)
const rankTab = ref('in') // 'in' | 'out'
const focusedSectorName = ref('')

const isPlaying = ref(false)
const currentTimeIndex = ref(0)
let playTimer = null
let pollTimer = null
let lastRenderedDate = null

const rankingList = ref([])
const chartData = reactive({
  times: [],
  series: [],
})

const cssVar = (name, fallback) => {
  if (typeof window === 'undefined') return fallback
  const val = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  return val || fallback
}

const currentTimeStr = computed(() => {
  if (!chartData.times.length) return ''
  const idx = Math.min(Math.max(currentTimeIndex.value, 0), chartData.times.length - 1)
  return chartData.times[idx] || ''
})

const effectiveDateText = computed(() => {
  if (effectiveTradeDate.value) return effectiveTradeDate.value
  return props.baseDate || '当日'
})

const tickLabels = computed(() => {
  const times = chartData.times
  if (!times.length) return ['09:30', '10:30', '11:30 / 13:00', '14:00', '15:00']
  const first = times[0]
  const last = times[times.length - 1]
  const hasMorningAndAfternoon = times.some((t) => t <= '11:30') && times.some((t) => t >= '13:00')
  const midLabel = hasMorningAndAfternoon ? '11:30 / 13:00' : times[Math.floor(times.length / 2)]
  const t1 = times[Math.floor(times.length * 0.25)] || ''
  const t3 = times[Math.floor(times.length * 0.75)] || ''
  return [first, t1, midLabel, t3, last]
})

const rankingMap = computed(() => {
  const m = new Map()
  rankingList.value.forEach((r) => {
    if (r?.sector_name) m.set(r.sector_name, r)
  })
  return m
})

// 按当前截面动态切分净流入 / 净流出系列并赋色
const splitSeries = computed(() => {
  if (!chartData.series.length || !chartData.times.length) {
    return { inflow: [], outflow: [] }
  }
  const idx = Math.min(Math.max(currentTimeIndex.value, 0), chartData.times.length - 1)
  const inflow = []
  const outflow = []

  chartData.series.forEach((s) => {
    const data = Array.isArray(s.data) ? s.data : []
    const curVal = Number(data[idx] ?? 0)
    const meta = rankingMap.value.get(s.name) || {}
    const entry = {
      name: s.name,
      code: meta.sector_code || '',
      changePct: Number(meta.change_pct ?? 0),
      leader: meta.leader_stock || '--',
      data,
      curVal,
    }
    if (curVal > 0) inflow.push(entry)
    else if (curVal < 0) outflow.push(entry)
  })

  inflow.sort((a, b) => b.curVal - a.curVal)
  outflow.sort((a, b) => a.curVal - b.curVal)

  inflow.forEach((item, i) => {
    item.color = IN_COLORS[i % IN_COLORS.length]
    item.inChart = i < topN.value
  })
  outflow.forEach((item, i) => {
    item.color = OUT_COLORS[i % OUT_COLORS.length]
    item.inChart = i < topN.value
  })

  return { inflow, outflow }
})

const inflowSeriesFull = computed(() => splitSeries.value.inflow)
const outflowSeriesFull = computed(() => splitSeries.value.outflow)

const displayedRankRows = computed(() => {
  const list = rankTab.value === 'in' ? inflowSeriesFull.value : outflowSeriesFull.value
  const maxAbs = list.length ? Math.max(1, ...list.map((r) => Math.abs(r.curVal))) : 1
  return list.slice(0, 50).map((r) => ({
    ...r,
    barPct: Math.max(6, Math.round((Math.abs(r.curVal) / maxAbs) * 100)),
  }))
})

const focusedInfo = computed(() => {
  if (!focusedSectorName.value) return null
  return (
    inflowSeriesFull.value.find((s) => s.name === focusedSectorName.value) ||
    outflowSeriesFull.value.find((s) => s.name === focusedSectorName.value) ||
    null
  )
})

function computeBounds(list, isInflow) {
  let minV = 0
  let maxV = 0
  list.forEach((s) => {
    s.data.forEach((v) => {
      const n = Number(v)
      if (!Number.isFinite(n)) return
      if (n < minV) minV = n
      if (n > maxV) maxV = n
    })
  })
  if (isInflow) {
    minV = Math.min(0, Math.floor(minV))
    const rawMax = Math.max(4, maxV * 1.12)
    const step = rawMax <= 10 ? 2 : rawMax <= 30 ? 5 : rawMax <= 100 ? 10 : 20
    maxV = Math.ceil(rawMax / step) * step
  } else {
    maxV = Math.max(0, Math.ceil(maxV))
    const rawMin = Math.min(-10, minV * 1.08)
    const absMin = Math.abs(rawMin)
    const step = absMin <= 20 ? 5 : absMin <= 100 ? 20 : absMin <= 300 ? 50 : 100
    minV = -Math.ceil(absMin / step) * step
  }
  return { minV, maxV }
}

const inflowBounds = computed(() => computeBounds(inflowSeriesFull.value.slice(0, topN.value), true))
const outflowBounds = computed(() => computeBounds(outflowSeriesFull.value.slice(0, topN.value), false))

const inflowScaleText = computed(() => `独立刻度 · ${inflowBounds.value.minV} ~ +${inflowBounds.value.maxV}亿`)
const outflowScaleText = computed(() => `独立刻度 · ${outflowBounds.value.maxV > 0 ? `+${outflowBounds.value.maxV}` : outflowBounds.value.maxV} ~ ${outflowBounds.value.minV}亿`)

function spreadLabels(items, minY, maxY, minGap) {
  const sorted = [...items].sort((a, b) => a.y - b.y)
  for (let i = 1; i < sorted.length; i++) {
    if (sorted[i].y - sorted[i - 1].y < minGap) sorted[i].y = sorted[i - 1].y + minGap
  }
  if (sorted.length && sorted[sorted.length - 1].y > maxY) {
    const over = sorted[sorted.length - 1].y - maxY
    sorted.forEach((d) => { d.y -= over })
  }
  for (let i = sorted.length - 2; i >= 0; i--) {
    if (sorted[i + 1].y - sorted[i].y < minGap) sorted[i].y = sorted[i + 1].y - minGap
  }
  if (sorted.length && sorted[0].y < minY) {
    const under = minY - sorted[0].y
    sorted.forEach((d) => { d.y += under })
  }
  return sorted
}

function buildEndGraphics(instance, list, maxIndex) {
  if (!instance || !list.length || !chartData.times.length) return []
  const height = instance.getHeight()
  const width = instance.getWidth()
  const topBound = 16
  const bottomBound = Math.max(topBound + 20, height - 28)
  const minGap = list.length >= 9 ? 16 : 18

  const textPrimary = cssVar('--text-color-primary', '#f1f5f9')
  const textRegular = cssVar('--text-color-regular', '#cbd5e1')

  const rawItems = []
  list.forEach((item) => {
    const val = Number(item.data[maxIndex] ?? 0)
    const pt = instance.convertToPixel({ seriesIndex: 0 }, [maxIndex, val])
    if (!pt || !Number.isFinite(pt[0]) || !Number.isFinite(pt[1])) return
    rawItems.push({
      name: item.name,
      code: item.code,
      color: item.color,
      val,
      px: pt[0],
      rawY: pt[1],
      y: pt[1],
    })
  })
  if (!rawItems.length) return []

  const spaced = spreadLabels(rawItems, topBound, bottomBound, minGap)
  const labelLeft = Math.max(rawItems[0].px + 12, width - 172)
  const graphics = []

  spaced.forEach((item) => {
    const isHov = focusedSectorName.value === item.name
    const isDim = Boolean(focusedSectorName.value) && !isHov
    const shortName = item.name.length > 7 ? `${item.name.slice(0, 6)}…` : item.name
    const labelOpacity = isDim ? 0.25 : 1

    // 牵引细线
    graphics.push({
      type: 'line',
      silent: true,
      z: 8,
      shape: { x1: item.px + 4, y1: item.rawY, x2: labelLeft - 5, y2: item.y },
      style: {
        stroke: item.color,
        lineWidth: 0.9,
        opacity: isDim ? 0.12 : 0.45,
      },
    })

    // 圆点
    graphics.push({
      type: 'circle',
      z: 10,
      shape: { cx: labelLeft, cy: item.y, r: 3.5 },
      style: { fill: item.color, opacity: labelOpacity },
      onmouseover: () => setFocusedSector(item.name),
      onmouseout: () => setFocusedSector(''),
      onclick: () => openSectorDialog(item.name, item.code),
    })

    // 板块名称
    graphics.push({
      type: 'text',
      z: 10,
      style: {
        x: labelLeft + 9,
        y: item.y,
        text: shortName,
        fill: isHov ? textPrimary : textRegular,
        font: `${isHov ? 700 : 600} 12px ${cssVar('--font-family-sans', 'Microsoft YaHei, PingFang SC, Arial, sans-serif')}`,
        textVerticalAlign: 'middle',
        opacity: labelOpacity,
      },
      onmouseover: () => setFocusedSector(item.name),
      onmouseout: () => setFocusedSector(''),
      onclick: () => openSectorDialog(item.name, item.code),
    })

    // 右对齐数值
    graphics.push({
      type: 'text',
      z: 10,
      style: {
        x: width - 8,
        y: item.y,
        text: `${item.val > 0 ? '+' : ''}${item.val.toFixed(1)}`,
        fill: item.color,
        font: `700 12px ${cssVar('--font-family-sans', 'Microsoft YaHei, PingFang SC, Arial, sans-serif')}`,
        textAlign: 'right',
        textVerticalAlign: 'middle',
        opacity: labelOpacity,
      },
      onmouseover: () => setFocusedSector(item.name),
      onmouseout: () => setFocusedSector(''),
      onclick: () => openSectorDialog(item.name, item.code),
    })
  })

  return graphics
}

function renderLaneChart(instance, fullList, bounds, isInflow) {
  if (!instance || !chartData.times.length) return
  const list = fullList.slice(0, topN.value)
  if (!list.length) {
    instance.clear()
    return
  }

  const maxIndex = Math.min(Math.max(currentTimeIndex.value, 0), chartData.times.length - 1)
  const times = chartData.times
  const subTextColor = cssVar('--text-color-secondary', '#94a3b8')
  const gridLineColor = cssVar('--el-border-color-lighter', 'rgba(148,163,184,0.12)')
  const zeroLineColor = cssVar('--el-border-color', 'rgba(148,163,184,0.32)')
  const accentColor = cssVar('--el-color-primary', '#22d3ee')
  const cardBg = cssVar('--card-bg-color', '#101728')

  const series = list.map((item) => {
    const isHov = focusedSectorName.value === item.name
    const isDim = Boolean(focusedSectorName.value) && !isHov
    const sliced = item.data.map((v, idx) => (idx <= maxIndex ? v : null))

    return {
      name: item.name,
      type: 'line',
      showSymbol: true,
      symbol: 'circle',
      symbolSize: (_val, params) => (params.dataIndex === maxIndex ? (isHov ? 8 : 5.5) : 0),
      smooth: 0.18,
      connectNulls: false,
      data: sliced,
      itemStyle: {
        color: item.color,
        borderColor: cardBg,
        borderWidth: 1.5,
      },
      lineStyle: {
        color: item.color,
        width: isHov ? 2.8 : 2,
        opacity: isDim ? 0.14 : (isHov ? 1 : 0.9),
      },
      areaStyle: isHov
        ? { color: item.color, opacity: 0.12 }
        : undefined,
      z: isHov ? 10 : 3,
      markLine: item === list[0]
        ? {
            symbol: ['none', 'none'],
            silent: true,
            animation: false,
            lineStyle: { color: accentColor, width: 1, type: 'dashed', opacity: 0.6 },
            label: { show: false },
            data: [{ xAxis: maxIndex }],
          }
        : undefined,
    }
  })

  instance.setOption(
    {
      animation: false,
      grid: {
        left: 48,
        right: 178,
        top: 12,
        bottom: 24,
        containLabel: false,
      },
      tooltip: {
        trigger: 'axis',
        showContent: false,
        axisPointer: {
          type: 'line',
          lineStyle: { color: accentColor, width: 1, type: 'dashed', opacity: 0.35 },
        },
      },
      xAxis: {
        type: 'category',
        data: times,
        boundaryGap: false,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: {
          color: subTextColor,
          fontSize: 12,
          fontFamily: cssVar('--font-family-sans', 'Microsoft YaHei, PingFang SC, Arial, sans-serif'),
          interval: Math.max(1, Math.floor((times.length - 1) / 5)),
          hideOverlap: true,
        },
      },
      yAxis: {
        type: 'value',
        min: bounds.minV,
        max: bounds.maxV,
        splitNumber: 3,
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: {
          color: subTextColor,
          fontSize: 12,
          fontFamily: cssVar('--font-family-sans', 'Microsoft YaHei, PingFang SC, Arial, sans-serif'),
          formatter: (v) => (isInflow && v > 0 ? `+${Math.round(v)}` : `${Math.round(v)}`),
        },
        splitLine: {
          show: true,
          lineStyle: {
            color: gridLineColor,
            type: 'dashed',
          },
        },
      },
      series,
      graphic: [],
    },
    true
  )

  const graphics = buildEndGraphics(instance, list, maxIndex)
  instance.setOption({ graphic: graphics }, false)
}

function bindLaneEvents(instance, getList) {
  instance.on('mouseover', 'series', (params) => {
    if (params?.seriesName) setFocusedSector(params.seriesName)
  })
  instance.on('mouseout', 'series', () => {
    setFocusedSector('')
  })
  instance.on('click', 'series', (params) => {
    if (!params?.seriesName) return
    const item = getList().find((s) => s.name === params.seriesName)
    openSectorDialog(params.seriesName, item?.code)
  })
}

function mountLane(elRef, isInflow) {
  const el = elRef.value
  if (!el || !hasChartContainerSize(el)) return false
  let inst = isInflow ? inflowInstance : outflowInstance
  if (inst && inst.getDom() !== el) {
    inst.dispose()
    inst = null
  }
  if (!inst) {
    inst = echarts.init(el, getChartTheme())
    bindLaneEvents(inst, () => (isInflow ? inflowSeriesFull.value : outflowSeriesFull.value))
    if (isInflow) inflowInstance = inst
    else outflowInstance = inst
  }
  renderAllCharts()
  return true
}

function ensureObservers() {
  if (inflowChartRef.value && (!cleanupInflowObserver || observedInflowEl !== inflowChartRef.value)) {
    cleanupInflowObserver?.()
    observedInflowEl = inflowChartRef.value
    cleanupInflowObserver = observeChartContainer(inflowChartRef, {
      onEnsure: () => {
        if (!hasData.value || laneMode.value === 'outflow') return false
        if (!inflowInstance || inflowInstance.getDom() !== inflowChartRef.value) {
          return mountLane(inflowChartRef, true)
        }
        return false
      },
      onResize: handleResize,
    })
  }
  if (outflowChartRef.value && (!cleanupOutflowObserver || observedOutflowEl !== outflowChartRef.value)) {
    cleanupOutflowObserver?.()
    observedOutflowEl = outflowChartRef.value
    cleanupOutflowObserver = observeChartContainer(outflowChartRef, {
      onEnsure: () => {
        if (!hasData.value || laneMode.value === 'inflow') return false
        if (!outflowInstance || outflowInstance.getDom() !== outflowChartRef.value) {
          return mountLane(outflowChartRef, false)
        }
        return false
      },
      onResize: handleResize,
    })
  }
}

function renderAllCharts() {
  if (!hasData.value || !chartData.times.length) return
  if (laneMode.value !== 'outflow' && inflowInstance) {
    renderLaneChart(inflowInstance, inflowSeriesFull.value, inflowBounds.value, true)
  }
  if (laneMode.value !== 'inflow' && outflowInstance) {
    renderLaneChart(outflowInstance, outflowSeriesFull.value, outflowBounds.value, false)
  }
}

async function initCharts() {
  await nextTick()
  ensureObservers()
  if (laneMode.value !== 'outflow') mountLane(inflowChartRef, true)
  if (laneMode.value !== 'inflow') mountLane(outflowChartRef, false)
  handleResize()
}

function handleResize() {
  if (inflowInstance && laneMode.value !== 'outflow' && hasChartContainerSize(inflowChartRef.value)) {
    inflowInstance.resize()
  }
  if (outflowInstance && laneMode.value !== 'inflow' && hasChartContainerSize(outflowChartRef.value)) {
    outflowInstance.resize()
  }
  renderAllCharts()
}

function setFocusedSector(name) {
  if (focusedSectorName.value === name) return
  focusedSectorName.value = name
  renderAllCharts()
}

function setLaneMode(mode) {
  laneMode.value = mode
  if (mode === 'inflow') rankTab.value = 'in'
  if (mode === 'outflow') rankTab.value = 'out'
  initCharts()
}

function setTopN(n) {
  topN.value = n
  renderAllCharts()
}

function openSectorDialog(sectorName, sectorCode) {
  if (!sectorName) return
  selectedSectorName.value = sectorName
  if (sectorCode) {
    selectedSectorCode.value = sectorCode
  } else {
    const found = rankingMap.value.get(sectorName)
    selectedSectorCode.value = found?.sector_code || ''
  }
  dialogVisible.value = true
}

function pausePlay() {
  isPlaying.value = false
  if (playTimer) {
    clearInterval(playTimer)
    playTimer = null
  }
}

function togglePlay() {
  if (isPlaying.value) {
    pausePlay()
    return
  }
  if (!chartData.times.length) return
  if (currentTimeIndex.value >= chartData.times.length - 1) {
    currentTimeIndex.value = 0
  }
  isPlaying.value = true
  playTimer = setInterval(() => {
    if (currentTimeIndex.value >= chartData.times.length - 1) {
      pausePlay()
      return
    }
    currentTimeIndex.value += 1
    renderAllCharts()
  }, 180)
}

function onScrubberInput(e) {
  pausePlay()
  currentTimeIndex.value = Number(e.target.value)
  renderAllCharts()
}

const fetchData = async (silent = false) => {
  if (loading.value) return
  if (!silent) loading.value = true
  const queryDate = props.baseDate || ''
  try {
    const params = {}
    if (queryDate) params.date = queryDate
    const res = await request.get('/api/v1/capital/sector-intraday-flow', { params })
    if (res && res.success && res.data) {
      const data = res.data
      if (Array.isArray(data.times) && data.times.length > 0) {
        lastRenderedDate = queryDate
        chartData.times = data.times
        chartData.series = data.series || []
        rankingList.value = data.latest_ranking || []
        effectiveTradeDate.value = data.tradeDate || queryDate
        hasData.value = true

        if (data.isFallback && data.tradeDate) {
          fallbackNotice.value = {
            requestedDate: data.requestedDate || queryDate,
            tradeDate: data.tradeDate,
          }
        } else {
          fallbackNotice.value = null
        }

        if (!isPlaying.value) {
          currentTimeIndex.value = data.times.length - 1
        }

        const now = new Date()
        lastUpdateTime.value = `${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}:${String(now.getSeconds()).padStart(2, '0')}`
        await initCharts()
      } else {
        if (hasData.value && chartData.times.length > 0 && queryDate === lastRenderedDate) {
          console.warn('[SectorIntradayFlow] 静默刷新收到空分时流向数据，保持当前图表')
        } else {
          hasData.value = false
          fallbackNotice.value = null
        }
      }
    }
  } catch (err) {
    console.error('获取分时资金流向失败', err)
  } finally {
    if (!silent) loading.value = false
  }
}

defineExpose({ fetchData })

function valClass(val) {
  const n = Number(val)
  if (!Number.isFinite(n) || n === 0) return 'muted'
  return n > 0 ? 'rise' : 'fall'
}

function fmtFlow(val) {
  const n = Number(val)
  if (!Number.isFinite(n)) return '--'
  return `${n > 0 ? '+' : ''}${n.toFixed(1)}亿`
}

function fmtPct(val) {
  const n = Number(val)
  if (!Number.isFinite(n)) return '--'
  return `${n > 0 ? '+' : ''}${n.toFixed(2)}%`
}

const stopThemeListener = onChartThemeChange(() => {
  if (inflowInstance) {
    inflowInstance.dispose()
    inflowInstance = null
  }
  if (outflowInstance) {
    outflowInstance.dispose()
    outflowInstance = null
  }
  if (hasData.value) initCharts()
})

watch(() => props.baseDate, (newDate, oldDate) => {
  pausePlay()
  if (newDate !== oldDate) lastRenderedDate = null
  fetchData(false)
})

onMounted(() => {
  ensureObservers()
  fetchData(false)
  pollTimer = setInterval(() => {
    fetchData(true)
  }, 60000)
})

onUnmounted(() => {
  pausePlay()
  if (pollTimer) clearInterval(pollTimer)
  cleanupInflowObserver?.()
  cleanupOutflowObserver?.()
  cleanupInflowObserver = null
  cleanupOutflowObserver = null
  observedInflowEl = null
  observedOutflowEl = null
  stopThemeListener?.()
  inflowInstance?.dispose()
  outflowInstance?.dispose()
  inflowInstance = null
  outflowInstance = null
})
</script>

<style scoped>
.intraday-flow-panel {
  background: var(--card-bg-color);
  border: 1px solid var(--el-border-color-light);
  border-radius: 12px;
  overflow: hidden;
  font-family: var(--font-family-sans);
  color: var(--text-color-primary);
}

.num { font-variant-numeric: tabular-nums; }
.rise { color: var(--color-rise); }
.fall { color: var(--color-fall); }
.muted { color: var(--text-color-secondary); }

/* ── 头部 ── */
.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 14px 18px;
  border-bottom: 1px solid var(--el-border-color-light);
}

.head-left {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.title-bar {
  width: 5px;
  height: 18px;
  border-radius: 3px;
  background: linear-gradient(180deg, var(--color-rise), var(--el-color-primary));
}

.panel-title {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
  color: var(--text-color-primary);
}

.pill {
  display: inline-flex;
  align-items: center;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
}

.pill-time {
  color: var(--el-color-primary);
  background: var(--el-color-primary-light-9);
  border: 1px solid var(--el-color-primary-light-7);
}

.pill-warn {
  color: var(--el-color-warning);
  background: color-mix(in srgb, var(--el-color-warning) 12%, transparent);
  border: 1px solid color-mix(in srgb, var(--el-color-warning) 32%, transparent);
}

.head-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.segmented {
  display: inline-flex;
  align-items: center;
  height: 32px;
  padding: 3px;
  border-radius: 8px;
  background: var(--surface-muted-bg);
  border: 1px solid var(--el-border-color-light);
  gap: 2px;
}

.seg-btn {
  height: 24px;
  padding: 0 10px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--text-color-secondary);
  font-family: inherit;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  white-space: nowrap;
  transition: all 0.15s ease;
}

.seg-btn:hover { color: var(--text-color-primary); }

.seg-btn.active {
  color: var(--el-color-primary);
  background: var(--card-bg-color);
  box-shadow: 0 0 0 1px var(--el-color-primary-light-7) inset;
}

.update-time {
  font-size: 12px;
  color: var(--text-color-secondary);
}

.refresh-btn {
  width: 32px;
  height: 32px;
  padding: 0;
}

/* ── 无重叠极简时间轴 ── */
.scrubber-bar {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 10px 18px;
  background: var(--surface-muted-bg);
  border-bottom: 1px solid var(--el-border-color-light);
}

.play-btn {
  height: 30px;
  padding: 0 12px;
  border-radius: 8px;
  border: 1px solid var(--el-color-primary-light-7);
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
  font-family: inherit;
  font-size: 12px;
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  gap: 5px;
  cursor: pointer;
  white-space: nowrap;
}

.scrubber-track-wrap {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.range-input {
  -webkit-appearance: none;
  appearance: none;
  width: 100%;
  height: 4px;
  border-radius: 999px;
  background: var(--el-border-color);
  outline: none;
  cursor: pointer;
}

.range-input::-webkit-slider-thumb {
  -webkit-appearance: none;
  appearance: none;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  background: var(--el-color-primary);
  border: 2px solid var(--card-bg-color);
  box-shadow: 0 0 0 2px var(--el-color-primary-light-7);
  cursor: grab;
}

.range-ticks {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: var(--text-color-secondary);
}

.range-ticks span { white-space: nowrap; }
.snap-count { font-size: 12px; color: var(--text-color-secondary); white-space: nowrap; }

/* ── 主体分栏 ── */
.intraday-body { min-height: 220px; }

.empty-state {
  padding: 56px 20px;
  text-align: center;
  font-size: 13px;
  color: var(--text-color-secondary);
}

.body-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 316px;
}

.chart-stage {
  padding: 14px 16px 12px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  border-right: 1px solid var(--el-border-color-light);
  min-width: 0;
}

.lane-card {
  position: relative;
  background: var(--surface-muted-bg);
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 10px;
  padding: 10px 10px 6px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.lane-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 0 4px;
}

.lane-title {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-color-primary);
  display: inline-flex;
  align-items: center;
  gap: 7px;
}

.lane-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.rise-dot { background: var(--color-rise); }
.fall-dot { background: var(--color-fall); }

.scale-badge {
  font-size: 12px;
  color: var(--text-color-secondary);
  background: var(--card-bg-color);
  border: 1px solid var(--el-border-color-light);
  border-radius: 6px;
  padding: 1px 8px;
}

.lane-chart {
  width: 100%;
  height: 224px;
}

.lane-chart--tall {
  height: 360px;
}

.lane-empty {
  position: absolute;
  inset: 40px 0 0;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  color: var(--text-color-secondary);
  pointer-events: none;
}

.chart-hint-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 12px;
  padding: 0 2px;
}

.focus-banner {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 22px;
  line-height: 22px;
  max-width: 100%;
  min-width: 0;
  overflow: hidden;
  white-space: nowrap;
  color: var(--text-color-regular);
  flex-wrap: nowrap;
}

.focus-banner > * {
  flex-shrink: 0;
  white-space: nowrap;
}

.focus-banner > span:last-child {
  flex: 0 1 auto;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
}

.focus-swatch {
  width: 10px;
  height: 10px;
  border-radius: 3px;
  flex-shrink: 0;
}

.focus-name { color: var(--text-color-primary); }
.scale-note { font-size: 12px; }

/* ── 右侧排行榜 ── */
.side-rank {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.rank-head {
  padding: 12px 14px 10px;
  border-bottom: 1px solid var(--el-border-color-lighter);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.rank-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
}

.rank-title {
  font-size: 14px;
  font-weight: 700;
  color: var(--text-color-primary);
}

.rank-seg {
  width: 100%;
  display: flex;
}

.rank-seg .seg-btn { flex: 1; }

.rank-list {
  flex: 1;
  overflow-y: auto;
  max-height: 516px;
  padding: 6px 10px 10px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.rank-empty {
  padding: 36px 12px;
  text-align: center;
  font-size: 12px;
  color: var(--text-color-secondary);
}

.rank-row {
  position: relative;
  flex-shrink: 0;
  min-height: 50px;
  display: grid;
  grid-template-columns: 10px minmax(0, 1fr) 70px;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid transparent;
  overflow: hidden;
  cursor: pointer;
  transition: border-color 0.14s ease, background 0.14s ease, opacity 0.14s ease;
}

.rank-row:hover,
.rank-row.active {
  background: var(--surface-hover-bg);
  border-color: var(--el-color-primary-light-7);
}

.rank-row.dimmed { opacity: 0.42; }

.rank-row-bar {
  position: absolute;
  top: 0;
  bottom: 0;
  right: 0;
  opacity: 0.12;
  pointer-events: none;
  transition: width 0.22s ease;
}

.rise-bar { background: var(--color-rise); }
.fall-bar { background: var(--color-fall); }

.r-swatch {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  position: relative;
  z-index: 1;
}

.r-main {
  min-width: 0;
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.r-name {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-color-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.r-meta {
  font-size: 12px;
  color: var(--text-color-secondary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.r-flow {
  position: relative;
  z-index: 1;
  text-align: right;
  font-size: 13px;
  font-weight: 700;
}

@media (max-width: 1080px) {
  .body-grid { grid-template-columns: 1fr; }
  .chart-stage {
    border-right: none;
    border-bottom: 1px solid var(--el-border-color-light);
  }
}
</style>
