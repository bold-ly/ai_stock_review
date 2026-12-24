<template>
  <div class="cycle-sentiment">
    <!-- 左侧：周期定位 -->
    <div class="cycle-left">
      <div class="section-subtitle">
        <span class="subtitle-dot dot-cycle"></span>周期定位
      </div>

      <div class="cycle-phase-card">
        <div class="phase-badge">{{ data?.cyclePhase || '-' }}</div>
        <div class="phase-desc">当前经济周期阶段</div>
      </div>

      <div v-if="data?.growthMomentum != null || data?.inflationExpectation != null" class="metric-bars">
        <!-- 增长动能 -->
        <div v-if="data?.growthMomentum != null" class="metric-item">
          <div class="metric-header">
            <span class="metric-label">增长动能</span>
            <span class="metric-value" :class="momentumClass">{{ data.growthMomentum }}</span>
          </div>
          <div class="metric-bar">
            <div
              class="metric-fill fill-growth"
              :style="{ width: data.growthMomentum + '%' }"
            ></div>
          </div>
        </div>
        <!-- 通胀预期 -->
        <div v-if="data?.inflationExpectation != null" class="metric-item">
          <div class="metric-header">
            <span class="metric-label">通胀预期</span>
            <span class="metric-value" :class="inflationClass">{{ data.inflationExpectation }}</span>
          </div>
          <div class="metric-bar">
            <div
              class="metric-fill fill-inflation"
              :style="{ width: data.inflationExpectation + '%' }"
            ></div>
          </div>
        </div>
      </div>
      <div v-else class="metric-unavailable">暂无可验证的周期量化指标</div>

      <!-- 行为特征 -->
      <div class="section-subtitle" style="margin-top: 4px;">
        <span class="subtitle-dot dot-behavior"></span>行为特征
      </div>
      <div class="behavior-grid">
        <div
          v-for="feat in data?.behaviorFeatures"
          :key="feat.label"
          class="behavior-item"
        >
          <span class="behavior-label">{{ feat.label }}</span>
          <span class="behavior-value">{{ feat.value }}</span>
        </div>
      </div>
    </div>

    <!-- 右侧：情绪雷达图 -->
    <div class="cycle-right">
      <div class="section-subtitle">
        <span class="subtitle-dot dot-radar"></span>市场情绪多维画像
      </div>
      <div ref="radarRef" class="radar-chart"></div>
      <div v-if="!data?.radar?.length" class="radar-empty">暂无可验证的多维情绪数据</div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import { getChartTheme, onChartThemeChange } from '@/utils/chartTheme'

const props = defineProps({
  data: { type: Object, default: null },
})

const radarRef = ref(null)
let chart = null

const momentumClass = computed(() => {
  const v = props.data?.growthMomentum ?? 50
  if (v >= 60) return 'val-high'
  if (v <= 40) return 'val-low'
  return 'val-mid'
})

const inflationClass = computed(() => {
  const v = props.data?.inflationExpectation ?? 50
  if (v >= 60) return 'val-warn'
  if (v <= 40) return 'val-low'
  return 'val-mid'
})

function renderRadar() {
  if (!radarRef.value) return
  if (!chart) chart = echarts.init(radarRef.value)

  const indicators = (props.data?.radar || []).map(r => ({
    name: r.name,
    max: r.max || 100,
  }))
  const values = (props.data?.radar || []).map(r => r.value)
  const t = getChartTheme()

  if (!indicators || indicators.length === 0) {
    chart.clear()
    return
  }

  chart.setOption({
    tooltip: {
      trigger: 'item',
      backgroundColor: t.backgroundColor,
      borderColor: t.axisLineColor,
      textStyle: { color: t.textColor },
      formatter: (p) => {
        if (Array.isArray(p.value)) {
          let html = `<div style="font-weight:bold;margin-bottom:4px;">${p.name}</div>`;
          p.value.forEach((v, idx) => {
            const val = typeof v === 'number' ? v.toFixed(2) : v;
            const indicatorName = indicators[idx]?.name || '';
            html += `<div>${indicatorName}: <b style="float:right;margin-left:15px;">${val}</b></div>`;
          });
          return html;
        }
        return `${p.name}: <b>${typeof p.value === 'number' ? p.value.toFixed(2) : p.value}</b>`
      },
    },
    radar: {
      center: ['50%', '55%'],
      radius: '68%',
      indicator: indicators,
      axisName: {
        color: t.textColor,
        fontSize: 13,
        fontWeight: 600,
        borderRadius: 3,
        padding: [2, 4],
      },
      axisLine: { lineStyle: { color: t.axisLineColor } },
      splitLine: { lineStyle: { color: t.splitLineColor } },
      splitArea: {
        areaStyle: { color: [t.splitLineColor, t.backgroundColor] },
      },
    },
    series: [{
      type: 'radar',
      data: [{
        value: values,
        name: '市场情绪',
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 1, 1, [
            { offset: 0, color: 'rgba(64, 158, 255, 0.35)' },
            { offset: 1, color: 'rgba(118, 75, 162, 0.25)' },
          ]),
        },
        lineStyle: { color: '#409EFF', width: 2 },
        itemStyle: { color: '#409EFF', borderColor: t.backgroundColor, borderWidth: 2 },
        symbol: 'circle',
        symbolSize: 6,
      }],
    }],
  })
}

function handleResize() {
  chart?.resize()
}

watch(() => props.data, () => {
  nextTick(renderRadar)
}, { deep: true })

onMounted(() => {
  nextTick(renderRadar)
  window.addEventListener('resize', handleResize)
  onChartThemeChange(renderRadar)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  chart?.dispose()
})
</script>

<style scoped>
.cycle-sentiment {
  display: grid;
  grid-template-columns: 300px 1fr;
  gap: 0;
}

/* ====== Left ====== */
.cycle-left {
  position: relative;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-right: 20px;
}

.cycle-left::after {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
}

.section-subtitle {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: var(--dash-label);
  font-weight: 600;
  color: var(--text-color-primary);
}

.subtitle-dot {
  width: 7px;
  height: 7px;
  border-radius: 2px;
}
.dot-cycle { background: #409EFF; }
.dot-behavior { background: #E6A23C; }
.dot-radar { background: #764ba2; }

.cycle-phase-card {
  background: var(--news-cycle-phase-bg);
  border: 1px solid rgba(64, 158, 255, 0.15);
  border-radius: 8px;
  padding: 16px;
  text-align: center;
}

.phase-badge {
  display: inline-block;
  font-size: var(--dash-card-title);
  font-weight: 800;
  color: #409EFF;
  padding: 6px 20px;
  background: rgba(64, 158, 255, 0.1);
  border-radius: 20px;
  margin-bottom: 6px;
}

.phase-desc {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-sub);
}

/* 动能条 */
.metric-bars {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.metric-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.metric-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.metric-label {
  font-size: var(--dash-label);
  color: var(--dash-text-label);
}

.metric-value {
  font-size: var(--dash-content);
  font-weight: 800;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.val-high { color: #67C23A; }
.val-low  { color: var(--dash-text-sub); }
.val-mid  { color: #409EFF; }
.val-warn { color: #F56C6C; }

.metric-bar {
  height: 6px;
  background: var(--dash-box-bg);
  border-radius: 3px;
  overflow: hidden;
}

.metric-fill {
  height: 100%;
  border-radius: 3px;
  transition: width 0.8s cubic-bezier(0.4, 0, 0.2, 1);
}

.fill-growth {
  background: linear-gradient(90deg, #67C23A, #409EFF);
}

.fill-inflation {
  background: linear-gradient(90deg, #E6A23C, #F56C6C);
}

/* 行为特征 */
.behavior-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.behavior-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  background: var(--dash-box-bg);
  border-radius: 6px;
  padding: 10px 12px;
  border: 1px solid var(--border-color-lighter);
}

.behavior-label {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
}

.behavior-value {
  font-size: var(--dash-content);
  font-weight: 700;
  color: var(--text-color-primary);
}

/* ====== Right: Radar ====== */
.cycle-right {
  position: relative;
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-width: 0;
  padding-left: 20px;
}

.radar-chart {
  flex: 1;
  width: 100%;
  min-height: 320px;
}
.metric-unavailable,
.radar-empty {
  padding: 12px 0;
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
}
.radar-empty {
  position: absolute;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  white-space: nowrap;
  pointer-events: none;
}

/* ====== Responsive ====== */
@media (max-width: 1100px) {
  .cycle-sentiment {
    grid-template-columns: 1fr;
  }
  .cycle-left {
    padding-right: 0;
    padding-bottom: 16px;
  }
  .cycle-left::after {
    top: auto;
    left: 12px;
    right: 12px;
    bottom: 0;
    width: auto;
    height: 3px;
    background: var(--dash-grid-h-line);
  }
  .cycle-right {
    padding-left: 0;
  }
  .behavior-grid {
    grid-template-columns: repeat(4, 1fr);
  }
}

@media (max-width: 768px) {
  .behavior-grid {
    grid-template-columns: 1fr 1fr;
  }
}
</style>
