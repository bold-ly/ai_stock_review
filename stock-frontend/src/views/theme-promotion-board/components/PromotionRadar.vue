<template>
  <div class="panel-card promotion-radar">
    <div class="panel-header">
      <el-icon class="panel-icon" color="#F56C6C"><Aim /></el-icon>
      晋级概率雷达对比
      <span class="sub-link text-blue">星网宇达</span>
    </div>
    
    <div class="chart-container" ref="chartRef"></div>
    <div class="legend-area">
      <div class="legend-item">
        <span class="legend-color block-green"></span>
        技术位置
      </div>
      <div class="legend-item">
        <span class="legend-color block-blue"></span>
        星网宇达
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch, onBeforeUnmount } from 'vue'
import { Aim } from '@element-plus/icons-vue'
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
  
  const option = {
    radar: {
      indicator: props.data.indicator,
      center: ['50%', '50%'],
      radius: '65%',
      axisName: {
        color: '#909399',
        fontSize: 12
      },
      splitArea: {
        areaStyle: {
          color: ['#fff', '#fff', '#fff', '#fff']
        }
      },
      axisLine: {
        lineStyle: { color: '#ebeef5' }
      },
      splitLine: {
        lineStyle: { color: '#ebeef5' }
      }
    },
    series: [{
      type: 'radar',
      data: [
        {
          value: props.data.data,
          name: '星网宇达',
          itemStyle: { color: '#67C23A' }, // 绿色
          areaStyle: { color: 'rgba(103, 194, 58, 0.2)' },
          lineStyle: { color: '#67C23A', width: 2 }
        }
      ]
    }]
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
.promotion-radar {
  position: relative;
  
  .panel-header {
    .sub-link {
      margin-left: auto;
      font-size: 14px;
      cursor: pointer;
    }
  }

  .chart-container {
    width: 100%;
    height: 220px;
    margin-top: -10px;
  }

  .text-blue { color: #409EFF; }

  .legend-area {
    display: flex;
    justify-content: center;
    gap: 20px;
    font-size: 12px;
    color: #606266;
    margin-top: auto;

    .legend-item {
      display: flex;
      align-items: center;
      gap: 6px;
    }

    .legend-color {
      width: 16px;
      height: 8px;
      border-radius: 2px;
      
      &.block-green { background: #67C23A; }
      &.block-blue { background: #409EFF; } // 示例图似乎只有绿色，不过为了还原legend先放着
    }
  }
}
</style>
