<template>
  <div class="admin-overview" v-loading="loading">
    <!-- Top KPI Cards -->
    <el-row :gutter="20" class="kpi-row">
      <el-col :span="6">
        <el-card shadow="hover" class="kpi-card">
          <div class="kpi-title">总用户数</div>
          <div class="kpi-value">{{ stats.totalUsers || 0 }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="kpi-card">
          <div class="kpi-title">今日活跃用户</div>
          <div class="kpi-value">{{ stats.activeToday || 0 }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="kpi-card">
          <div class="kpi-title">新增注册</div>
          <div class="kpi-value">{{ stats.newRegisters || 0 }}</div>
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card shadow="hover" class="kpi-card">
          <div class="kpi-title">系统状态</div>
          <div class="kpi-value" style="color: #67C23A">健康</div>
          <div class="kpi-change">
            API 响应延迟 <span class="kpi-desc">~120ms</span>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- Charts Row -->
    <el-row :gutter="20" class="chart-row">
      <el-col :span="16">
        <el-card shadow="hover" class="chart-card">
          <template #header>
            <div class="card-header">
              <span>近 10 天用户登录与注册趋势</span>
            </div>
          </template>
          <div ref="trendChartRef" class="trend-chart"></div>
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card shadow="hover" class="chart-card">
          <template #header>
            <div class="card-header">
              <span>用户角色分布</span>
            </div>
          </template>
          <div ref="pieChartRef" class="pie-chart"></div>
        </el-card>
      </el-col>
    </el-row>

    <!-- Recent Logs Table -->
    <el-card shadow="hover" class="table-card">
      <template #header>
        <div class="card-header">
          <span>最新用户活动</span>
          <el-button type="primary" link @click="$router.push('/admin/logs')">查看全部日志</el-button>
        </div>
      </template>
      <el-table :data="logs" style="width: 100%" stripe>
        <el-table-column prop="id" label="ID" width="100" />
        <el-table-column prop="username" label="用户名" width="150" />
        <el-table-column prop="email" label="邮箱" min-width="200" />
        <el-table-column prop="action_type" label="活动类型" width="120">
          <template #default="{ row }">
            <el-tag :type="row.action_type === '注册' ? 'success' : 'info'" size="small">
              {{ row.action_type }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="ip_address" label="IP 地址" width="150" />
        <el-table-column prop="created_at" label="时间" width="180" />
        <el-table-column prop="status" label="状态" width="120">
          <template #default="{ row }">
            <span :class="row.status === '成功' ? 'text-success' : 'text-danger'">
              {{ row.status }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click="viewLogDetails(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <!-- 日志详情 Drawer -->
    <el-drawer
      v-model="detailsVisible"
      title="活动日志详情"
      direction="rtl"
      :size="adminLogDrawerSize"
      :class="{ 'is-resizing-drawer': isAdminLogResizing }"
    >
      <DrawerResizeHandle
        side="right"
        :active="isAdminLogResizing"
        :value="adminLogDrawerWidth"
        :min="adminLogMinWidth"
        :max="adminLogMaxWidth"
        label="拖拽调整日志详情侧栏宽度"
        @resize-start="startAdminLogResize"
        @reset="resetAdminLogWidth"
        @keydown="handleAdminLogResizeKeydown"
      />
      <el-descriptions v-if="currentLog" :column="1" border>
        <el-descriptions-item label="日志 ID">{{ currentLog.id }}</el-descriptions-item>
        <el-descriptions-item label="用户名">{{ currentLog.username }}</el-descriptions-item>
        <el-descriptions-item label="邮箱">{{ currentLog.email || '未绑定' }}</el-descriptions-item>
        <el-descriptions-item label="活动类型">
          <el-tag :type="currentLog.action_type === '注册' ? 'success' : 'info'" size="small">
            {{ currentLog.action_type }}
          </el-tag>
        </el-descriptions-item>
        <el-descriptions-item label="IP 地址">{{ currentLog.ip_address }}</el-descriptions-item>
        <el-descriptions-item label="操作时间">{{ currentLog.created_at }}</el-descriptions-item>
        <el-descriptions-item label="状态">
          <span :class="currentLog.status === '成功' ? 'text-success' : 'text-danger'">
            {{ currentLog.status }}
          </span>
        </el-descriptions-item>
      </el-descriptions>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, nextTick, watch } from 'vue'
import * as echarts from 'echarts'
import { getAdminOverviewStats, getRecentUserLogs } from '@/api/admin'
import DrawerResizeHandle from '@/components/DrawerResizeHandle.vue'
import { useResizableDrawer } from '@/composables/useResizableDrawer'

const {
  drawerWidth: adminLogDrawerWidth,
  drawerSize: adminLogDrawerSize,
  isResizing: isAdminLogResizing,
  minWidth: adminLogMinWidth,
  maxWidth: adminLogMaxWidth,
  startResize: startAdminLogResize,
  resetWidth: resetAdminLogWidth,
  handleResizeKeydown: handleAdminLogResizeKeydown,
} = useResizableDrawer({
  storageKey: 'kepple_drawer_width_admin_overview',
  defaultWidth: 420,
  minWidth: 360,
  maxWidth: 860,
  side: 'right',
})
import { isRequestCanceled } from '@/utils/request'
import { ElMessage } from 'element-plus'
import { useTheme } from '@/composables/useTheme'
import { getAdminChartPalette } from '@/utils/chartTheme'

const { currentTheme } = useTheme()

const loading = ref(false)
const stats = ref({})
const logs = ref([])
const detailsVisible = ref(false)
const currentLog = ref(null)

const viewLogDetails = (row) => {
  currentLog.value = row
  detailsVisible.value = true
}

const trendChartRef = ref(null)
const pieChartRef = ref(null)
let trendChart = null
let pieChart = null

const getChangeClass = (change) => {
  if (!change) return ''
  return change.startsWith('+') ? 'text-success' : 'text-danger'
}

const initTrendChart = () => {
  if (!trendChartRef.value) return
  if (!trendChart) {
    trendChart = echarts.init(trendChartRef.value)
  }
  const palette = getAdminChartPalette(currentTheme.value)
  const option = {
    tooltip: { trigger: 'axis', ...palette.tooltip },
    legend: {
      data: ['登录次数', '新增注册'],
      textStyle: { color: palette.textColor, fontSize: 12 },
    },
    grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: stats.value.trendData?.dates || [],
      axisLabel: { color: palette.textColor, fontSize: 12 },
      axisLine: { lineStyle: { color: palette.borderColor } },
    },
    yAxis: {
      type: 'value',
      axisLabel: { color: palette.textColor, fontSize: 12 },
      splitLine: palette.splitLine,
    },
    series: [
      {
        name: '登录次数',
        type: 'line',
        smooth: true,
        data: stats.value.trendData?.logins || [],
        itemStyle: { color: '#409EFF' },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(64,158,255,0.3)' },
            { offset: 1, color: 'rgba(64,158,255,0.05)' }
          ])
        }
      },
      {
        name: '新增注册',
        type: 'line',
        smooth: true,
        data: stats.value.trendData?.registers || [],
        itemStyle: { color: '#67C23A' }
      }
    ]
  }
  trendChart.setOption(option, true)
}

const initPieChart = () => {
  if (!pieChartRef.value) return
  if (!pieChart) {
    pieChart = echarts.init(pieChartRef.value)
  }
  const palette = getAdminChartPalette(currentTheme.value)
  const option = {
    tooltip: { trigger: 'item', ...palette.tooltip },
    legend: {
      bottom: '0%',
      left: 'center',
      textStyle: { color: palette.textColor, fontSize: 12 },
    },
    series: [
      {
        name: '角色分布',
        type: 'pie',
        radius: ['40%', '70%'],
        avoidLabelOverlap: false,
        itemStyle: {
          borderRadius: 10,
          borderColor: palette.pieBorderColor,
          borderWidth: 2
        },
        label: { show: false, position: 'center' },
        emphasis: {
          label: {
            show: true,
            fontSize: 18,
            fontWeight: 'bold',
            color: palette.strongTextColor,
          }
        },
        labelLine: { show: false },
        data: stats.value.roleDistribution || [
          { value: 0, name: '暂无数据' }
        ]
      }
    ]
  }
  pieChart.setOption(option, true)
}

const handleResize = () => {
  trendChart?.resize()
  pieChart?.resize()
}

const loadData = async () => {
  loading.value = true
  try {
    const [statsRes, logsRes] = await Promise.all([
      getAdminOverviewStats(),
      getRecentUserLogs()
    ])
    
    if (statsRes.success) {
      stats.value = statsRes.data
      nextTick(() => {
        initTrendChart()
        initPieChart()
      })
    }
    
    if (logsRes.success) {
      logs.value = logsRes.data.list
    }
  } catch (error) {
    if (isRequestCanceled(error)) return
    console.error(error)
    ElMessage.error('加载后台数据失败')
  } finally {
    loading.value = false
  }
}

watch(currentTheme, () => {
  nextTick(() => {
    initTrendChart()
    initPieChart()
  })
})

onMounted(() => {
  loadData()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  trendChart?.dispose()
  pieChart?.dispose()
})
</script>

<style scoped>
.admin-overview {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.kpi-card {
  min-height: 140px;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.kpi-title {
  font-size: 14px;
  color: var(--dash-text-sub, #909399);
  margin-bottom: 12px;
}

.kpi-value {
  font-size: 28px;
  font-weight: bold;
  color: var(--dash-number, #303133);
  margin-bottom: 12px;
}

.kpi-change {
  font-size: 14px;
  font-weight: 500;
  color: var(--dash-text-sub, #606266);
}

.kpi-desc {
  color: var(--dash-text-sub, #909399);
  font-weight: normal;
  margin-left: 4px;
}

.text-success { color: var(--el-color-success, #67C23A); }
.text-danger { color: var(--el-color-danger, #F56C6C); }

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: bold;
  color: var(--dash-text-label, #303133);
}

.trend-chart {
  height: 300px;
  width: 100%;
}

.pie-chart {
  height: 300px;
  width: 100%;
}
</style>
