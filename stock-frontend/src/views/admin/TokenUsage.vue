<template>
  <div class="token-usage-page" v-loading="loading">
    <!-- 计费规则说明条 -->
    <el-alert
      title="大模型计费规则提示：当前接入模型 mimo-v2.6-flash（输入 1.00元 / 百万Tokens，输出 2.00元 / 百万Tokens；即输入 0.001元/千Tokens，输出 0.002元/千Tokens）。所有消耗与费用均为实时精准结算记录。"
      type="info"
      :closable="false"
      show-icon
      class="rule-alert"
    />

    <!-- KPI 概览卡片 -->
    <el-row :gutter="20" class="kpi-row">
      <el-col :span="6">
        <el-card shadow="hover" class="kpi-card">
          <div class="kpi-header">
            <span class="kpi-title">今日消耗</span>
            <el-tag size="small" type="primary">Today</el-tag>
          </div>
          <div class="kpi-value">{{ formatNumber(kpi.today_tokens) }} <span class="unit">Tokens</span></div>
          <div class="kpi-footer">
            <span>折算费用: <b class="cost-text">¥{{ formatCost(kpi.today_cost) }}</b></span>
            <span class="calls-text">调用 {{ kpi.today_calls || 0 }} 次</span>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="kpi-card">
          <div class="kpi-header">
            <span class="kpi-title">本月消耗</span>
            <el-tag size="small" type="success">Month</el-tag>
          </div>
          <div class="kpi-value">{{ formatNumber(kpi.month_tokens) }} <span class="unit">Tokens</span></div>
          <div class="kpi-footer">
            <span>折算费用: <b class="cost-text">¥{{ formatCost(kpi.month_cost) }}</b></span>
            <span class="calls-text">调用 {{ kpi.month_calls || 0 }} 次</span>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="kpi-card">
          <div class="kpi-header">
            <span class="kpi-title">累计总消耗</span>
            <el-tag size="small" type="warning">Total</el-tag>
          </div>
          <div class="kpi-value">{{ formatNumber(kpi.total_tokens) }} <span class="unit">Tokens</span></div>
          <div class="kpi-footer">
            <span>累计总费用: <b class="cost-text">¥{{ formatCost(kpi.total_cost) }}</b></span>
            <span class="calls-text">调用 {{ kpi.total_calls || 0 }} 次</span>
          </div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="kpi-card">
          <div class="kpi-header">
            <span class="kpi-title">结构与单均</span>
            <el-tag size="small" type="info">Metrics</el-tag>
          </div>
          <div class="kpi-value">{{ avgTokensPerCall }} <span class="unit">Tokens/次</span></div>
          <div class="kpi-footer">
            <span>输入: {{ formatCompact(kpi.total_prompt_tokens) }}</span>
            <span class="calls-text">输出: {{ formatCompact(kpi.total_completion_tokens) }}</span>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 筛选工具栏 -->
    <el-card shadow="never" class="filter-card">
      <el-form :inline="true" :model="filters" class="filter-form">
        <el-form-item label="时间范围">
          <el-date-picker
            v-model="dateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            value-format="YYYY-MM-DD"
            :shortcuts="dateShortcuts"
            @change="handleDateChange"
          />
        </el-form-item>
        <el-form-item label="调用场景">
          <el-select v-model="filters.call_type" placeholder="全部场景" clearable style="width: 170px" @change="fetchData">
            <el-option label="全部场景" value="" />
            <el-option v-for="opt in CALL_TYPE_DEFS" :key="opt.value" :label="opt.label" :value="opt.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="调用状态">
          <el-select v-model="filters.status" placeholder="全部状态" clearable style="width: 130px" @change="fetchData">
            <el-option label="全部状态" value="" />
            <el-option label="成功 (success)" value="success" />
            <el-option label="失败 (failed)" value="failed" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :icon="Search" @click="fetchData">查询</el-button>
          <el-button :icon="Refresh" @click="resetFilters">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 图表分析行 -->
    <el-row :gutter="20" class="charts-row">
      <el-col :span="16">
        <el-card shadow="hover" class="chart-card">
          <template #header>
            <div class="card-header">
              <span class="header-title">Token 消耗与费用双轴走势</span>
              <span class="header-desc">展示每日 Prompt Tokens、Completion Tokens 及对应的实时折算费用</span>
            </div>
          </template>
          <div ref="trendChartRef" class="chart-container"></div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="hover" class="chart-card">
          <template #header>
            <div class="card-header">
              <span class="header-title">业务调用场景分布</span>
              <span class="header-desc">各分析模块消耗比例</span>
            </div>
          </template>
          <div class="pie-card-body">
            <div ref="pieChartRef" class="pie-chart-canvas"></div>
            <div v-if="pieLegendItems.length" class="pie-legend-list">
              <div
                v-for="(item, idx) in pieLegendItems"
                :key="item.key"
                class="pie-legend-item"
                @mouseenter="highlightPieSlice(idx)"
                @mouseleave="downplayPieSlice(idx)"
              >
                <span class="pie-legend-dot" :style="{ backgroundColor: item.color }"></span>
                <span class="pie-legend-name">{{ item.name }}</span>
              </div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 调用明细流水表格 -->
    <el-card shadow="hover" class="table-card">
      <template #header>
        <div class="card-header">
          <span class="header-title">调用明细流水</span>
          <span class="header-desc">共计 {{ tableTotal }} 条记录</span>
        </div>
      </template>

      <el-table :data="tableLogs" style="width: 100%" stripe border>
        <el-table-column prop="id" label="ID" width="80" align="center" />
        <el-table-column prop="created_at" label="调用时间" width="170" align="center" />
        <el-table-column prop="call_type" label="场景" width="150" align="center">
          <template #default="{ row }">
            <el-tag :type="getCallTypeTagType(row.call_type)" size="small">
              {{ formatCallTypeName(row.call_type) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="model" label="模型" width="120" align="center">
          <template #default="{ row }">
            <el-tag type="info" size="small">{{ row.model || 'mimo-v2.6-flash' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="prompt_tokens" label="输入 Tokens" min-width="110" align="right">
          <template #default="{ row }">
            {{ formatNumber(row.prompt_tokens) }}
          </template>
        </el-table-column>
        <el-table-column prop="completion_tokens" label="输出 Tokens" min-width="110" align="right">
          <template #default="{ row }">
            {{ formatNumber(row.completion_tokens) }}
          </template>
        </el-table-column>
        <el-table-column prop="total_tokens" label="总 Tokens" min-width="120" align="right">
          <template #default="{ row }">
            <b>{{ formatNumber(row.total_tokens) }}</b>
          </template>
        </el-table-column>
        <el-table-column prop="cost" label="折算费用(元)" min-width="130" align="right">
          <template #default="{ row }">
            <span class="cost-cell">¥{{ formatCost(row.cost) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="duration_ms" label="耗时" width="100" align="center">
          <template #default="{ row }">
            <span>{{ row.duration_ms }} ms</span>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="90" align="center">
          <template #default="{ row }">
            <el-tag :type="row.status === 'success' ? 'success' : 'danger'" size="small">
              {{ row.status === 'success' ? '成功' : '失败' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="operator" label="操作人/来源" width="110" align="center">
          <template #default="{ row }">
            <span>{{ row.operator || 'system' }}</span>
          </template>
        </el-table-column>
      </el-table>

      <!-- 分页栏 -->
      <div class="pagination-container">
        <el-pagination
          v-model:current-page="pagination.page"
          v-model:page-size="pagination.pageSize"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          :total="tableTotal"
          @size-change="handlePageSizeChange"
          @current-change="handlePageCurrentChange"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { Search, Refresh } from '@element-plus/icons-vue'
import * as echarts from 'echarts'
import { getTokenUsageStats, getTokenUsageLogs } from '@/api/admin'
import { ElMessage } from 'element-plus'
import { useTheme } from '@/composables/useTheme'
import { getAdminChartPalette } from '@/utils/chartTheme'

const { currentTheme } = useTheme()
const loading = ref(false)
const lastTrendData = ref([])
const lastDistData = ref([])

// KPI 数据
const kpi = reactive({
  today_tokens: 0,
  today_cost: 0,
  today_calls: 0,
  month_tokens: 0,
  month_cost: 0,
  month_calls: 0,
  total_tokens: 0,
  total_prompt_tokens: 0,
  total_completion_tokens: 0,
  total_cost: 0,
  total_calls: 0
})

// 筛选条件
const dateRange = ref([])
const filters = reactive({
  start_date: '',
  end_date: '',
  call_type: '',
  status: ''
})

// 分页与表格
const pagination = reactive({
  page: 1,
  pageSize: 20
})
const tableTotal = ref(0)
const tableLogs = ref([])

// 图表 DOM 与实例
const trendChartRef = ref(null)
const pieChartRef = ref(null)
let trendChart = null
let pieChart = null

// 日期快捷选项
const dateShortcuts = [
  {
    text: '今天',
    value: () => {
      const today = new Date()
      return [today, today]
    }
  },
  {
    text: '近 7 天',
    value: () => {
      const end = new Date()
      const start = new Date()
      start.setTime(start.getTime() - 3600 * 1000 * 24 * 6)
      return [start, end]
    }
  },
  {
    text: '近 30 天',
    value: () => {
      const end = new Date()
      const start = new Date()
      start.setTime(start.getTime() - 3600 * 1000 * 24 * 29)
      return [start, end]
    }
  }
]

// 均值计算
const avgTokensPerCall = computed(() => {
  if (!kpi.total_calls || kpi.total_calls <= 0) return 0
  return Math.round(kpi.total_tokens / kpi.total_calls).toLocaleString()
})

// 数字格式化
const formatNumber = (val) => {
  if (val === undefined || val === null) return '0'
  return Number(val).toLocaleString()
}

const formatCost = (val) => {
  if (val === undefined || val === null) return '0.000000'
  return Number(val).toFixed(6)
}

const formatCompact = (val) => {
  if (!val) return '0'
  if (val >= 1000000) {
    return (val / 1000000).toFixed(2) + 'M'
  }
  if (val >= 1000) {
    return (val / 1000).toFixed(1) + 'K'
  }
  return String(val)
}

const CALL_TYPE_DEFS = [
  { value: 'daily_news_analysis', label: '今日核心新闻分析', tagType: 'primary' },
  { value: 'keyword_sentiment', label: '词云情绪研判', tagType: 'success' },
  { value: 'chain_research', label: '产业链投研报告', tagType: 'warning' },
  { value: 'chain_briefing', label: '产业链 AI 简报', tagType: 'warning' },
  { value: 'chain_stock_insight', label: '产业链个股洞察', tagType: 'success' },
  { value: 'stock_diagnosis', label: '自选个股 AI 体检', tagType: 'primary' },
  { value: 'national_team_review', label: '国家队资金 AI 复盘', tagType: 'danger' },
  { value: 'sector_anomaly_review', label: '板块异动 AI 复盘', tagType: 'warning' },
  { value: 'anomaly_workbench_review', label: '实时异动 AI 复盘', tagType: 'danger' },
  { value: 'chat_completion', label: '通用 AI 对话分析', tagType: 'info' },
]
const CALL_TYPE_MAP = Object.fromEntries(CALL_TYPE_DEFS.map(item => [item.value, item]))

const PIE_COLORS = [
  '#5470c6', '#91cc75', '#fac858', '#ee6666', '#73c0de',
  '#3ba272', '#fc8452', '#9a60b4', '#ea7ccc', '#38bdf8'
]

const formatCallTypeName = (type) => CALL_TYPE_MAP[type]?.label || type || '其他'

const getCallTypeTagType = (type) => CALL_TYPE_MAP[type]?.tagType || 'info'

const pieLegendItems = computed(() => {
  const list = lastDistData.value || []
  return list.map((item, idx) => ({
    key: item.call_type || idx,
    name: formatCallTypeName(item.call_type),
    color: PIE_COLORS[idx % PIE_COLORS.length],
  }))
})

const highlightPieSlice = (dataIndex) => {
  pieChart?.dispatchAction({ type: 'highlight', seriesIndex: 0, dataIndex })
  pieChart?.dispatchAction({ type: 'showTip', seriesIndex: 0, dataIndex })
}

const downplayPieSlice = (dataIndex) => {
  pieChart?.dispatchAction({ type: 'downplay', seriesIndex: 0, dataIndex })
  pieChart?.dispatchAction({ type: 'hideTip' })
}

// 日期变动
const handleDateChange = (val) => {
  if (val && val.length === 2) {
    filters.start_date = val[0]
    filters.end_date = val[1]
  } else {
    filters.start_date = ''
    filters.end_date = ''
  }
  fetchData()
}

const resetFilters = () => {
  dateRange.value = []
  filters.start_date = ''
  filters.end_date = ''
  filters.call_type = ''
  filters.status = ''
  pagination.page = 1
  fetchData()
}

// 分页变动
const handlePageSizeChange = (val) => {
  pagination.pageSize = val
  pagination.page = 1
  fetchLogs()
}

const handlePageCurrentChange = (val) => {
  pagination.page = val
  fetchLogs()
}

// 获取统计数据与图表
const fetchStats = async () => {
  try {
    const params = {
      start_date: filters.start_date || undefined,
      end_date: filters.end_date || undefined,
      call_type: filters.call_type || undefined
    }
    const res = await getTokenUsageStats(params)
    if (res && res.success && res.data) {
      const data = res.data
      if (data.kpi) {
        Object.assign(kpi, data.kpi)
      }
      lastTrendData.value = data.trend || []
      lastDistData.value = data.distribution || []
      renderTrendChart(lastTrendData.value)
      renderPieChart(lastDistData.value)
    }
  } catch (error) {
    ElMessage.error('加载 Token 用量统计失败')
  }
}

// 获取流水明细
const fetchLogs = async () => {
  try {
    const params = {
      limit: pagination.pageSize,
      offset: (pagination.page - 1) * pagination.pageSize,
      start_date: filters.start_date || undefined,
      end_date: filters.end_date || undefined,
      call_type: filters.call_type || undefined,
      status: filters.status || undefined
    }
    const res = await getTokenUsageLogs(params)
    if (res && res.success && res.data) {
      tableLogs.value = res.data.list || []
      tableTotal.value = res.data.total || 0
    }
  } catch (error) {
    ElMessage.error('加载流水明细失败')
  }
}

const fetchData = async () => {
  loading.value = true
  try {
    await Promise.all([fetchStats(), fetchLogs()])
  } finally {
    loading.value = false
  }
}

// 渲染走势图 (双轴: 柱状图Tokens + 折线图费用)
const renderTrendChart = (trendList) => {
  if (!trendChartRef.value) return
  if (!trendChart) {
    trendChart = echarts.init(trendChartRef.value)
  }

  const dates = trendList.map(item => item.date)
  const promptData = trendList.map(item => item.prompt_tokens)
  const completionData = trendList.map(item => item.completion_tokens)
  const costData = trendList.map(item => item.cost)
  const palette = getAdminChartPalette(currentTheme.value)

  const option = {
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'cross' },
      ...palette.tooltip,
      formatter: (params) => {
        if (!params || params.length === 0) return ''
        let tip = `<div style="font-weight: bold; margin-bottom: 4px;">${params[0].axisValue}</div>`
        params.forEach(p => {
          if (p.seriesName === '折算费用') {
            tip += `<div>${p.marker} ${p.seriesName}: <b>¥${formatCost(p.value)}</b></div>`
          } else {
            tip += `<div>${p.marker} ${p.seriesName}: <b>${formatNumber(p.value)} Tokens</b></div>`
          }
        })
        return tip
      }
    },
    legend: {
      data: ['Prompt Tokens', 'Completion Tokens', '折算费用'],
      top: 0,
      textStyle: { color: palette.textColor, fontSize: 12 },
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '3%',
      top: '14%',
      containLabel: true
    },
    xAxis: [
      {
        type: 'category',
        data: dates,
        axisPointer: { type: 'shadow' },
        axisLabel: { color: palette.textColor, fontSize: 11 },
        axisLine: { lineStyle: { color: palette.borderColor } },
      }
    ],
    yAxis: [
      {
        type: 'value',
        name: 'Tokens',
        nameTextStyle: { color: palette.textColor, fontSize: 11 },
        axisLabel: {
          color: palette.textColor,
          fontSize: 11,
          formatter: (v) => formatCompact(v)
        },
        splitLine: palette.splitLine,
      },
      {
        type: 'value',
        name: '费用 (元)',
        nameTextStyle: { color: palette.textColor, fontSize: 11 },
        axisLabel: {
          color: palette.textColor,
          fontSize: 11,
          formatter: '¥{value}'
        },
        splitLine: { show: false }
      }
    ],
    series: [
      {
        name: 'Prompt Tokens',
        type: 'bar',
        stack: 'Tokens',
        data: promptData,
        itemStyle: { color: '#409EFF' }
      },
      {
        name: 'Completion Tokens',
        type: 'bar',
        stack: 'Tokens',
        data: completionData,
        itemStyle: { color: '#67C23A' }
      },
      {
        name: '折算费用',
        type: 'line',
        yAxisIndex: 1,
        smooth: true,
        data: costData,
        itemStyle: { color: '#E6A23C' },
        lineStyle: { width: 3 }
      }
    ]
  }

  trendChart.setOption(option, true)
}

// 渲染场景饼图
const renderPieChart = (distList) => {
  if (!pieChartRef.value) return
  if (!pieChart) {
    pieChart = echarts.init(pieChartRef.value)
  }

  const palette = getAdminChartPalette(currentTheme.value)
  const pieData = distList.map((item, idx) => ({
    name: formatCallTypeName(item.call_type),
    value: item.total_tokens,
    cost: item.cost,
    count: item.call_count,
    itemStyle: { color: PIE_COLORS[idx % PIE_COLORS.length] }
  }))

  const option = {
    tooltip: {
      trigger: 'item',
      ...palette.tooltip,
      formatter: (params) => {
        const item = params.data
        return `<div style="font-weight: bold;">${params.name}</div>
                <div>Tokens: <b>${formatNumber(item.value)}</b> (${params.percent}%)</div>
                <div>折算费用: <b>¥${formatCost(item.cost)}</b></div>
                <div>调用次数: <b>${item.count} 次</b></div>`
      }
    },
    legend: { show: false },
    series: [
      {
        name: '场景用量',
        type: 'pie',
        center: ['50%', '50%'],
        radius: ['48%', '80%'],
        avoidLabelOverlap: false,
        itemStyle: {
          borderRadius: 8,
          borderColor: palette.pieBorderColor,
          borderWidth: 2
        },
        label: {
          show: false,
          position: 'center'
        },
        emphasis: {
          label: {
            show: true,
            fontSize: 16,
            fontWeight: 'bold',
            color: palette.strongTextColor,
          }
        },
        labelLine: {
          show: false
        },
        data: pieData.length > 0 ? pieData : [{ name: '暂无数据', value: 0 }]
      }
    ]
  }

  pieChart.setOption(option, true)
}

const handleResize = () => {
  if (trendChart) trendChart.resize()
  if (pieChart) pieChart.resize()
}

watch(currentTheme, () => {
  nextTick(() => {
    renderTrendChart(lastTrendData.value)
    renderPieChart(lastDistData.value)
  })
})

onMounted(() => {
  fetchData()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  if (trendChart) trendChart.dispose()
  if (pieChart) pieChart.dispose()
})
</script>

<style scoped>
.token-usage-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.rule-alert {
  border-radius: 8px;
  font-size: 13px;
}

.kpi-card {
  border-radius: 8px;
}

.kpi-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.kpi-title {
  font-size: 14px;
  color: var(--dash-text-sub, #909399);
}

.kpi-value {
  font-size: 26px;
  font-weight: bold;
  color: var(--dash-number, #303133);
  margin: 12px 0 8px 0;
}

.kpi-value .unit {
  font-size: 14px;
  font-weight: normal;
  color: var(--dash-text-sub, #909399);
}

.kpi-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 13px;
  color: var(--dash-text-sub, #606266);
  border-top: 1px dashed var(--dash-grid-border, #ebeef5);
  padding-top: 8px;
}

.cost-text {
  color: var(--el-color-warning, #e6a23c);
  font-weight: 600;
}

.calls-text {
  color: var(--dash-text-sub, #909399);
}

.filter-card {
  border-radius: 8px;
}

.filter-form {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
}

.charts-row {
  margin-bottom: 0;
}

.chart-card {
  border-radius: 8px;
  height: 100%;
}

.card-header {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.header-title {
  font-size: 16px;
  font-weight: 600;
  color: var(--dash-number, #303133);
}

.header-desc {
  font-size: 12px;
  color: var(--dash-text-sub, #909399);
}

.chart-container {
  height: 320px;
  width: 100%;
}

.pie-card-body {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  min-height: 320px;
  gap: 12px;
}

.pie-chart-canvas {
  height: 210px;
  width: 100%;
}

.pie-legend-list {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 8px 14px;
  padding-top: 10px;
  border-top: 1px dashed var(--dash-grid-border, #ebeef5);
}

.pie-legend-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--dash-text-sub, #606266);
  cursor: pointer;
  line-height: 1.4;
}

.pie-legend-item:hover {
  color: var(--dash-text-label, #303133);
}

.pie-legend-dot {
  width: 14px;
  height: 9px;
  border-radius: 3px;
  flex-shrink: 0;
}

.table-card {
  border-radius: 8px;
}

.cost-cell {
  color: var(--el-color-warning, #e6a23c);
  font-weight: 600;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.pagination-container {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}
</style>
