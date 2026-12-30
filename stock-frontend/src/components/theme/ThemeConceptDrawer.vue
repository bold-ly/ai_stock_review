<template>
  <el-drawer
    v-model="drawerVisible"
    direction="rtl"
    :size="drawerSize"
    :with-header="false"
    append-to-body
    destroy-on-close
    class="theme-concept-drawer"
    :class="{ 'is-resizing': isResizing }"
  >
    <div class="drawer-resizable-shell">
      <DrawerResizeHandle
        side="right"
        :active="isResizing"
        :value="drawerWidth"
        :min="minWidth"
        :max="maxWidth"
        label="拖拽调整概念详情侧栏宽度"
        @resize-start="startResize"
        @reset="resetWidth"
        @keydown="handleResizeKeydown"
      />
      <div v-if="sector" class="drawer-inner">
      <div class="drawer-head">
        <div class="drawer-title-wrap">
          <h2 class="drawer-title">{{ sector.name || '--' }}</h2>
          <div class="drawer-meta num">
            <span>{{ sector.code || '--' }}</span>
            <span v-if="tradeDate">· {{ tradeDate }}</span>
          </div>
        </div>
        <button class="drawer-close" type="button" aria-label="关闭" @click="drawerVisible = false">
          <el-icon :size="16"><Close /></el-icon>
        </button>
      </div>

      <!-- 多周期涨跌幅 -->
      <section class="drawer-section">
        <h3 class="drawer-section-title">多周期涨跌幅</h3>
        <div class="metric-grid num">
          <div class="metric-box">
            <span class="metric-k">今日</span>
            <strong class="metric-v" :class="valueClass(sector.changePct)">{{ fmtPct(sector.changePct) }}</strong>
          </div>
          <div class="metric-box">
            <span class="metric-k">5日</span>
            <strong class="metric-v" :class="valueClass(sector.fiveDayChange)">{{ fmtPct(sector.fiveDayChange) }}</strong>
          </div>
          <div class="metric-box">
            <span class="metric-k">10日</span>
            <strong class="metric-v" :class="valueClass(sector.tenDayChange)">{{ fmtPct(sector.tenDayChange) }}</strong>
          </div>
        </div>
      </section>

      <!-- 多周期主力净额 -->
      <section class="drawer-section">
        <h3 class="drawer-section-title">多周期主力净额</h3>
        <div class="metric-grid num">
          <div class="metric-box">
            <span class="metric-k">今日</span>
            <strong class="metric-v" :class="valueClass(sector.netMoneyFlow)">{{ fmtFlow(sector.netMoneyFlow) }}</strong>
          </div>
          <div class="metric-box">
            <span class="metric-k">5日</span>
            <strong class="metric-v" :class="valueClass(sector.fiveDayFlow)">{{ fmtFlow(sector.fiveDayFlow) }}</strong>
          </div>
          <div class="metric-box">
            <span class="metric-k">10日</span>
            <strong class="metric-v" :class="valueClass(sector.tenDayFlow)">{{ fmtFlow(sector.tenDayFlow) }}</strong>
          </div>
        </div>
      </section>

      <!-- 宽度与成交 -->
      <section class="drawer-section">
        <h3 class="drawer-section-title">板块宽度与成交</h3>
        <div class="metric-grid num">
          <div class="metric-box">
            <span class="metric-k">上涨</span>
            <strong class="metric-v rise">{{ sector.upCount }} 只</strong>
          </div>
          <div class="metric-box">
            <span class="metric-k">下跌</span>
            <strong class="metric-v fall">{{ sector.downCount }} 只</strong>
          </div>
          <div class="metric-box">
            <span class="metric-k">成交额</span>
            <strong class="metric-v">{{ fmtTurnover(sector.turnover) }}</strong>
          </div>
        </div>
      </section>

      <!-- 代表个股 -->
      <section v-if="leaderItem || laggardItem" class="drawer-section">
        <h3 class="drawer-section-title">代表个股（点击查看个股详情）</h3>
        <div class="rep-list">
          <button
            v-if="leaderItem"
            type="button"
            class="rep-card"
            @click="openStock(leaderItem)"
          >
            <div class="rep-left">
              <span class="role-dot lead">领</span>
              <span class="rep-name">{{ leaderItem.name }}</span>
              <span class="rep-code num">{{ leaderItem.code }}</span>
            </div>
            <strong class="num" :class="valueClass(leaderItem.changePct)">{{ fmtPct(leaderItem.changePct) }}</strong>
          </button>
          <button
            v-if="laggardItem"
            type="button"
            class="rep-card"
            @click="openStock(laggardItem)"
          >
            <div class="rep-left">
              <span class="role-dot lag">跌</span>
              <span class="rep-name">{{ laggardItem.name }}</span>
              <span class="rep-code num">{{ laggardItem.code }}</span>
            </div>
            <strong class="num" :class="valueClass(laggardItem.changePct)">{{ fmtPct(laggardItem.changePct) }}</strong>
          </button>
        </div>
      </section>

      <!-- 成分股列表 -->
      <section class="drawer-section drawer-section--stocks">
        <div class="stocks-head">
          <h3 class="drawer-section-title">成分股明细（{{ stocks.length }} 只）</h3>
          <span class="stocks-hint">点击行打开个股详情</span>
        </div>

        <div class="stocks-table-wrap" v-loading="loading">
          <table class="stocks-table">
            <thead>
              <tr>
                <th class="col-stk">股票</th>
                <th class="right sortable" @click="toggleSort('latestPrice')">
                  最新价 <span class="sort-mark">{{ sortMark('latestPrice') }}</span>
                </th>
                <th class="right sortable" @click="toggleSort('changePct')">
                  涨跌幅 <span class="sort-mark">{{ sortMark('changePct') }}</span>
                </th>
                <th class="right sortable" @click="toggleSort('turnoverRate')">
                  换手率 <span class="sort-mark">{{ sortMark('turnoverRate') }}</span>
                </th>
                <th class="right sortable" @click="toggleSort('circulatingMarketCap')">
                  流通市值 <span class="sort-mark">{{ sortMark('circulatingMarketCap') }}</span>
                </th>
              </tr>
            </thead>
            <tbody>
              <tr v-if="!loading && sortedStocks.length === 0">
                <td colspan="5" class="empty-cell">{{ loadError || '暂无成分股数据' }}</td>
              </tr>
              <tr
                v-for="row in pagedStocks"
                :key="row.code"
                class="stk-row"
                @click="openStock(row)"
              >
                <td>
                  <div class="stk-cell">
                    <span class="stk-name">{{ row.name }}</span>
                    <span class="stk-code num">{{ row.code }}</span>
                  </div>
                </td>
                <td class="right num">{{ fmtPrice(row.latestPrice) }}</td>
                <td class="right num" :class="valueClass(row.changePct)">{{ fmtPct(row.changePct) }}</td>
                <td class="right num muted">{{ fmtRate(row.turnoverRate) }}</td>
                <td class="right num muted">{{ fmtCap(row.circulatingMarketCap) }}</td>
              </tr>
            </tbody>
          </table>
        </div>

        <div v-if="sortedStocks.length > pageSize" class="stocks-pager">
          <el-pagination
            v-model:current-page="currentPage"
            :page-size="pageSize"
            :total="sortedStocks.length"
            layout="total, prev, pager, next"
            size="small"
            background
          />
        </div>
      </section>
      </div>
    </div>
  </el-drawer>
</template>

<script setup>
import { ref, computed, watch, inject } from 'vue'
import { Close } from '@element-plus/icons-vue'
import { getBoardStocks } from '@/api/hotSectors'
import { normalizeStockCode } from '@/utils/stockUtils'
import DrawerResizeHandle from '@/components/DrawerResizeHandle.vue'
import { useResizableDrawer } from '@/composables/useResizableDrawer'

const {
  drawerWidth,
  drawerSize,
  isResizing,
  minWidth,
  maxWidth,
  startResize,
  resetWidth,
  handleResizeKeydown,
} = useResizableDrawer({
  storageKey: 'kepple_drawer_width_theme_concept',
  defaultWidth: 560,
  minWidth: 420,
  maxWidth: 1100,
  maxViewportRatio: 0.92,
  side: 'right',
})

const props = defineProps({
  visible: { type: Boolean, default: false },
  sector: { type: Object, default: null },
  tradeDate: { type: String, default: '' },
})

const emit = defineEmits(['update:visible'])
const openStockDiagnosis = inject('openStockDiagnosis', null)

const drawerVisible = computed({
  get: () => props.visible,
  set: (val) => emit('update:visible', val),
})

const loading = ref(false)
const loadError = ref('')
const stocks = ref([])
const sortKey = ref('changePct')
const sortDir = ref('desc')
const currentPage = ref(1)
const pageSize = 20
let requestSeq = 0

const leaderItem = computed(() => props.sector?.leaderStocks?.[0] || null)
const laggardItem = computed(() => props.sector?.laggardStocks?.[0] || null)

const sortedStocks = computed(() => {
  const list = [...stocks.value]
  const key = sortKey.value
  const dir = sortDir.value === 'asc' ? 1 : -1
  list.sort((a, b) => {
    const va = Number.isFinite(Number(a[key])) ? Number(a[key]) : -Infinity
    const vb = Number.isFinite(Number(b[key])) ? Number(b[key]) : -Infinity
    return (va - vb) * dir
  })
  return list
})

const pagedStocks = computed(() => {
  const start = (currentPage.value - 1) * pageSize
  return sortedStocks.value.slice(start, start + pageSize)
})

function toggleSort(key) {
  if (sortKey.value === key) {
    sortDir.value = sortDir.value === 'desc' ? 'asc' : 'desc'
  } else {
    sortKey.value = key
    sortDir.value = 'desc'
  }
  currentPage.value = 1
}

function sortMark(key) {
  if (sortKey.value !== key) return '↕'
  return sortDir.value === 'desc' ? '↓' : '↑'
}

async function fetchStocks(boardCode) {
  const seq = ++requestSeq
  stocks.value = []
  loadError.value = ''
  currentPage.value = 1
  if (!boardCode) return
  if (window.__PREVIEW_MODE__) {
    loadError.value = '预览模式不请求实时成分股'
    return
  }
  loading.value = true
  try {
    const res = await getBoardStocks(boardCode)
    if (seq !== requestSeq) return
    if (res?.success && Array.isArray(res?.data?.items)) {
      stocks.value = res.data.items.map((item) => ({
        code: item.code || '',
        name: item.name || '',
        latestPrice: item.latestPrice == null ? null : Number(item.latestPrice),
        changePct: item.changePct == null ? null : Number(item.changePct),
        turnoverRate: item.turnoverRate == null ? null : Number(item.turnoverRate),
        circulatingMarketCap: item.circulatingMarketCap == null ? null : Number(item.circulatingMarketCap),
      }))
    } else {
      loadError.value = res?.message || '暂无成分股数据'
    }
  } catch (err) {
    if (seq !== requestSeq) return
    console.error('获取成分股失败:', err)
    loadError.value = '成分股加载失败，请稍后重试'
  } finally {
    if (seq === requestSeq) loading.value = false
  }
}

watch(
  () => [props.visible, props.sector?.code],
  ([vis, code]) => {
    if (vis && code) fetchStocks(code)
    if (!vis) requestSeq += 1
  }
)

function openStock(item) {
  const code = normalizeStockCode(item?.code)
  if (!code || typeof openStockDiagnosis !== 'function') return
  const contextList = sortedStocks.value
    .map((s) => ({ code: normalizeStockCode(s.code), name: s.name }))
    .filter((s) => s.code)
  openStockDiagnosis(code, item?.name || '', contextList)
}

function valueClass(val) {
  const n = Number(val)
  if (!Number.isFinite(n) || n === 0) return 'muted'
  return n > 0 ? 'rise' : 'fall'
}

function fmtPct(val) {
  if (val == null || val === '') return '--'
  const n = Number(val)
  if (!Number.isFinite(n)) return '--'
  return `${n > 0 ? '+' : ''}${n.toFixed(2)}%`
}

function fmtFlow(val) {
  if (val == null || val === '') return '--'
  const n = Number(val)
  if (!Number.isFinite(n)) return '--'
  const yi = n / 1e8
  return `${yi > 0 ? '+' : ''}${yi.toFixed(2)}亿`
}

function fmtTurnover(val) {
  if (val == null || val === '') return '--'
  const n = Number(val)
  if (!Number.isFinite(n) || n < 0) return '--'
  return `${(n / 1e8).toFixed(1)}亿`
}

function fmtPrice(val) {
  if (val == null || !Number.isFinite(Number(val))) return '--'
  return Number(val).toFixed(2)
}

function fmtRate(val) {
  if (val == null || !Number.isFinite(Number(val))) return '--'
  return `${Number(val).toFixed(2)}%`
}

function fmtCap(val) {
  if (val == null || !Number.isFinite(Number(val))) return '--'
  return `${(Number(val) / 1e8).toFixed(1)}亿`
}
</script>

<style scoped>
.drawer-resizable-shell {
  position: relative;
  height: 100%;
  background: var(--card-bg-color);
  container-type: inline-size;
}

.drawer-inner {
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding: 20px 22px 24px 24px;
  height: 100%;
  overflow-y: auto;
  background: var(--card-bg-color);
  color: var(--text-color-primary);
  font-family: var(--font-family-sans);
}

.drawer-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--el-border-color-light);
}

.drawer-title {
  margin: 0;
  font-size: 20px;
  font-weight: 700;
  color: var(--text-color-primary);
}

.drawer-meta {
  margin-top: 4px;
  font-size: 12px;
  color: var(--text-color-secondary);
}

.drawer-close {
  width: 32px;
  height: 32px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  border: 1px solid var(--el-border-color-light);
  background: var(--surface-muted-bg);
  color: var(--text-color-regular);
  cursor: pointer;
  transition: all 0.16s ease;
}

.drawer-close:hover {
  border-color: var(--el-color-primary-light-5);
  color: var(--el-color-primary);
}

.drawer-section-title {
  margin: 0 0 8px;
  font-size: 12px;
  font-weight: 700;
  color: var(--text-color-secondary);
  letter-spacing: 0.03em;
}

.metric-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.metric-box {
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid var(--el-border-color-light);
  background: var(--surface-muted-bg);
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.metric-k {
  font-size: 12px;
  color: var(--text-color-secondary);
}

.metric-v {
  font-size: 16px;
  font-weight: 700;
}

.rep-list {
  display: grid;
  grid-template-columns: 1fr;
  gap: 8px;
}

@container (min-width: 720px) {
  .rep-list {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.rep-card {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  border-radius: 8px;
  border: 1px solid var(--el-border-color-light);
  background: var(--surface-muted-bg);
  color: var(--text-color-primary);
  font-family: inherit;
  font-size: 13px;
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease;
}

.rep-card:hover {
  border-color: var(--el-color-primary-light-5);
  background: var(--surface-hover-bg);
}

.rep-left {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.role-dot {
  width: 18px;
  height: 18px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.role-dot.lead {
  color: var(--color-rise);
  background: color-mix(in srgb, var(--color-rise) 14%, transparent);
}

.role-dot.lag {
  color: var(--color-fall);
  background: color-mix(in srgb, var(--color-fall) 14%, transparent);
}

.rep-name { font-weight: 600; }
.rep-code { font-size: 12px; color: var(--text-color-secondary); }

.drawer-section--stocks {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 220px;
}

.stocks-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.stocks-head .drawer-section-title { margin-bottom: 0; }
.stocks-hint { font-size: 12px; color: var(--text-color-secondary); }

.stocks-table-wrap {
  border: 1px solid var(--el-border-color-light);
  border-radius: 8px;
  overflow-x: auto;
  overflow-y: hidden;
  min-height: 140px;
}

.stocks-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}

.stocks-table th {
  padding: 9px 10px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-color-secondary);
  background: var(--surface-muted-bg);
  border-bottom: 1px solid var(--el-border-color-light);
  text-align: left;
  white-space: nowrap;
}

.stocks-table th.sortable { cursor: pointer; user-select: none; }
.stocks-table th.sortable:hover { color: var(--text-color-primary); }
.sort-mark { font-size: 12px; opacity: 0.7; }

.stocks-table td {
  padding: 9px 10px;
  border-bottom: 1px solid var(--el-border-color-lighter);
}

.stk-row { cursor: pointer; transition: background 0.14s ease; }
.stk-row:hover { background: var(--surface-hover-bg); }
.stk-row:last-child td { border-bottom: none; }

.stk-cell {
  display: flex;
  align-items: baseline;
  gap: 6px;
}

.stk-name { font-weight: 600; color: var(--text-color-primary); }
.stk-code { font-size: 12px; color: var(--text-color-secondary); }

.empty-cell {
  padding: 28px 12px;
  text-align: center;
  color: var(--text-color-secondary);
  font-size: 13px;
}

.stocks-pager {
  margin-top: 12px;
  display: flex;
  justify-content: flex-end;
}

.right { text-align: right; }
.num { font-variant-numeric: tabular-nums; }
.rise { color: var(--color-rise); }
.fall { color: var(--color-fall); }
.muted { color: var(--text-color-secondary); }
</style>

<style>
.theme-concept-drawer .el-drawer__body {
  padding: 0;
  overflow: hidden;
  background: var(--card-bg-color);
}

.theme-concept-drawer.is-resizing {
  transition: none !important;
}
</style>
