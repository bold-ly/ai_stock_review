<template>
  <div class="detail-container">
    <!-- Header Cards -->
    <div class="summary-cards">
      <div class="summary-card">
        <div class="card-title">买入</div>
        <div class="card-value is-positive">{{ onlyExit ? '0.00千万' : summary.buy }}</div>
      </div>
      <div class="summary-card">
        <div class="card-title">卖出</div>
        <div class="card-value is-negative">{{ onlyExit ? '0.00千万' : summary.sell }}</div>
      </div>
      <div class="summary-card">
        <div class="card-title">净买入</div>
        <div
          class="card-value"
          :class="onlyExit ? 'is-muted' : (summary.net && summary.net.startsWith('-') ? 'is-negative' : 'is-positive')"
        >
          {{ onlyExit ? '今日未上榜' : summary.net }}
        </div>
      </div>
      <div class="summary-card">
        <div class="card-title">较前日动作</div>
        <div class="card-value card-value-action">
          <template v-if="seatFund8 && seatFund8.seatStateLabel">
            <span class="action-badge" :style="{ '--st-color': seatStateMeta?.color || '#64748b' }">
              {{ seatFund8.seatStateLabel }}
            </span>
            <span class="action-delta" :class="seatFund8.delta > 0 ? 'is-positive' : (seatFund8.delta < 0 ? 'is-negative' : 'is-muted')">
              {{ formatYuanDelta(seatFund8.delta) }}
            </span>
          </template>
          <span v-else class="is-muted">--</span>
        </div>
      </div>
    </div>

    <!-- Table Section -->
    <div class="table-section">
      <div class="table-header">
        <div class="table-header-left">
          <span class="table-title">{{ currentName || '请选择游资席位' }}</span>
          <span class="table-subtitle">点击左侧列表切换查看明细</span>
          <el-tooltip
            content="统计口径说明：右侧卡片与明细已剔除同笔交易多规则重复披露及3日榜重叠累计，还原单日真实成交；「资金行为」与「较前日」严格复用市场分析资金 8 态口径（按营业部×个股连续交易日计算）。"
            placement="top"
            effect="dark"
          >
            <span class="cal-badge">
              <el-icon><QuestionFilled /></el-icon>
              口径说明
            </span>
          </el-tooltip>
        </div>

        <el-radio-group
          v-if="exitedStocks.length > 0"
          v-model="detailViewMode"
          size="small"
          class="view-mode-group"
        >
          <el-radio-button label="today" :disabled="onlyExit">当日明细</el-radio-button>
          <el-radio-button label="all" :disabled="onlyExit">含离场 ({{ exitedStocks.length }})</el-radio-button>
          <el-radio-button label="exit">仅离场 ({{ exitedStocks.length }})</el-radio-button>
        </el-radio-group>
      </div>

      <el-table
        :data="displayRows"
        v-loading="loading"
        style="width: 100%; flex: 1; height: 100%;"
        height="100%"
        class="custom-table"
        header-row-class-name="custom-header"
        :row-class-name="getRowClassName"
      >
        <el-table-column prop="type" label="买卖" width="76" align="center">
          <template #default="scope">
            <span v-if="scope.row.isExitRow" class="is-muted">离场</span>
            <span v-else :class="scope.row.type === '买入' ? 'is-positive' : 'is-negative'">{{ scope.row.type }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="stockCode" label="股票代码" width="96" align="center">
          <template #default="scope">
            <a
              href="javascript:void(0)"
              class="stock-link"
              @click.prevent.stop="openStockDiagnosis?.(scope.row.stockCode, scope.row.stockName)"
            >{{ scope.row.stockCode }}</a>
          </template>
        </el-table-column>
        <el-table-column prop="stockName" label="股票名称" width="110" align="center">
          <template #default="scope">
            <a
              href="javascript:void(0)"
              class="stock-link"
              @click.prevent.stop="openStockDiagnosis?.(scope.row.stockCode, scope.row.stockName)"
            >{{ scope.row.stockName }}</a>
          </template>
        </el-table-column>
        <el-table-column label="资金行为" width="92" align="center">
          <template #default="scope">
            <el-tooltip
              v-if="scope.row.fund8StateMeta"
              :content="scope.row.fund8StateMeta.desc"
              placement="top"
              effect="dark"
            >
              <span
                class="behavior-pill"
                :style="{ '--st-color': scope.row.fund8StateMeta.color }"
              >
                {{ scope.row.fund8StateMeta.label }}
              </span>
            </el-tooltip>
            <span v-else class="is-muted">--</span>
          </template>
        </el-table-column>
        <el-table-column label="较前日" width="112" align="center">
          <template #default="scope">
            <span
              v-if="scope.row.fund8DeltaText"
              class="delta-num"
              :class="scope.row.fund8Delta > 0 ? 'is-positive' : (scope.row.fund8Delta < 0 ? 'is-negative' : 'is-muted')"
            >
              {{ scope.row.fund8DeltaText }}
            </span>
            <span v-else class="is-muted">--</span>
          </template>
        </el-table-column>
        <el-table-column prop="periodType" label="类型" width="82" align="center">
          <template #default="scope">
            <el-tag
              v-if="scope.row.isExitRow"
              size="small"
              type="info"
              effect="plain"
            >
              昨日净买
            </el-tag>
            <el-tag
              v-else
              size="small"
              :type="scope.row.periodType === '3日榜' ? 'danger' : (scope.row.periodType === '高换手' ? 'warning' : 'primary')"
              effect="plain"
            >
              {{ scope.row.periodType || '单日榜' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="reason" label="上榜原因" min-width="170" show-overflow-tooltip>
          <template #default="scope">
            <span class="reason-text">{{ scope.row.reason || '--' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="limitInfo" label="题材概念" min-width="180" show-overflow-tooltip>
          <template #default="scope">
            <span class="limit-info-text">{{ scope.row.limitInfo || '--' }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="price" label="最新价" width="80" align="center" />
        <el-table-column prop="change" label="涨幅" width="80" align="center" />
        <el-table-column prop="amount" label="金额（千万）" width="108" align="center">
          <template #default="scope">
            <span v-if="scope.row.isExitRow" class="is-muted">--</span>
            <span v-else :class="scope.row.type === '买入' ? 'is-positive' : 'is-negative'">{{ scope.row.amount }}</span>
          </template>
        </el-table-column>
      </el-table>

      <!-- Pagination -->
      <div class="pagination-wrapper" v-if="detailViewMode !== 'exit' && !onlyExit">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50]"
          layout="sizes, prev, pager, next"
          :total="total"
          @size-change="handleSizeChange"
          @current-change="handleCurrentChange"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch, inject } from 'vue'
import { QuestionFilled } from '@element-plus/icons-vue'
import { getHotMoneyDetail } from '@/api/hotMoney'
import { ATTACK_STATES, RETREAT_STATES } from '@/api/marketAnalysis'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const stateMetaMap = Object.fromEntries(
  [...ATTACK_STATES, ...RETREAT_STATES].map((s) => [s.key, s])
)

const props = defineProps({
  currentName: {
    type: String,
    default: ''
  },
  currentDate: {
    type: String,
    default: ''
  },
  currentYybCode: {
    type: String,
    default: ''
  },
  onlyExit: {
    type: Boolean,
    default: false
  },
  fund8Data: {
    type: Object,
    default: null
  },
  activeStateFilter: {
    type: String,
    default: ''
  }
})

const loading = ref(false)
const summary = ref({ buy: '0.00千万', sell: '0.00千万', net: '0.00千万' })
const tableData = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(10)
const detailViewMode = ref('today')

const seatFund8 = computed(() => {
  if (!props.currentYybCode || !props.fund8Data?.hasData) return null
  return props.fund8Data.seats?.[props.currentYybCode] || null
})

const seatStateMeta = computed(() => {
  const key = seatFund8.value?.seatState
  return key ? stateMetaMap[key] || null : null
})

const exitedStocks = computed(() => seatFund8.value?.exitedStocks || [])

const formatYuanDelta = (val) => {
  if (val === null || val === undefined || Number.isNaN(Number(val))) return ''
  const num = Number(val)
  const sign = num > 0 ? '+' : num < 0 ? '-' : ''
  const abs = Math.abs(num)
  if (abs >= 1e8) return `${sign}${(abs / 1e8).toFixed(2)}亿`
  if (abs >= 1e7) return `${sign}${(abs / 1e7).toFixed(2)}千万`
  if (abs >= 1e4) return `${sign}${(abs / 1e4).toFixed(0)}万`
  return `${sign}${abs.toFixed(0)}元`
}

const decoratedTodayRows = computed(() => {
  const stocksMap = seatFund8.value?.stocks || {}
  return tableData.value.map((row) => {
    const f8 = stocksMap[String(row.stockCode || '')] || null
    const stMeta = f8?.state ? stateMetaMap[f8.state] || null : null
    const deltaVal = f8 ? Number(f8.delta) : null
    return {
      ...row,
      isExitRow: false,
      fund8StateMeta: stMeta,
      fund8Delta: deltaVal,
      fund8DeltaText: f8 ? formatYuanDelta(deltaVal) : ''
    }
  })
})

const decoratedExitRows = computed(() => {
  const exitMeta = stateMetaMap.exit
  const prevDate = props.fund8Data?.prevDate || '前日'
  return exitedStocks.value.map((s) => ({
    type: '离场',
    stockCode: s.stockCode,
    stockName: s.stockName,
    periodType: '昨日净买',
    reason: `${prevDate} 净买入 ${formatYuanDelta(s.prevNet)}，今日无上榜记录`,
    limitInfo: '--',
    price: '-',
    change: '-',
    amount: '--',
    isExitRow: true,
    fund8StateMeta: exitMeta,
    fund8Delta: Number(s.delta || 0),
    fund8DeltaText: formatYuanDelta(s.delta)
  }))
})

const displayRows = computed(() => {
  if (props.onlyExit || detailViewMode.value === 'exit') {
    return decoratedExitRows.value
  }
  if (detailViewMode.value === 'all') {
    return [...decoratedTodayRows.value, ...decoratedExitRows.value]
  }
  return decoratedTodayRows.value
})

const getRowClassName = ({ row }) => {
  if (row.isExitRow) return 'exit-detail-row'
  if (props.activeStateFilter && row.fund8StateMeta?.key === props.activeStateFilter) {
    return 'matched-state-row'
  }
  return ''
}

const fetchDetail = async () => {
  if (!props.currentYybCode || props.onlyExit) {
    tableData.value = []
    total.value = 0
    summary.value = { buy: '0.00千万', sell: '0.00千万', net: '0.00千万' }
    return
  }

  loading.value = true
  try {
    const res = await getHotMoneyDetail({
      date: props.currentDate,
      yyb_code: props.currentYybCode,
      page: currentPage.value,
      page_size: pageSize.value
    })
    if (res.success && res.data) {
      summary.value = res.data.summary || { buy: '0.00千万', sell: '0.00千万', net: '0.00千万' }
      tableData.value = res.data.list || []
      total.value = res.data.total || 0
    }
  } catch (error) {
    console.error('Failed to fetch hot money detail', error)
  } finally {
    loading.value = false
  }
}

watch(
  [() => props.currentYybCode, () => props.currentDate, () => props.onlyExit],
  () => {
    currentPage.value = 1
    if (props.onlyExit) {
      detailViewMode.value = 'exit'
    } else if (props.activeStateFilter === 'exit' && exitedStocks.value.length > 0) {
      detailViewMode.value = 'all'
    } else {
      detailViewMode.value = 'today'
    }
    fetchDetail()
  },
  { immediate: true }
)

watch(
  () => props.activeStateFilter,
  (val) => {
    if (props.onlyExit) {
      detailViewMode.value = 'exit'
    } else if (val === 'exit' && exitedStocks.value.length > 0) {
      detailViewMode.value = 'all'
    }
  }
)

let lastPageSize = pageSize.value

const handleSizeChange = (val) => {
  if (val === lastPageSize) return
  lastPageSize = val
  currentPage.value = 1
  fetchDetail()
}

const handleCurrentChange = () => {
  fetchDetail()
}
</script>

<style scoped>
.detail-container {
  display: flex;
  flex-direction: column;
  height: 100%;
  gap: 16px;
}

.summary-cards {
  display: flex;
  gap: 16px;
}

.summary-card {
  flex: 1;
  background-color: var(--card-bg-color, var(--el-bg-color));
  border: 1px solid var(--border-color-base, var(--el-border-color-light));
  border-radius: 8px;
  padding: 16px 12px;
  text-align: center;
  box-shadow: var(--dash-panel-shadow, 0 4px 20px rgba(0, 0, 0, 0.25));
  transition: all 0.25s;
}

.summary-card:hover {
  border-color: var(--el-color-primary, rgba(0, 240, 255, 0.4));
}

.card-title {
  color: var(--text-color-secondary, var(--el-text-color-secondary));
  font-size: 13px;
  font-weight: 500;
  margin-bottom: 8px;
}

.card-value {
  font-size: 20px;
  font-weight: 700;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.card-value-action {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  font-size: 16px;
}

.action-badge,
.behavior-pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 2px 8px;
  border-radius: 4px;
  font-size: 12px;
  font-weight: 600;
  line-height: 1.35;
  color: var(--st-color);
  background: color-mix(in srgb, var(--st-color) 14%, transparent);
  border: 1px solid color-mix(in srgb, var(--st-color) 35%, transparent);
  white-space: nowrap;
}

.action-delta,
.delta-num {
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  font-weight: 600;
  font-size: 13px;
}

.is-positive {
  color: var(--color-rise, #ff3358);
}

.is-negative {
  color: var(--color-fall, #00e676);
}

.is-muted {
  color: var(--text-color-secondary, var(--el-text-color-secondary));
}

.table-section {
  flex: 1;
  background-color: var(--card-bg-color, var(--el-bg-color));
  border: 1px solid var(--border-color-base, var(--el-border-color-light));
  border-radius: 8px;
  padding: 16px;
  display: flex;
  flex-direction: column;
  min-height: 0;
  box-shadow: var(--dash-panel-shadow, 0 4px 20px rgba(0, 0, 0, 0.25));
}

.table-header {
  margin-bottom: 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 10px 12px;
}

.table-header-left {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.table-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-color-primary, var(--el-text-color-primary));
}

.cal-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--text-color-secondary, var(--el-text-color-secondary));
  background: color-mix(in srgb, var(--el-color-primary, #38bdf8) 10%, transparent);
  border: 1px solid color-mix(in srgb, var(--el-color-primary, #38bdf8) 28%, transparent);
  padding: 2px 8px;
  border-radius: 4px;
  cursor: pointer;
}

.table-subtitle {
  font-size: 12px;
  color: var(--text-color-secondary, var(--el-text-color-secondary));
}

.limit-info-text {
  color: var(--el-color-warning, #f59e0b);
  font-size: 12px;
}

.reason-text {
  color: var(--text-color-primary, var(--el-text-color-primary));
  font-size: 12px;
}

.stock-link {
  text-decoration: none;
  font-weight: 600;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  color: var(--dash-link, var(--el-color-primary));
}

.stock-link:hover {
  text-decoration: underline;
}

.pagination-wrapper {
  margin-top: 14px;
  display: flex;
  justify-content: flex-end;
}

:deep(.custom-table) {
  background: transparent !important;
  --el-table-bg-color: transparent;
  --el-table-tr-bg-color: transparent;
  --el-table-header-bg-color: var(--el-fill-color-light, rgba(10, 15, 30, 0.7));
  --el-table-row-hover-bg-color: var(--el-fill-color, rgba(0, 240, 255, 0.06));
  --el-table-border-color: var(--border-color-lighter, rgba(56, 189, 248, 0.1));
}

:deep(.custom-header th) {
  background-color: var(--el-fill-color-light, rgba(10, 15, 30, 0.8)) !important;
  color: var(--text-color-secondary, var(--el-text-color-secondary)) !important;
  font-weight: 600;
  font-size: 12px;
  border-bottom: 1px solid var(--border-color-light, rgba(56, 189, 248, 0.15)) !important;
}

:deep(.exit-detail-row) {
  opacity: 0.78;
}

:deep(.matched-state-row) {
  background-color: color-mix(in srgb, var(--el-color-primary, #3b82f6) 8%, transparent) !important;
}
</style>
