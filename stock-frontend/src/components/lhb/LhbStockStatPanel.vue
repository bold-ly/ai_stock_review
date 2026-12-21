<template>
  <div class="module-panel">
    <div class="module-toolbar">
      <div class="toolbar-group">
        <span class="ctrl-label">统计周期</span>
        <el-radio-group v-model="cycle" size="small" @change="handleFilter">
          <el-radio-button value="1m">近1个月</el-radio-button>
          <el-radio-button value="3m">近3个月</el-radio-button>
          <el-radio-button value="6m">近6个月</el-radio-button>
          <el-radio-button value="1y">近1年</el-radio-button>
        </el-radio-group>
      </div>
      <div class="toolbar-group">
        <el-select v-model="market" size="small" style="width: 110px" @change="handleFilter">
          <el-option label="全部市场" value="all" />
          <el-option label="主板" value="main" />
          <el-option label="创业板" value="cyb" />
          <el-option label="科创板" value="kcb" />
          <el-option label="北交所" value="bj" />
        </el-select>
        <el-input
          v-model="keyword"
          size="small"
          clearable
          placeholder="搜索代码或名称"
          style="width: 160px"
          @keyup.enter="handleFilter"
          @clear="handleFilter"
        />
        <el-button size="small" type="primary" :loading="loading" @click="handleFilter">查询</el-button>
      </div>
    </div>

    <LhbStatusBanner
      :status="dataStatus"
      :source="meta.source"
      :date-text="`${meta.cycleLabel}${meta.asOfDate ? ` (截止 ${meta.asOfDate})` : ''}`"
      :updated-at="meta.fetchedAt"
      :notice="errorMsg || meta.notice"
    />

    <div class="table-card">
      <el-table
        :data="items"
        v-loading="loading"
        size="small"
        empty-text="暂无个股龙虎榜统计数据"
        :default-sort="{ prop: 'billboardTimes', order: 'descending' }"
        @sort-change="handleSort"
      >
        <el-table-column prop="rank" label="#" width="50" align="center" />
        <el-table-column prop="code" label="代码" width="82">
          <template #default="{ row }">
            <a href="javascript:void(0)" class="stock-link" @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)">
              {{ row.code }}
            </a>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="名称" width="108" show-overflow-tooltip>
          <template #default="{ row }">
            <a href="javascript:void(0)" class="stock-link" @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)">
              {{ row.name }}
            </a>
          </template>
        </el-table-column>
        <el-table-column prop="latestDate" label="最近上榜日期" min-width="126" sortable="custom" />
        <el-table-column prop="billboardTimes" label="上榜次数" min-width="100" align="right" sortable="custom">
          <template #default="{ row }">{{ formatInt(row.billboardTimes) }}</template>
        </el-table-column>
        <el-table-column prop="buyAmount" label="龙虎榜买入额" min-width="128" align="right" sortable="custom">
          <template #default="{ row }"><span class="text-rise">{{ formatYuanAmount(row.buyAmount) }}</span></template>
        </el-table-column>
        <el-table-column prop="sellAmount" label="龙虎榜卖出额" min-width="128" align="right" sortable="custom">
          <template #default="{ row }"><span class="text-fall">{{ formatYuanAmount(row.sellAmount) }}</span></template>
        </el-table-column>
        <el-table-column prop="netBuyAmount" label="净买额" min-width="120" align="right" sortable="custom">
          <template #default="{ row }">
            <span :class="getDirectionColorClass(row.netBuyAmount)">{{ formatYuanAmount(row.netBuyAmount, { showPlus: true }) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="totalDealAmount" label="总成交额" min-width="124" align="right" sortable="custom">
          <template #default="{ row }">{{ formatYuanAmount(row.totalDealAmount) }}</template>
        </el-table-column>
        <el-table-column prop="instNetBuyAmount" label="机构净买额" min-width="122" align="right" sortable="custom">
          <template #default="{ row }">
            <span :class="getDirectionColorClass(row.instNetBuyAmount)">{{ formatYuanAmount(row.instNetBuyAmount, { showPlus: true }) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="periodChangePct" label="区间涨跌幅" min-width="112" align="right" sortable="custom">
          <template #default="{ row }">
            <span :class="getDirectionColorClass(row.periodChangePct)">{{ formatPct(row.periodChangePct) }}</span>
          </template>
        </el-table-column>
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
import { getLhbStockStatistic } from '@/api/dragonTiger'
import { isRequestCanceled } from '@/utils/request'
import { formatInt, formatPct, formatYuanAmount, getDirectionColorClass } from '@/utils/lhbFormatters'
import { createLatestRequestState } from '@/utils/lhbRequestState'
import LhbStatusBanner from './LhbStatusBanner.vue'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const cycle = ref('1m')
const market = ref('all')
const keyword = ref('')
const sortBy = ref('billboardTimes')
const sortOrder = ref('desc')
const page = ref(1)
const pageSize = ref(20)

const loading = ref(false)
const errorMsg = ref('')
const dataStatus = ref('ready')
const total = ref(0)
const items = ref([])
const meta = reactive({
  source: '东方财富',
  cycleLabel: '近1个月',
  asOfDate: '',
  fetchedAt: '',
  notice: '',
})

const reqState = createLatestRequestState((val) => { loading.value = val })

async function loadData(silent = false) {
  const req = reqState.begin({ silent })
  errorMsg.value = ''

  try {
    const res = await getLhbStockStatistic(
      {
        cycle: cycle.value,
        market: market.value,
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
      dataStatus.value = d.status || 'ready'
      meta.source = d.source || meta.source
      meta.cycleLabel = d.cycleLabel || ''
      meta.asOfDate = d.asOfDate || ''
      meta.fetchedAt = d.fetchedAt || ''
      meta.notice = d.notice || ''
    }
  } catch (err) {
    if (isRequestCanceled(err) || !reqState.isCurrent(req)) return
    dataStatus.value = 'error'
    errorMsg.value = '获取个股龙虎榜统计失败'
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
    sortBy.value = 'billboardTimes'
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
:deep(.el-table__header th .cell) {
  white-space: nowrap;
}
</style>
