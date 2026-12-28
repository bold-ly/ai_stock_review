<template>
  <div class="seal-fund-page">
    <!-- 顶部工具头 -->
    <header class="page-header">
      <div class="page-header-inner">
        <div class="header-left">
          <h1 class="page-title">封板资金</h1>
          <span class="caliber-pill num" v-if="resolvedTradeDate">
            交易日 {{ resolvedTradeDate }}<template v-if="isDateFallback">（{{ fallbackPillText }}）</template>
          </span>
          <span class="caliber-pill num">
            全市场涨停 {{ totalMarketLimitCount }} 只 · 题材池覆盖 {{ dedupStocks.length }} 只
          </span>
          <span v-if="selectedTheme" class="linked-theme-chip">
            <span>联动题材：{{ selectedTheme }}</span>
            <button
              type="button"
              class="chip-clear"
              aria-label="清除题材联动"
              @click="selectedTheme = ''; selectedThemeDate = ''"
            >
              ✕
            </button>
          </span>
        </div>

        <div class="header-right">
          <span class="ctrl-label">查询日期</span>
          <el-date-picker
            v-model="selectedDate"
            type="date"
            value-format="YYYY-MM-DD"
            format="YYYY-MM-DD"
            size="small"
            :clearable="false"
            class="seal-date-picker"
            placeholder="选择日期"
          />
          <button
            type="button"
            class="header-refresh"
            :class="{ loading: summaryLoading }"
            :disabled="summaryLoading"
            aria-label="刷新数据"
            @click="refreshAllData"
          >
            <el-icon><Refresh /></el-icon>
          </button>
        </div>
      </div>
    </header>

    <!-- 顶部 4+1 浓缩 KPI（1px 精密分隔） -->
    <section class="overview-panel">
      <div class="seal-kpi-grid">
        <!-- 1. 全市场封板总额 -->
        <div class="seal-kpi-cell">
          <div class="kpi-top">
            <span class="kpi-label">全市场封板总额</span>
            <span class="kpi-tag rise num">{{ limitBoardStats.limit_up_count ?? limitUpCount }} 家涨停</span>
          </div>
          <div class="kpi-value rise num">
            {{ summaryLoading ? '--' : `${Number(sealTotal || 0).toFixed(2)}亿` }}
          </div>
          <div class="ladder-mini num">
            <span>首板 {{ limitBoardStats.one_board ?? '--' }}</span>
            <span>2板 {{ limitBoardStats.two_board ?? '--' }}</span>
            <span>3板 {{ limitBoardStats.three_board ?? '--' }}</span>
            <span>高位 {{ limitBoardStats.high_board ?? '--' }}</span>
          </div>
        </div>

        <!-- 2. 全市场炸板率 -->
        <div class="seal-kpi-cell">
          <div class="kpi-top">
            <span class="kpi-label">全市场炸板率</span>
            <span class="kpi-tag num" :class="bombStatus.cls">{{ bombStatus.label }}</span>
          </div>
          <div class="kpi-value num">
            {{ summaryLoading || bombRateDisplay === null ? '--' : `${bombRateDisplay.toFixed(2)}%` }}
          </div>
          <div class="kpi-sub num">
            炸板 {{ limitBoardStats.bomb_count ?? '--' }} 家 · 来源 {{ limitBoardStats.data_source || '东方财富' }}
          </div>
        </div>

        <!-- 3. 连板最高标 -->
        <div class="seal-kpi-cell">
          <div class="kpi-top">
            <span class="kpi-label">市场连板最高标</span>
            <span class="kpi-tag rise num">
              {{ limitBoardStats.max_board_count ? `${limitBoardStats.max_board_count} 连板` : '--' }}
            </span>
          </div>
          <div
            class="kpi-value linkable"
            :title="limitBoardStats.max_board_stock ? '点击打开个股详情' : ''"
            @click="openMaxBoardStock"
          >
            {{ summaryLoading ? '--' : (limitBoardStats.max_board_stock || '--') }}
          </div>
          <div class="kpi-sub num">
            {{
              limitBoardStats.max_board_change != null
                ? `涨幅 +${Number(limitBoardStats.max_board_change).toFixed(2)}% · 点击查看详情`
                : '点击查看标的详情'
            }}
          </div>
        </div>

        <!-- 4. 涨停股主力净额（按股去重） -->
        <div class="seal-kpi-cell">
          <div class="kpi-top">
            <span class="kpi-label">涨停主力净额(去重)</span>
            <span class="kpi-tag accent">按股去重</span>
          </div>
          <div
            class="kpi-value num"
            :class="mainNetTotal != null ? (Number(mainNetTotal) >= 0 ? 'rise' : 'fall') : ''"
          >
            {{ summaryLoading ? '--' : formatYiValue(mainNetTotal) }}
          </div>
          <div class="kpi-sub num">
            覆盖全市场 {{ limitUpCount || '--' }} 只（按股去重）
          </div>
        </div>

        <!-- 5. 最强热点题材（净流入） -->
        <div class="seal-kpi-cell">
          <div class="kpi-top">
            <span class="kpi-label">最强热点(净流入)</span>
            <span class="kpi-tag accent num" v-if="topHotSector">
              {{ topHotSector.avgChange >= 0 ? '+' : '' }}{{ Number(topHotSector.avgChange || 0).toFixed(2) }}%
            </span>
          </div>
          <div
            class="kpi-value linkable"
            :title="topHotSector ? '点击联动过滤下方题材' : ''"
            @click="topHotSector && selectThemeAndFocus(topHotSector.sectorName)"
          >
            {{ summaryLoading ? '--' : (topHotSector?.sectorName || '--') }}
          </div>
          <div class="kpi-sub num">
            {{
              topHotSector
                ? `净流入 ${formatSealMoneyYuan(topHotSector.netMoneyFlow, true)} · 涨停 ${topHotSector.limitUpCount} 家`
                : '点击联动过滤热点题材'
            }}
          </div>
        </div>
      </div>
    </section>

    <!-- 核心双视图工作区 -->
    <section ref="hotPanelRef" class="content-panel hot-panel">
      <div class="panel-header seal-panel-header">
        <div class="panel-heading">
          <h2 class="seal-panel-title">热点题材与全市场封单明细</h2>
          <span class="panel-hint">
            默认折叠，点击题材展开封单明细 · 含封成比、炸板与连板 · 点行看详情
          </span>
        </div>

        <div class="view-actions">
          <div class="seg-group" role="tablist" aria-label="视图切换">
            <button
              type="button"
              class="seg-btn"
              :class="{ active: viewMode === 'accordion' }"
              @click="viewMode = 'accordion'"
            >
              题材聚合视图
            </button>
            <button
              type="button"
              class="seg-btn"
              :class="{ active: viewMode === 'flat' }"
              @click="viewMode = 'flat'"
            >
              全市场封单详表（去重）
            </button>
          </div>
          <button
            v-if="viewMode === 'accordion' && displayGroups.length"
            type="button"
            class="ctrl-btn"
            @click="toggleExpandAll"
          >
            {{ expandAll ? '收起全部' : '展开全部' }}
          </button>
        </div>
      </div>

      <!-- 快捷风控过滤与搜索工具条 -->
      <div class="filter-toolbar">
        <div class="filter-pills">
          <button
            v-for="pill in quickFilterOptions"
            :key="pill.key"
            type="button"
            class="pill-btn"
            :class="{ active: quickFilter === pill.key }"
            @click="quickFilter = pill.key"
          >
            {{ pill.label }}
          </button>
        </div>

        <div class="search-controls">
          <input
            v-model="searchQuery"
            type="text"
            class="ctrl-input"
            placeholder="搜索代码 / 名称 / 题材 / 原因"
          />
          <select v-model="sortBy" class="ctrl-select" aria-label="排序方式">
            <option value="sealAmount_desc">按封板资金 ↓</option>
            <option value="sealRatio_desc">按封成比 ↓</option>
            <option value="boardCount_desc">按连板高度 ↓</option>
            <option value="firstTime_asc">按首封时间 ↑</option>
            <option value="mainNetInflow_desc">按主力净额 ↓</option>
            <option value="openTimes_desc">按炸板次数 ↓</option>
          </select>
        </div>
      </div>

      <!-- 视图 A：题材聚合手风琴 -->
      <div v-if="viewMode === 'accordion'" class="sector-list-wrap">
        <div v-if="displayGroups.length" class="sector-list">
          <article
            v-for="group in displayGroups"
            :key="group.id"
            class="seal-sector-card"
            :class="{
              expanded: isGroupExpanded(group),
              highlighted: selectedTheme && group.name === selectedTheme,
            }"
          >
            <div class="sector-head" @click="toggleSector(group.id)">
              <div class="sector-head-left">
                <span class="rank-badge num" :class="{ top3: group.rankIndex < 3 }">
                  {{ group.rankIndex + 1 }}
                </span>
                <span class="sector-name">{{ group.name }}</span>
                <span class="sector-count num">{{ group.filteredStocks.length }} 只封板</span>
              </div>

              <div class="sector-metrics">
                <div class="sector-metric">
                  <span class="lbl">板块净流</span>
                  <span
                    class="val num"
                    :class="group.netVal > 0 ? 'rise' : group.netVal < 0 ? 'fall' : ''"
                  >
                    {{ group.netDisplay }}
                  </span>
                </div>
                <div class="sector-metric">
                  <span class="lbl">组内封单</span>
                  <span class="val num">{{ formatSealMoneyYuan(group.groupSealSum) }}</span>
                </div>
                <div class="sector-metric">
                  <span class="lbl">均封成比</span>
                  <span class="val num">
                    {{ group.avgRatio === null ? '--' : `${group.avgRatio.toFixed(1)}%` }}
                  </span>
                </div>
                <div class="sector-metric">
                  <span class="lbl">板块涨幅</span>
                  <span
                    class="val num"
                    :class="group.avgChange != null ? (group.avgChange >= 0 ? 'rise' : 'fall') : ''"
                  >
                    {{
                      group.avgChange == null
                        ? '--'
                        : `${group.avgChange > 0 ? '+' : ''}${group.avgChange.toFixed(2)}%`
                    }}
                  </span>
                </div>
                <span class="chev">▶</span>
              </div>
            </div>

            <SealStockTable
              v-if="isGroupExpanded(group)"
              :stocks="group.filteredStocks"
              :pop-map="popMap"
              :sort-by="sortBy"
              :show-themes="false"
              :row-key-prefix="group.id"
              @open-stock="handleOpenStock"
              @change-sort="(val) => (sortBy = val)"
            />
          </article>
        </div>

        <div v-else class="empty-band">
          <p>
            {{
              rawGroups.length
                ? `${resolvedTradeDate || selectedDate} 当前筛选条件或联动题材暂无匹配的独立封板分组。`
                : (fallbackReason === 'pre_market' || isPreMarketToday ? '未开盘暂无数据' : '当前日期暂无封板资金数据')
            }}
          </p>
          <div v-if="rawGroups.length && hasActiveFilters" class="empty-actions">
            <button
              v-if="selectedThemeDate && selectedThemeDate !== (resolvedTradeDate || selectedDate)"
              type="button"
              class="ctrl-btn primary"
              @click="selectedDate = selectedThemeDate"
            >
              切换至 {{ selectedThemeDate }} 查看当日封板
            </button>
            <button type="button" class="ctrl-btn" @click="viewMode = 'flat'">
              切到全市场封单详表
            </button>
            <button type="button" class="ctrl-btn" @click="resetFilters">
              清除筛选条件
            </button>
          </div>
        </div>
      </div>

      <!-- 视图 B：全市场去重封单排行详表 -->
      <div v-else>
        <SealStockTable
          :stocks="flatFilteredStocks"
          :pop-map="popMap"
          :sort-by="sortBy"
          :show-themes="true"
          max-height="540px"
          row-key-prefix="flat"
          @open-stock="handleOpenStock"
          @change-sort="(val) => (sortBy = val)"
        >
          <template #empty>
            <p style="margin: 0 0 10px;">
              {{ resolvedTradeDate || selectedDate }} 当前筛选条件下暂无匹配的封板标的
            </p>
            <div v-if="hasActiveFilters" class="empty-actions">
              <button
                v-if="selectedThemeDate && selectedThemeDate !== (resolvedTradeDate || selectedDate)"
                type="button"
                class="ctrl-btn primary"
                @click="selectedDate = selectedThemeDate"
              >
                切换至 {{ selectedThemeDate }} 查看当日封板
              </button>
              <button type="button" class="ctrl-btn" @click="resetFilters">
                清除筛选条件
              </button>
            </div>
          </template>
        </SealStockTable>
      </div>

      <footer class="seal-summary-footer num">
        <span v-if="viewMode === 'accordion'">
          当前视图：题材聚合手风琴（展示 {{ displayGroups.length }} 个题材 · 含跨题材归属共 {{ accordionTotalStockRows }} 条记录）
        </span>
        <span v-else>
          当前视图：全市场去重详表 · 命中 {{ flatFilteredStocks.length }} 只 · 封单合计 {{ formatSealMoneyYuan(flatSealSum) }} · 主力净额合计 {{ formatSealMoneyYuan(flatNetSum, true) }}
        </span>
        <span class="footer-tip">
          单击任意行打开「个股详情」抽屉（支持 ↑ / ↓ 连续切换）
        </span>
      </footer>
    </section>

    <!-- 10日题材资金轮动 · 双向联动横向矩阵 -->
    <section class="content-panel rotation-panel">
      <div class="panel-header seal-panel-header">
        <div class="panel-heading">
          <h2 class="seal-panel-title">10日题材资金轮动 · 双向联动</h2>
          <span class="panel-hint">
            单击题材格联动筛选并定位上方封板；点击龙头股名或双击题材格查看「个股详情」
          </span>
        </div>

        <label class="meta-filter-label">
          <input v-model="hideMetaBoards" type="checkbox" />
          过滤昨日连板/打板复盘指数标签
        </label>
      </div>

      <div v-if="visibleRotationDays.length" class="rotation-scroll">
        <div class="seal-rotation-grid">
          <div
            v-for="(day, dIdx) in visibleRotationDays"
            :key="day.tradeDate"
            class="rot-day-col"
            :class="{ 'current-day': dIdx === 0 }"
          >
            <div class="rot-day-head">
              <span class="day-title num">
                <el-icon><Calendar /></el-icon>
                {{ day.tradeDate }}
              </span>
              <span class="day-badge num">{{ dIdx === 0 ? '最新' : `T-${dIdx}` }}</span>
            </div>

            <div class="rot-items">
              <div
                v-for="item in day.items"
                :key="`${day.tradeDate}-${item.sectorName}`"
                class="seal-rot-item"
                :class="{
                  active: selectedTheme === item.sectorName,
                  dimmed: selectedTheme && selectedTheme !== item.sectorName,
                }"
                @click="selectThemeAndFocus(item.sectorName, day.tradeDate)"
                @dblclick="openRotationLeader(item, day.items)"
              >
                <div class="rot-item-top">
                  <span class="rot-theme" :title="item.sectorName">{{ item.sectorName }}</span>
                  <span
                    class="rot-flow num"
                    :class="item.netMoneyFlow >= 0 ? 'rise' : 'fall'"
                  >
                    {{ formatSealMoneyYuan(item.netMoneyFlow, true) }}
                  </span>
                </div>
                <div class="rot-item-sub num">
                  <span style="white-space: nowrap;">
                    {{ item.limitUpCount }}涨停 · {{ item.avgChange >= 0 ? '+' : '' }}{{ Number(item.avgChange || 0).toFixed(2) }}%
                  </span>
                  <a
                    v-if="item.leaderStock"
                    href="javascript:void(0)"
                    class="rot-leader"
                    :title="`查看 ${item.leaderStock} 详情`"
                    @click.stop.prevent="openRotationLeader(item, day.items)"
                  >
                    {{ item.leaderStock }}
                  </a>
                </div>
              </div>
              <div v-if="!day.items.length" class="rot-empty">无数据</div>
            </div>
          </div>
        </div>
      </div>
      <div v-else class="empty-band">暂无10日轮动数据</div>
    </section>
  </div>
</template>

<script setup>
import { computed, inject, ref, watch, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Calendar, Refresh } from '@element-plus/icons-vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import { getLimitBoardData } from '@/api/limitBoard'
import { getHotSectors, getSectorDates } from '@/api/hotSectors'
import { getNewsLimitStocks } from '@/api/newsIntel'
import { getAllPopularityRank } from '@/api/popularity'
import { formatDateYMD } from '@/utils/dateDefaults'
import { getBeijingDate } from '@/utils/tradingTime'
import SealStockTable from '@/components/capital/SealStockTable.vue'
import {
  isMetaRotationBoard,
  calcSealRatio,
  formatSealMoneyYuan,
  formatYiValue,
  deduplicateLimitStocks,
  matchesQuickFilter,
  matchesStockSearch,
  matchesLinkedTheme,
  sortSealStocks,
} from '@/utils/sealFundUtils'

function getInitialTradeDate() {
  const d = new Date()
  // 周末默认回退至周五，避免休市日请求自然日
  if (d.getDay() === 6) d.setDate(d.getDate() - 1)
  else if (d.getDay() === 0) d.setDate(d.getDate() - 2)
  return formatDateYMD(d)
}

const openStockDiagnosis = inject('openStockDiagnosis', null)

const hotPanelRef = ref(null)
const selectedDate = ref(getInitialTradeDate())
const resolvedTradeDate = ref('')
const isDateFallback = ref(false)
const fallbackReason = ref('')
const summaryLoading = ref(false)

const isPreMarketToday = computed(() => {
  const bj = getBeijingDate()
  const day = bj.getDay()
  if (day === 0 || day === 6) return false
  const todayStr = formatDateYMD(bj)
  if ((selectedDate.value || '') !== todayStr) return false
  return bj.getHours() * 60 + bj.getMinutes() < 9 * 60 + 25
})

const fallbackPillText = computed(() => {
  if (fallbackReason.value === 'pre_market') return '未开盘，已回落至上一交易日'
  return '所选休市，已回落'
})

const limitBoardStats = ref({})
const rawSectorsList = ref([])
const rawGroups = ref([])
const popMap = ref({})
const rotationDays = ref([])

const limitUpCount = ref(0)
const sealTotal = ref(0)
const mainNetTotal = ref(null)

// 交互状态
const viewMode = ref('accordion')
const quickFilter = ref('all')
const searchQuery = ref('')
const sortBy = ref('sealAmount_desc')
const selectedTheme = ref('')
const selectedThemeDate = ref('')
const hideMetaBoards = ref(true)
const expandAll = ref(false)
const expandedIds = ref(new Set())

const quickFilterOptions = [
  { key: 'all', label: '全部' },
  { key: 'early_solid', label: '秒封(≤09:35无炸)' },
  { key: 'clean', label: '零炸稳封' },
  { key: 'bombed', label: '炸板回封' },
  { key: 'multi', label: '2板及以上' },
  { key: 'high_ratio', label: '高封成比≥30%' },
]

let activeLoadSeq = 0
let activeRotSeq = 0

const sectorMetaMap = computed(() => {
  const map = {}
  for (const s of rawSectorsList.value) {
    if (s?.sectorName) map[s.sectorName] = s
  }
  return map
})

const dedupStocks = computed(() => deduplicateLimitStocks(rawGroups.value))

const totalMarketLimitCount = computed(() => {
  return limitUpCount.value || limitBoardStats.value?.limit_up_count || 0
})

const bombRateDisplay = computed(() => {
  const val = limitBoardStats.value?.bomb_rate
  if (val === null || val === undefined || !Number.isFinite(Number(val))) return null
  return Number(val)
})

const bombStatus = computed(() => {
  const r = bombRateDisplay.value
  if (r === null) return { label: '--', cls: 'warn' }
  if (r < 20) return { label: '承接稳健', cls: 'fall' }
  if (r <= 35) return { label: '分歧适中', cls: 'warn' }
  return { label: '高位分歧', cls: 'rise' }
})

const topHotSector = computed(() => {
  const filtered = rawSectorsList.value.filter(s => !isMetaRotationBoard(s?.sectorName))
  if (!filtered.length) return null
  return [...filtered].sort((a, b) => Number(b.netMoneyFlow || 0) - Number(a.netMoneyFlow || 0))[0]
})

const hasActiveFilters = computed(() => {
  return quickFilter.value !== 'all' || Boolean(searchQuery.value.trim()) || Boolean(selectedTheme.value)
})

const displayGroups = computed(() => {
  const result = []
  rawGroups.value.forEach((group, idx) => {
    const filtered = sortSealStocks(
      (group.stocks || []).filter(
        s =>
          matchesQuickFilter(s, quickFilter.value) &&
          matchesStockSearch(s, searchQuery.value, group.name) &&
          matchesLinkedTheme(s, group.name, selectedTheme.value)
      ),
      sortBy.value
    )

    if (!filtered.length && hasActiveFilters.value) {
      return
    }

    const meta = sectorMetaMap.value[group.name]
    const groupSealSum = filtered.reduce((acc, s) => acc + Number(s.sealAmount || 0), 0)
    const ratios = filtered.map(calcSealRatio).filter(v => v !== null)
    const avgRatio = ratios.length ? ratios.reduce((a, b) => a + b, 0) / ratios.length : null
    const netVal = meta ? Number(meta.netMoneyFlow || 0) : Number(group.netMoneyFlow || 0)
    const netDisplay = meta
      ? formatSealMoneyYuan(meta.netMoneyFlow, true)
      : group.netMoneyFlow
        ? formatYiValue(group.netMoneyFlow)
        : '--'

    result.push({
      ...group,
      rankIndex: idx,
      filteredStocks: filtered,
      groupSealSum,
      avgRatio,
      netVal,
      netDisplay,
      avgChange: meta?.avgChange ?? null,
    })
  })
  return result
})

const accordionTotalStockRows = computed(() =>
  displayGroups.value.reduce((sum, g) => sum + g.filteredStocks.length, 0)
)

const flatFilteredStocks = computed(() => {
  const filtered = dedupStocks.value.filter(
    s =>
      matchesQuickFilter(s, quickFilter.value) &&
      matchesStockSearch(s, searchQuery.value) &&
      matchesLinkedTheme(s, (s.themes || []).join(' '), selectedTheme.value)
  )
  return sortSealStocks(filtered, sortBy.value)
})

const flatSealSum = computed(() =>
  flatFilteredStocks.value.reduce((acc, s) => acc + Number(s.sealAmount || 0), 0)
)

const flatNetSum = computed(() =>
  flatFilteredStocks.value.reduce(
    (acc, s) => acc + (Number.isFinite(Number(s.mainNetInflow)) ? Number(s.mainNetInflow) : 0),
    0
  )
)

const visibleRotationDays = computed(() => {
  return rotationDays.value.map(day => {
    let list = day.sectors || []
    if (hideMetaBoards.value) {
      list = list.filter(s => !isMetaRotationBoard(s?.sectorName))
    }
    const sorted = [...list]
      .sort((a, b) => Number(b.netMoneyFlow || 0) - Number(a.netMoneyFlow || 0))
      .slice(0, 8)
    return {
      tradeDate: day.tradeDate,
      items: sorted,
    }
  })
})

function isGroupExpanded(group) {
  if (expandAll.value) return true
  if (selectedTheme.value && group.name === selectedTheme.value) return true
  return expandedIds.value.has(group.id)
}

function toggleSector(id) {
  expandAll.value = false
  const next = new Set(expandedIds.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  expandedIds.value = next
}

function toggleExpandAll() {
  expandAll.value = !expandAll.value
}

function resetFilters() {
  quickFilter.value = 'all'
  searchQuery.value = ''
  selectedTheme.value = ''
  selectedThemeDate.value = ''
}

function selectThemeAndFocus(themeName, sourceDate = '') {
  if (selectedTheme.value === themeName) {
    selectedTheme.value = ''
    selectedThemeDate.value = ''
  } else {
    selectedTheme.value = themeName
    selectedThemeDate.value = sourceDate || ''
    hotPanelRef.value?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  }
}

function handleOpenStock(stock, contextList = []) {
  if (!stock?.code) {
    ElMessage.info('暂无该标的股票代码')
    return
  }
  openStockDiagnosis?.(
    stock.code,
    stock.name || '',
    (contextList || []).map(item => ({ code: item.code, name: item.name }))
  )
}

function openMaxBoardStock() {
  const targetName = limitBoardStats.value?.max_board_stock
  if (!targetName) return
  const fromDedup = dedupStocks.value.find(s => s.name === targetName)
  if (fromDedup) {
    handleOpenStock(fromDedup, dedupStocks.value)
    return
  }
  const fromSectors = rawSectorsList.value.find(s => s.leaderStock === targetName && s.leaderCode)
  if (fromSectors) {
    handleOpenStock({ code: fromSectors.leaderCode, name: targetName }, dedupStocks.value)
    return
  }
  ElMessage.info(`暂未检索到 ${targetName} 的股票代码`)
}

function openRotationLeader(item, dayItems = []) {
  const name = item?.leaderStock
  if (!name) return
  let code = item.leaderCode
  if (!code) {
    const found = dedupStocks.value.find(s => s.name === name)
    code = found?.code || ''
  }
  if (!code) {
    ElMessage.info(`暂无龙头股「${name}」代码，请先切至对应日期或搜索查看`)
    return
  }
  const ctx = dayItems
    .filter(d => d.leaderCode && d.leaderStock)
    .map(d => ({ code: d.leaderCode, name: d.leaderStock }))
  openStockDiagnosis?.(code, name, ctx.length ? ctx : [{ code, name }])
}

async function loadRotationData(forceRefresh = false) {
  if (!forceRefresh && rotationDays.value.length > 0) {
    return
  }
  const rotSeq = ++activeRotSeq
  try {
    const datesRes = await getSectorDates()
    if (rotSeq !== activeRotSeq) return
    const rawDates = datesRes?.data?.dates || datesRes?.data
    const dates = Array.isArray(rawDates) ? rawDates.slice(0, 10) : []
    if (!dates.length) {
      rotationDays.value = []
      return
    }

    const results = await Promise.allSettled(
      dates.map(d => getHotSectors({ trade_date: d, limit: 600 }))
    )
    if (rotSeq !== activeRotSeq) return

    rotationDays.value = dates.map((dateStr, i) => {
      const res = results[i]
      const sectors =
        res.status === 'fulfilled' && Array.isArray(res.value?.data)
          ? res.value.data.filter(s => (s.limitUpCount ?? 0) > 0)
          : []
      return {
        tradeDate: dateStr,
        sectors,
      }
    })
  } catch {
    // 轮动失败不影响主区展示
  }
}

async function loadAllData(date = null, force = false, silent = false) {
  const seq = ++activeLoadSeq
  if (!silent) summaryLoading.value = true
  const tradeDate = date || selectedDate.value

  try {
    let [limitRes, sectorsRes, limitStocksRes, popularityRes] = await Promise.all([
      getLimitBoardData({ trade_date: tradeDate, force_refresh: force }),
      getHotSectors({ trade_date: tradeDate, limit: 600, refresh: force }),
      getNewsLimitStocks({ trade_date: tradeDate, group_limit: 500, stock_limit: 100, refresh: force }),
      getAllPopularityRank(),
    ])

    if (seq !== activeLoadSeq) return

    const effectiveDate = limitStocksRes?.tradeDate || tradeDate
    const fallbackFlag = Boolean(limitStocksRes?.isFallback) || (Boolean(limitStocksRes?.tradeDate) && limitStocksRes.tradeDate !== tradeDate)
    isDateFallback.value = fallbackFlag
    fallbackReason.value = limitStocksRes?.fallbackReason || ''

    // 若用户所选为周末/节假日且后端自动回落至最近交易日，则补齐同日涨停统计与板块资金，确保全页同口径
    if (fallbackFlag && effectiveDate !== tradeDate) {
      const [alignedLimitRes, alignedSectorsRes] = await Promise.all([
        getLimitBoardData({ trade_date: effectiveDate, force_refresh: false }),
        getHotSectors({ trade_date: effectiveDate, limit: 600, refresh: false }),
      ])
      if (seq !== activeLoadSeq) return
      limitRes = alignedLimitRes
      sectorsRes = alignedSectorsRes
    }

    if (limitRes?.data) {
      limitBoardStats.value = limitRes.data
      sealTotal.value = Number(limitRes.data.seal_amount ?? 0)
    } else {
      limitBoardStats.value = {}
      sealTotal.value = 0
    }

    rawSectorsList.value = Array.isArray(sectorsRes?.data) ? sectorsRes.data : []

    if (limitStocksRes) {
      resolvedTradeDate.value = limitStocksRes.tradeDate || tradeDate
      limitUpCount.value = limitStocksRes.totalCount || 0
      mainNetTotal.value = limitStocksRes.mainNetTotal ?? null
      const groups = Array.isArray(limitStocksRes.groups) ? limitStocksRes.groups : []
      rawGroups.value = groups

      // 默认全部折叠，仅保留当前日期下用户已展开的分组
      const validIds = new Set(groups.map(g => g.id))
      expandedIds.value = new Set([...expandedIds.value].filter(id => validIds.has(id)))
    } else {
      resolvedTradeDate.value = tradeDate
      limitUpCount.value = 0
      mainNetTotal.value = null
      rawGroups.value = []
    }

    const nextPop = {}
    if (Array.isArray(popularityRes?.data?.eastmoney)) {
      for (const item of popularityRes.data.eastmoney) {
        const code = String(item.code || '').trim().padStart(6, '0')
        if (code) nextPop[code] = item
      }
    }
    popMap.value = nextPop

    loadRotationData(force)
  } catch {
    if (seq === activeLoadSeq && !silent) {
      ElMessage.warning('获取封板资金数据失败')
    }
  } finally {
    if (seq === activeLoadSeq && !silent) {
      summaryLoading.value = false
    }
  }
}

async function refreshAllData() {
  await loadAllData(null, true, false)
  ElMessage.success('已从本地数据库刷新数据')
}

watch(selectedDate, (newDate) => {
  if (newDate) loadAllData(newDate, false, false)
})

onMounted(() => {
  loadAllData(selectedDate.value, false, false)
})

useAutoRefresh('CapitalSealFund', (silent = true) => loadAllData(null, false, silent))
</script>

<style scoped lang="scss">
.seal-fund-page {
  --seal-rise: #dc2626;
  --seal-rise-bg: rgba(220, 38, 38, 0.09);
  --seal-rise-border: rgba(220, 38, 38, 0.24);
  --seal-fall: #059669;
  --seal-fall-bg: rgba(5, 150, 105, 0.09);
  --seal-fall-border: rgba(5, 150, 105, 0.24);
  --seal-warn: #d97706;
  --seal-warn-bg: rgba(217, 119, 6, 0.1);
  --seal-warn-border: rgba(217, 119, 6, 0.28);
  --seal-accent: #2563eb;
  --seal-accent-bg: rgba(37, 99, 235, 0.1);
  --seal-accent-border: rgba(37, 99, 235, 0.28);
  --seal-track-bg: #e2e8f0;

  min-height: 100%;
  height: auto;
  padding: 12px 16px 28px;
  background: var(--page-bg-color);
  color: var(--dash-text-label);
  font-family: var(--font-family-sans);
  display: block;

  > * + * {
    margin-top: 12px;
  }
}

:global(html.dark[data-theme='tech']) .seal-fund-page {
  --seal-rise: #f87171;
  --seal-rise-bg: rgba(248, 113, 113, 0.14);
  --seal-rise-border: rgba(248, 113, 113, 0.28);
  --seal-fall: #34d399;
  --seal-fall-bg: rgba(52, 211, 153, 0.14);
  --seal-fall-border: rgba(52, 211, 153, 0.28);
  --seal-warn: #fbbf24;
  --seal-warn-bg: rgba(251, 191, 36, 0.14);
  --seal-warn-border: rgba(251, 191, 36, 0.3);
  --seal-accent: #22d3ee;
  --seal-accent-bg: rgba(34, 211, 238, 0.14);
  --seal-accent-border: rgba(34, 211, 238, 0.3);
  --seal-track-bg: rgba(148, 163, 184, 0.16);
}

.num {
  font-variant-numeric: tabular-nums;
}

.rise {
  color: var(--seal-rise);
}

.fall {
  color: var(--seal-fall);
}

/* ====== 外层卡片（1px 边界，兼容全局 dashboard-theme.scss） ====== */
.page-header,
.overview-panel,
.content-panel {
  border-radius: 8px;
  background: var(--card-bg-color);
  border: var(--dash-panel-border-width, 1px) solid var(--dash-panel-border-color, var(--dash-grid-border));
  box-shadow: var(--dash-panel-shadow);
  overflow: hidden;
  flex-shrink: 0;
}

.page-header-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  flex-wrap: wrap;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.page-title {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
  color: var(--dash-text-label);
}

.caliber-pill {
  font-size: 12px;
  padding: 2px 9px;
  border-radius: 999px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-tab-bg);
  color: var(--dash-text-sub);
}

.linked-theme-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  background: var(--seal-accent-bg);
  border: 1px solid var(--seal-accent-border);
  color: var(--seal-accent);
}

.chip-clear {
  border: none;
  background: transparent;
  color: inherit;
  cursor: pointer;
  font-size: 13px;
  line-height: 1;
  padding: 0 2px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.ctrl-label {
  font-size: 12px;
  color: var(--dash-text-sub);
}

.seal-date-picker {
  width: 138px;
}

.header-refresh {
  width: 28px;
  height: 28px;
  border-radius: 6px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-tab-bg);
  color: var(--dash-text-sub);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  transition: all 0.15s;

  &:hover:not(:disabled) {
    border-color: var(--dash-grid-border-accent);
    color: var(--dash-link);
    background: var(--dash-tab-hover);
  }

  &.loading svg {
    animation: seal-spin 0.9s linear infinite;
  }
}

@keyframes seal-spin {
  to {
    transform: rotate(360deg);
  }
}

/* ====== 顶部 4+1 KPI ====== */
.seal-kpi-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
}

.seal-kpi-cell {
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 5px;
  border-right: 1px solid var(--dash-grid-divider);
  min-width: 0;

  &:last-child {
    border-right: none;
  }
}

.kpi-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.kpi-label {
  font-size: 12px;
  color: var(--dash-text-sub);
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.kpi-tag {
  font-size: 12px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 4px;
  border: 1px solid transparent;
  white-space: nowrap;

  &.rise {
    color: var(--seal-rise);
    background: var(--seal-rise-bg);
    border-color: var(--seal-rise-border);
  }

  &.fall {
    color: var(--seal-fall);
    background: var(--seal-fall-bg);
    border-color: var(--seal-fall-border);
  }

  &.warn {
    color: var(--seal-warn);
    background: var(--seal-warn-bg);
    border-color: var(--seal-warn-border);
  }

  &.accent {
    color: var(--seal-accent);
    background: var(--seal-accent-bg);
    border-color: var(--seal-accent-border);
  }
}

.kpi-value {
  font-size: 21px;
  font-weight: 700;
  color: var(--dash-number);
  line-height: 1.25;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;

  &.rise {
    color: var(--seal-rise);
  }

  &.fall {
    color: var(--seal-fall);
  }

  &.linkable {
    cursor: pointer;

    &:hover {
      color: var(--dash-link);
      text-decoration: underline;
    }
  }
}

.kpi-sub {
  font-size: 12px;
  color: var(--dash-text-code);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.ladder-mini {
  display: flex;
  gap: 5px;
  flex-wrap: wrap;
  font-size: 12px;
  color: var(--dash-text-sub);

  span {
    padding: 0 5px;
    border-radius: 3px;
    background: var(--dash-tab-bg);
    border: 1px solid var(--dash-grid-divider);
  }
}

/* ====== 主内容头部 & 视图切换 ====== */
.seal-panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  flex-wrap: wrap;
}

.panel-heading {
  display: flex;
  align-items: baseline;
  gap: 10px;
  flex-wrap: wrap;
}

.seal-panel-title {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  color: var(--dash-text-label);
}

.panel-hint {
  font-size: 12px;
  color: var(--dash-text-sub);
}

.view-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.seg-group {
  display: inline-flex;
  padding: 2px;
  border-radius: 6px;
  background: var(--dash-tab-bg);
  border: 1px solid var(--dash-grid-border);
  gap: 2px;
}

.seg-btn {
  border: none;
  background: transparent;
  color: var(--dash-text-sub);
  font-family: inherit;
  font-size: 12px;
  font-weight: 500;
  padding: 4px 10px;
  border-radius: 4px;
  cursor: pointer;
  white-space: nowrap;
  transition: background-color 0.15s, color 0.15s;

  &:hover {
    background: var(--dash-tab-hover);
    color: var(--dash-text-label);
  }

  &.active {
    background: var(--card-bg-color);
    color: var(--seal-accent);
    font-weight: 600;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
  }
}

.ctrl-btn {
  border: 1px solid var(--dash-grid-border);
  background: var(--card-bg-color);
  color: var(--dash-text-label);
  font-family: inherit;
  font-size: 12px;
  font-weight: 500;
  padding: 5px 11px;
  border-radius: 6px;
  cursor: pointer;
  white-space: nowrap;
  transition: border-color 0.15s, background-color 0.15s;

  &:hover {
    border-color: var(--dash-grid-border-accent);
    background: var(--dash-tab-hover);
  }

  &.primary {
    border-color: var(--seal-accent-border);
    background: var(--seal-accent-bg);
    color: var(--seal-accent);
    font-weight: 600;
  }
}

/* ====== 筛选工具条 ====== */
.filter-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 10px 16px;
  background: var(--capital-toolbar-bg, var(--dash-tab-bg));
  border-bottom: 1px solid var(--dash-grid-divider);
  flex-wrap: wrap;
}

.filter-pills {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.pill-btn {
  border: 1px solid var(--dash-grid-border);
  background: var(--card-bg-color);
  color: var(--dash-text-sub);
  font-family: inherit;
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 999px;
  cursor: pointer;
  white-space: nowrap;
  transition: all 0.15s;

  &:hover {
    border-color: var(--dash-grid-border-accent);
    color: var(--dash-text-label);
  }

  &.active {
    background: var(--seal-accent-bg);
    border-color: var(--seal-accent-border);
    color: var(--seal-accent);
    font-weight: 600;
  }
}

.search-controls {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.ctrl-input,
.ctrl-select {
  height: 30px;
  padding: 0 10px;
  border: 1px solid var(--dash-grid-border);
  border-radius: 6px;
  background: var(--card-bg-color);
  color: var(--dash-text-label);
  font-family: inherit;
  font-size: 12px;
  outline: none;

  &:focus {
    border-color: var(--dash-control-focus-border);
    box-shadow: var(--dash-control-focus-shadow);
  }
}

.ctrl-input {
  width: 190px;
}

/* ====== 手风琴卡片（内置滚动条承载全市场题材） ====== */
.sector-list-wrap {
  max-height: 520px;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: var(--dash-grid-border-accent) transparent;

  &::-webkit-scrollbar {
    width: 6px;
  }

  &::-webkit-scrollbar-thumb {
    background: var(--dash-grid-border-accent);
    border-radius: 3px;
  }

  &::-webkit-scrollbar-track {
    background: transparent;
  }
}

.sector-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px 16px;
}

.seal-sector-card {
  border: 1px solid var(--dash-grid-border);
  border-radius: 6px;
  background: var(--card-bg-color);
  overflow: hidden;
  transition: border-color 0.15s, box-shadow 0.15s;

  &.expanded {
    border-color: var(--dash-grid-border-accent);
  }

  &.highlighted {
    border-color: var(--seal-accent);
    box-shadow: var(--dash-control-focus-shadow);
  }
}

.sector-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 14px;
  background: var(--dash-tab-bg);
  cursor: pointer;
  user-select: none;
  flex-wrap: wrap;

  &:hover {
    background: var(--dash-tab-hover);
  }
}

.sector-head-left {
  display: flex;
  align-items: center;
  gap: 9px;
  min-width: 0;
}

.rank-badge {
  width: 22px;
  height: 22px;
  border-radius: 5px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 700;
  background: var(--card-bg-color);
  border: 1px solid var(--dash-grid-border);
  color: var(--dash-text-sub);
  flex-shrink: 0;

  &.top3 {
    background: var(--seal-rise-bg);
    border-color: var(--seal-rise-border);
    color: var(--seal-rise);
  }
}

.sector-name {
  font-size: 14px;
  font-weight: 700;
  color: var(--dash-text-label);
}

.sector-count {
  font-size: 12px;
  padding: 1px 7px;
  border-radius: 999px;
  background: var(--card-bg-color);
  border: 1px solid var(--dash-grid-border);
  color: var(--dash-text-sub);
}

.sector-metrics {
  display: flex;
  align-items: center;
  gap: 16px;
  flex-wrap: wrap;
}

.sector-metric {
  display: flex;
  align-items: baseline;
  gap: 5px;
  font-size: 12px;

  .lbl {
    color: var(--dash-text-code);
  }

  .val {
    font-weight: 700;
    color: var(--dash-number);

    &.rise {
      color: var(--seal-rise);
    }

    &.fall {
      color: var(--seal-fall);
    }
  }
}

.chev {
  font-size: 12px;
  color: var(--dash-text-code);
  transition: transform 0.15s, color 0.15s;
}

.seal-sector-card.expanded .chev {
  transform: rotate(90deg);
  color: var(--seal-accent);
}

.seal-summary-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 16px;
  background: var(--dash-tab-bg);
  border-top: 1px solid var(--dash-grid-divider);
  font-size: 12px;
  color: var(--dash-text-sub);
  flex-wrap: wrap;
}

.footer-tip {
  color: var(--dash-text-code);
}

.empty-band {
  padding: 32px 16px;
  text-align: center;
  color: var(--dash-text-sub);
  font-size: 13px;

  p {
    margin: 0 0 10px;
  }
}

.empty-actions {
  display: inline-flex;
  gap: 8px;
  flex-wrap: wrap;
}

/* ====== 10日轮动横向矩阵 ====== */
.meta-filter-label {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: var(--dash-text-sub);
  cursor: pointer;
}

.rotation-scroll {
  width: 100%;
  overflow-x: auto;
  padding: 12px 16px 14px;
}

.seal-rotation-grid {
  display: grid;
  grid-auto-flow: column;
  grid-auto-columns: minmax(162px, 1fr);
  gap: 9px;
  min-width: 920px;
}

.rot-day-col {
  border: 1px solid var(--dash-grid-border);
  border-radius: 6px;
  background: var(--dash-tab-bg);
  overflow: hidden;
  display: flex;
  flex-direction: column;

  &.current-day {
    border-color: var(--seal-accent-border);
  }
}

.rot-day-head {
  padding: 7px 10px;
  border-bottom: 1px solid var(--dash-grid-divider);
  background: var(--card-bg-color);
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 12px;
  font-weight: 700;
}

.day-title {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  color: var(--dash-text-label);
}

.day-badge {
  font-size: 12px;
  font-weight: 500;
  color: var(--dash-text-code);
}

.rot-items {
  padding: 6px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.seal-rot-item {
  padding: 6px 8px;
  border-radius: 5px;
  border: 1px solid transparent;
  background: var(--card-bg-color);
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 2px;
  transition: all 0.12s;

  &:hover {
    border-color: var(--dash-grid-border-accent);
    background: var(--dash-row-hover);
  }

  &.active {
    border-color: var(--seal-accent);
    background: var(--seal-accent-bg);
  }

  &.dimmed {
    opacity: 0.42;
  }
}

.rot-item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.rot-theme {
  font-size: 12px;
  font-weight: 600;
  color: var(--dash-text-label);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.rot-flow {
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
}

.rot-item-sub {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  font-size: 12px;
  color: var(--dash-text-code);
}

.rot-leader {
  color: var(--dash-link);
  text-decoration: none;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;

  &:hover {
    text-decoration: underline;
  }
}

.rot-empty {
  padding: 12px;
  text-align: center;
  font-size: 12px;
  color: var(--dash-text-code);
}

/* ====== 响应式断点 ====== */
@media (max-width: 1120px) {
  .seal-kpi-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }

  .seal-kpi-cell:nth-child(3) {
    border-right: none;
  }

  .seal-kpi-cell:nth-child(1),
  .seal-kpi-cell:nth-child(2),
  .seal-kpi-cell:nth-child(3) {
    border-bottom: 1px solid var(--dash-grid-divider);
  }
}

@media (max-width: 900px) {
  .seal-fund-page {
    padding: 10px 10px 24px;
  }

  .seal-kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .seal-kpi-cell {
    border-bottom: 1px solid var(--dash-grid-divider);

    &:nth-child(even) {
      border-right: none;
    }

    &:nth-child(3) {
      border-right: 1px solid var(--dash-grid-divider);
    }
  }

  .ctrl-input {
    width: 180px;
  }
}
</style>
