<template>
  <div class="charts-container" v-loading="loading">
    <div class="panel-header">
      <div class="panel-title">
        <el-icon><Histogram /></el-icon> 板块资金流向统计
      </div>
    </div>
    <div class="charts-body">
      <!-- 机构净买入区域 -->
      <div class="chart-section">
        <h3 class="chart-section-title">机构净买入</h3>
        <div class="chart-wrapper">
          <div class="chart-center-overlay">
            <div class="overlay-text">{{ periodText }} - 总计{{ data.instTotal || '0.00' }}亿</div>
          </div>
          <div ref="instChartRef" class="echart-div"></div>
        </div>
      </div>
      
      <!-- 游资净买入区域 -->
      <div class="chart-section">
        <h3 class="chart-section-title">游资净买入</h3>
        <div class="chart-wrapper">
          <div class="chart-center-overlay">
            <div class="overlay-text">{{ periodText }} - 总计{{ data.hotTotal || '0.00' }}亿</div>
          </div>
          <div ref="hotChartRef" class="echart-div"></div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch, nextTick, shallowRef } from 'vue'
import { Histogram } from '@element-plus/icons-vue'
import * as echarts from 'echarts'

const props = defineProps({
  data: {
    type: Object,
    default: () => ({
      instTotal: '0.00',
      hotTotal: '0.00',
      instData: [],
      hotData: []
    })
  },
  loading: {
    type: Boolean,
    default: false
  },
  periodText: {
    type: String,
    default: '近5天'
  }
})

const instChartRef = ref(null)
const hotChartRef = ref(null)

const instChart = shallowRef(null)
const hotChart = shallowRef(null)

const initCharts = () => {
  if (instChartRef.value && !instChart.value) {
    instChart.value = echarts.init(instChartRef.value)
  }
  if (hotChartRef.value && !hotChart.value) {
    hotChart.value = echarts.init(hotChartRef.value)
  }
}

const updateCharts = () => {
  if (!instChart.value || !hotChart.value) return

  const commonOption = {
    tooltip: {
      trigger: 'item',
      formatter: '{b}: {d}%'
    },
    series: [
      {
        type: 'pie',
        radius: ['0%', '70%'],
        center: ['50%', '60%'],
        label: {
          show: true,
          position: 'outside',
          formatter: '{b}: {d}%',
          color: '#606266'
        },
        labelLine: {
          show: true,
          length: 15,
          length2: 20
        },
        data: []
      }
    ],
    color: ['#409EFF', '#67C23A', '#E6A23C', '#F56C6C', '#909399', '#ff9800', '#00bcd4', '#9c27b0', '#e91e63']
  }

  // Inst Option
  const instOption = JSON.parse(JSON.stringify(commonOption))
  instOption.series[0].data = props.data.instData || []
  instChart.value.setOption(instOption)

  // Hot Option
  const hotOption = JSON.parse(JSON.stringify(commonOption))
  hotOption.series[0].data = props.data.hotData || []
  hotChart.value.setOption(hotOption)
}

watch(() => props.data, () => {
  nextTick(() => {
    updateCharts()
  })
}, { deep: true })

const handleResize = () => {
  if (instChart.value) instChart.value.resize()
  if (hotChart.value) hotChart.value.resize()
}

onMounted(() => {
  initCharts()
  updateCharts()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  if (instChart.value) {
    instChart.value.dispose()
    instChart.value = null
  }
  if (hotChart.value) {
    hotChart.value.dispose()
    hotChart.value = null
  }
  window.removeEventListener('resize', handleResize)
})
</script>

<style scoped>
.charts-container {
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 2px 12px 0 rgba(0,0,0,0.05);
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
}

.panel-header {
  padding: 16px 20px;
  border-bottom: 1px solid #ebeef5;
}

.panel-title {
  font-size: 18px;
  font-weight: bold;
  color: #303133;
  display: flex;
  align-items: center;
  gap: 8px;
}
.panel-title .el-icon {
  color: #409EFF;
}

.charts-body {
  flex: 1;
  padding: 20px;
  display: flex;
  flex-direction: column;
  overflow-y: auto;
}

.chart-section {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 300px;
}

.chart-section:not(:last-child) {
  margin-bottom: 20px;
  border-bottom: 1px dashed #ebeef5;
  padding-bottom: 10px;
}

.chart-section-title {
  font-size: 17px;
  font-weight: bold;
  color: #303133;
  margin: 0 0 10px 0;
}

.chart-wrapper {
  position: relative;
  flex: 1;
  min-height: 250px;
}

.echart-div {
  width: 100%;
  height: 100%;
}

.chart-center-overlay {
  position: absolute;
  top: 10px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 10;
  pointer-events: none;
}

.overlay-text {
  font-size: 14px;
  color: #606266;
}
</style>
