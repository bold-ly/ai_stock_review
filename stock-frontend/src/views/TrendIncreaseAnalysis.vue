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
          :min="5"
          :max="60"
          controls-position="right"
          style="width: 100px;"
          @change="fetchData"
        />

        <el-button type="primary" @click="fetchData" class="refresh-btn" :loading="loading" style="margin-left: 16px;">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>

        <span class="hint-text" style="margin-left: 16px;">
          数据来源: {{ dataSource }} | 统计各概念板块当日涨停股数量及表现
        </span>
      </div>
    </div>

    <!-- 数据面板 -->
    <div class="data-panel" style="margin-top: 16px; background: #fff; padding: 20px; border-radius: 8px;">
      <el-tabs v-model="activeTab" @tab-change="handleTabChange">
        <el-tab-pane label="板块涨停统计" name="stats">
          <div class="tab-content" v-loading="loading">
            <div class="stats-hint" style="text-align: right; margin-bottom: 10px; color: #909399; font-size: 12px;">
              {{ queryParams.date }} 各概念板块涨停股统计 | 盈利率 = 板块上涨家数 / 成分股总数
            </div>
            <el-table :data="statsData" border stripe style="width: 100%" :header-cell-style="{ background: '#f5f7fa', color: '#606266', fontWeight: 'bold' }">
              <el-table-column label="概念板块" min-width="160">
                <template #default="{ row }">
                  <div class="reason-cell">
                    <div class="reason-name" style="color: #409EFF; font-weight: bold; margin-bottom: 6px;">
                      {{ row.reason }}
                    </div>
                    <div style="font-size: 12px; color: #909399;">成分股 {{ row.stockCount }}只</div>
                  </div>
                </template>
              </el-table-column>
              <el-table-column label="板块行情" min-width="280">
                <template #default="{ row }">
                  <div class="reason-cell">
                    <div class="sector-reason-text" style="margin-bottom: 6px; color: #303133; font-size: 13px;">
                      {{ row.sectorReason }}
                    </div>
                    <el-tag size="small" effect="plain" style="cursor: pointer;" @click="openDetailsDialog(row)">
                      {{ row.limitUpCount }}只涨停
                    </el-tag>
                  </div>
                </template>
              </el-table-column>
              <el-table-column prop="avgIncrease" label="板块涨跌幅" align="center" width="120" sortable>
                <template #default="{ row }">
                  <span :style="{ color: row.avgIncrease > 0 ? '#F56C6C' : row.avgIncrease < 0 ? '#67C23A' : '#909399' }">
                    {{ row.avgIncrease > 0 ? '+' : '' }}{{ row.avgIncrease }}%
                  </span>
                </template>
              </el-table-column>
              <el-table-column prop="maxIncrease" label="涨停最大涨幅" align="center" width="130" sortable>
                <template #default="{ row }">
                  <span style="color: #F56C6C;">+{{ row.maxIncrease }}%</span>
                </template>
              </el-table-column>
              <el-table-column prop="minIncrease" label="涨停最小涨幅" align="center" width="130" sortable>
                <template #default="{ row }">
                  <span style="color: #67C23A;">+{{ row.minIncrease }}%</span>
                </template>
              </el-table-column>
              <el-table-column prop="winRate" label="盈利率" align="center" width="140" sortable>
                <template #default="{ row }">
                  <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; width: 100%;">
                    <span>{{ row.winRate }}%</span>
                    <div style="width: 80%; height: 4px; background: #E4E7ED; margin-top: 4px; border-radius: 2px; overflow: hidden;">
                      <div :style="{ width: row.winRate + '%', height: '100%', background: '#67C23A' }"></div>
                    </div>
                  </div>
                </template>
              </el-table-column>
              <el-table-column prop="totalVolume" label="涨停总成交额" align="center" width="130">
                <template #default="{ row }">
                  {{ row.totalVolume }}亿
                </template>
              </el-table-column>
            </el-table>
          </div>
        </el-tab-pane>

        <el-tab-pane label="题材曲线图" name="curve">
          <div class="tab-content" v-loading="curveLoading">
            <div class="curve-toolbar" style="margin-bottom: 20px; display: flex; align-items: center;">
              <el-input
                v-model="curveKeyword"
                placeholder="输入板块关键词搜索，如：新能源、芯片"
                style="width: 280px;"
                clearable
                @keyup.enter="fetchCurveData"
              >
                <template #suffix>
                  <el-icon class="el-input__icon"><Search /></el-icon>
                </template>
              </el-input>
              <el-button type="primary" style="margin-left: 10px;" @click="fetchCurveData">搜索</el-button>
              <span class="hint-text" style="margin-left: 16px;">
                展示 Top2 累计涨停板块 + 关键词匹配板块的每日涨停数走势
              </span>
            </div>
            <div class="chart-container" style="height: 500px; width: 100%;">
              <div ref="curveChartRef" style="width: 100%; height: 100%;"></div>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>

    <!-- 个股详情弹窗 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="900px" destroy-on-close>
      <el-table :data="dialogData" border stripe v-loading="dialogLoading" :header-cell-style="{ background: '#f5f7fa', color: '#606266', fontWeight: 'bold' }">
        <el-table-column prop="code" label="股票代码" align="center" width="100">
          <template #default="{ row }">
            <span style="color: #409EFF;">{{ row.code }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="股票名称" align="center" width="120">
          <template #default="{ row }">
            <span style="color: #409EFF; font-weight: 500;">{{ row.name }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="sector" label="所属板块" align="center" min-width="140" />
        <el-table-column prop="increase" label="当日涨幅" align="center" width="110" sortable>
          <template #default="{ row }">
            <span :style="{ color: parseFloat(row.increase) > 0 ? '#F56C6C' : '#67C23A' }">{{ row.increase }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="volume" label="成交额" align="center" width="110" sortable />
      </el-table>
      <div class="dialog-pagination" style="margin-top: 20px; display: flex; justify-content: flex-end;">
        <el-pagination
          v-if="dialogData.length > 0"
          background
          layout="total"
          :total="dialogData.length"
          :page-size="50"
        />
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick, shallowRef, onBeforeUnmount, computed } from 'vue'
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
  days: 30
})
const loading = ref(false)
const activeTab = ref('stats')
const dataSource = ref('')

// 板块涨停统计
const statsData = ref([])

// 弹窗状态
const dialogVisible = ref(false)
const dialogLoading = ref(false)
const dialogTitle = ref('')
const dialogData = ref([])

// 曲线图状态
const curveKeyword = ref('')
const curveLoading = ref(false)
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
    const res = await getTrendReasonStats(queryParams.value.date)
    if (res.success) {
      const items = res.data.items || []
      dataSource.value = res.data.source || '未知'

      // 将后端字段映射到前端表格
      statsData.value = items.map(item => ({
        // 原始数据
        _sectorName: item.sector_name,
        // 表格显示字段
        reason: item.sector_name,
        stockCount: item.stock_count,
        sectorReason: [
          `涨幅 ${item.change_pct > 0 ? '+' : ''}${item.change_pct}%`,
          `上涨 ${item.up_count} / 下跌 ${item.down_count}`,
          `领涨: ${item.leader_stock}(${item.leader_change > 0 ? '+' : ''}${item.leader_change}%)`
        ].join(' | '),
        limitUpCount: item.limit_up_count,
        avgIncrease: item.change_pct,
        maxIncrease: item.max_increase,
        minIncrease: item.min_increase,
        winRate: item.win_rate,
        totalVolume: item.total_volume
      }))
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
  dialogTitle.value = `${row._sectorName} - 涨停个股详情 (共${row.limitUpCount}只)`
  dialogVisible.value = true
  dialogLoading.value = true
  try {
    const res = await getTrendReasonStockDetails(queryParams.value.date, row._sectorName)
    if (res.success) {
      dialogData.value = res.data || []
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

  if (!data.series || data.series.length === 0) {
    chartInstance.value.setOption({
      title: { text: '暂无数据', left: 'center', top: 'center', textStyle: { color: '#999' } }
    })
    return
  }

  const colorMap = ['#E6A23C', '#409EFF', '#67C23A', '#F56C6C']

  const option = {
    tooltip: {
      trigger: 'axis',
      formatter: (params) => {
        let html = `<b>${params[0].axisValue}</b><br/>`
        params.forEach(p => {
          const item = data.series[p.seriesIndex]?.data?.[p.dataIndex]
          const label = item?.label || p.seriesName
          html += `${p.marker} ${p.seriesName}: ${p.value}只 ${label !== p.seriesName ? '(' + label + ')' : ''}<br/>`
        })
        return html
      }
    },
    legend: {
      data: data.series.map(s => s.name),
      bottom: 10,
      icon: 'circle'
    },
    grid: {
      left: '3%',
      right: '4%',
      bottom: '12%',
      top: '5%',
      containLabel: true
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: data.dates,
      axisLabel: {
        color: '#666',
        rotate: 45
      },
      name: '日期',
      nameLocation: 'center',
      nameGap: 35
    },
    yAxis: {
      type: 'value',
      name: '涨停数量',
      nameLocation: 'middle',
      nameGap: 40,
      minInterval: 1,
      axisLabel: {
        color: '#666'
      }
    },
    series: data.series.map((s, index) => ({
      name: s.name,
      type: 'line',
      smooth: true,
      data: s.data.map(item => item.value),
      symbol: 'circle',
      symbolSize: 6,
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
    }))
  }

  chartInstance.value.setOption(option, true)
}

const fetchCurveData = async () => {
  try {
    curveLoading.value = true
    const res = await getTrendThemeCurve(
      queryParams.value.date,
      queryParams.value.days,
      curveKeyword.value
    )
    if (res.success && res.data) {
      renderChart(res.data)
    }
  } catch (error) {
    ElMessage.error('获取曲线图数据失败')
    console.error(error)
  } finally {
    curveLoading.value = false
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
  flex-wrap: wrap;
  gap: 4px;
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
