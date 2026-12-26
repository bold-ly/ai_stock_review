<template>
  <div class="hot-day-expectation-page" :class="{ 'is-preview': isPreview }">
    <header v-if="!isPreview" class="page-header">
      <div>
        <h1 class="page-title">当日 & 预期热点股</h1>
        <p class="page-sub">未来催化事件 · 当日新闻涨停题材</p>
      </div>
      <div class="header-right">
        <span class="date-flag num">查询日 {{ query.date }}</span>
        <el-date-picker
          v-model="query.date"
          type="date"
          value-format="YYYY-MM-DD"
          format="YYYY-MM-DD"
          :clearable="false"
          :editable="false"
          size="small"
          @change="handleRefresh"
        />
        <div class="segmented" role="group" aria-label="未来事件时间窗">
          <button
            v-for="opt in daysOptions"
            :key="opt.value"
            type="button"
            :class="{ active: daysAhead === opt.value }"
            :title="`查看查询日起${opt.label}内的预期事件`"
            @click="changeDays(opt.value)"
          >{{ opt.label }}</button>
        </div>
        <button type="button" class="icon-btn" :disabled="loading" @click="handleRefresh">↻</button>
      </div>
    </header>

    <section v-if="!isPreview" class="kpi-row">
      <div class="kpi-card">
        <div class="kpi-label">预期事件</div>
        <div class="kpi-value num">{{ expectedRaw.length }}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">最近事件日</div>
        <div class="kpi-value num">{{ nearestEventDate }}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">当日热点个股</div>
        <div class="kpi-value num">{{ dailyStockCount }}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">覆盖题材</div>
        <div class="kpi-value num">{{ dailyGroups.length }}</div>
      </div>
    </section>

    <section v-if="!isPreview" class="toolbar">
      <input v-model.trim="keyword" type="text" placeholder="搜索事件 / 题材 / 股票" />
    </section>

    <section class="panel">
      <div class="panel-header">
        <h3>预期热点</h3>
        <span>共 {{ filteredExpected.length }} 条</span>
      </div>
      <div v-if="expectedError" class="state-box">
        {{ expectedError }}
        <button type="button" class="retry-btn" @click="fetchExpectedData">重试</button>
      </div>
      <div v-else-if="loadingExpected" class="state-box">加载中...</div>
      <div v-else-if="!filteredExpected.length" class="state-box">暂无预期热点</div>
      <div v-else class="event-list">
        <article v-for="item in pagedExpected" :key="`${item.eventDate}-${item.summary}`" class="event-card">
          <div class="event-date num">{{ item.eventDate }}</div>
          <div class="event-body">
            <div class="event-theme">{{ item.relatedTheme }}</div>
            <button type="button" class="event-title" @click="toggleEvent(item)">{{ item.summary }}</button>
            <p v-if="expandedKey === eventKey(item)" class="event-full">{{ item.fullContent || item.summary }}</p>
          </div>
        </article>
      </div>
      <div v-if="filteredExpected.length && !isPreview" class="pager">
        <el-pagination
          v-model:current-page="expectedCurrentPage"
          v-model:page-size="expectedPageSize"
          :page-sizes="[8, 12, 20]"
          :total="filteredExpected.length"
          layout="prev, pager, next, sizes"
          background
        />
      </div>
    </section>

    <section class="panel">
      <div class="panel-header">
        <h3>每日新闻热点个股</h3>
        <span>共 {{ filteredStockCount }} 只 · {{ filteredGroups.length }} 个题材</span>
      </div>
      <div v-if="dailyError" class="state-box">
        {{ dailyError }}
        <button type="button" class="retry-btn" @click="fetchDailyData">重试</button>
      </div>
      <div v-else-if="loadingDaily" class="state-box">加载中...</div>
      <div v-else-if="!filteredGroups.length" class="state-box">暂无当日热点个股</div>
      <div v-else class="group-list">
        <article v-for="group in filteredGroups" :key="group.name" class="group-card">
          <div class="group-head">
            <strong>{{ group.name }}</strong>
            <span class="group-meta">
              <span class="group-flow num" :class="flowClass(group.netMoneyFlow)">题材资金 {{ group.flowText || '--' }}</span>
              <span>{{ group.stocks.length }} 只</span>
            </span>
          </div>
          <div class="stock-grid">
            <button
              v-for="stock in group.stocks"
              :key="`${group.name}-${stock.code}`"
              type="button"
              class="stock-chip"
              @click="openStockDiagnosis?.(stock.code, stock.name)"
            >
              <div class="stock-chip-top">
                <b>{{ stock.name }}</b>
                <span v-if="stock.rank === 1" class="hot">热度第一</span>
              </div>
              <div class="stock-chip-meta num">
                <span>{{ stock.code }}</span>
                <span>¥{{ stock.latestPrice }}</span>
                <span :class="pctClass(stock.changePct)">{{ formatIncrease(stock.changePct) }}</span>
              </div>
              <div class="stock-chip-extra num">
                <span :class="{ rise: stock.boardCount >= 2 }">{{ stock.boardText || '--' }}</span>
                <span>首封 {{ stock.firstTime || '--' }}</span>
                <span>换手 {{ stock.turnover }}</span>
                <span>{{ stock.amountText }}</span>
              </div>
            </button>
          </div>
        </article>
      </div>
    </section>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, inject, watch } from 'vue'
import { getExpectedHotSpots, getDailyNewsHotStocks } from '@/api/hotDayExpectation'
import { getLatestDate } from '@/utils/dateDefaults'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false,
  },
})

const daysOptions = [
  { value: 7, label: '未来7天' },
  { value: 30, label: '未来30天' },
  { value: 60, label: '未来60天' },
]

const query = ref({ date: getLatestDate() })
const daysAhead = ref(60)
const keyword = ref('')
const loadingExpected = ref(false)
const loadingDaily = ref(false)
const expectedError = ref('')
const dailyError = ref('')
const expectedRaw = ref([])
const dailyGroups = ref([])
const expectedCurrentPage = ref(1)
const expectedPageSize = ref(8)
const expandedKey = ref('')

const loading = computed(() => loadingExpected.value || loadingDaily.value)

const eventKey = (item) => `${item.eventDate}-${item.summary}`

const filteredExpected = computed(() => {
  const q = keyword.value.trim().toLowerCase()
  const list = [...expectedRaw.value].sort((a, b) => String(a.eventDate).localeCompare(String(b.eventDate)))
  if (!q) return list
  return list.filter((item) => [item.summary, item.fullContent, item.relatedTheme, item.eventDate]
    .some((v) => String(v || '').toLowerCase().includes(q)))
})

const pagedExpected = computed(() => {
  const start = (expectedCurrentPage.value - 1) * expectedPageSize.value
  return filteredExpected.value.slice(start, start + expectedPageSize.value)
})

const nearestEventDate = computed(() => filteredExpected.value[0]?.eventDate || expectedRaw.value[0]?.eventDate || '--')

const dailyStockCount = computed(() => dailyGroups.value.reduce((sum, g) => sum + (g.stocks?.length || 0), 0))
const filteredStockCount = computed(() => filteredGroups.value.reduce((sum, g) => sum + (g.stocks?.length || 0), 0))

const filteredGroups = computed(() => {
  const q = keyword.value.trim().toLowerCase()
  if (!q) return dailyGroups.value
  return dailyGroups.value
    .map((group) => {
      const nameHit = String(group.name || '').toLowerCase().includes(q)
      const stocks = nameHit
        ? group.stocks
        : (group.stocks || []).filter((s) => [s.name, s.code].some((v) => String(v || '').toLowerCase().includes(q)))
      return { ...group, stocks }
    })
    .filter((group) => group.stocks.length)
})

const fetchExpectedData = async () => {
  loadingExpected.value = true
  expectedError.value = ''
  try {
    const res = await getExpectedHotSpots({ date: query.value.date, daysAhead: daysAhead.value })
    if (res && res.success) {
      expectedRaw.value = res.data || []
      expectedCurrentPage.value = 1
    } else {
      expectedRaw.value = []
      expectedError.value = res?.message || '获取预期热点失败'
    }
  } catch (error) {
    expectedRaw.value = []
    expectedError.value = '获取预期热点失败'
    console.error('获取预期热点失败:', error)
  } finally {
    loadingExpected.value = false
  }
}

const fetchDailyData = async () => {
  loadingDaily.value = true
  dailyError.value = ''
  try {
    const res = await getDailyNewsHotStocks({
      date: query.value.date,
      page: 1,
      pageSize: 100,
    })
    if (res && res.success) {
      dailyGroups.value = res.data.groups || []
    } else {
      dailyGroups.value = []
      dailyError.value = res?.message || '获取每日新闻热点个股失败'
    }
  } catch (error) {
    dailyGroups.value = []
    dailyError.value = '获取每日新闻热点个股失败'
    console.error('获取每日新闻热点个股失败:', error)
  } finally {
    loadingDaily.value = false
  }
}

const handleRefresh = async () => {
  await Promise.all([fetchExpectedData(), fetchDailyData()])
}

const changeDays = (value) => {
  if (daysAhead.value === value) return
  daysAhead.value = value
  fetchExpectedData()
}

const toggleEvent = (item) => {
  const key = eventKey(item)
  expandedKey.value = expandedKey.value === key ? '' : key
}

const pctClass = (val) => {
  const num = Number(val)
  if (num > 0) return 'rise'
  if (num < 0) return 'fall'
  return ''
}

const flowClass = (val) => {
  const num = Number(val)
  if (num > 0) return 'rise'
  if (num < 0) return 'fall'
  return ''
}

const formatIncrease = (val) => {
  if (val == null) return '--'
  const num = Number(val)
  return `${num > 0 ? '+' : ''}${num.toFixed(2)}%`
}

watch(keyword, () => {
  expectedCurrentPage.value = 1
})

onMounted(() => {
  handleRefresh()
})
</script>

<style scoped>
.hot-day-expectation-page {
  padding: 20px 24px 32px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.hot-day-expectation-page > * {
  flex-shrink: 0;
}
.page-header, .kpi-card, .toolbar, .panel {
  background: var(--card-bg-color);
  border: 1px solid var(--dash-grid-border, #e5e9f2);
  border-radius: 12px;
}
.page-header, .toolbar, .panel-header, .pager {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 14px 16px;
  flex-wrap: wrap;
}
.page-title { margin: 0; font-size: 22px; }
.page-sub, .date-flag, .panel-header span { margin: 4px 0 0; color: var(--dash-text-label, #64748b); font-size: 12px; }
.header-right, .segmented { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.icon-btn, .retry-btn, .segmented button, .event-title, .stock-chip {
  cursor: pointer;
}
.icon-btn {
  width: 32px; height: 32px; border-radius: 8px;
  border: 1px solid var(--dash-grid-border, #e5e9f2);
  background: transparent; color: inherit;
}
.kpi-row { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.kpi-card { padding: 12px 14px; }
.kpi-label { font-size: 12px; color: var(--dash-text-label, #64748b); }
.kpi-value { margin-top: 6px; font-size: 22px; font-weight: 800; }
.toolbar input {
  width: 280px; height: 32px; border-radius: 8px; padding: 0 10px;
  border: 1px solid var(--dash-grid-border, #e5e9f2);
  background: var(--dash-box-bg, #f8fafc); color: inherit;
}
.segmented { padding: 3px; border-radius: 8px; background: var(--dash-box-bg, #f8fafc); }
.segmented button {
  border: 0; background: transparent; color: inherit;
  height: 28px; padding: 0 10px; border-radius: 6px; font-size: 12px;
}
.segmented button.active { background: var(--dash-link, #3b71ff); color: #fff; }
.panel-header h3 { margin: 0; font-size: 16px; }
.event-list, .group-list { padding: 0 16px 8px; display: flex; flex-direction: column; gap: 10px; }
.event-card {
  display: grid;
  grid-template-columns: 110px 1fr;
  gap: 12px;
  padding: 12px;
  border-radius: 10px;
  background: var(--dash-box-bg, #f8fafc);
}
.event-date { font-weight: 700; }
.event-theme { font-size: 12px; color: var(--dash-link, #3b71ff); }
.event-title {
  margin-top: 4px; border: 0; background: transparent; color: inherit;
  text-align: left; font-weight: 700; padding: 0;
}
.event-full { margin: 8px 0 0; line-height: 1.6; color: var(--dash-text-label, #64748b); }
.group-card { padding: 12px; border-radius: 10px; background: var(--dash-box-bg, #f8fafc); }
.group-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; margin-bottom: 10px; flex-wrap: wrap; }
.group-meta { display: flex; align-items: center; gap: 10px; font-size: 12px; color: var(--dash-text-label, #64748b); }
.group-flow { font-weight: 700; }
.stock-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 8px; }
.stock-chip {
  text-align: left; border: 1px solid var(--dash-grid-border, #e5e9f2);
  border-radius: 8px; padding: 10px; background: var(--card-bg-color); color: inherit;
}
.stock-chip-top { display: flex; justify-content: space-between; gap: 8px; }
.hot { font-size: 11px; color: #e6a23c; }
.stock-chip-meta, .stock-chip-extra { margin-top: 6px; display: flex; flex-wrap: wrap; gap: 8px; font-size: 12px; color: var(--dash-text-label, #64748b); }
.stock-chip-extra { margin-top: 4px; }
.state-box { padding: 36px 16px; text-align: center; color: var(--dash-text-label, #64748b); }
.retry-btn { margin-left: 8px; border: 0; border-radius: 6px; padding: 4px 10px; background: var(--dash-link, #3b71ff); color: #fff; }
.num { font-variant-numeric: tabular-nums; }
.rise { color: var(--color-rise, #d93025); }
.fall { color: var(--color-fall, #0f9960); }
.hot-day-expectation-page.is-preview { padding: 8px 12px; gap: 10px; }
.hot-day-expectation-page.is-preview .panel-header,
.hot-day-expectation-page.is-preview .event-list,
.hot-day-expectation-page.is-preview .group-list { padding-left: 10px; padding-right: 10px; }
.hot-day-expectation-page.is-preview .event-card,
.hot-day-expectation-page.is-preview .group-card { padding: 8px; }
.hot-day-expectation-page.is-preview .stock-grid { grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); }
@media (max-width: 900px) {
  .kpi-row { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .event-card { grid-template-columns: 1fr; }
}
</style>
