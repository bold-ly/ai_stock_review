<template>
  <div class="module-panel">
    <div class="module-toolbar">
      <div class="toolbar-group">
        <span class="ctrl-label">统计周期</span>
        <el-radio-group v-model="days" size="small" @change="handleFilter">
          <el-radio-button :value="1">单日</el-radio-button>
          <el-radio-button :value="3">近3日</el-radio-button>
          <el-radio-button :value="5">近5日</el-radio-button>
          <el-radio-button :value="10">近10日</el-radio-button>
          <el-radio-button :value="30">近30日</el-radio-button>
        </el-radio-group>
        <span class="ctrl-label">截止日期</span>
        <el-date-picker
          v-model="targetDate"
          type="date"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          placeholder="默认最新"
          clearable
          size="small"
          style="width: 168px"
          @change="handleFilter"
        />
      </div>

      <div class="toolbar-group">
        <el-select v-model="market" size="small" style="width: 108px" @change="handleFilter">
          <el-option label="全部市场" value="all" />
          <el-option label="主板" value="main" />
          <el-option label="创业板" value="cyb" />
          <el-option label="科创板" value="kcb" />
          <el-option label="北交所" value="bj" />
        </el-select>
        <el-select v-model="direction" size="small" style="width: 100px" @change="handleFilter">
          <el-option label="全部方向" value="all" />
          <el-option label="机构净买" value="buy" />
          <el-option label="机构净卖" value="sell" />
        </el-select>
        <el-input
          v-model="keyword"
          size="small"
          clearable
          placeholder="搜索代码或名称"
          style="width: 150px"
          @keyup.enter="handleFilter"
          @clear="handleFilter"
        />
        <el-button size="small" type="primary" :loading="loading" @click="handleFilter">查询</el-button>
      </div>
    </div>

    <LhbStatusBanner
      :status="dataStatus"
      :source="meta.source"
      :date-text="meta.dateRangeText"
      :updated-at="meta.updatedAt"
      :notice="errorMsg || meta.error"
    />

    <div class="mini-summary">
      <div class="mini-card">
        <span class="k">涉及个股数</span>
        <span class="v">{{ summary.stockCount ?? 0 }} 只</span>
      </div>
      <div class="mini-card">
        <span class="k">机构买入总额</span>
        <span class="v text-rise">{{ formatYuanAmount(summary.totalBuy) }}</span>
      </div>
      <div class="mini-card">
        <span class="k">机构卖出总额</span>
        <span class="v text-fall">{{ formatYuanAmount(summary.totalSell) }}</span>
      </div>
      <div class="mini-card">
        <span class="k">机构净买额</span>
        <span class="v" :class="getDirectionColorClass(summary.netBuy)">
          {{ formatYuanAmount(summary.netBuy, { showPlus: true }) }}
        </span>
      </div>
    </div>

    <div class="table-card">
      <el-table
        :data="items"
        v-loading="loading"
        size="small"
        empty-text="暂无机构买卖数据"
        :default-sort="{ prop: 'net_buy_amount', order: 'descending' }"
        @sort-change="handleSort"
      >
        <el-table-column prop="rank" label="#" width="50" align="center" />
        <el-table-column prop="name" label="股票名称" width="108" show-overflow-tooltip>
          <template #default="{ row }">
            <a href="javascript:void(0)" class="stock-link" @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)">
              {{ row.name }}
            </a>
          </template>
        </el-table-column>
        <el-table-column prop="code" label="代码" width="82">
          <template #default="{ row }">
            <a href="javascript:void(0)" class="stock-link" @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)">
              {{ row.code }}
            </a>
          </template>
        </el-table-column>
        <el-table-column prop="trade_date" label="上榜日期" min-width="112" sortable="custom">
          <template #default="{ row }">{{ row.tradeDate }}</template>
        </el-table-column>
        <el-table-column prop="buy_org_count" label="买方机构数" min-width="108" align="center" sortable="custom">
          <template #default="{ row }">{{ formatInt(row.buyOrgCount) }}</template>
        </el-table-column>
        <el-table-column prop="sell_org_count" label="卖方机构数" min-width="108" align="center" sortable="custom">
          <template #default="{ row }">{{ formatInt(row.sellOrgCount) }}</template>
        </el-table-column>
        <el-table-column prop="buy_amount" label="机构买入总额" min-width="126" align="right" sortable="custom">
          <template #default="{ row }"><span class="text-rise">{{ formatYuanAmount(row.buyAmount) }}</span></template>
        </el-table-column>
        <el-table-column prop="sell_amount" label="机构卖出总额" min-width="126" align="right" sortable="custom">
          <template #default="{ row }"><span class="text-fall">{{ formatYuanAmount(row.sellAmount) }}</span></template>
        </el-table-column>
        <el-table-column prop="net_buy_amount" label="机构净买额" min-width="122" align="right" sortable="custom">
          <template #default="{ row }">
            <span :class="getDirectionColorClass(row.netBuyAmount)">{{ formatYuanAmount(row.netBuyAmount, { showPlus: true }) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="change_pct" label="涨跌幅" min-width="96" align="right" sortable="custom">
          <template #default="{ row }">
            <span :class="getDirectionColorClass(row.changePct)">{{ formatPct(row.changePct) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="reason" label="上榜原因" min-width="220" show-overflow-tooltip />
      </el-table>

      <div class="pagination-wrapper">
        <span class="total-text">共 {{ total }} 条</span>
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :page-sizes="[20, 50, 100]"
          layout="sizes, prev, pager, next"
          :total="total"
          @size-change="(v) => { pageSize = v; page = 1; loadData(false) }"
          @current-change="(v) => { page = v; loadData(false) }"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { inject, onMounted, onUnmounted, reactive, ref } from 'vue'
import { getLhbOrgTrades } from '@/api/dragonTiger'
import { getLhbLatestDate } from '@/utils/dateDefaults'
import { isRequestCanceled } from '@/utils/request'
import { formatInt, formatPct, formatYuanAmount, getDirectionColorClass } from '@/utils/lhbFormatters'
import { createLatestRequestState } from '@/utils/lhbRequestState'
import LhbStatusBanner from './LhbStatusBanner.vue'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const days = ref(1)
const targetDate = ref(getLhbLatestDate())
const market = ref('all')
const direction = ref('all')
const keyword = ref('')
const sortBy = ref('net_buy_amount')
const sortOrder = ref('desc')
const page = ref(1)
const pageSize = ref(20)

const loading = ref(false)
const errorMsg = ref('')
const dataStatus = ref('ready')
const total = ref(0)
const items = ref([])
const summary = ref({})
const meta = reactive({
  source: '东方财富',
  dateRangeText: '',
  updatedAt: '',
  error: '',
})

const reqState = createLatestRequestState((val) => { loading.value = val })

async function loadData(silent = false) {
  const req = reqState.begin({ silent })
  errorMsg.value = ''

  try {
    const res = await getLhbOrgTrades(
      {
        date: targetDate.value || undefined,
        days: days.value,
        market: market.value,
        direction: direction.value,
        keyword: keyword.value.trim() || undefined,
        sort_by: sortBy.value,
        sort_order: sortOrder.value,
        page: page.value,
        pageSize: pageSize.value,
      },
      req.signal,
      { silent }
    )
    if (!reqState.isCurrent(req)) return
    const d = res?.data
    if (res?.code === 200 && d) {
      items.value = d.items || []
      total.value = d.total ?? 0
      summary.value = d.summary || {}
      dataStatus.value = d.status || 'ready'
      meta.source = d.source || meta.source
      const dr = d.dateRange || []
      meta.dateRangeText = dr.length === 2 ? (dr[0] === dr[1] ? dr[0] : `${dr[0]} ~ ${dr[1]}`) : ''
      meta.updatedAt = d.updatedAt || ''
      meta.error = d.error || ''
    }
  } catch (err) {
    if (isRequestCanceled(err) || !reqState.isCurrent(req)) return
    dataStatus.value = 'error'
    errorMsg.value = '获取机构买卖情况失败'
  } finally {
    reqState.finish(req)
  }
}

function handleFilter() {
  page.value = 1
  loadData(false)
}

function handleSort({ prop, order }) {
  if (!prop || !order) {
    sortBy.value = 'net_buy_amount'
    sortOrder.value = 'desc'
  } else {
    sortBy.value = prop
    sortOrder.value = order === 'ascending' ? 'asc' : 'desc'
  }
  page.value = 1
  loadData(false)
}

onMounted(() => loadData(false))
onUnmounted(() => reqState.abort())

defineExpose({ refresh: (silent = true) => loadData(silent) })
</script>

<style scoped lang="scss">
.module-panel { display: flex; flex-direction: column; gap: 12px; }
.module-toolbar {
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px;
  padding: 10px 14px; border-radius: 8px; background: var(--card-bg-color); border: 1px solid var(--dash-grid-border);
}
.toolbar-group { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.ctrl-label { font-size: 12px; color: var(--dash-text-label); }
.mini-summary {
  display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px;
}
.mini-card {
  display: flex; flex-direction: column; gap: 4px; padding: 10px 14px; border-radius: 8px;
  background: var(--card-bg-color); border: 1px solid var(--dash-grid-border);
  .k { font-size: 12px; color: var(--dash-text-sub); }
  .v { font-size: 18px; font-weight: 800; color: var(--text-color-primary); font-family: var(--font-family-sans); font-variant-numeric: tabular-nums; }
}
.table-card {
  border: 1px solid var(--dash-grid-border); border-radius: 8px; background: var(--card-bg-color); padding: 12px;
}
.stock-link { color: var(--dash-link); text-decoration: none; font-weight: 600; }
.text-rise { color: var(--el-color-danger, #f56c6c); font-weight: 600; }
.text-fall { color: var(--el-color-success, #67c23a); font-weight: 600; }
.pagination-wrapper {
  display: flex; justify-content: flex-end; align-items: center; margin-top: 12px; padding-top: 10px;
  border-top: 1px solid var(--dash-grid-border);
}
.total-text { font-size: 12px; color: var(--dash-text-label); margin-right: 12px; }
:deep(.el-table) {
  --el-table-bg-color: var(--card-bg-color);
  --el-table-tr-bg-color: var(--card-bg-color);
  --el-table-header-bg-color: var(--dash-box-bg);
  --el-table-row-hover-bg-color: var(--dash-box-hover);
  --el-table-border-color: var(--border-color-lighter);
  --el-table-text-color: var(--text-color-primary);
  --el-table-header-text-color: var(--text-color-primary);
}
@media (max-width: 900px) {
  .mini-summary { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
:deep(.el-table__header th .cell) {
  white-space: nowrap;
}
</style>
