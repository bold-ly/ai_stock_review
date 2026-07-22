<template>
  <div class="cycle-sentiment-page">
    <h1 class="page-title">
      <el-icon><DataLine /></el-icon>
      情绪周期
    </h1>
    
    <!-- 顶部概览数据 -->
    <el-row :gutter="24" class="summary-cards">
      <el-col :span="8">
        <el-card shadow="hover" class="metric-card">
          <div class="metric-header">沪深个股上涨数</div>
          <div class="metric-content">
            <div class="metric-value up">3,245</div>
            <div class="metric-sub">
              <span>上涨分布：</span>
              <span class="up">3245</span> / <span class="down">1532</span>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="hover" class="metric-card">
          <div class="metric-header">沪深个股涨停数</div>
          <div class="metric-content">
            <div class="metric-value up">86</div>
            <div class="metric-sub">较昨日 +12</div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="hover" class="metric-card">
          <div class="metric-header">市场情绪温度</div>
          <div class="metric-content">
            <div class="metric-value highlight">75°C</div>
            <div class="metric-sub">状态：活跃 (过热预警)</div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 趋势图表区 -->
    <el-card shadow="hover" class="chart-card">
      <template #header>
        <div class="card-header">
          <span>情绪周期演变趋势</span>
          <el-radio-group v-model="timeRange" size="small" @change="renderChart">
            <el-radio-button label="1w">近1周</el-radio-button>
            <el-radio-button label="1m">近1月</el-radio-button>
            <el-radio-button label="3m">近3月</el-radio-button>
          </el-radio-group>
        </div>
      </template>
      <div ref="chartRef" class="main-chart" v-loading="loading"></div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted, onActivated, onBeforeUnmount, nextTick } from 'vue'
import { DataLine } from '@element-plus/icons-vue'
import * as echarts from 'echarts'

const timeRange = ref('1m')
const chartRef = ref(null)
const loading = ref(false)
let chartInstance = null

const resizeChart = () => {
  chartInstance?.resize()
}

const renderChart = async () => {
  loading.value = true
  if (!chartInstance) {
    chartInstance = echarts.init(chartRef.value)
  }
  
  // 模拟请求延迟
  await new Promise(resolve => setTimeout(resolve, 400))
  
  // 生成假数据
  const days = timeRange.value === '1w' ? 7 : timeRange.value === '1m' ? 22 : 66
  const dates = []
  const advanceData = []
  const limitUpData = []
  const sentimentData = []
  
  let date = new Date()
  date.setDate(date.getDate() - days)
  
  for (let i = 0; i < days; i++) {
    date.setDate(date.getDate() + 1)
    if (date.getDay() === 0 || date.getDay() === 6) continue
    
    dates.push(date.toISOString().split('T')[0].slice(5)) // MM-DD
    advanceData.push(Math.floor(Math.random() * 4000) + 500)
    limitUpData.push(Math.floor(Math.random() * 120) + 10)
    sentimentData.push(Math.floor(Math.random() * 100))
  }

  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' }
    },
    legend: {
      data: ['个股上涨数', '涨停数', '市场情绪分'],
      bottom: 0
    },
    grid: {
      left: '3%',
      right: '3%',
      bottom: '10%',
      top: '10%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      data: dates,
      axisLabel: { color: 'var(--text-color-secondary)' }
    },
    yAxis: [
      {
        type: 'value',
        name: '家数',
        position: 'left',
        splitLine: {
          lineStyle: { type: 'dashed', color: 'var(--border-color)' }
        }
      },
      {
        type: 'value',
        name: '情绪分',
        position: 'right',
        max: 100,
        splitLine: { show: false }
      }
    ],
    series: [
      {
        name: '个股上涨数',
        type: 'bar',
        data: advanceData,
        itemStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: '#f56c6c' },
            { offset: 1, color: '#fbc4c4' }
          ])
        }
      },
      {
        name: '涨停数',
        type: 'line',
        data: limitUpData,
        smooth: true,
        symbol: 'circle',
        symbolSize: 6,
        itemStyle: { color: '#ff9900' },
        lineStyle: { width: 3 }
      },
      {
        name: '市场情绪分',
        type: 'line',
        yAxisIndex: 1,
        data: sentimentData,
        smooth: true,
        itemStyle: { color: '#409eff' },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(64,158,255,0.3)' },
            { offset: 1, color: 'rgba(64,158,255,0)' }
          ])
        }
      }
    ]
  }

  chartInstance.setOption(option)
  loading.value = false
}

onMounted(() => {
  renderChart()
  window.addEventListener('resize', resizeChart)
})

onActivated(() => {
  nextTick(() => {
    resizeChart()
  })
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeChart)
  chartInstance?.dispose()
})
</script>

<style scoped>
.cycle-sentiment-page {
  padding: 24px;
  min-height: 100vh;
  background-color: var(--page-bg-color);
}

.page-title {
  margin: 0 0 24px 0;
  font-size: 20px;
  font-weight: 600;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 8px;
}

.summary-cards {
  margin-bottom: 24px;
}

.metric-card {
  border-radius: 12px;
  border: 1px solid var(--card-border-color);
  background: var(--card-bg-color);
}

.metric-header {
  font-size: 14px;
  color: var(--text-color-secondary);
  margin-bottom: 12px;
}

.metric-content {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.metric-value {
  font-size: 32px;
  font-weight: bold;
}

.metric-value.up { color: var(--dash-up); }
.metric-value.down { color: var(--dash-down); }
.metric-value.highlight { color: #ff9900; }
span.up { color: var(--dash-up); font-weight: bold; }
span.down { color: var(--dash-down); font-weight: bold; }

.metric-sub {
  font-size: 13px;
  color: var(--text-color-secondary);
}

.chart-card {
  border-radius: 12px;
  border: 1px solid var(--card-border-color);
  background: var(--card-bg-color);
  margin-bottom: 24px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: 600;
}

.main-chart {
  height: 500px;
  width: 100%;
}
</style>
