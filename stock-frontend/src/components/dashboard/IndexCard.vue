<template>
  <el-card class="index-card" shadow="hover" :body-style="{ padding: '20px' }">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <div class="icon-halo">
            <el-icon style="color: var(--el-color-primary)" :size="18"><TrendCharts /></el-icon>
          </div>
          <span class="card-title">大盘指数</span>
          <ChartTitleTip
            label="大盘指数"
            text="展示上证、深成、创业板及科创综指盘中实时分时走势与均线。指数站上均线且振幅扩大时，说明资金承接较强。"
          />
          <span class="live-tag">
            <span class="pulse-dot"></span>
            实时分时
          </span>
        </div>
        <div class="header-right">
          <!-- 指数切换 Tabs -->
          <div class="index-tabs">
            <div 
              v-for="index in indexOptions" 
              :key="index.code"
              class="index-tab-item"
              :class="{ active: selectedIndex === index.code }"
              @click="selectIndex(index.code)"
            >
              {{ index.name }}
            </div>
          </div>

          <CardRefreshControl
            :loading="buttonLoading"
            :status="refreshStatus"
            :updated-at="lastUpdatedAt"
            title="刷新大盘指数"
            @refresh="handleRefresh"
          />
          <el-button type="primary" link size="small" @click="viewDetails" class="detail-link">
            东财行情 >
          </el-button>
        </div>
      </div>
    </template>

    <div class="card-content">
      <CardRefreshOverlay :visible="overlayLoading" />
      <!-- 核心行情看板与微指标区 -->
      <div class="index-stats-container">
        <!-- 主行情数字 -->
        <div class="index-hero-box">
          <div class="index-value" :class="changeClass">
            {{ formattedCurrent }}
          </div>
          <div class="index-change-pill" :class="changeClass">
            <span class="trend-icon">{{ Number(indexData.change) > 0 ? '▲' : (Number(indexData.change) < 0 ? '▼' : '—') }}</span>
            <span class="change-pct">{{ formattedChangePercent }}</span>
            <span class="change-num">{{ formattedChange }}</span>
          </div>
        </div>

        <!-- 辅助盘口微指标 -->
        <div class="index-sub-stats">
          <div class="sub-stat-item">
            <span class="stat-label"><i class="dot dot-high"></i>最高</span>
            <span class="stat-value high">{{ formattedHigh }}</span>
          </div>
          <div class="sub-stat-item">
            <span class="stat-label"><i class="dot dot-low"></i>最低</span>
            <span class="stat-value low">{{ formattedLow }}</span>
          </div>
          <div class="sub-stat-item">
            <span class="stat-label"><i class="dot dot-pre"></i>昨收</span>
            <span class="stat-value pre">{{ formattedPreClose }}</span>
          </div>
          <div class="sub-stat-item">
            <span class="stat-label"><i class="dot dot-amp"></i>振幅</span>
            <span class="stat-value">{{ formattedAmplitude }}</span>
          </div>
        </div>
      </div>

      <!-- 分时走势图表 -->
      <div class="chart-container">
        <div ref="chartRef" class="intraday-chart"></div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, shallowRef, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { TrendCharts } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import {
  getChartFontSize,
  getTrendColors,
  hexToRgba,
  onChartThemeChange,
  hasChartContainerSize,
  observeChartContainer,
} from '@/utils/chartTheme'
import { getIntradayData, getIntradayDataFromDB } from '@/api/intraday'
import { useDataSource } from '@/components/common/DataSourceMixin.js'
import ChartTitleTip from './ChartTitleTip.vue'
import CardRefreshControl from './CardRefreshControl.vue'
import CardRefreshOverlay from './CardRefreshOverlay.vue'
import { useCardRefresh } from '@/composables/useCardRefresh'
import { useWebSocketChannel } from '@/composables/useWebSocketChannel'

// 使用数据源混入
const { dataSourceInfo, loading, getDataSourceType, fetchWithFallback } = useDataSource()
const {
  buttonLoading,
  overlayLoading,
  refreshStatus,
  lastUpdatedAt,
  triggerManualRefresh,
  runExposedRefresh,
  markSilentUpdated,
} = useCardRefresh({ externalLoading: loading })
const selectedIndex = ref('000001')
const chartRef = ref(null)
const chartInstance = shallowRef(null)

const indexData = ref({
  current: 0,
  change: 0,
  changePercent: 0,
  high: 0,
  low: 0,
  preClose: 0,
  amplitude: 0,
  intradayData: []
})

// 指数选项
const indexOptions = [
  { code: '000001', name: '上证指数' },
  { code: '399001', name: '深证成指' },
  { code: '399006', name: '创业板指' },
  { code: '000688', name: '科创综指' }
]

// 安全格式化数据
const formattedCurrent = computed(() => {
  const val = Number(indexData.value.current || 0)
  return val > 0 ? val.toFixed(2) : '--'
})

const formattedChange = computed(() => {
  const val = Number(indexData.value.change || 0)
  if (isNaN(val)) return '0.00'
  return val > 0 ? `+${val.toFixed(2)}` : val.toFixed(2)
})

const formattedChangePercent = computed(() => {
  const val = Number(indexData.value.changePercent || 0)
  if (isNaN(val)) return '0.00%'
  return val > 0 ? `+${val.toFixed(2)}%` : `${val.toFixed(2)}%`
})

const formattedHigh = computed(() => {
  const val = Number(indexData.value.high || 0)
  return val > 0 ? val.toFixed(2) : '--'
})

const formattedLow = computed(() => {
  const val = Number(indexData.value.low || 0)
  return val > 0 ? val.toFixed(2) : '--'
})

const formattedPreClose = computed(() => {
  const val = Number(indexData.value.preClose || 0)
  return val > 0 ? val.toFixed(2) : '--'
})

const formattedAmplitude = computed(() => {
  const val = Number(indexData.value.amplitude || 0)
  return val > 0 ? `${val.toFixed(2)}%` : '--'
})

const changeClass = computed(() => {
  const change = Number(indexData.value.change || 0)
  if (change > 0) return 'positive'
  if (change < 0) return 'negative'
  return 'neutral'
})

// 选择指数
const selectIndex = (code) => {
  if (selectedIndex.value === code) return
  selectedIndex.value = code
  fetchData()
}

// 初始化图表
const initChart = () => {
  if (!chartRef.value) return false

  if (chartInstance.value) {
    chartInstance.value.dispose()
    chartInstance.value = null
  }
  if (!hasChartContainerSize(chartRef.value)) return false
  chartInstance.value = echarts.init(chartRef.value)
  
  const isDark = document.documentElement.getAttribute('data-theme') !== 'minimal'
  const trendColors = getTrendColors()

  const option = {
    animation: true,
    animationDuration: 600,
    tooltip: {
      trigger: 'axis',
      axisPointer: {
        type: 'cross',
        crossStyle: {
          color: isDark ? 'rgba(0, 240, 255, 0.6)' : 'rgba(59, 113, 255, 0.6)',
          width: 1,
          type: 'dashed'
        },
        label: {
          backgroundColor: isDark ? '#0F172A' : '#1E293B',
          borderColor: isDark ? 'rgba(0, 240, 255, 0.4)' : 'transparent',
          borderWidth: 1,
          color: '#E2E8F0',
          fontSize: 11,
        }
      },
      backgroundColor: isDark ? 'rgba(10, 20, 38, 0.92)' : 'rgba(255, 255, 255, 0.96)',
      borderColor: isDark ? 'rgba(0, 240, 255, 0.35)' : 'rgba(0, 0, 0, 0.08)',
      borderWidth: 1,
      padding: [10, 14],
      textStyle: {
        color: isDark ? '#E2E8F0' : '#1F2937',
        fontSize: 12
      },
      extraCssText: isDark
        ? 'box-shadow: 0 8px 24px rgba(0, 240, 255, 0.18); backdrop-filter: blur(10px); border-radius: 8px;'
        : 'box-shadow: 0 4px 16px rgba(0, 0, 0, 0.1); border-radius: 8px;',
      formatter: (params) => {
        if (!params || params.length === 0) return ''
        const timeStr = params[0].axisValue
        const pricePoint = params.find(p => p.seriesName === '分时走势')
        const avgPoint = params.find(p => p.seriesName === '分时均线')
        
        const price = pricePoint && pricePoint.value !== null ? Number(pricePoint.value) : null
        const avg = avgPoint && avgPoint.value !== null ? Number(avgPoint.value) : null
        const preClose = Number(indexData.value.preClose || 0)

        let changeStr = '-'
        let pctStr = '-'
        let currentChangeClass = 'neutral'
        if (price !== null && preClose > 0) {
          const diff = price - preClose
          const pct = (diff / preClose) * 100
          changeStr = (diff > 0 ? `+${diff.toFixed(2)}` : diff.toFixed(2))
          pctStr = (pct > 0 ? `+${pct.toFixed(2)}%` : `${pct.toFixed(2)}%`)
          currentChangeClass = diff > 0 ? 'positive' : (diff < 0 ? 'negative' : 'neutral')
        }

        const colorMap = {
          positive: trendColors.rise,
          negative: trendColors.fall,
          neutral: trendColors.neutral
        }

        let html = `
          <div style="padding:2px 0;">
            <div style="font-weight:600;font-size:13px;margin-bottom:6px;color:${isDark ? '#00F0FF' : '#2563EB'};display:flex;align-items:center;gap:6px;">
              <span>🕒 ${timeStr}</span>
            </div>
            <div style="display:flex;justify-content:space-between;gap:18px;margin-bottom:4px;">
              <span style="color:${isDark ? '#94A3B8' : '#64748B'};">当前点位:</span>
              <span style="font-weight:bold;font-family: var(--font-family-sans); font-variant-numeric: tabular-nums;color:${colorMap[currentChangeClass]};">${price !== null ? price.toFixed(2) : '-'}</span>
            </div>
            <div style="display:flex;justify-content:space-between;gap:18px;margin-bottom:4px;">
              <span style="color:${isDark ? '#94A3B8' : '#64748B'};">涨跌幅度:</span>
              <span style="font-weight:bold;font-family: var(--font-family-sans); font-variant-numeric: tabular-nums;color:${colorMap[currentChangeClass]};">${changeStr} (${pctStr})</span>
            </div>`

        if (avg !== null) {
          html += `
            <div style="display:flex;justify-content:space-between;gap:18px;margin-top:4px;border-top:1px dashed ${isDark ? 'rgba(255,255,255,0.1)' : 'rgba(0,0,0,0.08)'};padding-top:4px;">
              <span style="color:${isDark ? '#94A3B8' : '#64748B'};">分时均线:</span>
              <span style="font-weight:bold;font-family: var(--font-family-sans); font-variant-numeric: tabular-nums;color:#FADB14;">${avg.toFixed(2)}</span>
            </div>`
        }

        html += `</div>`
        return html
      }
    },
    legend: {
      show: true,
      top: 0,
      right: 12,
      itemWidth: 14,
      itemHeight: 6,
      textStyle: {
        color: isDark ? 'rgba(255, 255, 255, 0.65)' : '#6B7280',
        fontSize: 11
      },
      data: [
        { name: '分时走势', icon: 'roundRect' },
        { name: '分时均线', icon: 'roundRect' }
      ]
    },
    grid: {
      top: 32,
      right: 12,
      bottom: 8,
      left: 10,
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: [],
      boundaryGap: false,
      axisLine: {
        show: true,
        lineStyle: {
          color: isDark ? 'rgba(0, 240, 255, 0.2)' : 'rgba(0, 0, 0, 0.12)'
        }
      },
      axisTick: { show: false },
      axisLabel: {
        color: isDark ? 'rgba(255, 255, 255, 0.7)' : '#6B7280',
        fontSize: getChartFontSize('axis'),
        interval: (index, value) => ['09:30', '10:30', '11:30', '14:00', '15:00'].includes(value),
        formatter: (value) => {
          if (value === '11:30') return '11:30/13:00'
          return value
        }
      },
      splitLine: {
        show: true,
        interval: (index, value) => ['10:30', '11:30', '14:00'].includes(value),
        lineStyle: {
          type: 'dashed',
          color: isDark ? 'rgba(255, 255, 255, 0.05)' : 'rgba(0, 0, 0, 0.04)'
        }
      }
    },
    yAxis: [
      // 左侧：价格轴
      {
        type: 'value',
        scale: true,
        position: 'left',
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: {
          color: isDark ? 'rgba(255, 255, 255, 0.65)' : '#6B7280',
          fontSize: getChartFontSize('axis'),
          formatter: (val) => val.toFixed(2)
        },
        splitLine: {
          show: true,
          lineStyle: {
            type: 'dashed',
            color: isDark ? 'rgba(255, 255, 255, 0.06)' : 'rgba(0, 0, 0, 0.05)'
          }
        }
      },
      // 右侧：涨跌幅百分比轴 (以昨收为 0.00% 对齐)
      {
        type: 'value',
        scale: true,
        position: 'right',
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: {
          color: (val) => val > 0 ? trendColors.rise : (val < 0 ? trendColors.fall : trendColors.neutral),
          fontSize: getChartFontSize('axis'),
          formatter: (val) => `${val > 0 ? '+' : ''}${val.toFixed(2)}%`
        },
        splitLine: { show: false }
      }
    ],
    series: [
      // 1. 分时主曲线 (带极光渐变与发光线条)
      {
        name: '分时走势',
        type: 'line',
        yAxisIndex: 0,
        data: [],
        smooth: 0.15,
        symbol: 'none',
        lineStyle: {
          color: trendColors.rise,
          width: 2,
          shadowColor: hexToRgba(trendColors.rise, 0.45),
          shadowBlur: 8
        },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: hexToRgba(trendColors.rise, 0.28) },
            { offset: 0.5, color: hexToRgba(trendColors.rise, 0.08) },
            { offset: 1, color: hexToRgba(trendColors.rise, 0) }
          ])
        }
      },
      // 2. 分时均价线 (Intraday VWAP)
      {
        name: '分时均线',
        type: 'line',
        yAxisIndex: 0,
        data: [],
        smooth: 0.2,
        symbol: 'none',
        lineStyle: {
          color: '#FADB14',
          width: 1.5,
          opacity: 0.9
        }
      }
    ]
  }

  chartInstance.value.setOption(option)
  return true
}

// 更新图表数据
const updateChart = (data, current, change, preCloseVal) => {
  if (!chartInstance.value && !initChart()) return
  if (!data || !data.length) {
    chartInstance.value.clear()
    initChart()
    return
  }

  const isDark = document.documentElement.getAttribute('data-theme') !== 'minimal'

  // 1. 生成标准的 A 股分时时间轴 (共241个点: 9:30-11:30, 13:00-15:00)
  const fullTimes = []
  for (let h = 9; h <= 11; h++) {
    for (let m = 0; m < 60; m++) {
      if (h === 9 && m < 30) continue
      if (h === 11 && m > 30) break
      fullTimes.push(`${h < 10 ? '0'+h : h}:${m < 10 ? '0'+m : m}`)
    }
  }
  for (let h = 13; h <= 15; h++) {
    for (let m = 0; m < 60; m++) {
      if (h === 13 && m === 0) continue
      if (h === 15 && m > 0) break
      fullTimes.push(`${h}:${m < 10 ? '0'+m : m}`)
    }
  }

  // 2. 将后端分时点对齐映射
  const priceMap = {}
  data.forEach(item => {
    const t = item.time ? item.time.substring(0, 5) : ''
    if (t) priceMap[t] = Number(item.close)
  })

  // 3. 构造走势点序列并计算分时均线与极值点
  const prices = []
  const avgPrices = []
  let sumPrice = 0
  let validCount = 0
  let minPrice = Infinity
  let maxPrice = -Infinity
  let minIndex = -1
  let maxIndex = -1

  for (let i = 0; i < fullTimes.length; i++) {
    const t = fullTimes[i]
    const p = priceMap[t]
    if (p !== undefined && p !== null && !isNaN(p) && p > 0) {
      prices.push(p)
      sumPrice += p
      validCount++
      const avg = Number((sumPrice / validCount).toFixed(2))
      avgPrices.push(avg)

      if (p > maxPrice) {
        maxPrice = p
        maxIndex = i
      }
      if (p < minPrice) {
        minPrice = p
        minIndex = i
      }
    } else {
      prices.push(null)
      avgPrices.push(null)
    }
  }

  const currentPrice = Number(current)
  const changeValue = Number(change)
  const preClose = Number(preCloseVal) > 0 ? Number(preCloseVal) : (currentPrice - changeValue)

  // 4. 根据昨收计算对称 Y 轴区间 (保证 0.00% 昨收参考线永远在最中心)
  let maxDiff = 0
  if (preClose > 0) {
    const highDiff = maxPrice > 0 ? Math.abs(maxPrice - preClose) : 0
    const lowDiff = minPrice < Infinity ? Math.abs(minPrice - preClose) : 0
    maxDiff = Math.max(highDiff, lowDiff, preClose * 0.004)
  } else if (currentPrice > 0) {
    maxDiff = currentPrice * 0.01
  }

  const padFactor = 1.22
  const yMin = Number((preClose - maxDiff * padFactor).toFixed(2))
  const yMax = Number((preClose + maxDiff * padFactor).toFixed(2))
  const pctMax = preClose > 0 ? Number(((maxDiff * padFactor / preClose) * 100).toFixed(2)) : 1
  const pctMin = -pctMax

  // 5. 主题涨跌色计算（读取全局 --color-rise / --color-fall / --color-neutral）
  const trendColors = getTrendColors()
  const primaryColor = changeValue > 0 ? trendColors.rise : (changeValue < 0 ? trendColors.fall : trendColors.neutral)
  const shadowGlowColor = hexToRgba(primaryColor, 0.45)
  const areaGrad1 = hexToRgba(primaryColor, 0.28)
  const areaGrad2 = hexToRgba(primaryColor, 0.08)
  const areaGrad3 = hexToRgba(primaryColor, 0)

  // 6. 构造 markPoint 极值高低点（圆点 + 清晰胶囊标签，避免文字截断与遮挡横轴）
  const markPointData = []
  if (maxIndex >= 0 && maxPrice > 0) {
    const isNearRight = maxIndex > fullTimes.length * 0.85
    const isNearLeft = maxIndex < fullTimes.length * 0.12
    markPointData.push({
      name: '最高',
      value: `高 ${maxPrice.toFixed(2)}`,
      xAxis: fullTimes[maxIndex],
      yAxis: maxPrice,
      itemStyle: { color: trendColors.rise, borderColor: '#ffffff', borderWidth: 1.5 },
      symbol: 'circle',
      symbolSize: 7,
      label: {
        show: true,
        position: isNearRight ? 'left' : (isNearLeft ? 'right' : 'top'),
        distance: 5,
        fontSize: 11,
        fontWeight: 600,
        color: '#ffffff',
        backgroundColor: trendColors.rise,
        padding: [2, 6],
        borderRadius: 4,
      }
    })
  }
  if (minIndex >= 0 && minPrice < Infinity) {
    const isNearRight = minIndex > fullTimes.length * 0.85
    const isNearLeft = minIndex < fullTimes.length * 0.12
    markPointData.push({
      name: '最低',
      value: `低 ${minPrice.toFixed(2)}`,
      xAxis: fullTimes[minIndex],
      yAxis: minPrice,
      itemStyle: { color: trendColors.fall, borderColor: '#ffffff', borderWidth: 1.5 },
      symbol: 'circle',
      symbolSize: 7,
      label: {
        show: true,
        position: isNearRight ? 'left' : (isNearLeft ? 'right' : 'bottom'),
        distance: 5,
        fontSize: 11,
        fontWeight: 600,
        color: '#ffffff',
        backgroundColor: trendColors.fall,
        padding: [2, 6],
        borderRadius: 4,
      }
    })
  }

  // 7. 更新 ECharts 配置
  chartInstance.value.setOption({
    xAxis: { data: fullTimes },
    yAxis: [
      {
        min: yMin,
        max: yMax,
        interval: Number(((yMax - yMin) / 4).toFixed(2))
      },
      {
        min: pctMin,
        max: pctMax,
        interval: Number(((pctMax - pctMin) / 4).toFixed(2))
      }
    ],
    series: [
      // 1. 分时曲线
      {
        name: '分时走势',
        data: prices,
        lineStyle: {
          color: primaryColor,
          width: 2,
          shadowColor: shadowGlowColor,
          shadowBlur: 8
        },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: areaGrad1 },
            { offset: 0.5, color: areaGrad2 },
            { offset: 1, color: areaGrad3 }
          ])
        },
        markPoint: {
          data: markPointData,
          animation: true
        },
        markLine: {
          symbol: ['none', 'none'],
          silent: true,
          data: preClose > 0 ? [
            {
              yAxis: preClose,
              label: {
                position: 'insideStartTop',
                formatter: `昨收: ${preClose.toFixed(2)}`,
                color: isDark ? 'rgba(255, 255, 255, 0.45)' : 'rgba(0, 0, 0, 0.45)',
                fontSize: 10,
                padding: [2, 4]
              },
              lineStyle: {
                color: isDark ? 'rgba(255, 255, 255, 0.25)' : 'rgba(0, 0, 0, 0.2)',
                type: 'dashed',
                width: 1
              }
            }
          ] : []
        }
      },
      // 2. 均价线
      {
        name: '分时均线',
        data: avgPrices,
        lineStyle: {
          color: '#FADB14',
          width: 1.5,
          opacity: 0.9
        }
      }
    ]
  })

  requestAnimationFrame(() => chartInstance.value?.resize())
}

// 指数代码与 WebSocket 频道 payload key 映射
const indexKeyMap = {
  '000001': 'sh',
  '399001': 'sz',
  '399006': 'cyb',
  '000688': 'kc50'
}

// 分指数维护最近一次收到新鲜分时数据的时间戳，杜绝“上证有数据导致科创误跳过”的跨指数污染
const lastUpdatedByIndex = ref({
  '000001': 0,
  '399001': 0,
  '399006': 0,
  '000688': 0
})

// 统一分时数据解析与图表渲染
const processIntradayData = (data, isFromDatabase = false) => {
  if (!data) return null
  let currentVal = Number(data.current || 0)
  let changeVal = Number(data.change || 0)
  let changePercentVal = Number(data.change_percent || data.changePercent || 0)
  const intradayList = data.intraday_data || data.intradayData || []

  // 兜底：若数值为0但分时曲线有数据点，从分时序列提取最新数值
  let highVal = 0
  let lowVal = Infinity
  if (intradayList.length > 0) {
    const validPoints = intradayList.filter(p => p.close !== undefined && p.close !== null && Number(p.close) > 0)
    if (validPoints.length > 0) {
      const lastP = validPoints[validPoints.length - 1]
      const firstP = validPoints[0]
      if (!currentVal || currentVal === 0) {
        currentVal = Number(lastP.close)
        if (!changeVal && Number(firstP.close) > 0) {
          changeVal = Number((lastP.close - firstP.close).toFixed(2))
          changePercentVal = Number(((changeVal / firstP.close) * 100).toFixed(2))
        }
      }
      validPoints.forEach(p => {
        const c = Number(p.close)
        if (c > highVal) highVal = c
        if (c < lowVal) lowVal = c
      })
    }
  }

  if (lowVal === Infinity) lowVal = 0

  // 计算昨收与振幅
  let preCloseVal = Number(data.pre_close || data.preClose || 0)
  if (!preCloseVal || preCloseVal === 0) {
    if (currentVal > 0) {
      preCloseVal = Number((currentVal - changeVal).toFixed(2))
    }
  }

  let amplitudeVal = 0
  if (preCloseVal > 0 && highVal > 0 && lowVal > 0) {
    amplitudeVal = Number((((highVal - lowVal) / preCloseVal) * 100).toFixed(2))
  }

  // 统一数据格式
  const processedData = {
    current: currentVal,
    change: changeVal,
    changePercent: changePercentVal,
    high: highVal,
    low: lowVal,
    preClose: preCloseVal,
    amplitude: amplitudeVal,
    intradayData: intradayList
  }
  
  indexData.value = processedData
  updateChart(processedData.intradayData, processedData.current, processedData.change, processedData.preClose)
  
  return indexData.value
}

// ── 接入 WebSocket 频道订阅 ──
const { isConnected: isWsConnected } = useWebSocketChannel('market_index', (payload) => {
  if (!payload) return
  const currentKey = indexKeyMap[selectedIndex.value] || 'sh'
  const indexTick = payload[currentKey]
  if (indexTick) {
    lastUpdatedByIndex.value[selectedIndex.value] = Date.now()
    processIntradayData(indexTick)
    markSilentUpdated()
  }
})

// 获取数据 (支持双轨降级)
const fetchData = async (silent = false) => {
  const currentIndexCode = selectedIndex.value
  const lastTime = lastUpdatedByIndex.value[currentIndexCode] || 0
  const isWsFresh = isWsConnected.value && (Date.now() - lastTime < 45000)

  // 双轨降级保护：如果 WebSocket 处于正常连接状态且在最近 45 秒内刚收到过当前指数的最新推送，且当前是静默定时轮询
  // 则跳过 HTTP 冗余拉取，彻底消除 HTTP 流量！
  if (silent && isWsFresh) {
    return indexData.value
  }

  return await fetchWithFallback(
    () => getIntradayData(currentIndexCode),
    () => getIntradayDataFromDB(currentIndexCode),
    (data, isFromDB) => {
      // 避免用户快速切换 Tab 时旧异步响应后到覆盖当前最新选中的指数
      if (selectedIndex.value === currentIndexCode) {
        return processIntradayData(data, isFromDB)
      }
      return null
    },
    { showLoading: !silent }
  )
}

const handleRefresh = async () => {
  await triggerManualRefresh(() => fetchData(false))
}

// 查看详情 (外部跳转)
const viewDetails = () => {
  const urlMap = {
    '000001': 'https://quote.eastmoney.com/zs000001.html',
    '399001': 'https://quote.eastmoney.com/sz399001.html',
    '399006': 'https://quote.eastmoney.com/sz399006.html',
    '000688': 'https://quote.eastmoney.com/sh000688.html'
  }
  const url = urlMap[selectedIndex.value]
  if (url) {
    window.open(url, '_blank')
  } else {
    console.warn('Unknown index code:', selectedIndex.value)
  }
}

// 刷新数据（供父组件调用）
const refreshData = async (silent = false) => {
  await runExposedRefresh(silent, (isSilent) => fetchData(isSilent))
}

// 响应式处理
const handleResize = () => {
  if (chartInstance.value) {
    chartInstance.value.resize()
  }
}

const ensureAndReplayChart = () => {
  if (chartInstance.value) return false
  if (!initChart()) return false
  const d = indexData.value
  if (d.intradayData?.length) {
    updateChart(d.intradayData, d.current, d.change, d.preClose)
  }
  return true
}

const handleThemeChange = () => {
  if (!initChart()) return
  const d = indexData.value
  if (d.intradayData?.length) {
    updateChart(d.intradayData, d.current, d.change, d.preClose)
  }
}

let removeThemeListener = null
let cleanupChartObserver = null

// 生命周期
onMounted(async () => {
  await nextTick()
  cleanupChartObserver = observeChartContainer(chartRef, {
    onEnsure: ensureAndReplayChart,
    onResize: handleResize,
  })
  removeThemeListener = onChartThemeChange(handleThemeChange)
})

onUnmounted(() => {
  removeThemeListener?.()
  cleanupChartObserver?.()
  if (chartInstance.value) {
    chartInstance.value.dispose()
  }
})

// 暴露方法给父组件
defineExpose({
  refreshData
})
</script>

<style scoped>
.index-card {
  container-type: inline-size;
  height: 100%;
  min-height: 0;
  border-radius: 8px;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  border: 1px solid var(--border-color-light);
  background: var(--card-bg, #ffffff);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
}

html.dark .index-card {
  border-color: rgba(0, 240, 255, 0.15);
  background: linear-gradient(180deg, rgba(15, 23, 42, 0.85) 0%, rgba(10, 15, 30, 0.95) 100%);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
}

.index-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 25px rgba(0, 0, 0, 0.08);
}

html.dark .index-card:hover {
  box-shadow: 0 8px 30px rgba(0, 240, 255, 0.12);
  border-color: rgba(0, 240, 255, 0.3);
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  white-space: nowrap;
}

.icon-halo {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 6px;
  background: rgba(0, 240, 255, 0.1);
  border: 1px solid rgba(0, 240, 255, 0.25);
}

.card-title {
  font-size: var(--dash-card-title, 15px);
  font-weight: 600;
  color: var(--text-color-primary);
  letter-spacing: 0.5px;
}

.live-tag {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 10px;
  background: rgba(0, 240, 255, 0.08);
  color: #00F0FF;
  border: 1px solid rgba(0, 240, 255, 0.2);
}

html[data-theme="minimal"] .live-tag {
  background: rgba(59, 113, 255, 0.08);
  color: #2563EB;
  border-color: rgba(59, 113, 255, 0.2);
}

.pulse-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #00F0FF;
  box-shadow: 0 0 6px #00F0FF;
  animation: pulse-glow 1.8s infinite;
}

html[data-theme="minimal"] .pulse-dot {
  background: #2563EB;
  box-shadow: 0 0 6px #2563EB;
}

@keyframes pulse-glow {
  0% { transform: scale(0.9); opacity: 0.6; }
  50% { transform: scale(1.3); opacity: 1; box-shadow: 0 0 10px #00F0FF; }
  100% { transform: scale(0.9); opacity: 0.6; }
}

.header-right {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
  flex-shrink: 0;
}

/* 指数切换 Capsule 风格 Tabs */
.index-tabs {
  display: flex;
  gap: 2px;
  background-color: var(--dash-box-bg, rgba(255, 255, 255, 0.05));
  padding: 2px;
  border-radius: 6px;
  border: 1px solid var(--border-color-lighter, rgba(255, 255, 255, 0.08));
}

.index-tab-item {
  padding: 2px 7px;
  line-height: 1.4;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 500;
  color: var(--text-color-secondary, #94A3B8);
  cursor: pointer;
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
  user-select: none;
  white-space: nowrap;
}

.index-tab-item:hover {
  color: var(--text-color-primary, #FFFFFF);
  background-color: rgba(255, 255, 255, 0.06);
}

.index-tab-item.active {
  background: #3B71FF;
  color: #FFFFFF;
  font-weight: 600;
}

html.dark .index-tab-item.active {
  background: linear-gradient(135deg, #00F0FF 0%, #3B82F6 100%);
  color: #070A13;
  box-shadow: 0 0 10px rgba(0, 240, 255, 0.4);
}

.detail-link {
  font-size: var(--dash-content, 13px);
  color: var(--dash-link, #3B71FF);
}

.refresh-btn {
  border: none;
  color: var(--text-color-secondary);
}
.refresh-btn:hover {
  background-color: transparent;
  color: var(--dash-link, #00F0FF);
}

.card-content {
  position: relative;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

/* 核心行情与微指标区 */
.index-stats-container {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
  padding: 4px 0;
  flex-shrink: 0;
  flex-wrap: wrap;
  gap: 6px 8px;
}

/* 左侧主数字 */
.index-hero-box {
  display: flex;
  align-items: baseline;
  gap: 10px;
  min-width: 0;
  flex-shrink: 0;
}

.index-value {
  font-size: clamp(22px, 1.75vw, 28px);
  font-weight: 800;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  line-height: 1;
  letter-spacing: -0.5px;
}

.index-value.positive {
  color: var(--color-rise);
  text-shadow: 0 0 12px color-mix(in srgb, var(--color-rise) 35%, transparent);
}

.index-value.negative {
  color: var(--color-fall);
  text-shadow: 0 0 12px color-mix(in srgb, var(--color-fall) 35%, transparent);
}

.index-value.neutral {
  color: var(--color-neutral);
}

.index-change-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px;
  border-radius: 6px;
  font-size: 13px;
  font-weight: 700;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.index-change-pill.positive {
  background: color-mix(in srgb, var(--color-rise) 12%, transparent);
  color: var(--color-rise);
  border: 1px solid color-mix(in srgb, var(--color-rise) 30%, transparent);
}

.index-change-pill.negative {
  background: color-mix(in srgb, var(--color-fall) 12%, transparent);
  color: var(--color-fall);
  border: 1px solid color-mix(in srgb, var(--color-fall) 30%, transparent);
}

.index-change-pill.neutral {
  background: color-mix(in srgb, var(--color-neutral) 12%, transparent);
  color: var(--color-neutral);
  border: 1px solid color-mix(in srgb, var(--color-neutral) 20%, transparent);
}

.trend-icon {
  font-size: 10px;
}

/* 右侧辅助指标小胶囊 */
.index-sub-stats {
  display: flex;
  align-items: center;
  gap: 10px;
  background: var(--dash-box-bg, rgba(255, 255, 255, 0.03));
  padding: 5px 10px;
  border-radius: 6px;
  border: 1px solid var(--border-color-lighter, rgba(255, 255, 255, 0.06));
  flex-shrink: 0;
  max-width: 100%;
  box-sizing: border-box;
  flex-wrap: wrap;
  white-space: nowrap;
}

.sub-stat-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.stat-label {
  font-size: 11px;
  color: var(--text-color-secondary, #94A3B8);
  display: flex;
  align-items: center;
  gap: 4px;
}

.dot {
  width: 4px;
  height: 4px;
  border-radius: 50%;
  display: inline-block;
}

.dot-high { background: var(--color-rise); }
.dot-low { background: var(--color-fall); }
.dot-pre { background: var(--color-neutral); }
.dot-amp { background: var(--dash-link, #00F0FF); }

.stat-value {
  font-size: 12px;
  font-weight: 600;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  color: var(--text-color-primary, #E2E8F0);
}

.stat-value.high { color: var(--color-rise); }
.stat-value.low { color: var(--color-fall); }
.stat-value.pre { color: var(--color-neutral); }

/* 图表区 */
.chart-container {
  flex: 1;
  min-height: 256px;
  width: 100%;
  overflow: hidden;
  position: relative;
}

.intraday-chart {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}

/* 容器自适应紧凑断点：随侧边栏展开/缩放与双列卡片实宽自动维持单行不折行 */
@container (max-width: 650px) {
  .card-header {
    flex-wrap: nowrap;
    gap: 6px;
  }
  .header-right {
    gap: 6px;
  }
  .live-tag,
  .dash-refresh-status {
    display: none;
  }
  .index-tab-item {
    padding: 2px 6px;
  }
}

@container (max-width: 720px) {
  .index-hero-box {
    gap: 8px;
  }
  .index-value {
    font-size: 22px;
  }
  .index-change-pill {
    font-size: 12px;
    padding: 2px 6px;
  }
  .index-sub-stats {
    gap: 8px;
    padding: 4px 8px;
  }
}

@container (max-width: 480px) {
  .card-header {
    flex-wrap: wrap;
  }
}

/* 响应式适配 */
@media (min-width: 1401px) and (max-width: 1580px) {
  .card-header {
    flex-wrap: nowrap;
    gap: 6px;
  }

  .header-left {
    gap: 6px;
    min-width: 0;
  }

  .card-title {
    white-space: nowrap;
  }

  .header-right {
    gap: 6px;
    flex-shrink: 0;
  }

  .index-tabs {
    gap: 2px;
    padding: 2px;
  }

  .index-tab-item {
    padding: 2px 6px;
    font-size: 12px !important;
  }
}

@media (max-width: 900px) {
  .index-stats-container {
    flex-direction: column;
    align-items: flex-start;
  }
  
  .index-sub-stats {
    width: 100%;
    justify-content: space-between;
  }
  
  .index-tabs {
    flex-wrap: wrap;
  }
}
</style>
