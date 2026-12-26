<template>
  <div class="lhb-data-tab" :class="{ 'is-preview': isPreview }">
    <!-- 筛选控制区 -->
    <section v-if="!isPreview" class="filter-panel">
      <div class="filter-row">
        <div class="filter-item">
          <span class="ctrl-label">查询模式</span>
          <el-radio-group v-model="dateMode" size="small" @change="handleDateModeChange">
            <el-radio-button value="single">单日</el-radio-button>
            <el-radio-button value="range">多日区间</el-radio-button>
          </el-radio-group>
        </div>

        <div class="filter-item" v-if="dateMode === 'single'">
          <span class="ctrl-label">交易日期</span>
          <el-date-picker
            v-model="singleDate"
            type="date"
            placeholder="选择日期"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            :clearable="false"
            size="small"
            class="lhb-date-picker"
            @change="handleFilterChange"
          />
        </div>

        <div class="filter-item" v-else>
          <span class="ctrl-label">日期区间</span>
          <el-date-picker
            v-model="dateRange"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            :clearable="false"
            size="small"
            style="width: 240px"
            @change="handleFilterChange"
          />
        </div>

        <div class="filter-item">
          <span class="ctrl-label">市场范围</span>
          <el-select v-model="filters.market" size="small" style="width: 115px" @change="handleFilterChange">
            <el-option label="全部市场" value="all" />
            <el-option label="主板(沪深)" value="main" />
            <el-option label="沪市主板" value="sh" />
            <el-option label="深市主板" value="sz" />
            <el-option label="创业板" value="cyb" />
            <el-option label="科创板" value="kcb" />
            <el-option label="北交所" value="bj" />
          </el-select>
        </div>

        <div class="filter-item">
          <span class="ctrl-label">净额方向</span>
          <el-select v-model="filters.direction" size="small" style="width: 105px" @change="handleFilterChange">
            <el-option label="全部" value="all" />
            <el-option label="净买入" value="net_buy" />
            <el-option label="净卖出" value="net_sell" />
          </el-select>
        </div>

        <div class="filter-item">
          <span class="ctrl-label">上榜原因</span>
          <el-select
            v-model="filters.reason"
            size="small"
            clearable
            filterable
            placeholder="全部原因"
            style="width: 200px"
            @change="handleFilterChange"
          >
            <el-option
              v-for="r in availableReasons"
              :key="r"
              :label="r"
              :value="r"
            />
          </el-select>
        </div>

        <div class="filter-item">
          <el-input
            v-model="filters.keyword"
            size="small"
            clearable
            placeholder="搜索代码或简称"
            style="width: 155px"
            @keyup.enter="handleFilterChange"
            @clear="handleFilterChange"
          />
        </div>

        <div class="filter-actions">
          <el-button size="small" type="primary" :loading="loading" @click="handleFilterChange">
            查询
          </el-button>
          <el-button size="small" @click="resetFilters">重置</el-button>
        </div>
      </div>
    </section>

    <LhbStatusBanner
      v-if="!isPreview"
      :status="dataStatus"
      :source="statsMeta.source"
      :date-text="statsMeta.dateText"
      :updated-at="statsMeta.updatedAt"
      :notice="errorMsg || statsMeta.notice"
      :extra-note="statsMeta.formulaNote"
    />

    <!-- 5个统计卡片 -->
    <div class="overview-panel">
      <div class="summary-grid">
        <div
          v-for="(stat, index) in statsCards"
          :key="index"
          class="summary-cell"
        >
          <div class="card-decor" :class="stat.decor"></div>
          <div class="summary-content">
            <div class="summary-label">
              {{ stat.title }}
              <el-tooltip v-if="stat.tip" :content="stat.tip" placement="top">
                <span class="tip-badge">?</span>
              </el-tooltip>
            </div>
            <div class="summary-value" :class="stat.colorClass">
              <span class="stat-num">{{ stat.numText }}</span>
              <span v-if="stat.unitText" class="stat-unit">{{ stat.unitText }}</span>
            </div>
            <div v-if="stat.subText" class="summary-sub">{{ stat.subText }}</div>
          </div>
        </div>
      </div>
    </div>

    <!-- 明细表格 -->
    <section class="content-panel table-panel">
      <div class="panel-header">
        <span class="panel-title">龙虎榜明细</span>
        <span class="panel-hint">
          按(交易日, 股票代码)去重披露 · 点击股票查看个股详情 · 席位详情懒加载
        </span>
      </div>

      <el-alert
        v-if="errorMsg && !isPreview"
        type="error"
        :title="errorMsg"
        show-icon
        :closable="false"
        style="margin: 12px 20px 0"
      >
        <template #default>
          <el-button size="small" type="primary" link @click="refreshAll(false)">重试</el-button>
        </template>
      </el-alert>

      <div class="table-body">
        <LhbSyncedScrollTable :watch-key="`${tableData.length}-${loading}-${isPreview}`">
        <el-table
          :data="tableData"
          style="width: 100%"
          :max-height="isPreview ? 420 : 520"
          :scrollbar-always-on="true"
          v-loading="loading"
          empty-text="暂无符合条件的龙虎榜数据"
          :default-sort="{ prop: 'net_buy_amount', order: 'descending' }"
          @sort-change="handleSortChange"
        >
          <el-table-column prop="id" label="#" width="52" fixed="left" />
          <el-table-column label="股票" width="160" fixed="left">
            <template #default="{ row }">
              <a
                href="javascript:void(0)"
                class="stock-info stock-link"
                @click.prevent.stop="openStockDiagnosis?.(row.stockCode, row.stockName)"
              >
                <span class="stock-name">{{ row.stockName }}</span>
                <span class="stock-code">{{ row.stockCode }}</span>
              </a>
            </template>
          </el-table-column>

          <el-table-column
            v-if="!isPreview"
            prop="trade_date"
            label="上榜日期"
            width="106"
            sortable="custom"
          >
            <template #default="{ row }">{{ row.tradeDate || '—' }}</template>
          </el-table-column>

          <el-table-column
            v-if="!isPreview"
            prop="close_price"
            label="收盘价"
            width="84"
            align="right"
            sortable="custom"
          >
            <template #default="{ row }">{{ formatPrice(row.closePrice) }}</template>
          </el-table-column>

          <el-table-column
            v-if="!isPreview"
            prop="change_pct"
            label="涨跌幅"
            width="92"
            align="right"
            sortable="custom"
          >
            <template #default="{ row }">
              <span :class="getDirectionColorClass(row.changePct)">
                {{ formatPct(row.changePct) }}
              </span>
            </template>
          </el-table-column>

          <el-table-column
            v-if="!isPreview"
            prop="turnover_rate"
            label="换手率"
            width="88"
            align="right"
            sortable="custom"
          >
            <template #default="{ row }">{{ formatPct(row.turnoverRateVal, { showPlus: false }) }}</template>
          </el-table-column>

          <el-table-column
            v-if="!isPreview"
            prop="buy_amount"
            label="龙虎榜买入额"
            width="126"
            align="right"
            sortable="custom"
          >
            <template #default="{ row }">
              <span class="text-rise">{{ formatYuanAmount(row.lhbBuyAmount) }}</span>
            </template>
          </el-table-column>

          <el-table-column
            v-if="!isPreview"
            prop="sell_amount"
            label="龙虎榜卖出额"
            width="126"
            align="right"
            sortable="custom"
          >
            <template #default="{ row }">
              <span class="text-fall">{{ formatYuanAmount(row.lhbSellAmount) }}</span>
            </template>
          </el-table-column>

          <el-table-column
            prop="net_buy_amount"
            label="龙虎榜净买额"
            width="128"
            align="right"
            sortable="custom"
          >
            <template #default="{ row }">
              <span class="amount-val" :class="getDirectionColorClass(row.lhbNetBuyAmount ?? parseLegacyYi(row.buyAmount))">
                {{ row.lhbNetBuyAmount !== undefined ? formatYuanAmount(row.lhbNetBuyAmount, { showPlus: true }) : row.buyAmount }}
              </span>
            </template>
          </el-table-column>

          <el-table-column
            v-if="!isPreview"
            prop="lhb_turnover"
            label="龙虎榜成交额"
            width="126"
            align="right"
            sortable="custom"
          >
            <template #default="{ row }">{{ formatYuanAmount(row.lhbTurnover) }}</template>
          </el-table-column>

          <el-table-column
            v-if="!isPreview"
            prop="market_turnover"
            label="市场总成交额"
            width="126"
            align="right"
            sortable="custom"
          >
            <template #default="{ row }">{{ formatYuanAmount(row.marketTurnover) }}</template>
          </el-table-column>

          <el-table-column
            v-if="!isPreview"
            prop="net_buy_ratio"
            label="净买/总成交"
            width="132"
            align="right"
            sortable="custom"
          >
            <template #default="{ row }">{{ formatPct(row.netBuyRatio) }}</template>
          </el-table-column>

          <el-table-column
            v-if="!isPreview"
            prop="circulating_market_cap"
            label="流通市值"
            width="110"
            align="right"
            sortable="custom"
          >
            <template #default="{ row }">{{ formatYuanAmount(row.circulatingMarketCap, { unitMode: 'yi' }) }}</template>
          </el-table-column>

          <el-table-column v-if="!isPreview" label="上榜原因" width="220" show-overflow-tooltip>
            <template #default="{ row }">
              <div class="reason-cell">
                <el-tag v-if="row.periodTag" size="small" type="info" effect="plain">{{ row.periodTag }}</el-tag>
                <span class="reason-text">{{ row.reason || '—' }}</span>
              </div>
            </template>
          </el-table-column>

          <el-table-column label="买入席位" width="280">
            <template #default="{ row }">
              <el-tooltip
                v-if="getSeatTags(row.buySeatsList, row.buy_seats).length"
                placement="top"
                :show-after="200"
              >
                <template #content>
                  <div class="seat-tooltip-list">
                    <div v-for="(s, i) in getSeatTags(row.buySeatsList, row.buy_seats)" :key="i">
                      {{ i + 1 }}. {{ s }}
                    </div>
                  </div>
                </template>
                <div class="seat-tags seat-tags--single">
                  <span
                    v-for="(seat, idx) in getSeatTags(row.buySeatsList, row.buy_seats)"
                    :key="'buy-' + idx"
                    class="seat-pill"
                  >
                    {{ seat }}
                  </span>
                </div>
              </el-tooltip>
              <span v-else class="muted-placeholder">点击右侧历史席位查看</span>
            </template>
          </el-table-column>

          <el-table-column label="卖出席位" width="280">
            <template #default="{ row }">
              <el-tooltip
                v-if="getSeatTags(row.sellSeatsList, row.sell_seats).length"
                placement="top"
                :show-after="200"
              >
                <template #content>
                  <div class="seat-tooltip-list">
                    <div v-for="(s, i) in getSeatTags(row.sellSeatsList, row.sell_seats)" :key="i">
                      {{ i + 1 }}. {{ s }}
                    </div>
                  </div>
                </template>
                <div class="seat-tags seat-tags--single">
                  <span
                    v-for="(seat, idx) in getSeatTags(row.sellSeatsList, row.sell_seats)"
                    :key="'sell-' + idx"
                    class="seat-pill"
                  >
                    {{ seat }}
                  </span>
                </div>
              </el-tooltip>
              <span v-else class="muted-placeholder">—</span>
            </template>
          </el-table-column>

          <el-table-column
            prop="max_buy_amount"
            label="最大席位买入"
            width="136"
            align="right"
            sortable="custom"
          >
            <template #default="{ row }">
              <span class="amount-val">
                {{ formatYuanAmount(row.maxBuyAmount ?? row.max_buy_amount) }}
              </span>
            </template>
          </el-table-column>

          <el-table-column v-if="!isPreview" label="历史席位" width="96" fixed="right" align="center">
            <template #default="{ row }">
              <el-button
                size="small"
                type="primary"
                link
                @click.stop="openHistoryDrawer(row)"
              >
                历史明细
              </el-button>
            </template>
          </el-table-column>
        </el-table>
        </LhbSyncedScrollTable>

        <div class="pagination-wrapper">
          <span class="total-text">共 {{ total }} 条</span>
          <el-pagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :page-sizes="[10, 20, 50, 100]"
            layout="sizes, prev, pager, next, jumper"
            :total="total"
            @size-change="handleSizeChange"
            @current-change="handleCurrentChange"
          />
        </div>
      </div>
    </section>

    <LhbStockHistoryDrawer
      v-model:visible="drawerVisible"
      :stock-code="drawerStock.code"
      :stock-name="drawerStock.name"
      :initial-date="drawerStock.date"
    />
  </div>
</template>

<script setup>
import { computed, inject, onMounted, onUnmounted, reactive, ref } from 'vue'
import { getDragonTigerList, getDragonTigerStats, getLhbLatestMeta } from '@/api/dragonTiger'
import { getLhbLatestDate } from '@/utils/dateDefaults'
import { isRequestCanceled } from '@/utils/request'
import {
  formatPct,
  formatPrice,
  formatYuanAmount,
  getDirectionColorClass,
} from '@/utils/lhbFormatters'
import { createLatestRequestState } from '@/utils/lhbRequestState'
import LhbStatusBanner from './LhbStatusBanner.vue'
import LhbStockHistoryDrawer from './LhbStockHistoryDrawer.vue'
import LhbSyncedScrollTable from './LhbSyncedScrollTable.vue'

const props = defineProps({
  isPreview: { type: Boolean, default: false },
})

const openStockDiagnosis = inject('openStockDiagnosis', null)

const defaultDay = getLhbLatestDate()
const dateMode = ref('single')
const singleDate = ref(defaultDay)
const dateRange = ref([defaultDay, defaultDay])

const filters = reactive({
  market: 'all',
  direction: 'all',
  reason: '',
  keyword: '',
})

const sortState = reactive({
  sortBy: 'net_buy_amount',
  sortOrder: 'desc',
})

const loading = ref(false)
const errorMsg = ref('')
const dataStatus = ref('unreleased')
const availableReasons = ref([])

const statsRaw = ref(null)
const tableData = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(props.isPreview ? 10 : 20)

const drawerVisible = ref(false)
const drawerStock = reactive({ code: '', name: '', date: '' })

const reqState = createLatestRequestState((val) => { loading.value = val })

const statsMeta = computed(() => {
  const s = statsRaw.value || {}
  const dr = s.dateRange || [singleDate.value, singleDate.value]
  return {
    source: s.source || '东方财富',
    dateText: dr[0] === dr[1] ? dr[0] : `${dr[0]} ~ ${dr[1]}`,
    updatedAt: s.updatedAt || '',
    notice: s.error || '',
    formulaNote: s.formulaNote || '按(交易日, 股票代码)去重口径统计',
  }
})

function splitNumUnit(formattedStr) {
  if (!formattedStr || formattedStr === '—') return { num: '—', unit: '' }
  const m = String(formattedStr).match(/^([+-]?[0-9,.]+)(.*)$/)
  return m ? { num: m[1], unit: m[2] } : { num: String(formattedStr), unit: '' }
}

const statsCards = computed(() => {
  const s = statsRaw.value || {}
  const countVal = s.listedCount ?? s.totalRecords ?? 0
  const distinctStocks = s.distinctStockCount
  const buyFmt = formatYuanAmount(s.totalBuyAmount, { unitMode: 'yi' })
  const sellFmt = formatYuanAmount(s.totalSellAmount, { unitMode: 'yi' })
  const netFmt = s.totalNetBuyAmount !== undefined
    ? formatYuanAmount(s.totalNetBuyAmount, { showPlus: true, unitMode: 'yi' })
    : (s.totalNetBuy || '0.00亿元')
  const instFmt = formatYuanAmount(s.instNetBuyAmount, { showPlus: true, unitMode: 'yi' })

  const buyPart = splitNumUnit(buyFmt)
  const sellPart = splitNumUnit(sellFmt)
  const netPart = splitNumUnit(netFmt)
  const instPart = splitNumUnit(instFmt)

  return [
    {
      title: '上榜股票数量',
      numText: String(countVal),
      unitText: '家次',
      subText: distinctStocks && distinctStocks !== countVal ? `独立个股 ${distinctStocks} 只` : '',
      tip: '按(交易日, 股票代码)去重后的有效上榜数量；单日查询等于独立上榜个股数',
      decor: 'bg-blue',
      colorClass: '',
    },
    {
      title: '龙虎榜买入总额',
      numText: buyPart.num,
      unitText: buyPart.unit,
      tip: '去重后各上榜标的龙虎榜买入额之和（人民币）',
      decor: 'bg-coral',
      colorClass: 'is-rise',
    },
    {
      title: '龙虎榜卖出总额',
      numText: sellPart.num,
      unitText: sellPart.unit,
      tip: '去重后各上榜标的龙虎榜卖出额之和（人民币）',
      decor: 'bg-teal',
      colorClass: 'is-fall',
    },
    {
      title: '龙虎榜净买额',
      numText: netPart.num,
      unitText: netPart.unit,
      tip: '龙虎榜买入总额 - 龙虎榜卖出总额（按披露口径去重）',
      decor: 'bg-pink',
      colorClass: (s.totalNetBuyAmount ?? 0) < 0 ? 'is-fall' : 'is-rise',
    },
    {
      title: '机构净买额',
      numText: instPart.num,
      unitText: instPart.unit,
      tip: '同筛选范围内机构专用席位净买入总额（源自东方财富机构买卖统计）',
      decor: 'bg-purple',
      colorClass: (s.instNetBuyAmount ?? 0) < 0 ? 'is-fall' : 'is-rise',
    },
  ]
})

function buildQueryParams() {
  const isRange = !props.isPreview && dateMode.value === 'range'
  const start = isRange ? (dateRange.value?.[0] || singleDate.value) : singleDate.value
  const end = isRange ? (dateRange.value?.[1] || start) : singleDate.value
  return {
    date: start,
    start_date: start,
    end_date: end,
    market: filters.market,
    direction: filters.direction,
    reason: filters.reason || undefined,
    keyword: filters.keyword?.trim() || undefined,
    sort_by: sortState.sortBy,
    sort_order: sortState.sortOrder,
    page: currentPage.value,
    pageSize: pageSize.value,
  }
}

async function refreshAll(silent = false) {
  const req = reqState.begin({ silent })
  errorMsg.value = ''

  const params = buildQueryParams()
  try {
    const [statsRes, listRes] = await Promise.all([
      getDragonTigerStats(params, req.signal, { silent }),
      getDragonTigerList(params, req.signal, { silent }),
    ])
    if (!reqState.isCurrent(req)) return

    if (statsRes?.code === 200 && statsRes.data) {
      statsRaw.value = statsRes.data
      if (Array.isArray(statsRes.data.availableReasons)) {
        availableReasons.value = statsRes.data.availableReasons
      }
      dataStatus.value = statsRes.data.status || 'ready'
    }

    if (listRes?.code === 200 && listRes.data) {
      tableData.value = listRes.data.items || []
      total.value = listRes.data.total ?? 0
      if (listRes.data.status && dataStatus.value === 'ready') dataStatus.value = listRes.data.status
    } else if (!silent) {
      tableData.value = []
      total.value = 0
    }
  } catch (err) {
    if (isRequestCanceled(err) || !reqState.isCurrent(req)) return
    dataStatus.value = 'error'
    errorMsg.value = '加载龙虎榜数据失败，请检查网络后重试'
  } finally {
    reqState.finish(req)
  }
}

function handleDateModeChange() {
  if (dateMode.value === 'range' && (!dateRange.value || dateRange.value.length < 2)) {
    dateRange.value = [singleDate.value, singleDate.value]
  }
  handleFilterChange()
}

function handleFilterChange() {
  currentPage.value = 1
  refreshAll(false)
}

function resetFilters() {
  dateMode.value = 'single'
  filters.market = 'all'
  filters.direction = 'all'
  filters.reason = ''
  filters.keyword = ''
  sortState.sortBy = 'net_buy_amount'
  sortState.sortOrder = 'desc'
  currentPage.value = 1
  refreshAll(false)
}

function handleSortChange({ prop, order }) {
  if (!prop || !order) {
    sortState.sortBy = 'net_buy_amount'
    sortState.sortOrder = 'desc'
  } else {
    sortState.sortBy = prop
    sortState.sortOrder = order === 'ascending' ? 'asc' : 'desc'
  }
  currentPage.value = 1
  refreshAll(false)
}

function handleSizeChange(val) {
  pageSize.value = val
  currentPage.value = 1
  refreshAll(false)
}

function handleCurrentChange(val) {
  currentPage.value = val
  refreshAll(false)
}

function getSeatTags(arr, jsonFallback) {
  if (Array.isArray(arr) && arr.length) return arr
  if (!jsonFallback || jsonFallback === '[]') return []
  try {
    const parsed = JSON.parse(jsonFallback)
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

function parseLegacyYi(str) {
  const n = parseFloat(String(str || '').replace(/[^0-9.-]/g, ''))
  return Number.isFinite(n) ? n * 1e8 : null
}

function openHistoryDrawer(row) {
  drawerStock.code = row.stockCode || row.code
  drawerStock.name = row.stockName || row.name
  drawerStock.date = row.tradeDate || singleDate.value
  drawerVisible.value = true
}

onMounted(async () => {
  if (!props.isPreview) {
    try {
      const metaRes = await getLhbLatestMeta()
      if (metaRes?.data?.latestDate) {
        singleDate.value = metaRes.data.latestDate
        dateRange.value = [metaRes.data.latestDate, metaRes.data.latestDate]
      }
    } catch {
      // 保留默认 getLhbLatestDate()
    }
  }
  refreshAll(false)
})

onUnmounted(() => {
  reqState.abort()
})

defineExpose({
  refresh: (silent = true) => refreshAll(silent),
})
</script>

<style scoped lang="scss">
.lhb-data-tab {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.filter-panel,
.overview-panel,
.content-panel {
  border: 1px solid var(--dash-grid-border-accent, var(--dash-grid-border));
  border-radius: 8px;
  background: var(--card-bg-color);
  overflow: hidden;
}

.filter-panel {
  padding: 12px 16px;
}

.filter-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px 14px;
}

.filter-item {
  display: flex;
  align-items: center;
  gap: 6px;
}

.ctrl-label {
  font-size: 12px;
  color: var(--dash-text-label);
  white-space: nowrap;
}

.filter-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-left: auto;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
}

.summary-cell {
  position: relative;
  min-height: 106px;
  padding: 14px 18px;
  overflow: hidden;
}

.summary-cell:not(:last-child)::after {
  content: '';
  position: absolute;
  top: 12px;
  right: 0;
  bottom: 12px;
  width: 2px;
  background: var(--dash-grid-v-line, var(--dash-grid-border));
}

.card-decor {
  position: absolute;
  top: 0;
  right: 0;
  width: 92px;
  height: 24px;
  clip-path: polygon(0 0, 100% 0, 100% 100%, 18px 100%);
  &.bg-blue { background: linear-gradient(90deg, #9ec3fb 0%, #6396e6 100%); }
  &.bg-coral { background: linear-gradient(90deg, #ffc286 0%, #fb837e 100%); }
  &.bg-pink { background: linear-gradient(90deg, #ff86a2 0%, #ef6cc0 100%); }
  &.bg-teal { background: linear-gradient(90deg, #7ee8d6 0%, #3db9a5 100%); }
  &.bg-purple { background: linear-gradient(90deg, #a78bfa 0%, #806af5 100%); }
}

.summary-content {
  position: relative;
  z-index: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  height: 100%;
}

.summary-label {
  display: flex;
  align-items: center;
  gap: 5px;
  color: var(--dash-text-label);
  font-size: 13px;
  margin-bottom: 6px;
}

.tip-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 14px;
  height: 14px;
  border-radius: 50%;
  border: 1px solid var(--dash-grid-border);
  font-size: 12px;
  cursor: help;
}

.summary-value {
  display: flex;
  align-items: baseline;
  gap: 4px;
  color: var(--dash-number);
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  &.is-rise .stat-num { color: var(--el-color-danger, #f56c6c); }
  &.is-fall .stat-num { color: var(--el-color-success, #67c23a); }
}

.stat-num {
  font-size: var(--dash-number-stat, 24px);
  font-weight: 800;
  line-height: 1.1;
}

.stat-unit {
  font-size: 13px;
  color: var(--dash-text-sub);
}

.summary-sub {
  margin-top: 4px;
  font-size: 12px;
  color: var(--dash-text-sub);
}

.panel-header {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding: 12px 18px;
  border-bottom: 2px solid var(--dash-grid-border);
}

.panel-title {
  font-size: var(--dash-card-title, 16px);
  font-weight: 700;
  color: var(--text-color-primary);
}

.panel-hint {
  font-size: 12px;
  color: var(--dash-text-sub);
  padding-left: 10px;
  border-left: 2px solid var(--dash-grid-border);
}

.table-body {
  padding: 12px 18px 18px;
}

.stock-info {
  display: flex;
  align-items: center;
  gap: 6px;
  text-decoration: none;
}

.stock-name {
  color: var(--dash-link);
  font-weight: 600;
  font-size: 13px;
}

.stock-code {
  color: var(--dash-text-code, var(--dash-text-sub));
  font-size: 12px;
}

.reason-cell {
  display: flex;
  align-items: center;
  gap: 6px;
}

.reason-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.seat-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.seat-tags--single {
  flex-wrap: nowrap;
  overflow: hidden;
  white-space: nowrap;
  align-items: center;
  mask-image: linear-gradient(90deg, #000 88%, transparent 100%);
}

.seat-pill {
  flex-shrink: 0;
  display: inline-block;
  max-width: 132px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  padding: 2px 7px;
  border-radius: 4px;
  background-color: var(--dash-box-bg);
  border: 1px solid var(--border-color-lighter);
  color: var(--text-color-primary);
  font-size: 12px;
  line-height: 1.4;
}

.seat-tooltip-list {
  display: flex;
  flex-direction: column;
  gap: 3px;
  max-width: 340px;
  font-size: 12px;
  line-height: 1.45;
}

.muted-placeholder {
  font-size: 12px;
  color: var(--dash-text-sub);
}

.amount-val {
  font-weight: 700;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.text-rise {
  color: var(--el-color-danger, #f56c6c);
  font-weight: 600;
}

.text-fall {
  color: var(--el-color-success, #67c23a);
  font-weight: 600;
}

.pagination-wrapper {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--dash-grid-border);
}

.total-text {
  color: var(--dash-text-label);
  font-size: 12px;
  margin-right: 12px;
}

:deep(.el-table) {
  --el-table-bg-color: var(--card-bg-color);
  --el-table-tr-bg-color: var(--card-bg-color);
  --el-table-header-bg-color: var(--dash-box-bg);
  --el-table-row-hover-bg-color: var(--dash-box-hover);
  --el-table-border-color: var(--border-color-lighter);
  --el-table-text-color: var(--text-color-primary);
  --el-table-header-text-color: var(--text-color-primary);
}

:deep(.el-table th.el-table__cell .cell) {
  white-space: nowrap;
}

:deep(.el-table td.el-table__cell) {
  padding: 8px 0;
}

@media (max-width: 1200px) {
  .summary-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 768px) {
  .summary-grid {
    grid-template-columns: 1fr;
  }
}
</style>
