<template>
  <div class="index-sh-stocks-page">
    <!-- Top Chart: A Share Avg Price -->
    <div class="overview-panel dashboard-mode">
      <div class="overview-header">
        <h1 class="page-title">
          <el-icon><TrendCharts /></el-icon>
          A股平均价格
        </h1>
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
import { ref, onMounted, onActivated, onBeforeUnmount, nextTick } from 'vue'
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
  background: linear-gradient(135deg, var(--page-bg-color) 0%, rgba(30, 40, 60, 0.05) 100%);
}

.overview-panel.dashboard-mode {
  background: var(--card-bg-color);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border-radius: 16px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  display: flex;
  flex-direction: column;
  height: 480px;
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.08);
  overflow: hidden;
}

.overview-header {
  padding: 24px 28px 20px;
  border-bottom: 1px solid var(--border-color);
  background: rgba(var(--panel-header-bg-rgb), 0.5);
}

.page-title {
  margin: 0;
  font-size: 24px;
  font-weight: 700;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 10px;
}

.main-chart-body {
  flex: 1;
  min-height: 0;
  padding: 16px 28px;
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
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border-radius: 16px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  padding: 16px 20px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.05);
  height: 400px;
  display: flex;
  flex-direction: column;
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
