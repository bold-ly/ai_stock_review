<template>
  <div class="ls-page">
    <header class="ls-header">
      <div class="ls-title-group">
        <h1>上榜统计</h1>
        <div class="ls-subtitle">龙虎榜机构与游资资金统计 · 板块净买入分布与个股上榜频次</div>
      </div>
      <div class="ls-header-right">
        <el-date-picker
          v-model="currentDate"
          type="date"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          placeholder="选择日期"
          size="small"
          :clearable="false"
          class="ls-date-picker"
          @change="onDateChange"
        />
        <div class="ls-segmented">
          <button
            v-for="option in periodOptions"
            :key="option.value"
            type="button"
            :class="{ active: periodMode === option.value }"
            @click="setPeriod(option.value)"
          >{{ option.label }}</button>
        </div>
        <button
          type="button"
          class="ls-icon-btn"
          :class="{ loading: loadingData }"
          :disabled="loadingData"
          title="刷新并重新统计"
          aria-label="刷新并重新统计"
          @click="fetchData(true)"
        >↻</button>
      </div>
    </header>

    <section class="ls-kpi-row">
      <div class="ls-kpi">
        <div class="ls-kpi-label">机构活跃规模</div>
        <div class="ls-kpi-val num">{{ instTotalText }}<small>亿 · 板块绝对值合计</small></div>
      </div>
      <div class="ls-kpi">
        <div class="ls-kpi-label">游资活跃规模</div>
        <div class="ls-kpi-val num">{{ hotTotalText }}<small>亿 · 板块绝对值合计</small></div>
      </div>
      <div class="ls-kpi">
        <div class="ls-kpi-label">上榜个股</div>
        <div class="ls-kpi-val num">{{ listData.length }}<small>只 · 去重</small></div>
      </div>
      <div class="ls-kpi">
        <div class="ls-kpi-label">上榜频次合计</div>
        <div class="ls-kpi-val num">{{ totalListCount }}<small>次</small></div>
      </div>
    </section>

    <div class="ls-status-bar">
      <span class="ls-status-dot" :class="{ error: hasError }"></span>
      <span>{{ hasError ? `同步异常：${statusMessage}` : statusMessage }}</span>
      <span class="ls-sep">|</span>
      <span>A 股语义：红净买入 / 绿净卖出</span>
      <span class="ls-sep">|</span>
      <span>仅作龙虎榜公开信息归纳与功能展示，不提供任何股票推荐、配置建议或买卖依据</span>
    </div>

    <main class="ls-main-grid">
      <ListedStatCharts
        :data="chartData"
        :loading="loadingData"
        :period-text="periodDisplay"
        :selected-sector="selectedSector"
        @select-sector="setSector"
      />
      <ListedStatTable
        :data="listData"
        :loading="loadingData"
        :period-text="periodDisplay"
        :selected-sector="selectedSector"
        @update:selected-sector="setSector"
      />
    </main>

    <div class="ls-foot-note">
      口径说明：图表金额为亿元，按板块汇总机构 / 游资净买入，正负双向展示；「活跃规模」为板块金额绝对值合计（非净买入合计），与面板「板块净额」口径不同。明细金额为万元，按个股统计上榜次数与买卖次数；点击个股代码或名称可查看个股诊断。点击板块条可联动筛选明细表，再次点击取消。
    </div>
  </div>
</template>

<script setup>
import { computed, ref, onMounted } from 'vue'
import ListedStatCharts from '@/components/capital/ListedStatCharts.vue'
import ListedStatTable from '@/components/capital/ListedStatTable.vue'
import { getLatestDate } from '@/utils/dateDefaults'
import { normalizeChartData } from '@/utils/listedStat'
import request from '@/utils/request'

const periodOptions = [
  { label: '近5日', value: '5' },
  { label: '近10日', value: '10' },
  { label: '近一月', value: '30' },
]

const currentDate = ref(getLatestDate())
const periodMode = ref('5')
const loadingData = ref(false)
const errorMessage = ref('')
const selectedSector = ref('')

const chartData = ref({ instTotal: 0, hotTotal: 0, instData: [], hotData: [] })
const listData = ref([])

const periodDisplay = computed(() => periodOptions.find(item => item.value === periodMode.value)?.label || `近${periodMode.value}日`)
const chart = computed(() => normalizeChartData(chartData.value))
const instTotalText = computed(() => chart.value.instTotal.toFixed(2))
const hotTotalText = computed(() => chart.value.hotTotal.toFixed(2))
const totalListCount = computed(() => listData.value.reduce((sum, row) => sum + (Number(row.listCount) || 0), 0))
const hasError = computed(() => Boolean(errorMessage.value))
const statusMessage = computed(() => {
  if (errorMessage.value) return errorMessage.value
  if (loadingData.value) return '正在同步真实数据...'
  return '数据已同步 · 龙虎榜公开统计'
})

const fetchData = async (force = false) => {
  loadingData.value = true
  errorMessage.value = ''
  try {
    const params = { date: currentDate.value, days: Number(periodMode.value) }
    if (force) params.force_refresh = true
    const [chartRes, listRes] = await Promise.all([
      request.get('/api/v1/capital/listed-stat-charts', { params, _silent: true }).catch(() => null),
      request.get('/api/v1/capital/listed-stat-list', { params, _silent: true }).catch(() => null),
    ])
    const errors = []
    if (chartRes && chartRes.success) {
      chartData.value = chartRes.data
    } else {
      chartData.value = { instTotal: 0, hotTotal: 0, instData: [], hotData: [] }
      errors.push((chartRes && chartRes.message) || '板块分布加载失败')
    }
    if (listRes && listRes.success) {
      listData.value = listRes.data
    } else {
      listData.value = []
      errors.push((listRes && listRes.message) || '上榜明细加载失败')
    }
    errorMessage.value = [...new Set(errors)].join('；')
  } catch (error) {
    errorMessage.value = '上榜统计数据加载失败'
  } finally {
    loadingData.value = false
  }
}

function onDateChange() {
  selectedSector.value = ''
  fetchData()
}
function setPeriod(val) {
  if (periodMode.value === val) return
  periodMode.value = val
  selectedSector.value = ''
  fetchData()
}
function setSector(val) {
  selectedSector.value = val
}

onMounted(() => {
  fetchData()
})
</script>

<style scoped lang="scss">
.ls-page {
  min-height: 100%;
  padding: 14px 20px 18px;
  background: var(--nc-bg);
  color: var(--nc-text);
  font-family: var(--font-family-sans);
  display: flex;
  flex-direction: column;
  gap: 10px;
  box-sizing: border-box;
}
.ls-header { display: flex; justify-content: space-between; align-items: center; gap: 14px; flex-wrap: wrap; }
.ls-title-group h1 { margin: 0; font-size: 20px; font-weight: 600; color: var(--nc-text); }
.ls-subtitle { font-size: 12px; color: var(--nc-muted); margin-top: 2px; }
.ls-header-right { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.ls-date-picker { width: 148px; }
.ls-date-picker :deep(.el-input__wrapper) {
  background-color: var(--nc-panel); box-shadow: 0 0 0 1px var(--nc-border) inset;
}
.ls-date-picker :deep(.el-input__inner) { color: var(--nc-text) !important; font-size: 12px; }
.ls-segmented { display: inline-flex; border: 1px solid var(--nc-border); border-radius: 4px; overflow: hidden; }
.ls-segmented button {
  height: 28px; padding: 0 11px; border: none; border-right: 1px solid var(--nc-border);
  background: var(--nc-panel); color: var(--nc-muted); font-size: 12px; cursor: pointer;
}
.ls-segmented button:last-child { border-right: none; }
.ls-segmented button.active { background: var(--nc-link-bg); color: var(--nc-link); font-weight: 600; }
.ls-icon-btn {
  width: 30px; height: 30px; display: inline-grid; place-items: center; border: 1px solid var(--nc-border);
  border-radius: 4px; background: var(--nc-panel); color: var(--nc-muted); font-size: 15px; cursor: pointer;
}
.ls-icon-btn:hover:not(:disabled) { color: var(--nc-link); background: var(--nc-hover); }
.ls-icon-btn.loading { color: var(--nc-link); }
.ls-icon-btn:disabled { cursor: not-allowed; opacity: .6; }

.ls-kpi-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; }
.ls-kpi { border: 1px solid var(--nc-border); border-radius: 6px; background: var(--nc-panel); padding: 10px 14px; }
.ls-kpi-label { font-size: 12px; color: var(--nc-muted); }
.ls-kpi-val { font-size: 20px; font-weight: 600; margin-top: 2px; color: var(--nc-text); }
.ls-kpi-val small { font-size: 12px; font-weight: 400; color: var(--nc-muted); margin-left: 4px; }
.ls-status-bar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 11px; color: var(--nc-sub); }
.ls-status-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--nc-link); flex: 0 0 auto; }
.ls-status-dot.error { background: var(--nc-rise); }
.ls-sep { color: var(--nc-border); }

.ls-main-grid { display: grid; grid-template-columns: minmax(380px, .76fr) minmax(0, 1.24fr); gap: 12px; align-items: start; }
.ls-foot-note { font-size: 11px; color: var(--nc-sub); line-height: 1.7; }
@media (max-width: 1400px) {
  .ls-main-grid { grid-template-columns: 1fr; }
}
@media (max-width: 1200px) {
  .ls-kpi-row { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 720px) {
  .ls-page { padding: 12px; }
  .ls-kpi-row { grid-template-columns: 1fr; }
}
</style>
