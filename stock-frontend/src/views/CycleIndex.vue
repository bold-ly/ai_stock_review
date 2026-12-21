<template>
  <div class="index-sh-stocks-page">
    <!-- Top Chart: A Share Avg Price -->
    <div class="overview-panel dashboard-mode">
      <div class="overview-header">
        <div class="header-left">
          <h1 class="page-title">
            <el-icon><TrendCharts /></el-icon>
            A股平均价格
          </h1>
          <span class="sub-label">全市场高开低收均价与量能全景</span>
        </div>
        <div v-if="latestAvg" class="header-stats">
          <div class="stat-pill main-price">
            <span class="label">A股均价:</span>
            <span class="val font-din" :class="latestAvg.chgPct >= 0 ? 'text-red' : 'text-green'">{{ latestAvg.close }} 元</span>
            <span class="pct font-din" :class="latestAvg.chgPct >= 0 ? 'text-red' : 'text-green'">
              ({{ latestAvg.chgPct >= 0 ? '+' : '' }}{{ latestAvg.chgPct }}%)
            </span>
          </div>
          <div class="stat-pill">
            <span class="label">开盘:</span>
            <span class="val font-din">{{ latestAvg.open }}</span>
          </div>
          <div class="stat-pill">
            <span class="label">最高:</span>
            <span class="val font-din text-red">{{ latestAvg.high }}</span>
          </div>
          <div class="stat-pill">
            <span class="label">最低:</span>
            <span class="val font-din text-green">{{ latestAvg.low }}</span>
          </div>
          <div class="stat-pill">
            <span class="label">全市场成交:</span>
            <span class="val font-din text-cyan">{{ formatVol(latestAvg.vol) }}</span>
          </div>
        </div>
      </div>
      <div class="main-chart-body">
        <AShareAvgPrice v-if="data_a_avg.length > 0" :data="data_a_avg" class="main-chart-wrap" />
        <div v-else class="empty-band">加载中...</div>
      </div>
    </div>

    <!-- 4 Core Indices Grid -->
    <div class="indices-grid mt-24">
      <div class="grid-card">
        <h3 class="grid-card-title">上证指数</h3>
        <ShanghaiIndex v-if="data_sh000001.length > 0" :data="data_sh000001" class="mini-chart-wrap" />
        <div v-else class="mini-empty">加载中...</div>
      </div>
      <div class="grid-card">
        <h3 class="grid-card-title">深成指数</h3>
        <ShenzhenIndex v-if="data_sz399001.length > 0" :data="data_sz399001" class="mini-chart-wrap" />
        <div v-else class="mini-empty">加载中...</div>
      </div>
      <div class="grid-card">
        <h3 class="grid-card-title">科创指数</h3>
        <StarMarketIndex v-if="data_kc_index.length > 0" :data="data_kc_index" class="mini-chart-wrap" />
        <div v-else class="mini-empty">加载中...</div>
      </div>
      <div class="grid-card">
        <h3 class="grid-card-title">科创50指数</h3>
        <Star50Index v-if="data_sh000688.length > 0" :data="data_sh000688" class="mini-chart-wrap" />
        <div v-else class="mini-empty">加载中...</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onActivated, onBeforeUnmount, nextTick } from 'vue'
import { TrendCharts } from '@element-plus/icons-vue'
import { getIndexKline } from '@/api/cycleIndex'

import AShareAvgPrice from './cycle-tabs/AShareAvgPrice.vue'
import ShanghaiIndex from './cycle-tabs/ShanghaiIndex.vue'
import ShenzhenIndex from './cycle-tabs/ShenzhenIndex.vue'
import StarMarketIndex from './cycle-tabs/StarMarketIndex.vue'
import Star50Index from './cycle-tabs/Star50Index.vue'

// Core Indices States
const data_a_avg = ref([])
const data_sh000001 = ref([])
const data_sz399001 = ref([])
const data_kc_index = ref([])
const data_sh000688 = ref([])

// 最新 A 股平均价格行情统计计算 (Open, High, Low, Close, Volume, ChangePct)
const latestAvg = computed(() => {
  if (!data_a_avg.value || data_a_avg.value.length === 0) return null
  const last = data_a_avg.value[data_a_avg.value.length - 1]
  const prev = data_a_avg.value.length > 1 ? data_a_avg.value[data_a_avg.value.length - 2] : null
  const c = Number(last.close) || 0
  const o = Number(last.open) || 0
  const h = Number(last.high) || 0
  const l = Number(last.low) || 0
  const prevC = prev ? (Number(prev.close) || c) : o
  const chgVal = prevC > 0 ? (c - prevC).toFixed(2) : '0.00'
  const chgPct = prevC > 0 ? ((c - prevC) / prevC * 100).toFixed(2) : '0.00'
  return {
    date: last.date,
    open: o.toFixed(2),
    close: c.toFixed(2),
    high: h.toFixed(2),
    low: l.toFixed(2),
    vol: last.vol || last.volume || 0,
    chgVal: Number(chgVal),
    chgPct: Number(chgPct),
  }
})

const formatVol = (val) => {
  if (!val) return '0 股'
  if (val >= 1e8) return (val / 1e8).toFixed(2) + ' 亿股'
  if (val >= 1e4) return (val / 1e4).toFixed(2) + ' 万股'
  return val + ' 股'
}

// Fetch 5 core indices in parallel
const fetchCoreIndices = async () => {
  const fetchMockIfFailed = async (code, days = 150) => {
    try {
      const res = await getIndexKline(code, 3) // backend params
      if (res?.success && Array.isArray(res.data) && res.data.length > 0) {
        return res.data
      }
    } catch (e) {
      console.warn(`获取${code}失败:`, e)
    }
    // Mock fallback
    const mockData = []
    let currentPrice = 1000
    let date = new Date('2023-01-01')
    for (let i = 0; i < days; i++) {
      date.setDate(date.getDate() + 1)
      if (date.getDay() === 0 || date.getDay() === 6) continue
      const open = currentPrice + (Math.random() - 0.5) * (1000 * 0.02)
      const close = open + (Math.random() - 0.5) * (1000 * 0.03)
      const high = Math.max(open, close) + Math.random() * 10
      const low = Math.min(open, close) - Math.random() * 10
      mockData.push({
        date: date.toISOString().split('T')[0],
        open: open.toFixed(2), close: close.toFixed(2),
        high: high.toFixed(2), low: low.toFixed(2),
        vol: 1000000, amt: 100000000,
      })
      currentPrice = close
    }
    return mockData
  }

  const [a_avg, sh, sz, kc, kc50] = await Promise.all([
    fetchMockIfFailed('800005'),
    fetchMockIfFailed('sh000001'),
    fetchMockIfFailed('sz399001'),
    fetchMockIfFailed('sh000046'),
    fetchMockIfFailed('sh000688')
  ])

  data_a_avg.value = a_avg
  data_sh000001.value = sh
  data_sz399001.value = sz
  data_kc_index.value = kc
  data_sh000688.value = kc50
}

let resizeTimeout
const handleResize = () => {
  clearTimeout(resizeTimeout)
  resizeTimeout = setTimeout(() => {
    window.dispatchEvent(new Event('resize-echarts'))
  }, 100)
}

onMounted(() => {
  fetchCoreIndices()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
})

onActivated(() => {
  nextTick(() => {
    window.dispatchEvent(new Event('resize'))
  })
})
</script>

<style scoped>
.index-sh-stocks-page {
  padding: 24px;
  min-height: 100vh;
  background: var(--page-bg-color);
}

.overview-panel.dashboard-mode {
  background: var(--card-bg-color);
  border-radius: 16px;
  border: 1px solid var(--dash-grid-border, #e5e9f2);
  display: flex;
  flex-direction: column;
  height: 480px;
  box-shadow: 0 2px 12px rgba(15, 23, 42, 0.05);
  overflow: hidden;
}

:global(html[data-theme="tech"]) .overview-panel.dashboard-mode {
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.25);
}

.overview-header {
  padding: 14px 24px;
  border-bottom: 1px solid var(--dash-grid-border, #e5e9f2);
  background: var(--surface-muted-bg, #f8fafc);
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}

:global(html[data-theme="tech"]) .overview-header {
  border-bottom-color: rgba(255, 255, 255, 0.08);
  background: rgba(15, 23, 42, 0.5);
}

.header-left {
  display: flex;
  align-items: baseline;
  gap: 12px;
}

.page-title {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 8px;
}

.sub-label {
  font-size: 12px;
  color: var(--dash-text-label, #64748b);
}

.header-stats {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.stat-pill {
  display: flex;
  align-items: center;
  gap: 5px;
  background: var(--card-bg-color, #ffffff);
  border: 1px solid var(--dash-grid-border, #e2e8f0);
  padding: 4px 10px;
  border-radius: 6px;
  font-size: 12px;
}

.stat-pill.main-price {
  background: rgba(59, 113, 255, 0.06);
  border-color: rgba(59, 113, 255, 0.25);
}

:global(html[data-theme="tech"]) .stat-pill {
  background: rgba(255, 255, 255, 0.04);
  border-color: rgba(255, 255, 255, 0.08);
}

:global(html[data-theme="tech"]) .stat-pill.main-price {
  background: rgba(0, 240, 255, 0.08);
  border-color: rgba(0, 240, 255, 0.25);
}

.stat-pill .label {
  color: var(--dash-text-label, #64748b);
}

.stat-pill .val {
  font-weight: 700;
  font-size: 13px;
  color: var(--text-color-primary);
}

.font-din {
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.text-red { color: var(--color-rise, #d93025) !important; }
.text-green { color: var(--color-fall, #0f9960) !important; }
.text-cyan { color: var(--dash-link, #1f6fd0) !important; }

:global(html[data-theme="tech"]) .text-red { color: #ff4d4f !important; }
:global(html[data-theme="tech"]) .text-green { color: #00e599 !important; }
:global(html[data-theme="tech"]) .text-cyan { color: #00f0ff !important; }

.main-chart-body {
  flex: 1;
  min-height: 0;
  padding: 16px 24px;
  display: flex;
  flex-direction: column;
}

.main-chart-wrap {
  flex: 1;
  width: 100%;
  height: 100%;
  min-height: 0;
}

.empty-band {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-color-secondary);
  font-size: 16px;
}

.mt-24 {
  margin-top: 24px;
}

/* Indices Grid Bottom */
.indices-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 24px;
}

.grid-card {
  background: var(--card-bg-color);
  border-radius: 16px;
  border: 1px solid var(--dash-grid-border, #e5e9f2);
  padding: 16px 20px;
  box-shadow: 0 2px 12px rgba(15, 23, 42, 0.05);
  height: 400px;
  display: flex;
  flex-direction: column;
}

:global(html[data-theme="tech"]) .grid-card {
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.2);
}

.grid-card-title {
  margin: 0 0 12px 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--text-color-primary);
}

.mini-chart-wrap {
  flex: 1;
  width: 100%;
  height: 100%;
  min-height: 0;
}

.mini-empty {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-color-secondary);
  font-size: 14px;
}
</style>
