<template>
  <div class="app-container">
    <el-config-provider>
      <el-card class="box-card">
        <template #header>
          <div class="card-header">
            <div class="title-group">
              <span class="main-title">A股走势 (含五一节前数据)</span>
              <el-tag :type="wsStatus === 'connected' ? 'success' : 'danger'" effect="dark" round>
                {{ wsStatus === 'connected' ? '实时通道已就绪' : '连接断开' }}
              </el-tag>
            </div>
            <el-radio-group v-model="currentSymbol" @change="onSymbolChange" :disabled="loading">
              <el-radio-button label="000001.SH">上证指数</el-radio-button>
              <el-radio-button label="399001.SZ">深证成指</el-radio-button>
              <el-radio-button label="399006.SZ">创业板指</el-radio-button>
            </el-radio-group>
          </div>
        </template>

        <div class="price-display" v-loading="loading">
          <div :class="['current-price', priceChange >= 0 ? 'up' : 'down']">
            {{ lastPrice.toFixed(2) }}
          </div>
          <div :class="['change-info', priceChange >= 0 ? 'up' : 'down']">
            {{ priceChange >= 0 ? '+' : '' }}{{ priceChange.toFixed(2) }}
            ({{ priceChangePercent.toFixed(2) }}%)
          </div>
        </div>

        <div ref="chartRef" class="chart-container" v-loading="loading"></div>
      </el-card>
    </el-config-provider>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick } from 'vue'
import * as echarts from 'echarts'
import axios from 'axios'
import { ElMessage } from 'element-plus'

const currentSymbol = ref('000001.SH')
const lastPrice = ref(0)
const priceChange = ref(0)
const priceChangePercent = ref(0)
const wsStatus = ref('disconnected')
const loading = ref(false)
const chartRef = ref(null)

let myChart = null
let ws = null
let chartData = []
let basePrice = 0

// 后端 API 地址 (根据你的实际端口调整)
const API_BASE = 'http://localhost:8000'

const initChart = () => {
  if (!chartRef.value) return
  if (!myChart) myChart = echarts.init(chartRef.value)

  const option = {
    grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
    tooltip: {
      trigger: 'axis',
      formatter: (params) => {
        const data = params[0].data
        // 将时间格式化为可读的字符串，如 14:30:00
        const date = new Date(data[0])
        const timeStr = `${date.getHours().toString().padStart(2, '0')}:${date.getMinutes().toString().padStart(2, '0')}`
        return `时间: ${timeStr}<br/>指数: ${data[1]}`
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

// 1. 获取节前历史分时数据
const loadHistoryData = async (symbol) => {
  loading.value = true
  try {
    const res = await axios.get(`${API_BASE}/api/history/${symbol}`)
    if (res.data.status === 'success') {
      chartData = res.data.data

      if (chartData.length > 0) {
        // 设置基准价格为当天的开盘价（这里粗略用第一个点代替）
        basePrice = chartData[0][1]
        // 设置最新价为最后一个点
        lastPrice.value = chartData[chartData.length - 1][1]

        priceChange.value = lastPrice.value - basePrice
        priceChangePercent.value = (priceChange.value / basePrice) * 100
      }

      // 更新图表
      myChart.setOption({ series: [{ data: chartData }] })

      // 历史数据加载完成后，再开启 WebSocket 等待最新数据
      connectWS(symbol)
    } else {
      ElMessage.error('获取历史数据失败')
    }
  } catch (error) {
    console.error(error)
    ElMessage.error('后端请求异常，请检查 FastAPI 是否启动')
  } finally {
    loading.value = false
  }
}

// 2. 建立 WebSocket 连接 (休市期间挂起，开市自动接入)
const connectWS = (symbol) => {
  if (ws) ws.close()

  ws = new WebSocket(`ws://localhost:8000/ws/${symbol}`)

  ws.onopen = () => { wsStatus.value = 'connected' }

  ws.onmessage = (event) => {
    const res = JSON.parse(event.data)
    const price = parseFloat(res.price)
    const time = res.time * 1000

    if (basePrice === 0) basePrice = price

    priceChange.value = price - basePrice
    priceChangePercent.value = (priceChange.value / basePrice) * 100
    lastPrice.value = price

    // 把新数据追加到图表末尾
    chartData.push([time, price])
    if (chartData.length > 300) chartData.shift()

    myChart.setOption({ series: [{ data: chartData }] })
  }

  ws.onclose = () => { wsStatus.value = 'disconnected' }
}

const onSymbolChange = (val) => {
  if (ws) ws.close() // 先断开旧 WS
  loadHistoryData(val) // 重新加载新指数的历史数据
}

onMounted(() => {
  nextTick(() => {
    initChart()
    loadHistoryData(currentSymbol.value) // 首屏加载
    window.addEventListener('resize', () => myChart && myChart.resize())
  })
})

onUnmounted(() => {
  if (ws) ws.close()
  if (myChart) myChart.dispose()
})
</script>

<style scoped>
.app-container { background-color: #f5f7fa; min-height: 100vh; padding: 20px; display: flex; justify-content: center; }
.box-card { width: 100%; max-width: 900px; border-radius: 12px; }
.card-header { display: flex; justify-content: space-between; align-items: center; }
.main-title { font-size: 20px; font-weight: bold; margin-right: 15px; }
.price-display { text-align: center; padding: 20px 0; }
.current-price { font-size: 56px; font-weight: bold; font-family: 'Helvetica Neue', Arial, sans-serif; }
.change-info { font-size: 20px; margin-top: 8px; }
.up { color: #f56c6c; }
.down { color: #67c23a; }
.chart-container { width: 100%; height: 450px; margin-top: 20px; }
.title-group { display: flex; align-items: center; }
</style>