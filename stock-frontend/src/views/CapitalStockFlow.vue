<template>
  <div class="stock-flow-page">
    <!-- 顶部标题与全局控制栏 -->
    <header class="sf-topbar">
      <div class="sf-topbar-left">
        <div class="sf-title-row">
          <h1 class="sf-page-title">个股资金流向</h1>
          <el-tag size="small" :type="degraded ? 'warning' : 'success'" effect="plain">
            {{ degraded ? '数据延迟(保留最近快照)' : (marketStatus || '实时排行') }}
          </el-tag>
          <span v-if="updatedAt" class="sf-update-time num">更新 {{ formattedUpdatedAt }}</span>
        </div>
      </div>

      <div class="sf-topbar-right">
        <el-radio-group v-model="viewMode" size="small" @change="onViewModeChange">
          <el-radio-button label="dual">双榜对比</el-radio-button>
          <el-radio-button label="detail">全字段详表</el-radio-button>
        </el-radio-group>
        <el-button
          size="small"
          type="primary"
          plain
          :loading="manualRefreshing"
          :icon="Refresh"
          @click="handleManualRefresh"
        >
          刷新
        </el-button>
      </div>
    </header>

    <!-- 周期、市场、剔除ST与搜索工具栏 -->
    <section class="sf-toolbar-card">
      <div class="sf-filter-group">
        <span class="sf-label">周期</span>
        <div class="sf-period-pills">
          <button
            v-for="p in periodOptions"
            :key="p.value"
            type="button"
            class="sf-pill"
            :class="{ active: period === p.value }"
            @click="onPeriodChange(p.value)"
          >
            {{ p.label }}
          </button>
        </div>

        <span class="sf-label">市场</span>
        <el-select v-model="market" size="small" style="width: 112px" @change="onFilterChange">
          <el-option v-for="m in marketOptions" :key="m.value" :label="m.label" :value="m.value" />
        </el-select>

        <el-checkbox v-model="excludeSt" size="small" @change="onFilterChange">
          剔除 ST
        </el-checkbox>
      </div>

      <div class="sf-search-group">
        <el-input
          v-model="keyword"
          size="small"
          clearable
          placeholder="搜索股票代码 / 名称"
          style="width: 200px"
          @input="onKeywordInput"
          @clear="onKeywordClear"
        />
        <el-button size="small" @click="resetFilters">重置</el-button>
      </div>
    </section>

    <!-- 错误提示 -->
    <el-alert
      v-if="errorMsg"
      :title="`加载个股资金流向失败：${errorMsg}`"
      type="error"
      show-icon
      closable
      @close="errorMsg = ''"
    >
      <template #default>
        <el-button size="small" type="primary" @click="loadData(false)">重试</el-button>
      </template>
    </el-alert>

    <!-- 降级提示 -->
    <el-alert
      v-if="degraded && noticeMsg"
      :title="noticeMsg"
      type="warning"
      show-icon
      :closable="false"
    />

    <!-- 顶部 4 张摘要卡 -->
    <section class="sf-kpi-grid">
      <div
        class="sf-kpi-card"
        :class="{ clickable: Boolean(summary.topInflow) }"
        @click="summary.topInflow && openDiagnosis(summary.topInflow)"
      >
        <div class="sf-kpi-lbl">主力净流入 TOP1（{{ periodLabel }}）</div>
        <div class="sf-kpi-name">
          <template v-if="summary.topInflow">
            {{ summary.topInflow.name }}
            <span class="sf-code num">{{ summary.topInflow.code }}</span>
          </template>
          <template v-else>—</template>
        </div>
        <div class="sf-kpi-val num rise">
          <template v-if="summary.topInflow">
            {{ fmtAmt(summary.topInflow.mainNet) }} · {{ fmtPct(summary.topInflow.mainRatio) }}
          </template>
          <template v-else>—</template>
        </div>
      </div>

      <div
        class="sf-kpi-card"
        :class="{ clickable: Boolean(summary.topOutflow) }"
        @click="summary.topOutflow && openDiagnosis(summary.topOutflow)"
      >
        <div class="sf-kpi-lbl">主力净流出 TOP1（{{ periodLabel }}）</div>
        <div class="sf-kpi-name">
          <template v-if="summary.topOutflow">
            {{ summary.topOutflow.name }}
            <span class="sf-code num">{{ summary.topOutflow.code }}</span>
          </template>
          <template v-else>—</template>
        </div>
        <div class="sf-kpi-val num fall">
          <template v-if="summary.topOutflow">
            {{ fmtAmt(summary.topOutflow.mainNet) }} · {{ fmtPct(summary.topOutflow.mainRatio) }}
          </template>
          <template v-else>—</template>
        </div>
      </div>

      <div class="sf-kpi-card">
        <div class="sf-kpi-lbl">Top {{ topN }} 净额对照</div>
        <div class="sf-kpi-name num">
          <span class="rise">{{ fmtAmt(summary.inflowSampleSum) }}</span>
          <span class="sf-sep">/</span>
          <span class="fall">{{ fmtAmt(summary.outflowSampleSum) }}</span>
        </div>
        <div class="sf-kpi-sub num">
          覆盖市场样本 {{ overviewData?.marketTotal ?? detailTotal ?? '—' }} 只
        </div>
      </div>

      <div class="sf-kpi-card">
        <div class="sf-kpi-lbl">Top {{ topN }} 资金净差（{{ periodLabel }}）</div>
        <div class="sf-kpi-name num" :class="valClass(netSampleDiff)">
          {{ fmtAmt(netSampleDiff) }}
        </div>
        <div class="sf-kpi-sub">{{ marketLabel }} · {{ excludeSt ? '已剔除 ST' : '含 ST 标的' }}</div>
      </div>
    </section>

    <!-- 视图 A：双榜对比 -->
    <section v-if="viewMode === 'dual'" v-loading="loading" class="sf-dual-grid">
      <!-- 净流入榜 -->
      <div class="sf-card">
        <div class="sf-card-head">
          <div class="sf-card-title-wrap">
            <span class="sf-dot sf-dot-rise" />
            <h2 class="sf-card-title">主力净流入榜 TOP {{ topN }}</h2>
            <span class="sf-card-badge">{{ periodLabel }}</span>
          </div>
          <div class="sf-sort-toggle">
            <button
              type="button"
              class="sf-mini-btn"
              :class="{ active: inflowSort === 'net' }"
              @click="onDualSortChange('inflow', 'net')"
            >
              按净额
            </button>
            <button
              type="button"
              class="sf-mini-btn"
              :class="{ active: inflowSort === 'ratio' }"
              @click="onDualSortChange('inflow', 'ratio')"
            >
              按净占比
            </button>
          </div>
        </div>

        <el-empty v-if="!loading && inflowList.length === 0" description="暂无主力净流入标的" :image-size="64" />
        <div v-else class="sf-table-scroll">
          <table class="sf-table">
            <thead>
              <tr>
                <th class="col-rank">#</th>
                <th>股票 (点击诊股)</th>
                <th class="num">最新价</th>
                <th class="num">涨跌幅</th>
                <th class="num">主力净流入</th>
                <th class="num">净占比</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in inflowList"
                :key="row.code"
                class="sf-row"
                @click="openDiagnosis(row)"
              >
                <td class="col-rank num">
                  <span class="sf-rank-badge" :class="{ top3: row.rank <= 3 }">{{ row.rank }}</span>
                </td>
                <td>
                  <a
                    href="javascript:void(0)"
                    class="sf-stock-link"
                    @click.prevent.stop="openDiagnosis(row)"
                  >
                    <span class="sf-stock-name">{{ row.name }}</span>
                    <span class="sf-stock-code num">{{ row.code }}</span>
                    <span v-if="row.industry" class="sf-industry">{{ row.industry }}</span>
                  </a>
                </td>
                <td class="num">{{ fmtPrice(row.price) }}</td>
                <td class="num" :class="valClass(row.changePct)">{{ fmtPct(row.changePct) }}</td>
                <td class="num" :class="valClass(row.mainNet)">{{ fmtAmt(row.mainNet) }}</td>
                <td class="num" :class="valClass(row.mainRatio)">{{ fmtPct(row.mainRatio) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- 净流出榜 -->
      <div class="sf-card">
        <div class="sf-card-head">
          <div class="sf-card-title-wrap">
            <span class="sf-dot sf-dot-fall" />
            <h2 class="sf-card-title">主力净流出榜 TOP {{ topN }}</h2>
            <span class="sf-card-badge">{{ periodLabel }}</span>
          </div>
          <div class="sf-sort-toggle">
            <button
              type="button"
              class="sf-mini-btn"
              :class="{ active: outflowSort === 'net' }"
              @click="onDualSortChange('outflow', 'net')"
            >
              按净额
            </button>
            <button
              type="button"
              class="sf-mini-btn"
              :class="{ active: outflowSort === 'ratio' }"
              @click="onDualSortChange('outflow', 'ratio')"
            >
              按净占比
            </button>
          </div>
        </div>

        <el-empty v-if="!loading && outflowList.length === 0" description="暂无主力净流出标的" :image-size="64" />
        <div v-else class="sf-table-scroll">
          <table class="sf-table">
            <thead>
              <tr>
                <th class="col-rank">#</th>
                <th>股票 (点击诊股)</th>
                <th class="num">最新价</th>
                <th class="num">涨跌幅</th>
                <th class="num">主力净流出</th>
                <th class="num">净占比</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="row in outflowList"
                :key="row.code"
                class="sf-row"
                @click="openDiagnosis(row)"
              >
                <td class="col-rank num">
                  <span class="sf-rank-badge" :class="{ top3: row.rank <= 3 }">{{ row.rank }}</span>
                </td>
                <td>
                  <a
                    href="javascript:void(0)"
                    class="sf-stock-link"
                    @click.prevent.stop="openDiagnosis(row)"
                  >
                    <span class="sf-stock-name">{{ row.name }}</span>
                    <span class="sf-stock-code num">{{ row.code }}</span>
                    <span v-if="row.industry" class="sf-industry">{{ row.industry }}</span>
                  </a>
                </td>
                <td class="num">{{ fmtPrice(row.price) }}</td>
                <td class="num" :class="valClass(row.changePct)">{{ fmtPct(row.changePct) }}</td>
                <td class="num" :class="valClass(row.mainNet)">{{ fmtAmt(row.mainNet) }}</td>
                <td class="num" :class="valClass(row.mainRatio)">{{ fmtPct(row.mainRatio) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- 视图 B：全字段详表 -->
    <section v-else v-loading="loading" class="sf-card sf-detail-card">
      <div class="sf-card-head">
        <div class="sf-card-title-wrap">
          <el-radio-group v-if="!keyword.trim()" v-model="direction" size="small" @change="onDirectionChange">
            <el-radio-button label="inflow">主力净流入排行</el-radio-button>
            <el-radio-button label="outflow">主力净流出排行</el-radio-button>
          </el-radio-group>
          <el-tag v-else size="small" type="primary" effect="plain">
            关键词检索：{{ keyword.trim() }}（共 {{ detailTotal }} 条）
          </el-tag>
          <span class="sf-card-badge">点击表头可排序</span>
        </div>
        <span class="sf-card-badge num">共 {{ detailTotal }} 条</span>
      </div>

      <el-table
        :data="detailItems"
        size="small"
        stripe
        border
        style="width: 100%"
        :default-sort="{ prop: sortBy, order: sortOrder === 'asc' ? 'ascending' : 'descending' }"
        @sort-change="onDetailSortChange"
      >
        <el-table-column prop="rank" label="排名" width="60" align="center" fixed="left">
          <template #default="{ row }">
            <span class="num">{{ row.rank }}</span>
          </template>
        </el-table-column>

        <el-table-column label="代码 / 名称" min-width="156" fixed="left">
          <template #default="{ row }">
            <a
              href="javascript:void(0)"
              class="sf-stock-link"
              @click.prevent.stop="openDiagnosis(row)"
            >
              <span class="sf-stock-name">{{ row.name }}</span>
              <span class="sf-stock-code num">{{ row.code }}</span>
            </a>
          </template>
        </el-table-column>

        <el-table-column label="所属行业" width="96" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="sf-industry-cell">{{ row.industry || '—' }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="price" label="最新价" width="84" align="right" sortable="custom">
          <template #default="{ row }">
            <span class="num">{{ fmtPrice(row.price) }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="changePct" label="涨跌幅" width="90" align="right" sortable="custom">
          <template #default="{ row }">
            <span class="num" :class="valClass(row.changePct)">{{ fmtPct(row.changePct) }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="mainNet" label="主力净额 / 占比" min-width="124" align="right" sortable="custom">
          <template #default="{ row }">
            <div class="sf-dual-cell num">
              <span :class="valClass(row.mainNet)">{{ fmtAmt(row.mainNet) }}</span>
              <span class="sf-sub-ratio" :class="valClass(row.mainRatio)">{{ fmtPct(row.mainRatio) }}</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column prop="superNet" label="超大单净额 / 占比" min-width="132" align="right" sortable="custom">
          <template #default="{ row }">
            <div class="sf-dual-cell num">
              <span :class="valClass(row.superNet)">{{ fmtAmt(row.superNet) }}</span>
              <span class="sf-sub-ratio" :class="valClass(row.superRatio)">{{ fmtPct(row.superRatio) }}</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column prop="largeNet" label="大单净额 / 占比" min-width="124" align="right" sortable="custom">
          <template #default="{ row }">
            <div class="sf-dual-cell num">
              <span :class="valClass(row.largeNet)">{{ fmtAmt(row.largeNet) }}</span>
              <span class="sf-sub-ratio" :class="valClass(row.largeRatio)">{{ fmtPct(row.largeRatio) }}</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column prop="mediumNet" label="中单净额 / 占比" min-width="124" align="right" sortable="custom">
          <template #default="{ row }">
            <div class="sf-dual-cell num">
              <span :class="valClass(row.mediumNet)">{{ fmtAmt(row.mediumNet) }}</span>
              <span class="sf-sub-ratio" :class="valClass(row.mediumRatio)">{{ fmtPct(row.mediumRatio) }}</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column prop="smallNet" label="小单净额 / 占比" min-width="124" align="right" sortable="custom">
          <template #default="{ row }">
            <div class="sf-dual-cell num">
              <span :class="valClass(row.smallNet)">{{ fmtAmt(row.smallNet) }}</span>
              <span class="sf-sub-ratio" :class="valClass(row.smallRatio)">{{ fmtPct(row.smallRatio) }}</span>
            </div>
          </template>
        </el-table-column>
      </el-table>

      <div v-if="detailTotal > pageSize && !keyword.trim()" class="sf-pager">
        <el-pagination
          small
          background
          layout="total, prev, pager, next"
          :total="detailTotal"
          :page-size="pageSize"
          :current-page="page"
          @current-change="onPageChange"
        />
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, inject, onActivated, onDeactivated, onMounted, onUnmounted, ref } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import { getStockFlowOverview, getStockFlowRanking } from '@/api/stockFundFlow'
import { isRequestCanceled } from '@/utils/request'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const periodOptions = [
  { value: '1', label: '今日实时' },
  { value: '3', label: '3日' },
  { value: '5', label: '5日' },
  { value: '10', label: '10日' },
]

const marketOptions = [
  { value: 'all', label: '全部 A 股' },
  { value: 'main', label: '沪深主板' },
  { value: 'cyb', label: '创业板' },
  { value: 'kcb', label: '科创板' },
  { value: 'bj', label: '北交所' },
]

const viewMode = ref('dual')
const period = ref('1')
const market = ref('all')
const excludeSt = ref(true)
const keyword = ref('')
const topN = 20

const inflowSort = ref('net')
const outflowSort = ref('net')

const direction = ref('inflow')
const sortBy = ref('mainNet')
const sortOrder = ref('desc')
const page = ref(1)
const pageSize = 50

const overviewData = ref(null)
const detailItems = ref([])
const detailTotal = ref(0)

const loading = ref(false)
const manualRefreshing = ref(false)
const errorMsg = ref('')
const degraded = ref(false)
const noticeMsg = ref('')
const marketStatus = ref('')
const updatedAt = ref('')

let viewActive = true
let requestSeq = 0
let activeController = null
let kwTimer = null

const periodLabel = computed(() => periodOptions.find((x) => x.value === period.value)?.label || '今日实时')
const marketLabel = computed(() => marketOptions.find((x) => x.value === market.value)?.label || '全部 A 股')
const formattedUpdatedAt = computed(() => (updatedAt.value ? updatedAt.value.slice(0, 19).replace('T', ' ') : ''))
const summary = computed(() => overviewData.value?.summary || {})
const netSampleDiff = computed(() => {
  const ins = summary.value?.inflowSampleSum
  const outs = summary.value?.outflowSampleSum
  if (ins == null || outs == null) return null
  return Number(ins) + Number(outs)
})
const inflowList = computed(() => overviewData.value?.inflowList || [])
const outflowList = computed(() => overviewData.value?.outflowList || [])

function cancelInflight() {
  if (activeController) {
    activeController.abort()
    activeController = null
  }
}

function valClass(val) {
  if (val == null || Number.isNaN(Number(val)) || Number(val) === 0) return 'flat'
  return Number(val) > 0 ? 'rise' : 'fall'
}

function fmtPrice(val) {
  if (val == null || Number.isNaN(Number(val))) return '—'
  return Number(val).toFixed(2)
}

function fmtPct(val) {
  if (val == null || Number.isNaN(Number(val))) return '—'
  const num = Number(val)
  return `${num > 0 ? '+' : ''}${num.toFixed(2)}%`
}

function fmtAmt(val) {
  if (val == null || Number.isNaN(Number(val))) return '—'
  const num = Number(val)
  const sign = num > 0 ? '+' : num < 0 ? '-' : ''
  const abs = Math.abs(num)
  if (abs >= 1e8) return `${sign}${(abs / 1e8).toFixed(2)}亿`
  if (abs >= 1e4) return `${sign}${(abs / 1e4).toFixed(0)}万`
  return `${sign}${abs.toFixed(0)}元`
}

function openDiagnosis(row) {
  if (row?.code && openStockDiagnosis) {
    openStockDiagnosis(row.code, row.name || '')
  }
}

async function loadData(silent = false) {
  if (!viewActive) return
  cancelInflight()
  const controller = new AbortController()
  activeController = controller
  const seq = ++requestSeq

  if (!silent) loading.value = true
  errorMsg.value = ''

  try {
    const cleanKw = keyword.value.trim()
    if (viewMode.value === 'dual' && !cleanKw) {
      const data = await getStockFlowOverview(
        {
          period: period.value,
          market: market.value,
          exclude_st: excludeSt.value,
          top_n: topN,
          inflow_sort: inflowSort.value,
          outflow_sort: outflowSort.value,
        },
        controller.signal,
        { silent }
      )
      if (!viewActive || seq !== requestSeq) return
      overviewData.value = data
      degraded.value = Boolean(data?.degraded)
      noticeMsg.value = data?.notice || ''
      marketStatus.value = data?.marketStatus || ''
      updatedAt.value = data?.updatedAt || ''
    } else {
      const [ov, rk] = await Promise.all([
        overviewData.value
          ? Promise.resolve(overviewData.value)
          : getStockFlowOverview(
              { period: period.value, market: market.value, exclude_st: excludeSt.value, top_n: topN },
              controller.signal,
              { silent: true }
            ).catch(() => null),
        getStockFlowRanking(
          {
            direction: direction.value,
            period: period.value,
            market: market.value,
            exclude_st: excludeSt.value,
            sort_by: sortBy.value,
            sort_order: sortOrder.value,
            keyword: cleanKw || undefined,
            page: page.value,
            page_size: pageSize,
          },
          controller.signal,
          { silent }
        ),
      ])
      if (!viewActive || seq !== requestSeq) return
      if (ov && !overviewData.value) overviewData.value = ov
      detailItems.value = rk?.items || []
      detailTotal.value = rk?.total || 0
      degraded.value = Boolean(rk?.degraded)
      noticeMsg.value = rk?.notice || ''
      marketStatus.value = rk?.marketStatus || ''
      updatedAt.value = rk?.updatedAt || ''
    }
  } catch (err) {
    if (isRequestCanceled(err) || seq !== requestSeq) return
    errorMsg.value = err?.response?.data?.message || err?.message || '请稍后重试'
  } finally {
    if (seq === requestSeq) {
      loading.value = false
      manualRefreshing.value = false
    }
  }
}

async function handleManualRefresh() {
  manualRefreshing.value = true
  await loadData(false)
}

function onViewModeChange() {
  page.value = 1
  loadData(false)
}

function onPeriodChange(val) {
  if (period.value === val) return
  period.value = val
  page.value = 1
  overviewData.value = null
  loadData(false)
}

function onFilterChange() {
  page.value = 1
  overviewData.value = null
  loadData(false)
}

function onDualSortChange(side, mode) {
  if (side === 'inflow') {
    if (inflowSort.value === mode) return
    inflowSort.value = mode
  } else {
    if (outflowSort.value === mode) return
    outflowSort.value = mode
  }
  loadData(false)
}

function onDirectionChange(val) {
  direction.value = val
  sortBy.value = 'mainNet'
  sortOrder.value = val === 'outflow' ? 'asc' : 'desc'
  page.value = 1
  loadData(false)
}

function onDetailSortChange({ prop, order }) {
  if (!prop || !order) return
  sortBy.value = prop
  sortOrder.value = order === 'ascending' ? 'asc' : 'desc'
  page.value = 1
  loadData(false)
}

function onPageChange(nextPage) {
  page.value = nextPage
  loadData(false)
}

function onKeywordInput() {
  clearTimeout(kwTimer)
  kwTimer = setTimeout(() => {
    if (keyword.value.trim() && viewMode.value !== 'detail') {
      viewMode.value = 'detail'
    }
    page.value = 1
    loadData(false)
  }, 320)
}

function onKeywordClear() {
  clearTimeout(kwTimer)
  page.value = 1
  loadData(false)
}

function resetFilters() {
  clearTimeout(kwTimer)
  period.value = '1'
  market.value = 'all'
  excludeSt.value = true
  keyword.value = ''
  direction.value = 'inflow'
  sortBy.value = 'mainNet'
  sortOrder.value = 'desc'
  inflowSort.value = 'net'
  outflowSort.value = 'net'
  page.value = 1
  overviewData.value = null
  loadData(false)
}

useAutoRefresh('CapitalStockFlow', async (silent = true) => {
  if (!viewActive || document.hidden || manualRefreshing.value) return
  await loadData(silent)
})

function onVisibilityChange() {
  if (document.hidden) {
    cancelInflight()
    loading.value = false
  }
}

onMounted(() => {
  document.addEventListener('visibilitychange', onVisibilityChange)
  loadData(false)
})

onActivated(() => {
  const resumed = !viewActive
  viewActive = true
  if (resumed) loadData(true)
})

onDeactivated(() => {
  viewActive = false
  clearTimeout(kwTimer)
  cancelInflight()
  loading.value = false
})

onUnmounted(() => {
  viewActive = false
  document.removeEventListener('visibilitychange', onVisibilityChange)
  clearTimeout(kwTimer)
  cancelInflight()
})
</script>

<style scoped>
.stock-flow-page {
  min-width: 0;
  padding: 14px 16px 28px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  background: var(--dash-bg, var(--el-bg-color-page));
  color: var(--dash-text-primary, var(--el-text-color-primary));
  box-sizing: border-box;
}

.sf-topbar,
.sf-toolbar-card,
.sf-card,
.sf-kpi-card {
  background: var(--dash-surface-card, var(--dash-card-bg, var(--el-bg-color)));
  border: 1px solid var(--dash-border, var(--el-border-color-light));
  border-radius: 10px;
}

.sf-topbar {
  padding: 12px 16px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}

.sf-title-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.sf-page-title {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
}

.sf-update-time {
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sf-topbar-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.sf-toolbar-card {
  padding: 10px 14px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}

.sf-filter-group,
.sf-search-group {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.sf-label {
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sf-period-pills {
  display: inline-flex;
  gap: 4px;
  padding: 2px;
  border-radius: 8px;
  background: var(--dash-surface-subtle, var(--el-fill-color-light));
  border: 1px solid var(--dash-border, var(--el-border-color-lighter));
}

.sf-pill {
  border: 0;
  background: transparent;
  color: var(--dash-text-secondary, var(--el-text-color-regular));
  font-size: 12px;
  padding: 4px 10px;
  border-radius: 6px;
  cursor: pointer;
}

.sf-pill.active {
  background: #2563eb;
  color: #ffffff;
  font-weight: 600;
}

.sf-kpi-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}

.sf-kpi-card {
  padding: 12px 14px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.sf-kpi-card.clickable {
  cursor: pointer;
  transition: border-color 0.15s;
}

.sf-kpi-card.clickable:hover {
  border-color: var(--el-color-primary);
}

.sf-kpi-lbl,
.sf-kpi-sub {
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sf-kpi-name {
  font-size: 15px;
  font-weight: 700;
}

.sf-kpi-val {
  font-size: 14px;
  font-weight: 600;
}

.sf-code,
.sf-sep {
  margin-left: 4px;
  margin-right: 4px;
  font-size: 12px;
  font-weight: 500;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sf-dual-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.sf-card {
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  min-width: 0;
}

.sf-card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.sf-card-title-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.sf-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
}

.sf-dot-rise {
  background: #ef4444;
}

.sf-dot-fall {
  background: #10b981;
}

.sf-card-title {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
}

.sf-card-badge {
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sf-sort-toggle {
  display: inline-flex;
  gap: 4px;
  padding: 2px;
  border-radius: 6px;
  background: var(--dash-surface-subtle, var(--el-fill-color-light));
}

.sf-mini-btn {
  border: 0;
  background: transparent;
  color: var(--dash-text-secondary, var(--el-text-color-regular));
  font-size: 12px;
  padding: 3px 8px;
  border-radius: 4px;
  cursor: pointer;
}

.sf-mini-btn.active {
  background: #2563eb;
  color: #ffffff;
  font-weight: 600;
}

.sf-table-scroll {
  overflow-x: auto;
}

.sf-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 12.5px;
}

.sf-table th {
  text-align: left;
  padding: 8px 6px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
  font-weight: 600;
  border-bottom: 1px solid var(--dash-border, var(--el-border-color-lighter));
  white-space: nowrap;
}

.sf-table th.num,
.sf-table td.num {
  text-align: right;
  white-space: nowrap;
}

.sf-table th.col-rank,
.sf-table td.col-rank {
  width: 38px;
  text-align: center;
}

.sf-row {
  cursor: pointer;
  border-bottom: 1px solid var(--dash-border, var(--el-border-color-extra-light));
}

.sf-row:hover {
  background: var(--dash-surface-subtle, var(--el-fill-color-light));
}

.sf-row td {
  padding: 8px 6px;
}

.sf-rank-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  border-radius: 4px;
  font-size: 11.5px;
  font-weight: 700;
  background: var(--dash-surface-subtle, var(--el-fill-color));
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sf-rank-badge.top3 {
  background: #ef4444;
  color: #ffffff;
}

.sf-stock-link {
  display: inline-flex;
  align-items: baseline;
  gap: 5px;
  text-decoration: none;
  color: inherit;
}

.sf-stock-link:hover .sf-stock-name {
  color: var(--el-color-primary);
  text-decoration: underline;
}

.sf-stock-name {
  font-weight: 600;
  color: var(--dash-text-primary, var(--el-text-color-primary));
}

.sf-stock-code {
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sf-industry {
  font-size: 11.5px;
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--dash-surface-subtle, var(--el-fill-color-light));
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sf-industry-cell {
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sf-dual-cell {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  line-height: 1.3;
}

.sf-sub-ratio {
  font-size: 11.5px;
  opacity: 0.88;
}

.sf-pager {
  display: flex;
  justify-content: flex-end;
  padding-top: 6px;
}

.num {
  font-variant-numeric: tabular-nums;
}

.rise {
  color: #ef4444;
  font-weight: 600;
}

.fall {
  color: #10b981;
  font-weight: 600;
}

.flat {
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

@media (max-width: 1180px) {
  .sf-kpi-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .sf-dual-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}

@media (max-width: 680px) {
  .sf-kpi-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
