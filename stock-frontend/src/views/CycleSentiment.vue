<template>
  <div class="cycle-sentiment-page">
    <div class="page-header">
      <h1 class="page-title">
        <el-icon><DataLine /></el-icon>
        情绪周期
      </h1>
      <div class="header-desc">洞察市场情绪冰点与高潮，精准把握情绪周期演变</div>
    </div>
    
    <!-- 顶部概览卡片 (玻璃拟物风) -->
    <el-row :gutter="24" class="summary-cards">
      <!-- 上涨分布卡片 -->
      <el-col :span="8">
        <div class="glass-card metric-card">
          <div class="metric-header">
            <span>沪深个股上涨数</span>
            <el-tag size="small" type="danger" effect="dark">实时</el-tag>
          </div>
          <div class="metric-content">
            <div class="main-val up">3,245</div>
            <div class="progress-bar-container">
              <div class="progress-bar up-bar" :style="{ width: '68%' }"></div>
              <div class="progress-bar down-bar" :style="{ width: '32%' }"></div>
            </div>
            <div class="metric-sub flex-between">
              <span>涨 <span class="up">3245</span></span>
              <span>跌 <span class="down">1532</span></span>
            </div>
          </div>
        </div>
      </el-col>
      
      <!-- 涨停数卡片 -->
      <el-col :span="8">
        <div class="glass-card metric-card">
          <div class="metric-header">
            <span>沪深个股涨停数</span>
            <el-tag size="small" type="warning" effect="dark">活跃度</el-tag>
          </div>
          <div class="metric-content">
            <div class="main-val limit-up">86 <span class="unit">家</span></div>
            <div class="trend-indicator">
              <el-icon class="up"><Top /></el-icon>
              <span class="up">较昨日 +12家</span>
            </div>
            <div class="mini-chart-container" ref="miniChartRef"></div>
          </div>
        </div>
      </el-col>

      <!-- 情绪温度计卡片 -->
      <el-col :span="8">
        <div class="glass-card metric-card gauge-card">
          <div class="metric-header">
            <span>市场情绪温度</span>
            <el-tooltip content="基于涨跌分布、连板高度等综合计算" placement="top">
              <el-icon><QuestionFilled /></el-icon>
            </el-tooltip>
          </div>
          <div class="gauge-container" ref="gaugeChartRef"></div>
          <div class="gauge-status over-heat">状态：过热活跃</div>
        </div>
      </el-col>
    </el-row>

    <!-- 核心大图表 (情绪周期演变) -->
    <div class="glass-card chart-card">
      <div class="card-header">
        <div class="card-title">
          <div class="color-dot"></div>
          情绪周期演变趋势
        </div>
        <div class="glass-tabs">
          <div class="glass-tab" :class="{ active: timeRange === '1w' }" @click="timeRange = '1w'; renderMainChart()">近1周</div>
          <div class="glass-tab" :class="{ active: timeRange === '1m' }" @click="timeRange = '1m'; renderMainChart()">近1月</div>
          <div class="glass-tab" :class="{ active: timeRange === '3m' }" @click="timeRange = '3m'; renderMainChart()">近3月</div>
        </div>
      </div>
      <div ref="mainChartRef" class="main-chart" v-loading="loading"></div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onActivated, onBeforeUnmount, nextTick } from 'vue'
import { DataLine, Top, QuestionFilled } from '@element-plus/icons-vue'
import * as echarts from 'echarts'

const timeRange = ref('1m')
const loading = ref(false)

const miniChartRef = ref(null)
const gaugeChartRef = ref(null)
const mainChartRef = ref(null)

let miniChartInstance = null
let gaugeChartInstance = null
let mainChartInstance = null

const resizeCharts = () => {
  miniChartInstance?.resize()
  gaugeChartInstance?.resize()
  mainChartInstance?.resize()
}

// 渲染迷你涨停图表
const renderMiniChart = () => {
  if (!miniChartInstance) {
    miniChartInstance = echarts.init(miniChartRef.value)
  }
  const option = {
    grid: { top: 5, bottom: 5, left: 0, right: 0 },
    xAxis: { type: 'category', show: false, data: ['1','2','3','4','5','6','7'] },
    yAxis: { type: 'value', show: false },
    series: [{
      data: [45, 52, 68, 60, 74, 82, 86],
      type: 'bar',
      barWidth: '60%',
      itemStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: '#ff9900' },
          { offset: 1, color: 'rgba(255,153,0,0.2)' }
        ]),
        borderRadius: [4, 4, 0, 0]
      }
    }]
  }
  miniChartInstance.setOption(option)
}

// 渲染情绪仪表盘
const renderGaugeChart = () => {
  if (!gaugeChartInstance) {
    gaugeChartInstance = echarts.init(gaugeChartRef.value)
  }
  const option = {
    series: [
      {
        type: 'gauge',
        center: ['50%', '65%'],
        radius: '110%',
        startAngle: 200,
        endAngle: -20,
        min: 0,
        max: 100,
        splitNumber: 10,
        itemStyle: {
          color: '#ff4949'
        },
        progress: { show: true, width: 15 },
        pointer: { show: false },
        axisLine: {
          lineStyle: { width: 15, color: [[1, 'rgba(128,128,128,0.2)']] }
        },
        axisTick: { show: false },
        splitLine: { show: false },
        axisLabel: { show: false },
        detail: {
          valueAnimation: true,
          offsetCenter: [0, '0%'],
          fontSize: 28,
          fontWeight: 'bold',
          color: 'var(--text-color-primary)',
          formatter: '{value}°C'
        },
        data: [{ value: 75 }]
      }
    ]
  }
  gaugeChartInstance.setOption(option)
}

// 渲染主图表
const renderMainChart = async () => {
  loading.value = true
  if (!mainChartInstance) {
    mainChartInstance = echarts.init(mainChartRef.value)
  }
  
  await new Promise(resolve => setTimeout(resolve, 400))
  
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
    
    dates.push(date.toISOString().split('T')[0].slice(5))
    advanceData.push(Math.floor(Math.random() * 4000) + 500)
    limitUpData.push(Math.floor(Math.random() * 120) + 10)
    sentimentData.push(Math.floor(Math.random() * 100))
  }

  const option = {
    backgroundColor: 'transparent',
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(25, 25, 25, 0.8)',
      borderColor: 'rgba(255, 255, 255, 0.1)',
      textStyle: { color: '#fff' },
      axisPointer: { type: 'cross', crossStyle: { color: '#999' } }
    },
    legend: {
      data: ['个股上涨数', '涨停数', '市场情绪分'],
      bottom: 0,
      textStyle: { color: 'var(--text-color-secondary)' }
    },
    grid: { left: '2%', right: '2%', bottom: '10%', top: '15%', containLabel: true },
    xAxis: {
      type: 'category',
      data: dates,
      axisLine: { lineStyle: { color: 'rgba(128,128,128,0.3)' } },
      axisLabel: { color: 'var(--text-color-secondary)' }
    },
    yAxis: [
      {
        type: 'value',
        name: '家数',
        position: 'left',
        splitLine: { lineStyle: { type: 'dashed', color: 'rgba(128,128,128,0.1)' } },
        axisLabel: { color: 'var(--text-color-secondary)' },
        nameTextStyle: { color: 'var(--text-color-secondary)' }
      },
      {
        type: 'value',
        name: '情绪分',
        position: 'right',
        max: 100,
        splitLine: { show: false },
        axisLabel: { color: 'var(--text-color-secondary)' },
        nameTextStyle: { color: 'var(--text-color-secondary)' }
      }
    ],
    series: [
      {
        name: '个股上涨数',
        type: 'bar',
        data: advanceData,
        itemStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(245, 108, 108, 0.9)' },
            { offset: 1, color: 'rgba(245, 108, 108, 0.2)' }
          ]),
          borderRadius: [4, 4, 0, 0]
        }
      },
      {
        name: '涨停数',
        type: 'line',
        data: limitUpData,
        smooth: true,
        symbol: 'emptyCircle',
        symbolSize: 8,
        itemStyle: { color: '#ff9900' },
        lineStyle: { width: 3, shadowColor: 'rgba(255, 153, 0, 0.5)', shadowBlur: 10 }
      },
      {
        name: '市场情绪分',
        type: 'line',
        yAxisIndex: 1,
        data: sentimentData,
        smooth: true,
        showSymbol: false,
        itemStyle: { color: '#00e5ff' },
        lineStyle: { width: 3, color: '#00e5ff' },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(0, 229, 255, 0.4)' },
            { offset: 1, color: 'rgba(0, 229, 255, 0)' }
          ])
        }
      }
    ]
  }

  mainChartInstance.setOption(option)
  loading.value = false
}

onMounted(() => {
  renderMiniChart()
  renderGaugeChart()
  renderMainChart()
  window.addEventListener('resize', resizeCharts)
})

onActivated(() => {
  nextTick(() => {
    resizeCharts()
  })
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeCharts)
  miniChartInstance?.dispose()
  gaugeChartInstance?.dispose()
  mainChartInstance?.dispose()
})
</script>

<style scoped>
.cycle-sentiment-page {
  padding: 24px;
  min-height: 100vh;
  /* 加入科幻/暗黑渐变背景，同时适配亮色系 */
  background: linear-gradient(135deg, var(--page-bg-color) 0%, rgba(30, 40, 60, 0.05) 100%);
}

.page-header {
  margin-bottom: 24px;
}

.page-title {
  margin: 0 0 8px 0;
  font-size: 24px;
  font-weight: 700;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 10px;
}

.header-desc {
  font-size: 14px;
  color: var(--text-color-secondary);
  opacity: 0.8;
}

/* 玻璃拟物风格通用卡片 */
.glass-card {
  background: var(--card-bg-color);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid rgba(255, 255, 255, 0.1);
  box-shadow: 0 8px 32px 0 rgba(0, 0, 0, 0.05);
  border-radius: 16px;
  overflow: hidden;
  transition: transform 0.3s ease, box-shadow 0.3s ease;
}

.glass-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 12px 40px 0 rgba(0, 0, 0, 0.08);
}

.summary-cards {
  margin-bottom: 24px;
}

.metric-card {
  padding: 20px;
  height: 100%;
  display: flex;
  flex-direction: column;
}

.metric-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 15px;
  font-weight: 600;
  color: var(--text-color-regular);
  margin-bottom: 16px;
}

.metric-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.main-val {
  font-size: 40px;
  font-weight: 800;
  line-height: 1;
  margin-bottom: 16px;
  font-family: 'Inter', 'Roboto', sans-serif;
}

.main-val.unit {
  font-size: 16px;
  font-weight: normal;
  margin-left: 4px;
}

.main-val.up { color: #f56c6c; }
.main-val.limit-up { color: #ff9900; }
.main-val.highlight { color: #00e5ff; }

/* 进度条设计 */
.progress-bar-container {
  height: 8px;
  width: 100%;
  background: var(--border-color);
  border-radius: 4px;
  display: flex;
  overflow: hidden;
  margin-bottom: 12px;
}
.up-bar { background: linear-gradient(90deg, #f56c6c, #f89898); }
.down-bar { background: linear-gradient(90deg, #95d475, #67c23a); }

.flex-between {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.metric-sub {
  font-size: 14px;
  color: var(--text-color-secondary);
}
.metric-sub span.up { color: #f56c6c; font-weight: bold; }
.metric-sub span.down { color: #67c23a; font-weight: bold; }

.trend-indicator {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 14px;
  margin-bottom: 12px;
}
.trend-indicator .up { color: #f56c6c; font-weight: 600; }

.mini-chart-container {
  height: 60px;
  width: 100%;
  margin-top: auto;
}

/* 仪表盘设计 */
.gauge-card {
  position: relative;
}
.gauge-container {
  height: 140px;
  width: 100%;
  margin-top: -10px;
}
.gauge-status {
  text-align: center;
  font-size: 14px;
  font-weight: 600;
  margin-top: -10px;
}
.gauge-status.over-heat { color: #ff4949; }

/* 底部图表卡片 */
.chart-card {
  padding: 24px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}

.card-title {
  font-size: 18px;
  font-weight: 600;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 10px;
}

.color-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  background: #00e5ff;
  box-shadow: 0 0 10px #00e5ff;
}

/* 拟物风格 Tabs */
.glass-tabs {
  display: flex;
  background: rgba(128, 128, 128, 0.1);
  border-radius: 8px;
  padding: 4px;
}

.glass-tab {
  padding: 6px 16px;
  font-size: 13px;
  color: var(--text-color-secondary);
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.3s;
}

.glass-tab.active {
  background: var(--bg-color);
  color: var(--text-color-primary);
  font-weight: 600;
  box-shadow: 0 2px 8px rgba(0,0,0,0.1);
}

.main-chart {
  height: 500px;
  width: 100%;
}
</style>
