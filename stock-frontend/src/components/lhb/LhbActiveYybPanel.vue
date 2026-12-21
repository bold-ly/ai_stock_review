<template>
  <div class="module-panel">
    <div v-if="vipRestricted" class="vip-lock-card">
      <div class="lock-title">VIP3 专属功能 — 每日活跃营业部</div>
      <div class="lock-desc">营业部级资金动向与个股联动追踪为 VIP3 会员专属权限，升级会员即可解锁。</div>
    </div>

    <template v-else>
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
          <el-input
            v-model="keyword"
            size="small"
            clearable
            placeholder="搜索营业部名称或代码"
            style="width: 190px"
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
        :notice="errorMsg || meta.countNote"
      />

      <div class="table-card">
        <el-table
          :data="items"
          v-loading="loading"
          size="small"
          empty-text="暂无活跃营业部数据"
          :default-sort="{ prop: 'netAmount', order: 'descending' }"
          @sort-change="handleSort"
        >
          <el-table-column prop="rank" label="#" width="50" align="center" />
          <el-table-column prop="yybName" label="营业部名称" min-width="220" show-overflow-tooltip />
          <el-table-column prop="yybCode" label="营业部代码" width="98" />
          <el-table-column prop="buyAppearances" label="买入个股数(次)" width="118" align="right" sortable="custom">
            <template #default="{ row }">{{ formatInt(row.buyAppearances) }}</template>
          </el-table-column>
          <el-table-column prop="sellAppearances" label="卖出个股数(次)" width="118" align="right" sortable="custom">
            <template #default="{ row }">{{ formatInt(row.sellAppearances) }}</template>
          </el-table-column>
          <el-table-column prop="distinctStockCount" label="去重买入股数" width="110" align="right" sortable="custom">
            <template #default="{ row }">{{ formatInt(row.distinctStockCount) }}</template>
          </el-table-column>
          <el-table-column prop="buyAmount" label="买入总金额" width="118" align="right" sortable="custom">
            <template #default="{ row }"><span class="text-rise">{{ formatYuanAmount(row.buyAmount) }}</span></template>
          </el-table-column>
          <el-table-column prop="sellAmount" label="卖出总金额" width="118" align="right" sortable="custom">
            <template #default="{ row }"><span class="text-fall">{{ formatYuanAmount(row.sellAmount) }}</span></template>
          </el-table-column>
          <el-table-column prop="netAmount" label="净买卖金额" width="120" align="right" sortable="custom">
            <template #default="{ row }">
              <span :class="getDirectionColorClass(row.netAmount)">{{ formatYuanAmount(row.netAmount, { showPlus: true }) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="相关股票" min-width="220">
            <template #default="{ row }">
              <div class="rel-stocks">
                <template v-for="st in (row.relatedStocks || [])" :key="st.code || st.name">
                  <a
                    v-if="st.code"
                    href="javascript:void(0)"
                    class="rel-stock-chip"
                    @click.prevent.stop="openStockDiagnosis?.(st.code, st.name)"
                  >
                    {{ st.name }}
                  </a>
                  <span v-else class="rel-stock-chip muted-chip">{{ st.name }}</span>
                </template>
                <span v-if="!(row.relatedStocks || []).length" class="muted">—</span>
              </div>
            </template>
          </el-table-column>
        </el-table>

        <div class="pagination-wrapper">
          <span class="total-text">共 {{ total }} 家营业部</span>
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
    </template>
  </div>
</template>

<script setup>
import { inject, onMounted, onUnmounted, reactive, ref } from 'vue'
import { getLhbActiveYyb } from '@/api/dragonTiger'
import { getLhbLatestDate } from '@/utils/dateDefaults'
import { isRequestCanceled } from '@/utils/request'
import { formatInt, formatYuanAmount, getDirectionColorClass } from '@/utils/lhbFormatters'
import { createLatestRequestState } from '@/utils/lhbRequestState'
import LhbStatusBanner from './LhbStatusBanner.vue'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const days = ref(1)
const targetDate = ref(getLhbLatestDate())
const keyword = ref('')
const sortBy = ref('netAmount')
const sortOrder = ref('desc')
const page = ref(1)
const pageSize = ref(20)

const vipRestricted = ref(false)
const loading = ref(false)
const errorMsg = ref('')
const dataStatus = ref('ready')
const total = ref(0)
const items = ref([])
const meta = reactive({
  source: '东方财富',
  dateRangeText: '',
  updatedAt: '',
  countNote: '',
})

const reqState = createLatestRequestState((val) => { loading.value = val })

async function loadData(silent = false) {
  const req = reqState.begin({ silent })
  errorMsg.value = ''

  try {
    const res = await getLhbActiveYyb(
      {
        date: targetDate.value || undefined,
        days: days.value,
        keyword: keyword.value.trim() || undefined,
        sort_by: sortBy.value,
        sort_order: sortOrder.value,
        page: page.value,
        pageSize: pageSize.value,
      },
      req.signal,
      { silent: true }
    )
    if (!reqState.isCurrent(req)) return
    vipRestricted.value = false
    const d = res?.data
    if (res?.success && d) {
      items.value = d.items || []
      total.value = d.total ?? 0
      dataStatus.value = d.status || 'ready'
      meta.source = d.source || meta.source
      const dr = d.dateRange || []
      meta.dateRangeText = dr.length === 2 ? (dr[0] === dr[1] ? dr[0] : `${dr[0]} ~ ${dr[1]}`) : ''
      meta.updatedAt = d.updatedAt || ''
      meta.countNote = d.countNote || ''
    }
  } catch (err) {
    if (isRequestCanceled(err) || !reqState.isCurrent(req)) return
    if (err?.response?.status === 403) {
      vipRestricted.value = true
      return
    }
    dataStatus.value = 'error'
    errorMsg.value = '获取每日活跃营业部失败'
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
    sortBy.value = 'netAmount'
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
.vip-lock-card {
  padding: 28px 24px; border-radius: 8px; border: 1px dashed var(--dash-grid-border);
  background: var(--card-bg-color); text-align: center;
  .lock-title { font-size: 16px; font-weight: 700; color: var(--text-color-primary); margin-bottom: 6px; }
  .lock-desc { font-size: 13px; color: var(--dash-text-sub); }
}
.module-toolbar {
  display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px;
  padding: 10px 14px; border-radius: 8px; background: var(--card-bg-color); border: 1px solid var(--dash-grid-border);
}
.toolbar-group { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.ctrl-label { font-size: 12px; color: var(--dash-text-label); }
.table-card {
  border: 1px solid var(--dash-grid-border); border-radius: 8px; background: var(--card-bg-color); padding: 12px;
}
.rel-stocks { display: flex; flex-wrap: wrap; gap: 4px; }
.rel-stock-chip {
  font-size: 12px; color: var(--dash-link); text-decoration: none; padding: 1px 6px;
  border-radius: 4px; background: var(--dash-box-bg); border: 1px solid var(--border-color-lighter);
}
.rel-stock-chip:hover { border-color: var(--dash-link); }
.muted { color: var(--dash-text-sub); }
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
</style>
