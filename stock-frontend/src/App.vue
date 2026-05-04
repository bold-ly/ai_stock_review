<template>
  <div class="app-container">
    <el-config-provider>
      <el-card class="box-card">
        <!-- 头部：标题和切换按钮 -->
        <template #header>
          <div class="card-header">
            <div class="title-group">
              <span class="main-title">A股实时大盘走势</span>
              <el-tag :type="wsStatus === 'connected' ? 'success' : 'danger'" effect="dark" round>
                {{ wsStatus === 'connected' ? '实时连接中' : '连接已断开' }}
              </el-tag>
            </div>
            <el-radio-group v-model="currentSymbol" @change="onSymbolChange">
              <el-radio-button label="000001.SH">上证指数</el-radio-button>
              <el-radio-button label="399001.SZ">深证成指</el-radio-button>
              <el-radio-button label="399006.SZ">创业板指</el-radio-button>
            </el-radio-group>
          </div>
        </template>

        <!-- 价格大盘展示 -->
        <div class="price-display">
          <div :class="['current-price', priceChange >= 0 ? 'up' : 'down']">
            {{ lastPrice.toFixed(2) }}
          </div>
          <div :class="['change-info', priceChange >= 0 ? 'up' : 'down']">
            {{ priceChange >= 0 ? '+' : '' }}{{ priceChange.toFixed(2) }}
            ({{ priceChangePercent.toFixed(2) }}%)
          </div>
        </div>

        <!-- 图表容器 -->
        <div ref="chartRef" class="chart-container"></div>
      </el-card>
    </el-config-provider>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import * as echarts from 'echarts'

// 状态变量
const currentSymbol = ref('000001.SH')
const lastPrice = ref(0)
const priceChange = ref(0)
const priceChangePercent = ref(0)
const wsStatus = ref('disconnected')
const chartRef = ref(null)

let myChart = null
let ws = null
let chartData = []
let basePrice = 0 // 用于计算涨跌幅

// 初始化 ECharts
const initChart = () => {
  if (!chartRef.value) return
  myChart = echarts.init(chartRef.value)

  const option = {
    grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
    tooltip: {
      trigger: 'axis',
      formatter: (params) => {
        const data = params[0].data
        return `时间: ${new Date(data[0]).toLocaleTimeString()}<br/>价格: ${data[1]}`
      }
    },
    xAxis: {
      type: 'time',
      splitLine: { show: false },
      axisLabel: { color: '#999' }
    },
    yAxis: {
      type: 'value',
      scale: true,
      splitLine: { lineStyle: { type: 'dashed' } },
      axisLabel: { color: '#999' }
    },
    series: [{
      name: 'Index',
      type: 'line',
      showSymbol: false,
      smooth: true,
      data: chartData,
      lineStyle: { width: 2, color: '#409eff' },
      areaStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: 'rgba(64, 158, 255, 0.3)' },
          { offset: 1, color: 'rgba(64, 158, 255, 0)' }
        ])
      }
    }]
  }
  myChart.setOption(option)
}

// 建立 WebSocket 连接
const connectWS = (symbol) => {
  if (ws) ws.close()

  // 这里的端口 8000 需要对应你的 FastAPI 后端端口
  ws = new WebSocket(`ws://localhost:8000/ws/${symbol}`)

  ws.onopen = () => {
    wsStatus.value = 'connected'
    chartData = [] // 切换指数清空数据
    basePrice = 0
  }

  ws.onmessage = (event) => {
    const res = JSON.parse(event.data)
    const price = parseFloat(res.price)
    const time = res.time * 1000

    if (basePrice === 0) basePrice = price // 记录初始价格作为基准

    // 更新显示数据
    priceChange.value = price - basePrice
    priceChangePercent.value = (priceChange.value / basePrice) * 100
    lastPrice.value = price

    // 更新图表
    chartData.push([time, price])
    if (chartData.length > 500) chartData.shift() // 保持数据长度

    myChart.setOption({
      series: [{ data: chartData }]
    })
  }

  ws.onclose = () => {
    wsStatus.value = 'disconnected'
  }
}

const onSymbolChange = (val) => {
  connectWS(val)
}

// 生命周期挂载
onMounted(() => {
  nextTick(() => {
    initChart()
    connectWS(currentSymbol.value)
    window.addEventListener('resize', () => myChart && myChart.resize())
  })
})

onUnmounted(() => {
  if (ws) ws.close()
  if (myChart) myChart.dispose()
})
</script>

<style scoped>
.app-container {
  background-color: #f5f7fa;
  min-height: 100vh;
  padding: 20px;
  display: flex;
  justify-content: center;
}

.box-card {
  width: 100%;
  max-width: 900px;
  border-radius: 12px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.main-title {
  font-size: 20px;
  font-weight: bold;
  margin-right: 15px;
}

.price-display {
  text-align: center;
  padding: 20px 0;
}

.current-price {
  font-size: 56px;
  font-weight: bold;
  font-family: 'Helvetica Neue', Arial, sans-serif;
}

.change-info {
  font-size: 20px;
  margin-top: 8px;
}

.up { color: #f56c6c; }    /* A股红色为涨 */
.down { color: #67c23a; }  /* A股绿色为跌 */

.chart-container {
  width: 100%;
  height: 450px;
  margin-top: 20px;
}

.title-group {
  display: flex;
  align-items: center;
}
</style>