<template>
  <div class="sentiment-cycle-page">
    <!-- 顶部控制栏 -->
    <div class="control-bar">
      <div class="control-left">
        <div class="control-pill date-pill">
          <el-icon class="muted"><Filter /></el-icon>
          <span class="muted">选择日期范围</span>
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
        
        <span class="data-hint">数据提示: {{ chartData.length }}个交易日</span>
      </div>
    </div>

    <!-- 图表容器区 -->
    <div class="chart-panel">
      <div class="chart-header">
        <el-dropdown trigger="click" @command="handleLegendControl">
          <el-button class="control-dropdown-btn">
            显示控制 <el-icon class="el-icon--right"><ArrowDown /></el-icon>
          </el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="all">显示全部</el-dropdown-item>
              <el-dropdown-item command="basic">仅显示基础指标</el-dropdown-item>
              <el-dropdown-item command="rate">仅显示比率指标</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
      
      <div v-loading="loading" class="chart-wrapper">
        <div ref="chartRef" class="echarts-container"></div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch, shallowRef } from 'vue'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})
import { Filter, Refresh, ArrowDown } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getSentimentCycleData } from '@/api/sentiment'

// 日期范围，默认截图中的 2026-05-06 到 2026-06-01
const dateRange = ref(['2026-03-04', '2026-06-02'])
const loading = ref(false)
const chartData = ref([])

const chartRef = ref(null)
const chartInstance = shallowRef(null)

// 颜色定义 — 按指标族拉开色相，避免红/粉/绿/青互相混淆
const colors = {
  upCount: '#E63946',           // 涨停数 鲜红
  downCount: '#2A9D8F',         // 跌停数 青绿
  streakCount: '#264653',       // 连板数 深蓝绿 (柱状图)
  heightCount: '#6A4C93',       // 高度板高度 紫 (柱状图)
  brokenCount: '#F4A261',       // 炸板数 橙黄
  marketUpCount: '#FFB4A2',     // 市场上涨数 浅珊瑚 (面积)
  marketDownCount: '#B8E0D2',   // 市场下跌数 浅薄荷 (面积)
  sma5MarketUp: '#D62828',      // SMA5 上涨数 深红 (线)
  xma5MarketDown: '#006D77',    // XMA5 下跌数 深青 (线)
  streakSuccessRate: '#FFD166', // 连板晋级率 金黄
  brokenRate: '#EF476F',        // 炸板率 玫红
  marketUpRate: '#7B2CBF',      // 市场涨幅 深紫
  volume: '#8D99AE'             // 成交量 灰 (背景细柱)
}

// 获取数据
const fetchData = async () => {
  loading.value = true
  try {
    const res = await getSentimentCycleData({
      startDate: dateRange.value[0],
      endDate: dateRange.value[1]
    })
    
    if (res && res.success) {
      chartData.value = res.data || []
      renderChart()
    }
  } catch (error) {
    console.error('获取情绪周期数据失败:', error)
  } finally {
    loading.value = false
  }
}

const handleRefresh = () => {
  fetchData()
}

// 监听日期变化
watch(dateRange, () => {
  fetchData()
})

// 图表显示控制
const handleLegendControl = (command) => {
  if (!chartInstance.value) return
  
  const allLegends = [
    '涨停数', '跌停数', '连板数', '高度板高度', '炸板数',
    '市场上涨数', '市场下跌数', 'SMA(5)市场上涨数', 'XMA(5)市场下跌数',
    '连板晋级率', '炸板率', '市场涨幅', '成交量'
  ]
  
  let selected = {}
  
  if (command === 'all') {
    allLegends.forEach(l => selected[l] = true)
  } else if (command === 'basic') {
    allLegends.forEach(l => selected[l] = false)
    selected['涨停数'] = true
    selected['跌停数'] = true
    selected['连板数'] = true
    selected['高度板高度'] = true
    selected['成交量'] = true
  } else if (command === 'rate') {
    allLegends.forEach(l => selected[l] = false)
    selected['连板晋级率'] = true
    selected['炸板率'] = true
    selected['市场涨幅'] = true
  }
  
  chartInstance.value.setOption({
    legend: { selected }
  })
}

// 渲染图表
const renderChart = () => {
  if (!chartRef.value) return
  
  if (!chartInstance.value) {
    chartInstance.value = echarts.init(chartRef.value)
  }
  
  const xAxisData = chartData.value.map(item => item.date)
  
  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      backgroundColor: 'rgba(255, 255, 255, 0.95)',
      borderColor: '#e4e7ed',
      borderWidth: 1,
      padding: [10, 15],
      textStyle: { color: '#333', fontSize: 13 },
      formatter: function (params) {
        let date = params[0].axisValue
        let html = `<div style="font-weight:bold;margin-bottom:8px;text-align:center;border-bottom:1px solid #eee;padding-bottom:5px;">日期: ${date}</div>`
        
        // 按照特定的顺序和颜色渲染 tooltip
        const labelMap = {
          '涨停数': { color: colors.upCount, suffix: '个' },
          '跌停数': { color: colors.downCount, suffix: '个' },
          '连板数': { color: colors.streakCount, suffix: '个' },
          '高度板高度': { color: colors.heightCount, suffix: '板' },
          '炸板数': { color: colors.brokenCount, suffix: '个' },
          '市场上涨数': { color: colors.marketUpCount, suffix: '个' },
          '市场下跌数': { color: colors.marketDownCount, suffix: '个' },
          'SMA(5)市场上涨数': { color: colors.sma5MarketUp, suffix: '个' },
          'XMA(5)市场下跌数': { color: colors.xma5MarketDown, suffix: '个' },
          '连板晋级率': { color: colors.streakSuccessRate, suffix: '%' },
          '炸板率': { color: colors.brokenRate, suffix: '%' },
          '市场涨幅': { color: colors.marketUpRate, suffix: '%' },
          '成交量': { color: colors.volume, suffix: '千亿' }
        }
        
        params.forEach(param => {
          const config = labelMap[param.seriesName]
          if (config) {
            html += `<div style="display:flex;justify-content:space-between;line-height:22px;">
              <span style="color:${config.color};">${param.seriesName}:</span>
              <span style="color:${config.color};font-weight:500;">${param.value}${config.suffix}</span>
            </div>`
          }
        })
        
        return html
      }
    },
    legend: {
      type: 'scroll',
      bottom: 0,
      icon: 'roundRect',
      itemWidth: 14,
      itemHeight: 8,
      textStyle: { fontSize: 12 }
    },
    grid: {
      top: 60,
      left: 50,
      right: 130, // 右侧有3个Y轴(百分比/成交量/市场家数)，留足空间
      bottom: 60,
      containLabel: true
    },
    dataZoom: [
      {
        type: 'inside',
        start: 0,
        end: 100
      }
    ],
    xAxis: {
      type: 'category',
      data: xAxisData,
      axisLabel: {
        rotate: 45,
        color: '#666',
        fontSize: 11
      },
      axisLine: { lineStyle: { color: '#ddd' } },
      axisTick: { alignWithLabel: true }
    },
    yAxis: [
      {
        type: 'value',
        name: '数量/高度',
        position: 'left',
        splitLine: { lineStyle: { type: 'dashed', color: '#eee' } },
        axisLine: { show: true, lineStyle: { color: '#ccc' } },
        axisLabel: { color: '#666' }
      },
      {
        type: 'value',
        name: '百分比(%)',
        position: 'right',
        splitLine: { show: false },
        axisLine: { show: true, lineStyle: { color: '#ccc' } },
        axisLabel: { color: '#666', formatter: '{value}' }
      },
      {
        type: 'value',
        name: '成交量(千亿)',
        position: 'right',
        offset: 50, // 偏移量，避免和百分比轴重叠
        splitLine: { show: false },
        axisLine: { show: true, lineStyle: { color: '#ccc' } },
        axisLabel: { color: '#666' }
      },
      {
        type: 'value',
        name: '市场家数',
        position: 'right',
        offset: 100, // 再偏移，给市场上涨/下跌数一个独立轴，避免挤压小数量线条
        splitLine: { show: false },
        axisLine: { show: true, lineStyle: { color: '#ccc' } },
        axisLabel: { color: '#666' }
      }
    ],
    series: [
      // === 柱状图类 ===
      {
        name: '连板数',
        type: 'bar',
        yAxisIndex: 0,
        itemStyle: { color: colors.streakCount },
        data: chartData.value.map(item => item.streakCount),
        barMaxWidth: 15
      },
      {
        name: '高度板高度',
        type: 'bar',
        yAxisIndex: 0,
        itemStyle: { color: colors.heightCount },
        data: chartData.value.map(item => item.heightCount),
        barMaxWidth: 15
      },
      // === 主轴折线图类 (左Y轴) ===
      {
        name: '涨停数',
        type: 'line',
        yAxisIndex: 0,
        symbol: 'circle',
        symbolSize: 6,
        itemStyle: { color: colors.upCount },
        lineStyle: { width: 2 },
        data: chartData.value.map(item => item.upCount),
        label: { show: true, position: 'top', color: colors.upCount, fontSize: 10 } // 涨停数显示数值
      },
      {
        name: '跌停数',
        type: 'line',
        yAxisIndex: 0,
        symbol: 'triangle',
        symbolSize: 6,
        itemStyle: { color: colors.downCount },
        lineStyle: { width: 1.5, type: 'dashed' },
        data: chartData.value.map(item => item.downCount)
      },
      {
        name: '炸板数',
        type: 'line',
        yAxisIndex: 0,
        itemStyle: { color: colors.brokenCount },
        lineStyle: { width: 1.5, type: 'dashed' },
        data: chartData.value.map(item => item.brokenCount)
      },
      // === 百分比轴折线图 (右Y轴1) ===
      {
        name: '连板晋级率',
        type: 'line',
        yAxisIndex: 1,
        itemStyle: { color: colors.streakSuccessRate },
        lineStyle: { width: 1.5, type: 'dotted' },
        data: chartData.value.map(item => item.streakSuccessRate)
      },
      {
        name: '炸板率',
        type: 'line',
        yAxisIndex: 1,
        itemStyle: { color: colors.brokenRate },
        lineStyle: { width: 1.5, type: 'dotted' },
        data: chartData.value.map(item => item.brokenRate)
      },
      {
        name: '市场涨幅',
        type: 'line',
        yAxisIndex: 1,
        itemStyle: { color: colors.marketUpRate },
        lineStyle: { width: 1.5, type: 'dashed' },
        data: chartData.value.map(item => item.marketUpRate)
      },
      // === 市场数据 (独立第4轴: 市场家数) ===
      {
        name: '市场上涨数',
        type: 'line',
        yAxisIndex: 3,
        symbol: 'none',
        itemStyle: { color: colors.marketUpCount },
        lineStyle: { width: 1, opacity: 0.5 },
        areaStyle: { color: colors.marketUpCount, opacity: 0.08 },
        data: chartData.value.map(item => item.marketUpCount)
      },
      {
        name: '市场下跌数',
        type: 'line',
        yAxisIndex: 3,
        symbol: 'none',
        itemStyle: { color: colors.marketDownCount },
        lineStyle: { width: 1, opacity: 0.5 },
        areaStyle: { color: colors.marketDownCount, opacity: 0.08 },
        data: chartData.value.map(item => item.marketDownCount)
      },
      {
        name: 'SMA(5)市场上涨数',
        type: 'line',
        yAxisIndex: 3,
        symbol: 'none',
        itemStyle: { color: colors.sma5MarketUp },
        lineStyle: { width: 1.5 },
        data: chartData.value.map(item => item.sma5MarketUp)
      },
      {
        name: 'XMA(5)市场下跌数',
        type: 'line',
        yAxisIndex: 3,
        symbol: 'none',
        itemStyle: { color: colors.xma5MarketDown },
        lineStyle: { width: 1.5 },
        data: chartData.value.map(item => item.xma5MarketDown)
      },
      // === 成交量 (右Y轴2) ===
      {
        name: '成交量',
        type: 'bar', // 截图中像是一条条很细的线，可以用极细的bar或line实现
        yAxisIndex: 2,
        itemStyle: { color: colors.volume, opacity: 0.3 },
        barWidth: 2,
        data: chartData.value.map(item => item.volume)
      }
    ]
  }
  
  chartInstance.value.setOption(option, true)
}

// 处理窗口大小变化
const handleResize = () => {
  if (chartInstance.value) {
    chartInstance.value.resize()
  }
}

onMounted(() => {
  if (props.isPreview) return
  fetchData()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  if (chartInstance.value) {
    chartInstance.value.dispose()
    chartInstance.value = null
  }
})
</script>

<style scoped>
.sentiment-cycle-page {
  padding: 18px;
  background: #f2f5fa;
  min-height: 100%;
  display: flex;
  flex-direction: column;
  gap: 18px;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
}

/* ===== 控制栏 ===== */
.control-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: #ffffff;
  padding: 14px 20px;
  border-radius: 8px;
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
}

.control-left {
  display: flex;
  align-items: center;
  gap: 14px;
}

.control-pill {
  display: flex;
  align-items: center;
  gap: 8px;
  height: 36px;
  padding: 0 16px;
  border-radius: 18px;
  background: #f8fafc;
}

.muted {
  color: #64748b;
  font-size: 13px;
  white-space: nowrap;
}

.custom-date-picker {
  width: 260px !important;
}

.custom-date-picker :deep(.el-range-input) {
  font-weight: 600;
  color: #0f172a;
}

.custom-date-picker :deep(.el-input__wrapper) {
  background: transparent;
  box-shadow: none;
  padding: 0;
}

.action-btn {
  height: 36px;
  border-radius: 18px;
  font-weight: 600;
  padding: 0 20px;
}

.data-hint {
  color: #94a3b8;
  font-size: 13px;
  margin-left: 10px;
}

/* ===== 图表容器 ===== */
.chart-panel {
  background: #ffffff;
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
  flex: 1;
  display: flex;
  flex-direction: column;
}

.chart-header {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 10px;
}

.control-dropdown-btn {
  color: #409eff;
  border-color: #c6e2ff;
  background-color: #ecf5ff;
  border-radius: 4px;
}

.chart-wrapper {
  flex: 1;
  min-height: 600px;
  width: 100%;
}

.echarts-container {
  width: 100%;
  height: 100%;
}
</style>
