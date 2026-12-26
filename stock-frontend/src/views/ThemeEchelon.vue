<template>
  <div class="theme-echelon-page">
    <header class="page-header">
      <div>
        <h1 class="page-title">题材梯队</h1>
        <p class="page-sub">按题材归并今日涨停，并对照昨日梯队 · 点击个股打开诊断</p>
      </div>
      <div class="header-right">
        <span class="date-flag num">查询日 {{ currentDate }}</span>
        <el-date-picker
          v-model="currentDate"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          :clearable="false"
          size="small"
          @change="onDateChange"
        />
        <button type="button" class="icon-btn" :disabled="statsLoading || listLoading" @click="refreshData">↻</button>
      </div>
    </header>

    <section class="kpi-row">
      <div class="kpi-card">
        <div class="kpi-label">今日涨停总数</div>
        <div class="kpi-value rise num">{{ kpiStatsText('limitUpCount') }}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">上涨概念</div>
        <div class="kpi-value num">{{ kpiStatsText('upSectorCount') }}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">活跃题材</div>
        <div class="kpi-value num">{{ kpiStatsText('activeThemeCount') }}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">当前列表题材</div>
        <div class="kpi-value num">{{ listKpiText }}</div>
      </div>
    </section>
    <div v-if="statsError" class="stats-error">{{ statsError }}，列表仍可继续查看</div>

    <section class="toolbar">
      <div class="search-box">
        <input v-model.trim="keyword" type="text" placeholder="搜索题材 / 股票 / 代码" />
        <button v-if="keyword" type="button" class="clear-btn" @click="keyword = ''">×</button>
      </div>
      <div class="legend">
        <span><i class="dot lianban"></i>连板对照</span>
        <span><i class="dot new"></i>今日晋级</span>
        <span><i class="dot yesterday"></i>昨日对照</span>
      </div>
      <span class="hint">{{ searchHint }}</span>
    </section>

    <section class="list-panel" v-loading="listLoading">
      <div v-if="listError" class="state-box">
        <p>{{ listError }}</p>
        <button type="button" class="retry-btn" @click="refreshData">重试</button>
      </div>
      <div v-else-if="!filteredList.length && !listLoading" class="state-box">
        {{ emptyListText }}
      </div>
      <article v-for="sector in filteredList" :key="`${sector.name}-${sectorRank(sector)}`" class="echelon-row">
        <div class="sector-info">
          <div class="sector-rank">{{ sectorRank(sector) }}</div>
          <div>
            <div class="sector-name">{{ sector.name }}</div>
            <div class="sector-counts">
              今日 <b class="rise">{{ sector.todayCount }}</b>
              · 昨日 {{ sector.yesterdayCount }}
              <span class="heat" :class="heatClass(sector)">{{ heatText(sector) }}</span>
            </div>
          </div>
        </div>
        <div class="stocks-scroll-wrapper">
          <div v-for="(pair, idx) in sector.stockPairs" :key="idx" class="stock-col">
            <button
              v-if="pair.today"
              type="button"
              class="stock-card"
              :class="getStockTypeClass(pair.today.type)"
              @click="openStockDiagnosis?.(pair.today.code, pair.today.name)"
            >
              <div class="stock-card-top">
                <strong>{{ pair.today.name }}</strong>
                <span class="stock-badge">{{ pair.today.desc }}</span>
              </div>
              <div class="stock-meta">{{ pair.today.code }}<template v-if="pair.today.time"> · 首封 {{ pair.today.time }}</template></div>
            </button>
            <div v-else class="stock-card-empty">今日无对照</div>
            <button
              v-if="pair.yesterday"
              type="button"
              class="stock-card"
              :class="getStockTypeClass(pair.yesterday.type)"
              @click="openStockDiagnosis?.(pair.yesterday.code, pair.yesterday.name)"
            >
              <div class="stock-card-top">
                <strong>{{ pair.yesterday.name }}</strong>
                <span class="stock-badge">{{ pair.yesterday.desc }}</span>
              </div>
              <div class="stock-meta">{{ pair.yesterday.code }}<template v-if="pair.yesterday.time"> · 首封 {{ pair.yesterday.time }}</template></div>
            </button>
          </div>
        </div>
      </article>
    </section>

    <footer class="footer-pagination">
      <div class="sort-rule">排序规则：同一题材内按首封时间升序，首封相同时按连板数降序排列</div>
      <el-pagination
        v-model:current-page="currentPage"
        v-model:page-size="pageSize"
        :page-sizes="[10, 20, 50, 100]"
        layout="total, sizes, prev, pager, next, jumper"
        :total="totalCount"
        @size-change="handleSizeChange"
        @current-change="handleCurrentChange"
      />
    </footer>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, inject } from 'vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import { getThemeEchelonStats, getThemeEchelonList } from '@/api/themeEchelon'
import { getLatestDate } from '@/utils/dateDefaults'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const currentDate = ref(getLatestDate())
const statsLoading = ref(false)
const listLoading = ref(false)
const statsReady = ref(false)
const listReady = ref(false)
const statsError = ref('')
const listError = ref('')
const keyword = ref('')

const currentPage = ref(1)
const pageSize = ref(50)
const totalCount = ref(0)

const statsData = ref({
  limitUpCount: 0,
  upSectorCount: 0,
  activeThemeCount: 0,
})

const listData = ref([])

const getStockTypeClass = (type) => {
  const classMap = {
    lianban: 'is-lianban',
    new: 'is-new',
    yesterday: 'is-yesterday',
  }
  return classMap[type] || ''
}

const heatText = (sector) => {
  const delta = Number(sector.todayCount || 0) - Number(sector.yesterdayCount || 0)
  if (delta > 0) return '升温'
  if (delta < 0) return '降温'
  return '持平'
}

const heatClass = (sector) => {
  const delta = Number(sector.todayCount || 0) - Number(sector.yesterdayCount || 0)
  if (delta > 0) return 'up'
  if (delta < 0) return 'down'
  return ''
}

const matchStock = (stock, q) => {
  if (!stock) return false
  return [stock.name, stock.code, stock.desc].some((v) => String(v || '').toLowerCase().includes(q))
}

const filteredList = computed(() => {
  const q = keyword.value.trim().toLowerCase()
  if (!q) return listData.value
  return listData.value.filter((sector) => {
    if (String(sector.name || '').toLowerCase().includes(q)) return true
    return (sector.stockPairs || []).some((pair) => matchStock(pair.today, q) || matchStock(pair.yesterday, q))
  })
})

const kpiStatsText = (key) => {
  if (statsError.value || !statsReady.value) return '--'
  return statsData.value[key]
}

const listKpiText = computed(() => {
  if (listError.value || !listReady.value) return '--'
  return totalCount.value
})

const searchHint = computed(() => {
  const q = keyword.value.trim()
  if (!q) return '搜索只过滤当前页，排名保持本页原始位次'
  return `本页 ${listData.value.length} 个题材，搜索命中 ${filteredList.value.length} 个`
})

const emptyListText = computed(() => {
  const q = keyword.value.trim()
  if (q && listData.value.length) return `当前页没有匹配「${q}」的题材或股票，可清空搜索或翻页再试`
  return '当日暂无题材梯队数据'
})

const sectorRank = (sector) => {
  const index = listData.value.indexOf(sector)
  return (currentPage.value - 1) * pageSize.value + (index >= 0 ? index : 0) + 1
}

const fetchStats = async (forceRefresh = false, silent = false) => {
  if (!silent) {
    statsLoading.value = true
    statsReady.value = false
  }
  statsError.value = ''
  try {
    const res = await getThemeEchelonStats(currentDate.value, forceRefresh)
    if (res && res.success && res.data && !Array.isArray(res.data)) {
      statsData.value = res.data
      statsReady.value = true
    } else if (res && res.success) {
      statsData.value = { limitUpCount: 0, upSectorCount: 0, activeThemeCount: 0 }
      statsReady.value = true
    } else {
      statsError.value = res?.message || '统计获取失败'
      statsReady.value = false
    }
  } catch (error) {
    statsError.value = '统计获取失败'
    statsReady.value = false
    console.error('获取题材梯队统计失败:', error)
  } finally {
    if (!silent) statsLoading.value = false
  }
}

const fetchList = async (forceRefresh = false, silent = false) => {
  if (!silent) {
    listLoading.value = true
    listReady.value = false
  }
  listError.value = ''
  try {
    const res = await getThemeEchelonList({
      date: currentDate.value,
      page: currentPage.value,
      pageSize: pageSize.value,
      forceRefresh,
    })
    if (res && res.success) {
      listData.value = res.data.list || []
      totalCount.value = res.data.total || 0
      listReady.value = true
    } else {
      listData.value = []
      totalCount.value = 0
      listError.value = res?.message || '列表获取失败'
      listReady.value = false
    }
  } catch (error) {
    listData.value = []
    listError.value = '列表获取失败'
    listReady.value = false
    console.error('获取题材梯队列表失败:', error)
  } finally {
    if (!silent) listLoading.value = false
  }
}

const fetchData = async (forceRefresh = false, silent = false) => {
  if (!currentDate.value) currentDate.value = getLatestDate()
  await Promise.allSettled([
    fetchStats(forceRefresh, silent),
    fetchList(forceRefresh, silent),
  ])
}

useAutoRefresh('ThemeEchelon', (silent = true) => fetchData(false, silent))

const refreshData = () => fetchData(true, false)

const onDateChange = () => {
  currentPage.value = 1
  fetchData()
}

let lastPageSize = pageSize.value
const handleSizeChange = (val) => {
  if (val === lastPageSize) return
  lastPageSize = val
  pageSize.value = val
  currentPage.value = 1
  fetchList()
}

const handleCurrentChange = (val) => {
  currentPage.value = val
  fetchList()
}

onMounted(() => {
  fetchData()
})
</script>

<style scoped>
.theme-echelon-page {
  padding: 20px 24px 32px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.theme-echelon-page > * {
  flex-shrink: 0;
}

.page-header,
.kpi-card,
.toolbar,
.list-panel,
.footer-pagination {
  background: var(--card-bg-color);
  border: 1px solid var(--dash-grid-border, #e5e9f2);
  border-radius: 12px;
}

.page-header,
.toolbar,
.footer-pagination {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  flex-wrap: wrap;
}

.page-title { margin: 0; font-size: 22px; }
.page-sub, .date-flag, .hint, .sort-rule {
  color: var(--dash-text-label, #64748b);
  font-size: 12px;
}
.page-sub { margin: 4px 0 0; }

.header-right, .legend, .search-box {
  display: flex;
  align-items: center;
  gap: 8px;
}

.icon-btn, .retry-btn, .clear-btn {
  border: 1px solid var(--dash-grid-border, #e5e9f2);
  background: transparent;
  color: inherit;
  cursor: pointer;
}

.icon-btn {
  width: 32px;
  height: 32px;
  border-radius: 8px;
}

.kpi-row {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.stats-error {
  padding: 10px 14px;
  border-radius: 10px;
  border: 1px solid rgba(239, 68, 68, 0.35);
  color: #d93025;
  background: rgba(239, 68, 68, 0.08);
  font-size: 13px;
}

.kpi-card { padding: 12px 14px; }
.kpi-label { font-size: 12px; color: var(--dash-text-label, #64748b); }
.kpi-value { margin-top: 6px; font-size: 24px; font-weight: 800; }

.search-box input {
  width: 240px;
  height: 32px;
  border: 1px solid var(--dash-grid-border, #e5e9f2);
  border-radius: 8px;
  padding: 0 10px;
  background: var(--dash-box-bg, #f8fafc);
  color: inherit;
}

.legend span { font-size: 12px; display: inline-flex; align-items: center; gap: 4px; }
.dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
.dot.lianban { background: #f56c6c; }
.dot.new { background: var(--dash-link, #3b71ff); }
.dot.yesterday { background: #e6a23c; }

.list-panel { overflow: hidden; }
.echelon-row {
  display: flex;
  border-bottom: 1px solid var(--dash-grid-border, #e5e9f2);
}
.sector-info {
  width: 240px;
  flex-shrink: 0;
  display: flex;
  gap: 10px;
  padding: 16px;
  align-items: center;
}
.sector-rank {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--dash-link, #3b71ff);
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
}
.sector-name { font-weight: 700; }
.sector-counts { margin-top: 4px; font-size: 12px; color: var(--dash-text-label, #64748b); }
.heat { margin-left: 6px; }
.heat.up { color: var(--color-rise, #d93025); }
.heat.down { color: var(--color-fall, #0f9960); }

.stocks-scroll-wrapper {
  flex: 1;
  display: flex;
  overflow-x: auto;
}
.stock-col {
  width: 240px;
  flex-shrink: 0;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  border-left: 1px solid var(--dash-grid-border, #e5e9f2);
}
.stock-card {
  width: 100%;
  text-align: left;
  border: 0;
  border-left: 4px solid transparent;
  border-radius: 8px;
  padding: 10px 12px;
  background: var(--dash-box-bg, #f8fafc);
  color: inherit;
  cursor: pointer;
}
.stock-card-top { display: flex; justify-content: space-between; gap: 8px; }
.stock-badge {
  font-size: 12px;
  padding: 2px 6px;
  border-radius: 999px;
  background: rgba(245, 108, 108, 0.12);
  color: #f56c6c;
}
.stock-meta { margin-top: 6px; font-size: 12px; color: var(--dash-text-label, #64748b); }
.stock-card-empty {
  min-height: 58px;
  display: flex;
  align-items: center;
  color: var(--dash-text-label, #64748b);
  font-size: 12px;
}
.is-lianban { border-left-color: #f56c6c; background: rgba(245, 108, 108, 0.1); }
.is-new { border-left-color: var(--dash-link, #3b71ff); background: rgba(59, 113, 255, 0.1); }
.is-yesterday { border-left-color: #e6a23c; background: rgba(230, 162, 60, 0.1); }

.state-box {
  padding: 48px 16px;
  text-align: center;
  color: var(--dash-text-label, #64748b);
}
.retry-btn {
  margin-top: 10px;
  padding: 4px 10px;
  border-radius: 6px;
  background: var(--dash-link, #3b71ff);
  color: #fff;
  border: 0;
}

.num { font-variant-numeric: tabular-nums; }
.rise { color: var(--color-rise, #d93025); }

@media (max-width: 900px) {
  .kpi-row { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .echelon-row { flex-direction: column; }
  .sector-info { width: auto; }
}
</style>
