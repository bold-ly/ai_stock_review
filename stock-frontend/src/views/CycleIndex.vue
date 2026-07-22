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
        <ShCandlestickChart
          v-if="chartData.length > 0"
          :key="activeTab"
          :data="chartData"
          :ztPool="ztPool"
        />
        <div v-else-if="!loading" class="empty-band">暂无数据 (开发中...)</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onActivated, nextTick } from 'vue'
import { Histogram } from '@element-plus/icons-vue'
import ShCandlestickChart from '@/components/index/ShCandlestickChart.vue'

const activeTab = ref('sh000001')
const loading = ref(false)
const chartData = ref([])
const ztPool = ref([])

const handleTabClick = () => {
  fetchMockData()
}

const fetchMockData = async () => {
  loading.value = true
  
  // 模拟网络请求延迟
  await new Promise(resolve => setTimeout(resolve, 500))
  
  // 生成高度仿真的 Mock K线数据
  const mockData = []
  const basePrice = activeTab.value === 'a_avg' ? 15 : 
                    activeTab.value === 'sh000001' ? 3000 : 
                    activeTab.value === 'sz399001' ? 10000 : 1000;
  
  let currentPrice = basePrice
  let date = new Date('2023-01-01')
  
  for (let i = 0; i < 150; i++) {
    date.setDate(date.getDate() + 1)
    if (date.getDay() === 0 || date.getDay() === 6) continue // 跳过周末
    
    const open = currentPrice + (Math.random() - 0.5) * (basePrice * 0.02)
    const close = open + (Math.random() - 0.5) * (basePrice * 0.03)
    const high = Math.max(open, close) + Math.random() * (basePrice * 0.01)
    const low = Math.min(open, close) - Math.random() * (basePrice * 0.01)
    const vol = Math.floor(Math.random() * 100000000) + 50000000
    const amt = vol * currentPrice
    
    mockData.push({
      date: date.toISOString().split('T')[0],
      open: open.toFixed(2),
      close: close.toFixed(2),
      high: high.toFixed(2),
      low: low.toFixed(2),
      vol: vol,
      amt: amt
    })
    
    currentPrice = close
  }
  
  chartData.value = mockData
  ztPool.value = [] // 假数据暂时无需连板池
  loading.value = false
}

onMounted(() => {
  fetchMockData()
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
  background-color: var(--page-bg-color);
}

.overview-panel {
  background: var(--card-bg-color);
  border-radius: 12px;
  border: 1px solid var(--card-border-color);
  display: flex;
  flex-direction: column;
  height: calc(100vh - 48px);
  box-shadow: 0 4px 20px var(--card-shadow-color);
  overflow: hidden;
}

.overview-header {
  padding: 20px 24px 0;
  border-bottom: 1px solid var(--border-color);
  background: var(--panel-header-bg);
}

.overview-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
}

.toolbar-left {
  display: flex;
  align-items: flex-end;
  gap: 24px;
  width: 100%;
}

.page-title {
  margin: 0;
  margin-bottom: 12px;
  font-size: 20px;
  font-weight: 600;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 8px;
  white-space: nowrap;
}

.index-tabs {
  flex: 1;
}

.index-tabs :deep(.el-tabs__header) {
  margin: 0;
}

.index-tabs :deep(.el-tabs__nav-wrap::after) {
  display: none;
}

.index-tabs :deep(.el-tabs__item) {
  font-size: 16px;
  height: 48px;
  line-height: 48px;
}

.chart-body {
  flex: 1;
  min-height: 0;
  padding: 24px;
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
