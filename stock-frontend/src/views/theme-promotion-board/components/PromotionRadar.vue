<template>
  <div class="panel-card promotion-radar">
    <div class="panel-header">
      <el-icon class="panel-icon" color="#F56C6C"><Aim /></el-icon>
      多维强度雷达对比
      <span class="sub-link text-blue" v-if="data">{{ data.selectedName || '--' }}</span>
    </div>

    <div class="chart-container" ref="chartRef"></div>
    <div class="legend-area" v-if="data">
      <div class="legend-item">
        <span class="legend-color block-red"></span>
        {{ data.leaderName || '龙头' }}
      </div>
      <div class="legend-item">
        <span class="legend-color block-blue"></span>
        {{ data.selectedName || '选中' }}
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch, onBeforeUnmount } from 'vue'
import { Aim } from '@element-plus/icons-vue'
import * as echarts from 'echarts'

const props = defineProps({
  data: { type: Object, default: null }
})

const chartRef = ref(null)
let chart = null

function initChart() {
  if (!chartRef.value || !props.data) return
  if (!chart) chart = echarts.init(chartRef.value)

  const radarData = []
  
  const isSameStock = props.data.leaderName === props.data.selectedName

  // 龙头线（红色）
  if (props.data.leaderData && props.data.leaderData.length) {
    radarData.push({
      value: props.data.leaderData,
      name: props.data.leaderName || '龙头',
      itemStyle: { color: '#F56C6C' },
      areaStyle: { color: 'rgba(245, 108, 108, 0.15)' },
      lineStyle: { color: '#F56C6C', width: 2 },
    })
  }
  
  // 选中股线（蓝色）- 如果和龙头是同一只股票，就不重复绘制了
  if (!isSameStock && props.data.selectedData && props.data.selectedData.length) {
    radarData.push({
      value: props.data.selectedData,
      name: props.data.selectedName || '选中',
      itemStyle: { color: '#409EFF' },
      areaStyle: { color: 'rgba(64, 158, 255, 0.15)' },
      lineStyle: { color: '#409EFF', width: 2 },
    })
  }

  const option = {
    radar: {
      indicator: props.data.indicator || [
        { name: '环境', max: 25 }, { name: '题材', max: 25 },
        { name: '个股', max: 30 }, { name: '技术', max: 20 },
        { name: '竞价', max: 15 }, { name: '封单', max: 15 },
      ],
      center: ['50%', '50%'],
      radius: '65%',
      axisName: { color: '#909399', fontSize: 12 },
      splitArea: { areaStyle: { color: ['#fff', '#fff', '#fff', '#fff'] } },
      axisLine: { lineStyle: { color: '#ebeef5' } },
      splitLine: { lineStyle: { color: '#ebeef5' } },
    },
    series: [{ type: 'radar', data: radarData }],
  }
  
  chart.setOption(option, true)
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
.promotion-radar {
  position: relative;
  .panel-header { .sub-link { margin-left: auto; font-size: 14px; } }
  .chart-container { width: 100%; height: 220px; margin-top: -10px; }
  .text-blue { color: #409EFF; }
  .legend-area {
    display: flex; justify-content: center; gap: 20px;
    font-size: 12px; color: #606266; margin-top: auto;
    .legend-item { display: flex; align-items: center; gap: 6px; }
    .legend-color { width: 16px; height: 8px; border-radius: 2px; }
    .block-red { background: #F56C6C; }
    .block-blue { background: #409EFF; }
  }
}
</style>
