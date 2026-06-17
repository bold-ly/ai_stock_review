<template>
  <div class="trend-increase-page custom-container">
    <!-- 顶部操作栏 -->
    <div class="header-actions">
      <div class="action-left">
        <span class="label text-muted">选择日期</span>
        <el-date-picker
          v-model="queryParams.date"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          class="date-picker-single"
          @change="fetchData"
        />
        
        <span class="label text-muted" style="margin-left: 16px;">天数范围</span>
        <el-input-number
          v-model="queryParams.days"
          :min="1"
          controls-position="right"
          style="width: 100px;"
          @change="fetchData"
        />

        <el-button type="primary" @click="fetchData" class="refresh-btn" :loading="loading" style="margin-left: 16px;">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>

        <span class="hint-text" style="margin-left: 16px;">
          选择涨停日期，系统将分析该日各涨停原因对应股票在后续N天的涨幅表现 (可用日期: 2024-05-17 到 2026-06-09)
        </span>
      </div>
    </div>

    <!-- 数据面板 -->
    <div class="data-panel" style="margin-top: 16px; background: #fff; padding: 20px; border-radius: 8px;">
      <el-tabs v-model="activeTab" @tab-change="handleTabChange">
        <el-tab-pane label="涨停原因统计" name="stats">
          <div class="tab-content" v-loading="loading">
            <div class="stats-hint" style="text-align: right; margin-bottom: 10px; color: #909399; font-size: 12px;">
              分析2026-06-09当日各涨停原因对应股票在后续1天的涨幅表现。盈利率表示该原因下有多少比例的股票在分析期内获得正收益
            </div>
            <el-table :data="statsData" border stripe style="width: 100%" :header-cell-style="{ background: '#f5f7fa', color: '#606266', fontWeight: 'bold' }">
              <el-table-column prop="reason" label="涨停原因" min-width="150">
                <template #default="{ row }">
                  <div class="reason-cell">
                    <div class="reason-name" style="color: #409EFF; font-weight: bold; margin-bottom: 8px;">{{ row.reason }}</div>
                    <div style="font-size: 12px; color: #909399;">{{ row.stockCount }}只股票</div>
                  </div>
                </template>
              </el-table-column>
              <el-table-column prop="sectorReason" label="板块原因" min-width="300">
                <template #default="{ row }">
                  <div class="reason-cell">
                    <div class="sector-reason-text" style="margin-bottom: 8px; color: #303133;">{{ row.sectorReason }}</div>
                    <el-tag size="small" effect="plain" style="cursor: pointer;" @click="openDetailsDialog(row)">
                      {{ row.stockCount }}只涨停
                    </el-tag>
                  </div>
                </template>
              </el-table-column>
              <el-table-column prop="avgIncrease" label="平均涨幅" align="center" width="120" sortable />
              <el-table-column prop="maxIncrease" label="最大涨幅" align="center" width="120" sortable>
                <template #default="{ row }">
                  <span style="color: #F56C6C;">{{ row.maxIncrease }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="minIncrease" label="最小涨幅" align="center" width="120" sortable>
                <template #default="{ row }">
                  <span style="color: #67C23A;">{{ row.minIncrease }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="winRate" label="盈利率" align="center" width="150" sortable>
                <template #default="{ row }">
                  <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; width: 100%;">
                    <span>{{ row.winRate }}</span>
                    <div style="width: 80%; height: 4px; background: #E4E7ED; margin-top: 4px; border-radius: 2px; overflow: hidden;">
                      <div :style="{ width: getWinRatePercent(row.winRate) + '%', height: '100%', background: '#67C23A' }"></div>
                    </div>
                  </div>
                </template>
              </el-table-column>
              <el-table-column prop="totalVolume" label="总成交量" align="center" width="120" />
            </el-table>
          </div>
        </el-tab-pane>

        <el-tab-pane label="题材曲线图" name="curve">
          <div class="tab-content" v-loading="loading">
            <div class="curve-toolbar" style="margin-bottom: 20px; display: flex; align-items: center;">
              <el-input
                v-model="curveKeyword"
                placeholder="新能源"
                style="width: 250px;"
                clearable
                @keyup.enter="fetchCurveData"
              >
                <template #suffix>
                  <el-icon class="el-input__icon"><Search /></el-icon>
                </template>
              </el-input>
              <el-button type="primary" style="margin-left: 10px;" @click="fetchCurveData">搜索</el-button>
            </div>
            <div class="chart-container" style="height: 500px; width: 100%;">
              <div ref="curveChartRef" style="width: 100%; height: 100%;"></div>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>

    <!-- 个股详情弹窗 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="800px" destroy-on-close>
      <el-table :data="dialogData" border stripe v-loading="dialogLoading">
        <el-table-column prop="code" label="股票代码" align="center" width="100">
          <template #default="{ row }">
            <span style="color: #409EFF; cursor: pointer;">{{ row.code }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="股票名称" align="center" width="120">
          <template #default="{ row }">
            <span style="color: #409EFF; cursor: pointer;">{{ row.name }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="sector" label="板块名称" align="center" />
        <el-table-column prop="increase" label="涨幅" align="center" sortable />
        <el-table-column prop="maxIncrease" label="最大涨幅" align="center" sortable>
          <template #default="{ row }">
            <span style="color: #F56C6C;">{{ row.maxIncrease }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="minIncrease" label="最小涨幅" align="center" sortable>
          <template #default="{ row }">
            <span style="color: #67C23A;">{{ row.minIncrease }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="volume" label="成交量" align="center" sortable />
      </el-table>
      <div class="dialog-pagination" style="margin-top: 20px; display: flex; justify-content: flex-end;">
        <el-pagination
          background
          layout="total, sizes, prev, pager, next, jumper"
          :total="dialogTotal"
          :page-sizes="[10, 20, 50]"
          :default-page-size="20"
        />
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick, shallowRef, onBeforeUnmount } from 'vue'
import { Refresh, Search } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import { getTrendReasonStats, getTrendReasonStockDetails, getTrendThemeCurve } from '@/api/trendAnalysis'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})

// === 状态 ===
const queryParams = ref({
  date: '2026-06-04',
  days: 1
})
const loading = ref(false)
const activeTab = ref('stats')

// 涨停原因统计
const statsData = ref([])

// 弹窗状态
const dialogVisible = ref(false)
const dialogLoading = ref(false)
const dialogTitle = ref('')
const dialogData = ref([])
const dialogTotal = ref(0)

// 曲线图状态
const curveKeyword = ref('新能源')
const curveChartRef = ref(null)
const chartInstance = shallowRef(null)

// === 方法 ===
onMounted(() => {
  if (!props.isPreview) {
    fetchData()
  }
})

onBeforeUnmount(() => {
  if (chartInstance.value) {
    chartInstance.value.dispose()
    chartInstance.value = null
  }
})

const fetchData = async () => {
  if (activeTab.value === 'stats') {
    await fetchStatsData()
  } else {
    await fetchCurveData()
  }
}

const getWinRatePercent = (str) => {
  if (!str) return 0
  const match = str.match(/\((\d+(\.\d+)?)%\)/)
  if (match && match[1]) {
    return parseFloat(match[1])
  }
  return 0
}

const handleTabChange = (tabName) => {
  if (tabName === 'curve') {
    nextTick(() => {
      fetchCurveData()
    })
  } else {
    fetchStatsData()
  }
}

// 获取统计数据
const fetchStatsData = async () => {
  try {
    loading.value = true
    const res = await getTrendReasonStats(queryParams.value.date, queryParams.value.days)
    if (res.code === 200) {
      statsData.value = res.data || []
    }
  } catch (error) {
    ElMessage.error('获取统计数据失败')
    console.error(error)
  } finally {
    loading.value = false
  }
}

// 弹窗相关
const openDetailsDialog = async (row) => {
  dialogTitle.value = `${row.reason} - 个股详情 (共${row.stockCount}只股票)`
  dialogVisible.value = true
  dialogLoading.value = true
  try {
    const res = await getTrendReasonStockDetails(row.reason)
    if (res.code === 200) {
      dialogData.value = res.data || []
      dialogTotal.value = dialogData.value.length
    }
  } catch (error) {
    ElMessage.error('获取详情失败')
  } finally {
    dialogLoading.value = false
  }
}

// 渲染曲线图
const renderChart = (data) => {
  if (!curveChartRef.value) return
  if (!chartInstance.value) {
    chartInstance.value = echarts.init(curveChartRef.value)
  }

  const option = {
    tooltip: {
      trigger: 'axis'
    },
    legend: {
      data: data.series.map(s => s.name),
      bottom: 10,
      icon: 'circle'
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '10%',
      top: '5%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: data.dates,
      axisLabel: {
        color: '#666'
      },
      name: '日期',
      nameLocation: 'center',
      nameGap: 30
    },
    yAxis: {
      type: 'value',
      name: '涨停数量',
      nameLocation: 'middle',
      nameGap: 40,
      axisLabel: {
        color: '#666'
      }
    },
    series: data.series.map((s, index) => {
      const colorMap = ['#E6A23C', '#409EFF', '#67C23A']
      return {
        name: s.name,
        type: 'line',
        smooth: true,
        data: s.data.map(item => item.value),
        symbol: 'circle',
        symbolSize: 8,
        itemStyle: {
          color: colorMap[index % colorMap.length]
        },
        lineStyle: {
          width: 2
        },
        label: {
          show: true,
          position: 'top',
          formatter: (params) => {
            const originalItem = s.data[params.dataIndex]
            if (originalItem && originalItem.value > 0) {
              return `{labelStyle|${originalItem.label}}`
            }
            return ''
          },
          rich: {
            labelStyle: {
              color: colorMap[index % colorMap.length],
              borderWidth: 1,
              borderColor: colorMap[index % colorMap.length],
              borderRadius: 4,
              padding: [2, 4],
              backgroundColor: '#fff',
              fontSize: 10
            }
          }
        }
      }
    })
  }

  chartInstance.value.setOption(option)
}

const fetchCurveData = async () => {
  try {
    loading.value = true
    const res = await getTrendThemeCurve(queryParams.value.date, queryParams.value.days, curveKeyword.value)
    if (res.code === 200 && res.data) {
      renderChart(res.data)
    }
  } catch (error) {
    ElMessage.error('获取曲线图数据失败')
    console.error(error)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.trend-increase-page {
  padding-bottom: 20px;
}

.header-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  background-color: #fff;
  padding: 16px 20px;
  border-radius: 8px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.05);
}

.action-left {
  display: flex;
  align-items: center;
}

.label {
  font-size: 14px;
  margin-right: 8px;
}

.text-muted {
  color: #909399;
}

.hint-text {
  font-size: 13px;
  color: #909399;
}
</style>
