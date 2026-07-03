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
    <div class="data-panel">
      <el-tabs v-model="activeTab" @tab-change="handleTabChange">
        <el-tab-pane label="涨停原因统计" name="stats">
          <div class="tab-content" v-loading="loading">
            <div class="stats-hint">
              统计 {{ queryParams.date }} 各概念板块涨停股数量 | 涨幅/盈利率基于板块全部成分股计算
            </div>
            <el-table
              :data="statsData"
              border
              stripe
              class="stats-table"
              style="width: 100%"
              :row-style="{ height: '80px' }"
            >
              <el-table-column prop="reason" label="涨停原因" min-width="150" align="center" header-align="center">
                <template #default="{ row }">
                  <div class="reason-cell">
                    <div class="reason-name">{{ row.reason }}</div>
                    <div class="reason-count">{{ row.stockCount }}只股票</div>
                  </div>
                </template>
              </el-table-column>
              <el-table-column prop="sectorReason" label="板块原因" min-width="300" header-align="center">
                <template #default="{ row }">
                  <div class="sector-reason-wrapper">
                    <div class="sector-reason-text">{{ row.sectorReason }}</div>
                    <el-tag class="limit-up-link-tag" effect="plain" @click="openDetailsDialog(row)">
                      {{ row.limitUpCount }}只涨停
                    </el-tag>
                  </div>
                </template>
              </el-table-column>
              <el-table-column prop="avgIncrease" label="平均涨幅" align="center" width="120" sortable>
                <template #default="{ row }">
                  <span :style="{ color: parseFloat(row.avgIncrease) > 0 ? '#F56C6C' : parseFloat(row.avgIncrease) < 0 ? '#67C23A' : '#909399', fontSize: '15px', fontWeight: '600' }">
                    {{ row.avgIncrease }}
                  </span>
                </template>
              </el-table-column>
              <el-table-column prop="maxIncrease" label="最大涨幅" align="center" width="120" sortable>
                <template #default="{ row }">
                  <span style="color: #F56C6C; font-size: 15px; font-weight: 600;">{{ row.maxIncrease }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="minIncrease" label="最小涨幅" align="center" width="120" sortable>
                <template #default="{ row }">
                  <span style="color: #67C23A; font-size: 15px; font-weight: 600;">{{ row.minIncrease }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="winRate" label="盈利率" align="center" width="150" sortable>
                <template #default="{ row }">
                  <div style="display: flex; flex-direction: column; align-items: center; justify-content: center; width: 100%; font-size: 14px;">
                    <span>{{ row.winRate }}</span>
                    <div class="win-rate-bar">
                      <div class="win-rate-fill" :style="{ width: getWinRatePercent(row.winRate) + '%' }"></div>
                    </div>
                  </div>
                </template>
              </el-table-column>
              <el-table-column prop="totalVolume" label="总成交量" align="center" width="120" />
            </el-table>
          </div>
        </el-tab-pane>

        <el-tab-pane label="题材曲线图" name="curve">
          <div class="tab-content" v-loading="curveLoading">
            <div class="curve-toolbar">
              <el-input
                v-model="curveKeyword"
                placeholder="输入板块关键词搜索，如：新能源、芯片"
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
            <div class="chart-container">
              <div ref="curveChartRef" class="curve-chart"></div>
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
        <el-table-column prop="increase" label="涨幅" align="center" sortable>
          <template #default="{ row }">
            <span :style="{ color: parseFloat(row.increase) > 0 ? '#F56C6C' : '#67C23A' }">{{ row.increase }}</span>
          </template>
        </el-table-column>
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
          layout="total"
          :total="dialogData.length"
          :page-size="50"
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
import { getChartTheme, onChartThemeChange } from '@/utils/chartTheme'
import { getTrendReasonStats, getTrendReasonStockDetails, getTrendThemeCurve } from '@/api/trendAnalysis'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})

// ===== 状态 =====
const queryParams = ref({ date: new Date().toISOString().slice(0, 10), days: 30 })
const loading = ref(false)
const activeTab = ref('stats')
const dataSource = ref('')

// 统计表
const statsData = ref([])

// 弹窗
const dialogVisible = ref(false)
const dialogLoading = ref(false)
const dialogTitle = ref('')
const dialogData = ref([])

// 曲线图
const curveKeyword = ref('')
const curveLoading = ref(false)
const curveChartRef = ref(null)
const chartInstance = shallowRef(null)
let removeThemeListener = null
let curveDataCache = null

// ===== 初始化 =====
onMounted(() => {
  if (!props.isPreview) fetchData()
  removeThemeListener = onChartThemeChange(() => {
    if (curveDataCache) renderChart(curveDataCache)
  })
})
onBeforeUnmount(() => {
  removeThemeListener?.()
  if (chartInstance.value) { chartInstance.value.dispose(); chartInstance.value = null }
})

const fetchData = () => activeTab.value === 'stats' ? fetchStatsData() : fetchCurveData()

const handleTabChange = (name) => {
  nextTick(() => name === 'curve' ? fetchCurveData() : fetchStatsData())
}

// ===== 统计表 =====
const fetchStatsData = async () => {
  loading.value = true
  try {
    const res = await getTrendReasonStats(queryParams.value.date)
    if (res.success) {
      dataSource.value = res.data.source || ''
      statsData.value = (res.data.items || []).map(item => ({
        reason: item.sector_name,
        stockCount: item.stock_count,
        sectorReason: `涨幅 ${fmtPct(item.change_pct)} | 上涨${item.up_count} | 下跌${item.down_count} | 领涨: ${item.leader_stock}(${fmtPct(item.leader_change)})`,
        limitUpCount: item.limit_up_count,
        avgIncrease: fmtPct(item.change_pct),
        maxIncrease: fmtPct(item.max_increase),
        minIncrease: fmtPct(item.min_increase),
        winRate: `${item.up_count}/${item.stock_count} (${item.win_rate}%)`,
        totalVolume: `${item.total_volume}亿`,
        // 弹窗用
        _sectorName: item.sector_name,
      }))
    }
  } catch (e) { ElMessage.error('获取统计数据失败') }
  finally { loading.value = false }
}

function fmtPct(v) { return `${v >= 0 ? '+' : ''}${Number(v).toFixed(2)}%` }

function getWinRatePercent(str) {
  const m = str?.match(/\((\d+(\.\d+)?)%\)/)
  return m ? parseFloat(m[1]) : 0
}

// ===== 弹窗 =====
const openDetailsDialog = async (row) => {
  dialogTitle.value = `${row._sectorName} - 涨停个股详情 (共${row.limitUpCount}只)`
  dialogVisible.value = true
  dialogLoading.value = true
  try {
    const res = await getTrendReasonStockDetails(queryParams.value.date, row._sectorName)
    if (res.success) dialogData.value = res.data || []
  } catch (e) { ElMessage.error('获取详情失败') }
  finally { dialogLoading.value = false }
}

// ===== 曲线图 =====
const renderChart = (data) => {
  if (!curveChartRef.value) return
  if (!chartInstance.value) chartInstance.value = echarts.init(curveChartRef.value)
  if (!data.series?.length) {
    const t = getChartTheme()
    chartInstance.value.setOption({ title: { text: '暂无数据', left: 'center', top: 'center', textStyle: { color: t.subTextColor } } })
    return
  }
  const t = getChartTheme()
  const colorMap = ['#E6A23C', '#409EFF', '#67C23A', '#F56C6C', '#909399', '#E040FB']
  chartInstance.value.setOption({
    tooltip: {
      trigger: 'axis',
      backgroundColor: t.backgroundColor,
      borderColor: t.axisLineColor,
      textStyle: { color: t.textColor },
      formatter: (params) => {
        let h = `<b>${params[0].axisValue}</b><br/>`
        params.forEach(p => {
          const item = data.series[p.seriesIndex]?.data?.[p.dataIndex]
          h += `${p.marker} ${p.seriesName}: ${p.value}只${item?.label !== p.seriesName ? ' (' + item?.label + ')' : ''}<br/>`
        })
        return h
      }
    },
    legend: { data: data.series.map(s => s.name), bottom: 10, icon: 'circle', textStyle: { color: t.textColor } },
    grid: { left: '3%', right: '4%', bottom: '12%', top: '5%', containLabel: true },
    xAxis: { type: 'category', boundaryGap: false, data: data.dates, axisLabel: { color: t.textColor, rotate: 45 }, axisLine: { lineStyle: { color: t.axisLineColor } }, name: '日期', nameLocation: 'center', nameGap: 35, nameTextStyle: { color: t.textColor } },
    yAxis: { type: 'value', name: '涨停数量', nameLocation: 'middle', nameGap: 40, minInterval: 1, axisLabel: { color: t.textColor }, axisLine: { lineStyle: { color: t.axisLineColor } }, splitLine: { lineStyle: { color: t.splitLineColor, type: 'dashed' } }, nameTextStyle: { color: t.textColor } },
    series: data.series.map((s, i) => ({
      name: s.name, type: 'line', smooth: true, data: s.data.map(d => d.value),
      symbol: 'circle', symbolSize: 6,
      itemStyle: { color: colorMap[i % colorMap.length] },
      lineStyle: { width: 2 },
      label: {
        show: true, position: 'top',
        formatter: (p) => { const item = s.data[p.dataIndex]; return item?.value > 0 ? `{s|${item.label}}` : '' },
        rich: { s: { color: colorMap[i % colorMap.length], borderWidth: 1, borderColor: colorMap[i % colorMap.length], borderRadius: 4, padding: [2, 4], backgroundColor: t.backgroundColor, fontSize: 10 } }
      }
    }))
  }, true)
  chartInstance.value.resize()
}

const fetchCurveData = async () => {
  curveLoading.value = true
  try {
    const res = await getTrendThemeCurve(queryParams.value.date, queryParams.value.days, curveKeyword.value)
    if (res.success && res.data) {
      curveDataCache = res.data
      await nextTick()
      renderChart(res.data)
    }
  } catch (e) { ElMessage.error('获取曲线图数据失败') }
  finally { curveLoading.value = false }
}
</script>

<style scoped>
.trend-increase-page {
  padding-bottom: 20px;
  background: var(--page-bg-color);
  min-height: 100%;
}

.header-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
  background-color: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  padding: 16px 20px;
  border-radius: 8px;
  box-shadow: 0 1px 4px rgba(0,0,0,0.05);
}

.action-left { display: flex; align-items: center; flex-wrap: wrap; gap: 4px; }
.label { font-size: 14px; margin-right: 8px; }
.text-muted { color: var(--text-color-secondary); }
.hint-text { font-size: 13px; color: var(--text-color-secondary); }

.data-panel {
  margin-top: 16px;
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  padding: 20px;
  border-radius: 8px;
}

.stats-hint {
  text-align: right;
  margin-bottom: 10px;
  color: var(--text-color-secondary);
  font-size: 13px;
}

.curve-toolbar {
  margin-bottom: 20px;
  display: flex;
  align-items: center;
}

.chart-container {
  height: 500px;
  width: 100%;
}

.curve-chart {
  width: 100%;
  height: 100%;
  min-height: 500px;
}

.reason-name {
  color: #409EFF;
  font-weight: 700;
  font-size: 15px;
}

.reason-count {
  font-size: 13px;
  color: var(--text-color-secondary);
}

.win-rate-bar {
  width: 80%;
  height: 4px;
  background: var(--border-color-lighter);
  margin-top: 4px;
  border-radius: 2px;
  overflow: hidden;
}

.win-rate-fill {
  height: 100%;
  background: #67C23A;
}

.stats-table {
  --el-table-bg-color: var(--capital-surface-bg);
  --el-table-tr-bg-color: var(--capital-surface-bg);
  --el-table-header-bg-color: var(--dash-box-bg);
  --el-table-row-hover-bg-color: var(--dash-box-hover);
  --el-table-border-color: var(--border-color-lighter);
  --el-table-text-color: var(--text-color-regular);
  --el-table-header-text-color: var(--text-color-primary);
}

.stats-table :deep(.el-table__header th) {
  background-color: var(--dash-box-bg) !important;
  color: var(--text-color-primary) !important;
  font-weight: 700;
  font-size: 14px;
}

.stats-table :deep(.el-table__body td) {
  font-size: 14px;
  padding: 14px 12px;
  color: var(--text-color-regular);
  background-color: var(--capital-surface-bg);
}

.stats-table :deep(.el-table__body tr:hover > td) {
  background-color: var(--dash-box-hover) !important;
}

/* 板块原因单元格 — 内容居中、填满空间 */
.sector-reason-wrapper {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 48px;
  gap: 10px;
  text-align: center;
  width: 100%;
}

.sector-reason-text {
  color: var(--text-color-regular);
  font-size: 14px;
  line-height: 1.8;
  word-break: break-all;
  max-width: 100%;
}

.limit-up-link-tag {
  cursor: pointer;
  font-size: 13px;
}

.reason-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
}

/* 穿透 Element Plus 样式：让单元格内容撑满 */
:deep(.el-table__body td) {
  vertical-align: middle;
}

:deep(.el-table .cell) {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  width: 100%;
  padding: 0 !important;
}
</style>
