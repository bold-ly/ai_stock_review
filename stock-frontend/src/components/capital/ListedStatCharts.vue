<template>
  <div class="charts-container" v-loading="loading">
    <div class="panel-header">
      <div class="panel-title">
        <el-icon><Histogram /></el-icon>
        <span>板块资金流向统计</span>
      </div>
      <span class="panel-hint">{{ periodText }}机构/游资净买入分布</span>
    </div>
    <div class="charts-body">
      <div class="chart-section">
        <h3 class="chart-section-title">机构净买入</h3>
        <div class="chart-wrapper">
          <div class="chart-center-overlay">
            <div class="overlay-text">{{ periodText }} · 总计 {{ data.instTotal || '0.00' }} 亿</div>
          </div>
          <div ref="instChartRef" class="echart-div"></div>
        </div>
      </div>

      <div class="chart-section chart-section-divider">
        <h3 class="chart-section-title">游资净买入</h3>
        <div class="chart-wrapper">
          <div class="chart-center-overlay">
            <div class="overlay-text">{{ periodText }} · 总计 {{ data.hotTotal || '0.00' }} 亿</div>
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
        radius: ['0%', '68%'],
        center: ['50%', '58%'],
        label: {
          show: true,
          position: 'outside',
          formatter: '{b}: {d}%',
          color: t.textColor,
          fontSize: 12
        },
        labelLine: {
          show: true,
          length: 12,
          length2: 16,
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

<style scoped lang="scss">
.charts-container {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 100%;
  background: transparent;
  overflow: hidden;
}

.panel-header {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  flex-shrink: 0;
  min-height: 56px;
  padding: 14px 20px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.panel-title {
  font-size: var(--dash-card-title);
  font-weight: 600;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 8px;
}

.panel-title .el-icon {
  color: var(--dash-link);
}

.panel-hint {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-sub);
  padding-left: 10px;
  border-left: 2px solid var(--dash-grid-border);
}

.charts-body {
  flex: 1;
  padding: 16px 20px 20px;
  display: flex;
  flex-direction: column;
  overflow-y: auto;
  min-height: 0;
}

.chart-section {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 280px;
}

.chart-section-divider {
  margin-top: 8px;
  padding-top: 16px;
  border-top: 3px solid transparent;
  border-image: var(--dash-grid-h-line) 1;
}

.chart-section-title {
  font-size: var(--dash-content);
  font-weight: 700;
  color: var(--dash-text-label);
  margin: 0 0 8px;
}

.chart-wrapper {
  position: relative;
  flex: 1;
  min-height: 260px;
  height: 260px;
}

.echart-div {
  width: 100%;
  height: 260px;
  min-height: 260px;
}

.chart-center-overlay {
  position: absolute;
  top: 8px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 10;
  pointer-events: none;
}

.overlay-text {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-sub);
  white-space: nowrap;
}

@media (max-width: 768px) {
  .panel-hint {
    padding-left: 0;
    border-left: none;
  }
}
</style>
