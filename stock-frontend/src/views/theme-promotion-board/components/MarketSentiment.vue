<template>
  <div class="panel-card market-sentiment">
    <div class="panel-header">
      <el-icon class="panel-icon" color="#F56C6C"><Odometer /></el-icon>
      全市场情绪
      <span class="badge" v-if="data">{{ data.text }}</span>
    </div>
    
    <div class="gauge-container" ref="chartRef"></div>
    <div class="gauge-label">情绪指数</div>

    <div class="stats-grid" v-if="data">
      <div class="stat-item">
        <div class="stat-val text-red">{{ data.limitUpCount }}</div>
        <div class="stat-label">涨停家数</div>
      </div>
      <div class="stat-item">
        <div class="stat-val text-green">{{ data.limitDownCount }}</div>
        <div class="stat-label">跌停家数</div>
      </div>
      <div class="stat-item">
        <div class="stat-val text-green">{{ data.brokenRate }}</div>
        <div class="stat-label">炸板率</div>
      </div>
      <div class="stat-item">
        <div class="stat-val text-yellow">{{ data.height }}</div>
        <div class="stat-label">空间板</div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch, onBeforeUnmount } from 'vue'
import { Odometer } from '@element-plus/icons-vue'
import * as echarts from 'echarts'

const props = defineProps({
  data: {
    type: Object,
    default: null
  }
})

const chartRef = ref(null)
let chart = null

function initChart() {
  if (!chartRef.value || !props.data) return
  if (!chart) chart = echarts.init(chartRef.value)
  
  const val = props.data.value || 0
  const option = {
    series: [
      {
        type: 'gauge',
        startAngle: 180,
        endAngle: 0,
        min: 0,
        max: 100,
        splitNumber: 4,
        itemStyle: {
          color: '#E6A23C'
        },
        progress: {
          show: true,
          roundCap: true,
          width: 12
        },
        pointer: {
          icon: 'path://M12.8,0.7l12,40.1H0.7L12.8,0.7z',
          length: '50%',
          width: 10,
          offsetCenter: [0, '-20%'],
          itemStyle: {
            color: '#E6A23C'
          }
        },
        axisLine: {
          roundCap: true,
          lineStyle: {
            width: 12,
            color: [
              [0.3, '#67C23A'],
              [0.7, '#E6A23C'],
              [1, '#F56C6C']
            ]
          }
        },
        axisTick: {
          show: false
        },
        splitLine: {
          show: false
        },
        axisLabel: {
          show: false
        },
        title: {
          show: false
        },
        detail: {
          fontSize: 28,
          offsetCenter: [0, '20%'],
          valueAnimation: true,
          formatter: function (value) {
            return Math.round(value * 100) / 100;
          },
          color: '#303133'
        },
        data: [
          {
            value: val
          }
        ]
      }
    ]
  }
  chart.setOption(option)
}

watch(() => props.data, initChart, { deep: true })

onMounted(() => {
  initChart()
  window.addEventListener('resize', () => chart?.resize())
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', () => chart?.resize())
  chart?.dispose()
})
</script>

<style scoped lang="scss">
.market-sentiment {
  .panel-header {
    justify-content: flex-start;
    .badge {
      margin-left: auto;
      background: #e1f3d8;
      color: #67C23A;
      font-size: 12px;
      padding: 2px 8px;
      border-radius: 4px;
    }
  }

  .gauge-container {
    height: 180px;
    width: 100%;
    margin-top: -10px;
  }

  .gauge-label {
    text-align: center;
    font-size: 12px;
    color: #909399;
    margin-top: -20px;
    margin-bottom: 20px;
  }

  .stats-grid {
    display: flex;
    justify-content: space-between;
    border-top: 1px solid #ebeef5;
    padding-top: 16px;
    margin-top: auto;
  }

  .stat-item {
    text-align: center;
    flex: 1;
    border-right: 1px solid #ebeef5;
    &:last-child {
      border-right: none;
    }
  }

  .stat-val {
    font-size: 18px;
    font-weight: bold;
    margin-bottom: 4px;
  }

  .stat-label {
    font-size: 12px;
    color: #909399;
  }

  .text-red { color: #F56C6C; }
  .text-green { color: #67C23A; }
  .text-yellow { color: #E6A23C; }
}
</style>
