<template>
  <div class="sentiment-cycle-page">
    <!-- 顶部控制栏 -->
    <div class="page-header control-bar">
      <div class="control-left">
        <template v-if="!isPreview">
          <div class="control-pill date-pill">
            <el-icon class="pill-icon"><Filter /></el-icon>
            <span class="pill-label">选择日期范围</span>
            <el-date-picker
              v-model="dateRange"
              type="daterange"
              range-separator="-"
              start-placeholder="开始日期"
              end-placeholder="结束日期"
              value-format="YYYY-MM-DD"
              format="YYYY-MM-DD"
              :clearable="false"
              class="custom-date-picker"
            />
          </div>

          <el-button type="primary" round :loading="loading" class="action-btn" @click="handleRefresh">
            <el-icon><Refresh /></el-icon> 刷新
          </el-button>
        </template>
        <span v-else class="preview-badge">示例周期预览</span>

        <span class="data-hint">数据提示: {{ chartData.length }}个交易日 · 四图联动缩放 · Y轴随可见区间自适应</span>
      </div>
    </div>

    <!-- 四层图表 -->
    <div v-loading="loading" class="charts-stack">
      <div
        v-for="panel in cyclePanels"
        :key="panel.id"
        class="data-panel chart-sub-panel"
      >
        <div class="sub-panel-header">
          <span class="sub-panel-title">{{ panel.title }}</span>
          <span class="sub-panel-desc">{{ panel.desc }}</span>
        </div>
        <div
          :ref="(el) => setChartRef(panel.id, el)"
          class="cycle-chart"
        ></div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch, shallowRef, nextTick } from 'vue'
import { Filter, Refresh } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getSentimentCycleData } from '@/api/sentiment'
import { onChartThemeChange } from '@/utils/chartTheme'
import { getDefaultDateRange } from '@/utils/dateDefaults'
import {
  cyclePanels,
  CYCLE_CHART_GROUP,
  computeCycleBounds,
  computePanelBounds,
  cycleOptionBuilders,
  bindAdaptiveYAxis,
} from '@/components/sentiment/sentimentCycleChartConfig'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false,
  },
})

const dateRange = ref(getDefaultDateRange(90))
const loading = ref(false)
const chartData = ref([])

const chartRefMap = {}
const chartInstances = shallowRef({})

function setChartRef(id, el) {
  if (el) chartRefMap[id] = el
  else delete chartRefMap[id]
}

const fetchData = async () => {
  loading.value = true
  try {
    const res = await getSentimentCycleData({
      startDate: dateRange.value[0],
      endDate: dateRange.value[1],
    })
    if (res?.success) {
      chartData.value = res.data || []
      renderAllCharts()
    }
  } catch (error) {
    console.error('获取情绪周期数据失败:', error)
  } finally {
    loading.value = false
  }
}

const handleRefresh = () => fetchData()

watch(dateRange, () => fetchData())

const renderAllCharts = () => {
  if (!chartData.value.length) {
    Object.values(chartInstances.value).forEach((inst) => inst?.clear())
    return
  }

  const bounds = computeCycleBounds(chartData.value)
  const instances = { ...chartInstances.value }

  cyclePanels.forEach((panel) => {
    const el = chartRefMap[panel.id]
    if (!el) return

    const isNew = !instances[panel.id]
    if (isNew) {
      const inst = echarts.init(el)
      inst.group = CYCLE_CHART_GROUP
      instances[panel.id] = inst
    }

    const inst = instances[panel.id]
    const panelBounds = computePanelBounds(panel.id, chartData.value)
    const mergedBounds = { ...bounds, ...panelBounds }
    const option = cycleOptionBuilders[panel.id](chartData.value, mergedBounds)
    inst.setOption(option, true)
    bindAdaptiveYAxis(inst, panel.id, () => chartData.value)
  })

  chartInstances.value = instances
  echarts.connect(CYCLE_CHART_GROUP)
  handleResize()
}

const handleResize = () => {
  Object.values(chartInstances.value).forEach((inst) => inst?.resize())
}

let removeThemeListener = null
let resizeObserver = null

onMounted(async () => {
  await fetchData()
  await nextTick()
  window.addEventListener('resize', handleResize)
  resizeObserver = new ResizeObserver(() => handleResize())
  cyclePanels.forEach((panel) => {
    const el = chartRefMap[panel.id]
    if (el) resizeObserver.observe(el)
  })
  removeThemeListener = onChartThemeChange(() => {
    if (chartData.value.length) renderAllCharts()
  })
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  resizeObserver?.disconnect()
  removeThemeListener?.()
  echarts.disconnect(CYCLE_CHART_GROUP)
  Object.values(chartInstances.value).forEach((inst) => inst?.dispose())
  chartInstances.value = {}
})
</script>

<style scoped lang="scss">
.sentiment-cycle-page {
  padding: 20px;
  background: var(--page-bg-color);
  min-height: 100%;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.page-header.control-bar {
  display: flex;
  align-items: center;
  background: var(--card-bg-color);
  border: 3px solid var(--dash-grid-border-accent);
  padding: 16px 22px;
  border-radius: 10px;
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 12px rgba(59, 113, 255, 0.08);
}

.control-left {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}

.preview-badge {
  display: inline-flex;
  align-items: center;
  padding: 4px 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: var(--dash-link);
  background: rgba(59, 113, 255, 0.1);
  border: 1px solid rgba(59, 113, 255, 0.25);
}

.control-pill {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 44px;
  padding: 0 18px;
  border-radius: 22px;
  background: var(--dash-box-bg);
  border: 2px solid var(--dash-grid-border);
}

.pill-icon {
  color: var(--dash-link);
  font-size: 18px;
}

.pill-label {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 600;
  white-space: nowrap;
}

.custom-date-picker {
  width: 280px !important;
}

.custom-date-picker :deep(.el-range-input) {
  font-weight: 700;
  color: var(--text-color-primary);
  font-size: var(--dash-content);
}

.custom-date-picker :deep(.el-input__wrapper) {
  background: transparent;
  box-shadow: none;
  padding: 0;
}

.action-btn {
  height: 42px;
  border-radius: 21px;
  font-weight: 700;
  font-size: var(--dash-content);
  padding: 0 24px;
}

.data-hint {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  font-weight: 600;
}

.charts-stack {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.data-panel.chart-sub-panel {
  background: var(--card-bg-color);
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 10px;
  overflow: hidden;
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 12px rgba(59, 113, 255, 0.08);
}

.sub-panel-header {
  padding: 14px 20px 10px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 8px 14px;
}

.sub-panel-title {
  font-size: calc(var(--dash-card-title) + 1px);
  font-weight: 700;
  color: var(--text-color-primary);
}

.sub-panel-desc {
  font-size: var(--dash-content-sm);
  font-weight: 600;
  color: var(--dash-text-label);
}

.cycle-chart {
  width: 100%;
  height: 320px;
  min-height: 320px;
  padding: 4px 12px 8px;
}
</style>
