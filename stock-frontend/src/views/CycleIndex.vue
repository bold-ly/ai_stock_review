<template>
  <div class="index-sh-stocks-page">
    <div class="overview-panel">
      <div class="overview-header" v-loading="loading">
        <div class="overview-toolbar">
          <div class="toolbar-left">
            <h1 class="page-title">
              <el-icon><Histogram /></el-icon>
              指数周期
            </h1>
            
            <el-tabs v-model="activeTab" @tab-click="handleTabClick" class="index-tabs">
              <el-tab-pane label="A股平均价格" name="a_avg"></el-tab-pane>
              <el-tab-pane label="上证指数" name="sh000001"></el-tab-pane>
              <el-tab-pane label="深成指数" name="sz399001"></el-tab-pane>
              <el-tab-pane label="科创指数" name="kc_index"></el-tab-pane>
              <el-tab-pane label="科创50指数" name="sh000688"></el-tab-pane>
            </el-tabs>
          </div>
        </div>
      </div>

      <div class="chart-body">
        <template v-if="chartData.length > 0">
          <AShareAvgPrice 
            v-if="activeTab === 'a_avg'"
            :key="activeTab"
            :data="chartData"
          />
          <ShanghaiIndex
            v-else-if="activeTab === 'sh000001'"
            :key="activeTab"
            :data="chartData"
          />
          <ShenzhenIndex
            v-else-if="activeTab === 'sz399001'"
            :key="activeTab"
            :data="chartData"
          />
          <StarMarketIndex
            v-else-if="activeTab === 'kc_index'"
            :key="activeTab"
            :data="chartData"
          />
          <Star50Index
            v-else-if="activeTab === 'sh000688'"
            :key="activeTab"
            :data="chartData"
          />
        </template>
        <div v-else-if="!loading" class="empty-band">暂无数据 (开发中...)</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onActivated, nextTick } from 'vue'
import { Histogram } from '@element-plus/icons-vue'
import { getIndexKline } from '@/api/cycleIndex'
import AShareAvgPrice from './cycle-tabs/AShareAvgPrice.vue'
import ShanghaiIndex from './cycle-tabs/ShanghaiIndex.vue'
import ShenzhenIndex from './cycle-tabs/ShenzhenIndex.vue'
import StarMarketIndex from './cycle-tabs/StarMarketIndex.vue'
import Star50Index from './cycle-tabs/Star50Index.vue'

const activeTab = ref('a_avg')
const loading = ref(false)
const chartData = ref([])
const ztPool = ref([])

const handleTabClick = (tab) => {
  fetchData(tab.paneName)
}

// Tab名 → DB存储code 映射
const TAB_TO_CODE = {
  a_avg:     '800005',    // A股平均股价 (AKShare)
  sh000001:  'sh000001',  // 上证指数 (baostock)
  sz399001:  'sz399001',  // 深成指数 (baostock)
  kc_index:  'sh000046',  // 科创综指 (QMT)
  sh000688:  'sh000688',  // 科创50 (QMT)
}

const fetchData = async (tabName) => {
  const tab = tabName || activeTab.value
  loading.value = true

  const code = TAB_TO_CODE[tab]
  if (code) {
    try {
      const res = await getIndexKline(code, 3)
      if (res?.success && Array.isArray(res.data) && res.data.length > 0) {
        chartData.value = res.data
        loading.value = false
        return
      }
    } catch (e) {
      console.warn(`获取${tab}K线失败:`, e)
    }
    chartData.value = []
    loading.value = false
    return
  }

  // 未匹配的 Tab: Mock 兜底
  const mockData = []
  const basePrice = 1000
  let currentPrice = basePrice
  let date = new Date('2023-01-01')

  for (let i = 0; i < 150; i++) {
    date.setDate(date.getDate() + 1)
    if (date.getDay() === 0 || date.getDay() === 6) continue
    const open = currentPrice + (Math.random() - 0.5) * (basePrice * 0.02)
    const close = open + (Math.random() - 0.5) * (basePrice * 0.03)
    const high = Math.max(open, close) + Math.random() * (basePrice * 0.01)
    const low = Math.min(open, close) - Math.random() * (basePrice * 0.01)
    const vol = Math.floor(Math.random() * 100000000) + 50000000
    mockData.push({
      date: date.toISOString().split('T')[0],
      open: open.toFixed(2), close: close.toFixed(2),
      high: high.toFixed(2), low: low.toFixed(2),
      vol: vol, amt: vol * currentPrice,
    })
    currentPrice = close
  }
  chartData.value = mockData
  loading.value = false
}

onMounted(() => {
  fetchData(activeTab.value)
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

.overview-panel {
  background: var(--card-bg-color);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border-radius: 16px;
  border: 1px solid rgba(255, 255, 255, 0.1);
  display: flex;
  flex-direction: column;
  height: calc(100vh - 48px);
  box-shadow: 0 12px 40px rgba(0, 0, 0, 0.08);
  overflow: hidden;
}

.overview-header {
  padding: 24px 28px 0;
  border-bottom: 1px solid var(--border-color);
  background: rgba(var(--panel-header-bg-rgb), 0.5);
}

.overview-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
}

.toolbar-left {
  display: flex;
  align-items: flex-end;
  gap: 32px;
  width: 100%;
}

.page-title {
  margin: 0;
  margin-bottom: 12px;
  font-size: 24px;
  font-weight: 700;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 10px;
  white-space: nowrap;
}

.index-tabs {
  flex: 1;
}

.index-tabs :deep(.el-tabs__header) {
  margin: 0;
}

.index-tabs :deep(.el-tabs__nav-wrap::after) {
  height: 1px;
  background-color: var(--border-color);
}

.index-tabs :deep(.el-tabs__item) {
  font-size: 16px;
  height: 48px;
  line-height: 48px;
  font-weight: 500;
  transition: all 0.3s ease;
}

.index-tabs :deep(.el-tabs__item.is-active) {
  font-weight: 700;
}

.chart-body {
  flex: 1;
  min-height: 0;
  padding: 24px 28px;
  display: flex;
  flex-direction: column;
}

.empty-band {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-color-secondary);
  font-size: 16px;
}
</style>
