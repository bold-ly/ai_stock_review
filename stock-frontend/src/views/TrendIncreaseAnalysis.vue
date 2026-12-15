<template>
  <div class="trend-increase-page custom-container">
    <!-- 顶部操作栏 -->
    <div class="header-actions page-header">
      <div class="action-left">
        <span class="label field-label">选择日期</span>
        <el-date-picker
          v-model="queryParams.date"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          class="date-picker-single"
          @change="fetchData"
        />

        <template v-if="activeTab === 'curve'">
          <span class="label field-label">天数范围</span>
          <el-input-number
            v-model="queryParams.days"
            :min="5"
            :max="60"
            controls-position="right"
            class="days-input dash-days-input"
            @change="fetchData"
          />
        </template>

        <el-button type="primary" @click="fetchData" class="refresh-btn" :loading="loading">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>

        <el-tag
          v-if="activeTab === 'stats' && fallbackNotice"
          type="warning"
          effect="plain"
          size="small"
          class="fallback-tag"
        >
          {{ fallbackNotice }}
        </el-tag>
      </div>
    </div>

    <!-- 数据面板 -->
    <div class="data-panel">
      <el-tabs v-model="activeTab" @tab-change="handleTabChange">
        <el-tab-pane label="涨停原因统计" name="stats">
          <div class="tab-content" v-loading="loading">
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
                  <span :class="getIncreaseClass(row.avgIncrease)">{{ row.avgIncrease }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="maxIncrease" label="最大涨幅" align="center" width="120" sortable>
                <template #default="{ row }">
                  <span class="val-rise">{{ row.maxIncrease }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="minIncrease" label="最小涨幅" align="center" width="120" sortable>
                <template #default="{ row }">
                  <span class="val-fall">{{ row.minIncrease }}</span>
                </template>
              </el-table-column>
              <el-table-column prop="winRate" label="盈利率" align="center" width="150" sortable>
                <template #default="{ row }">
                  <div class="win-rate-cell">
                    <span class="win-rate-text">{{ row.winRate }}</span>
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
                class="curve-search-input"
                clearable
                @keyup.enter="fetchCurveData"
              >
                <template #suffix>
                  <el-icon class="el-input__icon"><Search /></el-icon>
                </template>
              </el-input>
              <el-button type="primary" class="curve-search-btn" @click="fetchCurveData">搜索</el-button>
            </div>
            <div class="chart-container">
              <div ref="curveChartRef" class="curve-chart"></div>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </div>

    <!-- 个股详情弹窗 -->
    <el-dialog v-model="dialogVisible" :title="dialogTitle" width="840px" destroy-on-close>
      <el-table :data="pagedDialogData" border stripe max-height="520" v-loading="dialogLoading">
        <el-table-column prop="code" label="股票代码" align="center" width="100">
          <template #default="{ row }">
            <a href="javascript:void(0)" class="stock-link" @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)" style="text-decoration: none; cursor: pointer;">{{ row.code }}</a>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="股票名称" align="center" width="120">
          <template #default="{ row }">
            <a href="javascript:void(0)" class="stock-link" @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)" style="text-decoration: none; cursor: pointer;">{{ row.name }}</a>
          </template>
        </el-table-column>
        <el-table-column prop="sector" label="板块名称" align="center" />
        <el-table-column prop="increase" label="涨幅" align="center" sortable>
          <template #default="{ row }">
            <span :class="getIncreaseClass(row.increase)">{{ row.increase }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="maxIncrease" label="最大涨幅" align="center" sortable>
          <template #default="{ row }">
            <span class="val-rise">{{ row.maxIncrease }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="minIncrease" label="最小涨幅" align="center" sortable>
          <template #default="{ row }">
            <span class="val-fall">{{ row.minIncrease }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="volume" label="成交量" align="center" sortable />
      </el-table>
      <div class="dialog-pagination">
        <el-pagination
          v-model:current-page="dialogPage"
          v-model:page-size="dialogPageSize"
          :page-sizes="[10, 20, 50, 100]"
          background
          layout="total, sizes, prev, pager, next"
          :total="dialogData.length"
          @size-change="dialogPage = 1"
        />
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick, shallowRef, onBeforeUnmount, watch, inject } from 'vue'

const openStockDiagnosis = inject('openStockDiagnosis', null)
import { Refresh, Search } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts'
import { getChartTheme, onChartThemeChange } from '@/utils/chartTheme'
import { getTrendReasonStats, getTrendReasonStockDetails, getTrendThemeCurve } from '@/api/trendAnalysis'
import { getLatestDate, DEFAULT_QUERY_DAYS } from '@/utils/dateDefaults'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})

// ===== 状态 =====
const queryParams = ref({ date: getLatestDate(), days: DEFAULT_QUERY_DAYS })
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
const dialogPage = ref(1)
const dialogPageSize = ref(10)
const pagedDialogData = computed(() => {
  const start = (dialogPage.value - 1) * dialogPageSize.value
  return dialogData.value.slice(start, start + dialogPageSize.value)
})

// 曲线图
const curveKeyword = ref('')
const curveLoading = ref(false)
const curveChartRef = ref(null)
const chartInstance = shallowRef(null)
let removeThemeListener = null
let curveDataCache = null
let resizeObserver = null

const handleChartResize = () => {
  chartInstance.value?.resize()
}

// ===== 初始化 =====
onMounted(() => {
  if (!props.isPreview) fetchData()
  removeThemeListener = onChartThemeChange(() => {
    if (curveDataCache) renderChart(curveDataCache)
  })
  window.addEventListener('resize', handleChartResize)
})
onBeforeUnmount(() => {
  removeThemeListener?.()
  resizeObserver?.disconnect()
  window.removeEventListener('resize', handleChartResize)
  if (chartInstance.value) { chartInstance.value.dispose(); chartInstance.value = null }
})

watch(() => queryParams.value.days, () => {
  if (activeTab.value === 'curve') fetchCurveData()
})

const fetchData = () => activeTab.value === 'stats' ? fetchStatsData() : fetchCurveData()

const handleTabChange = (name) => {
  nextTick(async () => {
    if (name === 'curve') {
      await fetchCurveData()
      await nextTick()
      handleChartResize()
    } else {
      fetchStatsData()
    }
  })
}

const effectiveStatsDate = ref('')
const fallbackNotice = ref('')

// ===== 统计表 =====
const fetchStatsData = async () => {
  loading.value = true
  try {
    const res = await getTrendReasonStats(queryParams.value.date)
    if (res.success) {
      dataSource.value = res.data.source || ''
      const actualDate = res.data.tradeDate || queryParams.value.date
      effectiveStatsDate.value = actualDate
      if (res.data.isFallback && actualDate && actualDate !== queryParams.value.date) {
        fallbackNotice.value = `${queryParams.value.date} 暂无数据，已回退展示 ${actualDate} 统计`
      } else {
        fallbackNotice.value = ''
      }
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
  } catch (e) { ElMessage.warning('获取统计数据失败') }
  finally { loading.value = false }
}

function fmtPct(v) { return `${v >= 0 ? '+' : ''}${Number(v).toFixed(2)}%` }

function getWinRatePercent(str) {
  const m = str?.match(/\((\d+(\.\d+)?)%\)/)
  return m ? parseFloat(m[1]) : 0
}

function getIncreaseClass(val) {
  const num = parseFloat(val)
  if (num > 0) return 'val-rise'
  if (num < 0) return 'val-fall'
  return 'val-flat'
}

// ===== 弹窗 =====
const openDetailsDialog = async (row) => {
  dialogTitle.value = `${row._sectorName} - 涨停个股详情 (共${row.limitUpCount}只)`
  dialogPage.value = 1
  dialogData.value = []
  dialogVisible.value = true
  dialogLoading.value = true
  try {
    const res = await getTrendReasonStockDetails(effectiveStatsDate.value || queryParams.value.date, row._sectorName)
    if (res.success) dialogData.value = res.data || []
  } catch (e) { ElMessage.warning('获取详情失败') }
  finally { dialogLoading.value = false }
}

// ===== 曲线图 =====
const renderChart = (data) => {
  if (!curveChartRef.value) return
  if (!chartInstance.value) chartInstance.value = echarts.init(curveChartRef.value)
  if (!resizeObserver) {
    resizeObserver = new ResizeObserver(handleChartResize)
    resizeObserver.observe(curveChartRef.value)
  }
  if (!data.series?.length) {
    const t = getChartTheme()
    chartInstance.value.setOption({
      title: { text: '暂无数据', left: 'center', top: 'center', textStyle: { color: t.subTextColor, fontSize: 16 } },
      grid: { left: 48, right: 24, bottom: 48, top: 36 },
      xAxis: { show: false },
      yAxis: { show: false },
      series: [],
    }, true)
    return
  }
  const t = getChartTheme()
  const colorMap = ['#E6A23C', '#409EFF', '#67C23A', '#F56C6C', '#909399', '#E040FB']
  const dateCount = data.dates?.length || 0
  const rootStyle = typeof document !== 'undefined' ? getComputedStyle(document.documentElement) : null
  const axisLabelColor = rootStyle?.getPropertyValue('--text-color-primary').trim() || t.textColor
  const axisNameColor = rootStyle?.getPropertyValue('--dash-link').trim() || '#409EFF'
  const axisFontSize = 17
  const axisNameFontSize = 18
  chartInstance.value.setOption({
    tooltip: {
      trigger: 'axis',
      confine: true,
      backgroundColor: t.backgroundColor,
      borderColor: t.axisLineColor,
      textStyle: { color: t.textColor, fontSize: 14 },
      formatter: (params) => {
        let h = `<b>${params[0].axisValue}</b><br/>`
        params.forEach(p => {
          const item = data.series[p.seriesIndex]?.data?.[p.dataIndex]
          const extra = item?.label && item.label !== p.seriesName ? ` (${item.label})` : ''
          h += `${p.marker} ${p.seriesName}: ${p.value}只${extra}<br/>`
        })
        return h
      }
    },
    legend: {
      data: data.series.map(s => s.name),
      bottom: 2,
      left: 'center',
      icon: 'circle',
      itemWidth: 12,
      itemHeight: 12,
      itemGap: 24,
      textStyle: { color: t.textColor, fontSize: 15, fontWeight: 600 }
    },
    grid: { left: 80, right: 28, bottom: 62, top: 40, containLabel: true },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: data.dates,
      axisLabel: {
        color: axisLabelColor,
        fontSize: axisFontSize,
        fontWeight: 700,
        rotate: dateCount > 20 ? 40 : 0,
        interval: dateCount > 24 ? 1 : 0,
        margin: 12,
      },
      axisLine: { lineStyle: { color: t.axisLineColor, width: 1.5 } },
      axisTick: { lineStyle: { color: t.axisLineColor } },
      name: '日期',
      nameLocation: 'center',
      nameGap: dateCount > 20 ? 48 : 34,
      nameTextStyle: {
        color: axisNameColor,
        fontSize: axisNameFontSize,
        fontWeight: 700,
      },
    },
    yAxis: {
      type: 'value',
      name: '涨\n停\n数\n量',
      nameLocation: 'middle',
      nameRotate: 0,
      nameGap: 72,
      minInterval: 1,
      axisLabel: {
        color: axisLabelColor,
        fontSize: axisFontSize,
        fontWeight: 700,
        margin: 10,
      },
      axisLine: { show: true, lineStyle: { color: t.axisLineColor, width: 1.5 } },
      axisTick: { show: true, lineStyle: { color: t.axisLineColor } },
      splitLine: { lineStyle: { color: t.splitLineColor, type: 'dashed' } },
      nameTextStyle: {
        color: axisNameColor,
        fontSize: axisNameFontSize,
        fontWeight: 700,
        lineHeight: 22,
        align: 'center',
      },
    },
    series: data.series.map((s, i) => ({
      name: s.name,
      type: 'line',
      smooth: true,
      data: s.data.map(d => d.value),
      symbol: 'circle',
      symbolSize: 7,
      itemStyle: { color: colorMap[i % colorMap.length] },
      lineStyle: { width: 2.5 },
      emphasis: { focus: 'series' },
      label: { show: false },
    }))
  }, true)
  handleChartResize()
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
  } catch (e) { ElMessage.warning('获取曲线图数据失败') }
  finally { curveLoading.value = false }
}
</script>

<style scoped>
.trend-increase-page {
  flex-shrink: 0;
  min-height: auto;
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding: 24px;
  box-sizing: border-box;
  background: var(--page-bg-color);
}

.page-header,
.data-panel {
  flex-shrink: 0;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

.header-actions {
  padding: 18px 22px;
}

.action-left {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 14px;
}

.field-label {
  color: var(--text-color-primary);
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
  white-space: nowrap;
}

.date-picker-single {
  width: 176px;
}

.date-picker-single :deep(.el-input__wrapper) {
  min-height: 46px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  box-shadow: none;
}

.date-picker-single :deep(.el-input__inner) {
  color: var(--text-color-primary);
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
}

.date-picker-single :deep(.el-input__prefix .el-icon) {
  font-size: calc(var(--dash-content) + 2px);
  color: var(--dash-link);
}

.days-input {
  width: 128px;
}

.days-input :deep(.el-input__wrapper) {
  min-height: 46px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  box-shadow: none;
}

.days-input :deep(.el-input__inner) {
  color: var(--text-color-primary);
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
}

.refresh-btn {
  height: 46px;
  border-radius: 23px;
  font-weight: 700;
  font-size: calc(var(--dash-content) + 2px);
  padding: 0 26px;
}

.refresh-btn :deep(.el-icon) {
  font-size: calc(var(--dash-content) + 3px);
}

.hint-text {
  font-size: var(--dash-content);
  color: var(--text-color-primary);
  font-weight: 600;
}

.data-panel {
  padding: 0;
}

.data-panel :deep(.el-tabs__header) {
  margin: 0;
  padding: 0 22px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
  background: var(--card-bg-color);
}

.data-panel :deep(.el-tabs__item) {
  font-size: var(--dash-content);
  font-weight: 700;
  color: var(--dash-text-label);
  height: 56px;
  line-height: 56px;
}

.data-panel :deep(.el-tabs__item.is-active) {
  color: var(--dash-link);
}

.data-panel :deep(.el-tabs__active-bar) {
  background-color: var(--dash-link);
  height: 3px;
}

.tab-content {
  padding: 18px 22px 12px;
}

.curve-toolbar {
  margin-bottom: 14px;
  display: flex;
  align-items: center;
  gap: 12px;
}

.curve-search-input {
  flex: 1;
  min-width: 420px;
  max-width: 640px;
}

.curve-search-input :deep(.el-input__wrapper) {
  min-height: 46px;
  padding: 0 14px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  box-shadow: none;
}

.curve-search-input :deep(.el-input__inner) {
  color: var(--text-color-primary);
  font-size: var(--dash-content);
  font-weight: 600;
}

.curve-search-input :deep(.el-input__inner::placeholder) {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
}

.curve-search-btn {
  height: 46px;
  border-radius: 23px;
  font-weight: 700;
  font-size: calc(var(--dash-content) + 1px);
  padding: 0 26px;
  flex-shrink: 0;
}

.chart-container {
  height: 580px;
  width: 100%;
  border: 2px solid var(--dash-grid-border);
  border-radius: 8px;
  overflow: hidden;
  background: var(--dash-box-bg);
}

.curve-chart {
  width: 100%;
  height: 100%;
}

.reason-name {
  color: var(--dash-link);
  font-weight: 700;
  font-size: calc(var(--dash-content) + 2px);
}

.reason-count {
  font-size: var(--dash-content);
  color: var(--dash-text-label);
  font-weight: 600;
}

.val-rise {
  color: #f56c6c;
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
}

.val-fall {
  color: #67c23a;
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
}

.val-flat {
  color: var(--text-color-primary);
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 700;
}

.win-rate-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  width: 100%;
}

.win-rate-text {
  font-size: calc(var(--dash-content) + 1px);
  font-weight: 700;
  color: var(--text-color-primary);
}

.win-rate-bar {
  width: 80%;
  height: 5px;
  background: var(--dash-grid-border);
  margin-top: 6px;
  border-radius: 2px;
  overflow: hidden;
}

.win-rate-fill {
  height: 100%;
  background: #67c23a;
}

.stats-table {
  --el-table-bg-color: var(--card-bg-color);
  --el-table-tr-bg-color: var(--card-bg-color);
  --el-table-header-bg-color: var(--dash-box-bg);
  --el-table-row-hover-bg-color: var(--dash-box-hover);
  --el-table-border-color: transparent;
  --el-table-text-color: var(--text-color-primary);
  --el-table-header-text-color: var(--text-color-primary);
}

.stats-table :deep(.el-table__header th) {
  background-color: var(--dash-box-bg) !important;
  color: var(--text-color-primary) !important;
  font-weight: 700;
  font-size: calc(var(--dash-content) + 2px);
  height: 60px;
  border-bottom: 3px solid transparent !important;
  border-image: var(--dash-section-header-line) 1 !important;
}

.stats-table :deep(.el-table__body td) {
  font-size: calc(var(--dash-content) + 2px);
  font-weight: 600;
  padding: 16px 12px;
  color: var(--text-color-primary);
  background-color: var(--card-bg-color);
  border-bottom: 1px dashed var(--dash-link) !important;
}

.stats-table :deep(.el-table__body tr:last-child td) {
  border-bottom: none !important;
}

.stats-table :deep(.el-table__body tr:hover > td) {
  background-color: var(--dash-box-hover) !important;
  border-bottom-color: var(--dash-grid-border-accent) !important;
}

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
  color: var(--text-color-primary);
  font-size: calc(var(--dash-content) + 1px);
  font-weight: 600;
  line-height: 1.8;
  word-break: break-all;
  max-width: 100%;
}

.limit-up-link-tag {
  cursor: pointer;
  font-size: var(--dash-content);
  font-weight: 700;
  color: var(--dash-link);
  border-color: var(--dash-link);
}

.reason-cell {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
}

.stock-link {
  color: var(--dash-link);
  font-weight: 700;
  font-size: var(--dash-content);
  cursor: pointer;
}

.stock-link:hover {
  text-decoration: underline;
}

.dialog-pagination {
  margin-top: 20px;
  display: flex;
  justify-content: flex-end;
}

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
