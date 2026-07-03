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
import { getChartTheme, onChartThemeChange } from '@/utils/chartTheme'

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

let resizeObserver = null
let removeThemeListener = null

const initCharts = () => {
  if (instChartRef.value && !instChart.value) {
    instChart.value = echarts.init(instChartRef.value)
  }
  if (hotChartRef.value && !hotChart.value) {
    hotChart.value = echarts.init(hotChartRef.value)
  }
}

const buildPieOption = (data) => {
  const t = getChartTheme()
  return {
    tooltip: {
      trigger: 'item',
      formatter: '{b}: {d}%',
      backgroundColor: t.backgroundColor,
      borderColor: t.axisLineColor,
      textStyle: { color: t.textColor },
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
          color: t.textColor
        },
        labelLine: {
          show: true,
          length: 15,
          length2: 20,
          lineStyle: { color: t.axisLineColor }
        },
        data: data || []
      }
    ],
    color: ['#409EFF', '#67C23A', '#E6A23C', '#F56C6C', '#909399', '#ff9800', '#00bcd4', '#9c27b0', '#e91e63']
  }
}

const resizeCharts = () => {
  instChart.value?.resize()
  hotChart.value?.resize()
}

const renderCharts = async () => {
  await nextTick()
  initCharts()
  if (!instChart.value || !hotChart.value) return

  instChart.value.setOption(buildPieOption(props.data.instData), true)
  hotChart.value.setOption(buildPieOption(props.data.hotData), true)

  await nextTick()
  requestAnimationFrame(resizeCharts)
}

watch(() => props.data, renderCharts, { deep: true })

watch(() => props.loading, (loading) => {
  if (!loading) renderCharts()
})

const handleResize = () => {
  resizeCharts()
}

onMounted(() => {
  renderCharts()
  window.addEventListener('resize', handleResize)
  removeThemeListener = onChartThemeChange(renderCharts)

  resizeObserver = new ResizeObserver(() => {
    resizeCharts()
  })
  if (instChartRef.value) resizeObserver.observe(instChartRef.value)
  if (hotChartRef.value) resizeObserver.observe(hotChartRef.value)
})

onUnmounted(() => {
  removeThemeListener?.()
  resizeObserver?.disconnect()
  resizeObserver = null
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
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 12px;
  box-shadow: 0 2px 12px 0 rgba(0,0,0,0.05);
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
}

.panel-header {
  padding: 16px 20px;
  border-bottom: 1px solid var(--border-color-lighter);
}

.panel-title {
  font-size: 18px;
  font-weight: bold;
  color: var(--text-color-primary);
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
  border-bottom: 1px dashed var(--border-color-lighter);
  padding-bottom: 10px;
}

.chart-section-title {
  font-size: 17px;
  font-weight: bold;
  color: var(--text-color-primary);
  margin: 0 0 10px 0;
}

.chart-wrapper {
  position: relative;
  flex: 1;
  min-height: 280px;
  height: 280px;
}

.echart-div {
  width: 100%;
  height: 280px;
  min-height: 280px;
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
  color: var(--text-color-regular);
}
</style>
