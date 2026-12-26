<template>
  <div class="theme-hot-sector-growth-page">
    <header class="page-header">
      <div>
        <h1 class="page-title">热点板块涨幅数据</h1>
        <p class="page-sub">当日涨停池 · 题材标签 · 封板时间与连板高度</p>
      </div>
      <div class="header-right">
        <span class="date-flag num">共 {{ filteredAll.length }} / {{ allData.length }} 条</span>
        <el-date-picker
          v-model="query.date"
          type="date"
          value-format="YYYY-MM-DD"
          format="YYYY-MM-DD"
          :clearable="false"
          :editable="false"
          :disabled-date="disabledDate"
          size="small"
        />
        <button type="button" class="icon-btn" :disabled="loading" @click="handleRefresh">↻</button>
      </div>
    </header>

    <section class="kpi-row">
      <div class="kpi-card">
        <div class="kpi-label">涨停家数</div>
        <div class="kpi-value rise num">{{ allData.length }}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">连板家数</div>
        <div class="kpi-value num">{{ lianbanCount }}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">最早首封</div>
        <div class="kpi-value num">{{ earliestSeal }}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">平均换手</div>
        <div class="kpi-value num">{{ avgTurnover }}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">覆盖题材</div>
        <div class="kpi-value num">{{ sectorCount }}</div>
      </div>
    </section>

    <section class="toolbar">
      <div class="search-box">
        <input v-model.trim="keyword" type="text" placeholder="搜索股票 / 代码 / 题材 / 解读" />
      </div>
      <div class="segmented">
        <button type="button" :class="{ active: boardFilter === 'all' }" @click="boardFilter = 'all'">全部</button>
        <button type="button" :class="{ active: boardFilter === 'lianban' }" @click="boardFilter = 'lianban'">仅连板</button>
        <button type="button" :class="{ active: boardFilter === 'first' }" @click="boardFilter = 'first'">仅首板</button>
      </div>
      <div class="chip-row">
        <button
          v-for="tag in topSectors"
          :key="tag.name"
          type="button"
          class="chip"
          :class="{ active: selectedSector === tag.name }"
          @click="toggleSector(tag.name)"
        >{{ tag.name }} {{ tag.count }}</button>
      </div>
    </section>

    <section class="table-panel">
      <div class="table-wrap">
        <table class="data-table">
          <thead>
            <tr>
              <th class="col-name" @click="handleSort('stockName')">股票名称</th>
              <th class="col-sector" @click="handleSort('sector')">板块</th>
              <th class="col-explanation">涨停解读</th>
              <th
                v-for="col in numericColumns"
                :key="col.key"
                :class="col.className"
                @click="handleSort(col.key)"
              >
                {{ col.label }}
                <span v-if="sortKey === col.key">{{ sortOrder === 'asc' ? '↑' : '↓' }}</span>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-if="loading && !allData.length">
              <td colspan="10" class="empty-text">数据加载中...</td>
            </tr>
            <tr v-else-if="loadError">
              <td colspan="10" class="empty-text">
                {{ loadError }}
                <button type="button" class="retry-btn" @click="handleRefresh">重试</button>
              </td>
            </tr>
            <tr v-else-if="!dataList.length">
              <td colspan="10" class="empty-text">{{ allData.length ? '没有符合筛选条件的股票' : '暂无数据' }}</td>
            </tr>
            <tr v-for="row in dataList" :key="row.stockCode" class="data-row">
              <td class="cell-name">
                <button type="button" class="stock-link" @click="openStockDiagnosis?.(row.stockCode, row.stockName)">
                  <span>{{ row.stockName }}</span>
                  <span class="stock-code-sub">{{ row.stockCode }}</span>
                </button>
              </td>
              <td class="cell-sector">
                <div class="sector-tags">
                  <button
                    v-for="tag in getSectorTags(row)"
                    :key="`${row.stockCode}-${tag}`"
                    type="button"
                    class="sector-tag"
                    :style="getSectorTagStyle(tag)"
                    @click="toggleSector(tag)"
                  >{{ tag }}</button>
                  <span v-if="!getSectorTags(row).length" class="sector-empty">--</span>
                </div>
              </td>
              <td class="cell-explanation">
                <button
                  v-if="row.explanation && row.explanation !== '--'"
                  type="button"
                  class="explanation-text"
                  :class="{ open: expandedCode === row.stockCode }"
                  @click="toggleExpand(row.stockCode)"
                >{{ row.explanation }}</button>
                <span v-else>--</span>
              </td>
              <td class="cell-price num">¥{{ Number(row.limitPrice || 0).toFixed(2) }}</td>
              <td class="cell-change num" :class="changeClass(row.changePct)">
                <span v-if="parseChangeNum(row.changePct) !== null" class="change-cell-inner">
                  <svg
                    v-if="changeDirection(row.changePct) > 0"
                    class="trend-arrow-svg"
                    viewBox="0 0 24 24"
                    width="15"
                    height="15"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2.4"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    aria-hidden="true"
                  >
                    <polyline points="3 17 9 11 13 15 21 7" />
                    <polyline points="15 7 21 7 21 13" />
                  </svg>
                  <svg
                    v-else-if="changeDirection(row.changePct) < 0"
                    class="trend-arrow-svg"
                    viewBox="0 0 24 24"
                    width="15"
                    height="15"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2.4"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    aria-hidden="true"
                  >
                    <polyline points="3 7 9 13 13 9 21 17" />
                    <polyline points="15 17 21 17 21 11" />
                  </svg>
                  <svg
                    v-else
                    class="trend-arrow-svg"
                    viewBox="0 0 24 24"
                    width="15"
                    height="15"
                    fill="none"
                    stroke="currentColor"
                    stroke-width="2.4"
                    stroke-linecap="round"
                    stroke-linejoin="round"
                    aria-hidden="true"
                  >
                    <line x1="5" y1="12" x2="19" y2="12" />
                  </svg>
                  <span>{{ formatPct(row.changePct) }}</span>
                </span>
                <span v-else>--</span>
              </td>
              <td class="cell-days">{{ row.daysBoards }}</td>
              <td class="cell-consecutive">{{ row.consecutiveBoards }}</td>
              <td class="cell-marketcap num">{{ Number(row.circulatingMarketCap || 0).toFixed(2) }}</td>
              <td class="cell-firstseal num">{{ row.firstSealTime }}</td>
              <td class="cell-turnover num">{{ formatPct(row.turnoverRate) }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="table-pagination">
        <span class="total-text">筛选后 {{ filteredAll.length }} 条</span>
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="filteredAll.length"
          layout="sizes, prev, pager, next, jumper"
          background
          @size-change="handleSizeChange"
        />
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch, inject } from 'vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import { getHotSectorGrowth } from '@/api/themeHotSectorGrowth'
import { getLatestDate } from '@/utils/dateDefaults'

const openStockDiagnosis = inject('openStockDiagnosis', null)
const FETCH_PAGE_SIZE = 500

const SECTOR_TAG_STYLES = [
  { background: 'rgba(59, 113, 255, 0.2)', borderColor: 'rgba(59, 113, 255, 0.45)', color: '#6ea8ff' },
  { background: 'rgba(255, 107, 129, 0.18)', borderColor: 'rgba(255, 107, 129, 0.45)', color: '#ff8fa3' },
  { background: 'rgba(255, 165, 2, 0.18)', borderColor: 'rgba(255, 165, 2, 0.45)', color: '#ffc048' },
  { background: 'rgba(46, 213, 115, 0.18)', borderColor: 'rgba(46, 213, 115, 0.45)', color: '#6ee7a0' },
  { background: 'rgba(165, 94, 234, 0.18)', borderColor: 'rgba(165, 94, 234, 0.45)', color: '#c39bff' },
  { background: 'rgba(72, 219, 251, 0.18)', borderColor: 'rgba(72, 219, 251, 0.45)', color: '#7ee9ff' },
  { background: 'rgba(255, 71, 87, 0.18)', borderColor: 'rgba(255, 71, 87, 0.45)', color: '#ff7b8a' },
  { background: 'rgba(30, 144, 255, 0.18)', borderColor: 'rgba(30, 144, 255, 0.45)', color: '#5eb3ff' },
]

const numericColumns = [
  { key: 'limitPrice', label: '涨停价', className: 'col-price' },
  { key: 'changePct', label: '涨幅', className: 'col-change' },
  { key: 'daysBoards', label: '几天几板', className: 'col-days' },
  { key: 'consecutiveBoards', label: '连板', className: 'col-consecutive' },
  { key: 'circulatingMarketCap', label: '流通市值(亿)', className: 'col-marketcap' },
  { key: 'firstSealTime', label: '首封', className: 'col-firstseal' },
  { key: 'turnoverRate', label: '换手率', className: 'col-turnover' },
]

const query = ref({ date: getLatestDate() })
const loading = ref(false)
const loadError = ref('')
const currentPage = ref(1)
const pageSize = ref(50)
const allData = ref([])
const sortKey = ref('')
const sortOrder = ref('desc')
const keyword = ref('')
const selectedSector = ref('')
const boardFilter = ref('all')
const expandedCode = ref('')

const getSectorTags = (row) => {
  if (Array.isArray(row.sectors) && row.sectors.length) return row.sectors
  if (row.sector && row.sector !== '--') {
    return row.sector.split(/[,，、+]/).map((s) => s.trim()).filter(Boolean)
  }
  return []
}

const parseConsecutive = (val) => {
  const m = String(val || '').match(/(\d+)/)
  return m ? Number(m[1]) : 0
}

const parseChangeNum = (val) => {
  if (val == null || val === '' || val === '--') return null
  const num = Number(String(val).replace('%', '').trim())
  return Number.isFinite(num) ? num : null
}

const changeDirection = (val) => {
  const num = parseChangeNum(val)
  if (num === null) return 0
  const rounded = Number(num.toFixed(2))
  if (rounded === 0) return 0
  return rounded > 0 ? 1 : -1
}

const changeClass = (val) => {
  const dir = changeDirection(val)
  if (dir > 0) return 'rise'
  if (dir < 0) return 'fall'
  return 'flat'
}

const formatPct = (val) => {
  const num = parseChangeNum(val)
  if (num === null) return '--'
  const rounded = Number(num.toFixed(2))
  return `${(rounded === 0 ? 0 : rounded).toFixed(2)}%`
}

const parseSealTime = (val) => {
  if (!val || val === '--') return 0
  const parts = String(val).split(':').map(Number)
  if (parts.length !== 3 || parts.some((n) => Number.isNaN(n))) return 0
  return parts[0] * 3600 + parts[1] * 60 + parts[2]
}

const parseDaysBoards = (val) => {
  if (!val || val === '--') return 0
  const s = String(val)
  const slash = s.match(/(\d+)\/(\d+)/)
  if (slash) return Number(slash[1]) * 100 + Number(slash[2])
  const cn = s.match(/(\d+)天(\d+)板/)
  if (cn) return Number(cn[1]) * 100 + Number(cn[2])
  return 0
}

const lianbanCount = computed(() => allData.value.filter((row) => parseConsecutive(row.consecutiveBoards) >= 2).length)
const earliestSeal = computed(() => {
  const times = allData.value.map((row) => row.firstSealTime).filter((t) => t && t !== '--')
  if (!times.length) return '--'
  return times.slice().sort((a, b) => parseSealTime(a) - parseSealTime(b))[0]
})
const avgTurnover = computed(() => {
  if (!allData.value.length) return '--'
  const sum = allData.value.reduce((acc, row) => acc + (Number(row.turnoverRate) || 0), 0)
  return `${(sum / allData.value.length).toFixed(2)}%`
})
const sectorCount = computed(() => {
  const set = new Set()
  allData.value.forEach((row) => getSectorTags(row).forEach((tag) => set.add(tag)))
  return set.size
})
const topSectors = computed(() => {
  const counter = new Map()
  allData.value.forEach((row) => {
    getSectorTags(row).forEach((tag) => counter.set(tag, (counter.get(tag) || 0) + 1))
  })
  return [...counter.entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, 12)
    .map(([name, count]) => ({ name, count }))
})

const filteredAll = computed(() => {
  const q = keyword.value.trim().toLowerCase()
  return allData.value.filter((row) => {
    if (boardFilter.value === 'lianban' && parseConsecutive(row.consecutiveBoards) < 2) return false
    if (boardFilter.value === 'first' && parseConsecutive(row.consecutiveBoards) !== 1) return false
    if (selectedSector.value && !getSectorTags(row).includes(selectedSector.value)) return false
    if (!q) return true
    const hay = [row.stockName, row.stockCode, row.explanation, row.sector, ...getSectorTags(row)]
      .join(' ')
      .toLowerCase()
    return hay.includes(q)
  })
})

const sortedAllData = computed(() => {
  const list = [...filteredAll.value]
  if (!sortKey.value) return list
  list.sort((a, b) => {
    const cmp = compareRows(a, b, sortKey.value)
    return sortOrder.value === 'asc' ? cmp : -cmp
  })
  return list
})

const dataList = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return sortedAllData.value.slice(start, start + pageSize.value)
})

const fetchData = async (silent = false) => {
  if (!silent) loading.value = true
  loadError.value = ''
  try {
    const res = await getHotSectorGrowth({
      date: query.value.date,
      page: 1,
      pageSize: FETCH_PAGE_SIZE,
    })
    if (res && res.success) {
      allData.value = res.data.items || []
    } else if (!silent) {
      allData.value = []
      loadError.value = res?.message || '获取热点板块涨幅数据失败'
    }
  } catch (error) {
    console.error('获取热点板块涨幅数据失败:', error)
    if (!silent) {
      allData.value = []
      loadError.value = '获取热点板块涨幅数据失败'
    }
  } finally {
    if (!silent) loading.value = false
  }
}

useAutoRefresh('ThemeHotSectorGrowth', fetchData)

const handleRefresh = () => {
  currentPage.value = 1
  fetchData(false)
}

const handleSizeChange = () => {
  currentPage.value = 1
}

const handleSort = (key) => {
  if (sortKey.value === key) sortOrder.value = sortOrder.value === 'asc' ? 'desc' : 'asc'
  else {
    sortKey.value = key
    sortOrder.value = 'desc'
  }
  currentPage.value = 1
}

const toggleSector = (tag) => {
  selectedSector.value = selectedSector.value === tag ? '' : tag
  currentPage.value = 1
}

const toggleExpand = (code) => {
  expandedCode.value = expandedCode.value === code ? '' : code
}

const getSectorColorIndex = (name) => {
  const str = String(name || '').trim()
  let hash = 0
  for (let i = 0; i < str.length; i += 1) hash = (hash * 31 + str.charCodeAt(i)) >>> 0
  return hash % SECTOR_TAG_STYLES.length
}

const getSectorTagStyle = (tagName) => SECTOR_TAG_STYLES[getSectorColorIndex(tagName)]

const getSortValue = (row, key) => {
  switch (key) {
    case 'stockName': return row.stockName || ''
    case 'sector': return getSectorTags(row).join('、')
    case 'limitPrice': return Number(row.limitPrice) || 0
    case 'changePct': return Number(row.changePct) || 0
    case 'daysBoards': return parseDaysBoards(row.daysBoards)
    case 'consecutiveBoards': return parseConsecutive(row.consecutiveBoards)
    case 'circulatingMarketCap': return Number(row.circulatingMarketCap) || 0
    case 'firstSealTime': return parseSealTime(row.firstSealTime)
    case 'turnoverRate': return Number(row.turnoverRate) || 0
    default: return ''
  }
}

const compareRows = (a, b, key) => {
  const va = getSortValue(a, key)
  const vb = getSortValue(b, key)
  if (typeof va === 'number' && typeof vb === 'number') return va - vb
  return String(va).localeCompare(String(vb), 'zh-CN')
}

watch(() => query.value.date, (newVal, oldVal) => {
  if (newVal && newVal !== oldVal) handleRefresh()
})
watch([keyword, selectedSector, boardFilter], () => {
  currentPage.value = 1
})

const disabledDate = (time) => time.getTime() > Date.now()

onMounted(() => {
  fetchData()
})
</script>

<style scoped>
.theme-hot-sector-growth-page {
  padding: 20px 24px 32px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.theme-hot-sector-growth-page > * {
  flex-shrink: 0;
}
.page-header, .kpi-card, .toolbar, .table-panel {
  background: var(--card-bg-color);
  border: 1px solid var(--dash-grid-border, #e5e9f2);
  border-radius: 12px;
}
.page-header, .toolbar, .table-pagination {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  flex-wrap: wrap;
}
.page-title { margin: 0; font-size: 22px; }
.page-sub, .date-flag, .total-text { margin: 4px 0 0; color: var(--dash-text-label, #64748b); font-size: 12px; }
.header-right, .search-box, .segmented, .chip-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.icon-btn, .retry-btn, .chip, .segmented button, .stock-link, .explanation-text, .sector-tag {
  cursor: pointer;
}
.icon-btn {
  width: 32px; height: 32px; border-radius: 8px;
  border: 1px solid var(--dash-grid-border, #e5e9f2);
  background: transparent; color: inherit;
}
.kpi-row { display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 12px; }
.kpi-card { padding: 12px 14px; }
.kpi-label { font-size: 12px; color: var(--dash-text-label, #64748b); }
.kpi-value { margin-top: 6px; font-size: 22px; font-weight: 800; }
.search-box input {
  width: 260px; height: 32px; border-radius: 8px; padding: 0 10px;
  border: 1px solid var(--dash-grid-border, #e5e9f2);
  background: var(--dash-box-bg, #f8fafc); color: inherit;
}
.segmented { padding: 3px; border-radius: 8px; background: var(--dash-box-bg, #f8fafc); }
.segmented button, .chip {
  border: 0; background: transparent; color: inherit;
  height: 28px; padding: 0 10px; border-radius: 6px; font-size: 12px;
}
.segmented button.active, .chip.active { background: var(--dash-link, #3b71ff); color: #fff; }
.chip { border: 1px solid var(--dash-grid-border, #e5e9f2); }
.table-wrap { overflow-x: auto; padding: 0 12px; }
.data-table { width: 100%; min-width: 1040px; border-collapse: collapse; }
.data-table th, .data-table td { padding: 10px 8px; text-align: center; border-bottom: 1px solid var(--dash-grid-border, #e5e9f2); }
.data-table th { cursor: pointer; font-size: 13px; white-space: nowrap; }
.data-table .col-name { min-width: 88px; }
.data-table .col-price, .data-table .col-change, .data-table .col-days, .data-table .col-consecutive, .data-table .col-marketcap, .data-table .col-firstseal, .data-table .col-turnover { white-space: nowrap; }
.stock-link { border: 0; background: transparent; color: var(--dash-link, #3b71ff); display: flex; flex-direction: column; align-items: center; white-space: nowrap; }
.stock-code-sub { color: var(--dash-text-label, #64748b); font-size: 12px; }
.sector-tags { display: flex; flex-wrap: wrap; justify-content: center; gap: 6px; }
.sector-tag { border: 1px solid; border-radius: 6px; padding: 2px 6px; font-size: 12px; }
.explanation-text {
  border: 0; background: transparent; color: inherit; text-align: left;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.explanation-text.open { display: block; }
.empty-text { text-align: center; padding: 36px 0; color: var(--dash-text-label, #64748b); }
.retry-btn { margin-left: 8px; border: 0; border-radius: 6px; padding: 4px 10px; background: var(--dash-link, #3b71ff); color: #fff; }
.num { font-variant-numeric: tabular-nums; }
.change-cell-inner { display: inline-flex; align-items: center; justify-content: center; gap: 4px; line-height: 1.2; font-weight: 700; }
.trend-arrow-svg { display: inline-block; flex-shrink: 0; }
.rise { color: var(--color-rise, #d93025); }
.fall { color: var(--color-fall, #0f9960); }
.flat { color: var(--dash-text-sub, #64748b); }
@media (max-width: 1100px) {
  .kpi-row { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
