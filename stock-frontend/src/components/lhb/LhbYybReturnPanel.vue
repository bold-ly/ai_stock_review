<template>
  <div class="module-panel">
    <div v-if="vipRestricted" class="vip-lock-card">
      <div class="lock-title">VIP3 专属功能 — 营业部回报排行</div>
      <div class="lock-desc">营业部上榜后各观察窗口表现统计为 VIP3 会员专属权限，升级会员即可解锁。</div>
    </div>

    <template v-else>
      <div class="module-toolbar">
        <div class="toolbar-group">
          <span class="ctrl-label">统计周期</span>
          <el-radio-group v-model="cycle" size="small" @change="handleFilter">
            <el-radio-button value="1m">近1个月</el-radio-button>
            <el-radio-button value="3m">近3个月</el-radio-button>
            <el-radio-button value="6m">近6个月</el-radio-button>
            <el-radio-button value="1y">近1年</el-radio-button>
          </el-radio-group>

          <span class="ctrl-label ml-8">主排序窗口</span>
          <el-radio-group v-model="horizon" size="small" @change="handleHorizonChange">
            <el-radio-button :value="1">上榜后1日</el-radio-button>
            <el-radio-button :value="2">上榜后2日</el-radio-button>
            <el-radio-button :value="3">上榜后3日</el-radio-button>
            <el-radio-button :value="5">上榜后5日</el-radio-button>
            <el-radio-button :value="10">上榜后10日</el-radio-button>
          </el-radio-group>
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
        :date-text="meta.cycleLabel"
        :updated-at="meta.fetchedAt"
        :notice="errorMsg || meta.notice"
      />

      <div class="table-card">
        <LhbSyncedScrollTable :watch-key="`${items.length}-${loading}`">
        <el-table
          :data="items"
          max-height="520"
          :scrollbar-always-on="true"
          v-loading="loading"
          size="small"
          empty-text="暂无营业部回报排行数据"
          @sort-change="handleSort"
        >
          <el-table-column prop="rank" label="#" width="50" align="center" fixed="left" />
          <el-table-column prop="yybName" label="营业部名称" min-width="210" fixed="left" show-overflow-tooltip />

          <el-table-column
            v-for="h in [1, 2, 3, 5, 10]"
            :key="h"
            :label="`上榜后${h}日`"
            align="center"
          >
            <el-table-column :prop="`buyCount${h}d`" label="有效买入" width="108" align="right" sortable="custom">
              <template #default="{ row }">{{ formatInt(row[`buyCount${h}d`]) }}</template>
            </el-table-column>
            <el-table-column :prop="`avgReturn${h}d`" label="平均涨幅" width="108" align="right" sortable="custom">
              <template #default="{ row }">
                <span :class="getDirectionColorClass(row[`avgReturn${h}d`])">
                  {{ formatPct(row[`avgReturn${h}d`]) }}
                </span>
              </template>
            </el-table-column>
            <el-table-column :prop="`riseProb${h}d`" label="上涨概率" width="108" align="right" sortable="custom">
              <template #default="{ row }">
                <span :class="getProbColorClass(row[`riseProb${h}d`])">
                  {{ formatPct(row[`riseProb${h}d`], { showPlus: false }) }}
                </span>
              </template>
            </el-table-column>
          </el-table-column>
        </el-table>
        </LhbSyncedScrollTable>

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
import { onMounted, onUnmounted, reactive, ref } from 'vue'
import { getLhbYybReturnRanking } from '@/api/dragonTiger'
import { isRequestCanceled } from '@/utils/request'
import { formatInt, formatPct, getDirectionColorClass, getProbColorClass } from '@/utils/lhbFormatters'
import { createLatestRequestState } from '@/utils/lhbRequestState'
import LhbStatusBanner from './LhbStatusBanner.vue'
import LhbSyncedScrollTable from './LhbSyncedScrollTable.vue'

const cycle = ref('1m')
const horizon = ref(1)
const keyword = ref('')
const sortBy = ref('buyCount1d')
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
  cycleLabel: '近1个月',
  fetchedAt: '',
  notice: '',
})

const reqState = createLatestRequestState((val) => { loading.value = val })

async function loadData(silent = false) {
  const req = reqState.begin({ silent })
  errorMsg.value = ''

  try {
    const res = await getLhbYybReturnRanking(
      {
        cycle: cycle.value,
        horizon: horizon.value,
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
      meta.cycleLabel = d.cycleLabel || ''
      meta.fetchedAt = d.fetchedAt || ''
      meta.notice = d.notice || ''
    }
  } catch (err) {
    if (isRequestCanceled(err) || !reqState.isCurrent(req)) return
    if (err?.response?.status === 403) {
      vipRestricted.value = true
      return
    }
    dataStatus.value = 'error'
    errorMsg.value = '获取营业部回报排行失败'
  } finally {
    reqState.finish(req)
  }
}

function handleFilter() {
  page.value = 1
  loadData(false)
}

function handleHorizonChange(h) {
  sortBy.value = `avgReturn${h}d`
  sortOrder.value = 'desc'
  page.value = 1
  loadData(false)
}

function handleSort({ prop, order }) {
  if (!prop || !order) {
    sortBy.value = `buyCount${horizon.value}d`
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
.ml-8 { margin-left: 8px; }
.table-card {
  border: 1px solid var(--dash-grid-border); border-radius: 8px; background: var(--card-bg-color); padding: 12px;
}
.pagination-wrapper {
  display: flex; justify-content: flex-end; align-items: center; margin-top: 12px; padding-top: 10px;
  border-top: 1px solid var(--dash-grid-border);
}
.total-text { font-size: 12px; color: var(--dash-text-label); margin-right: 12px; }
:deep(.text-rise) { color: var(--el-color-danger, #f56c6c); font-weight: 600; }
:deep(.text-fall) { color: var(--el-color-success, #67c23a); font-weight: 600; }
:deep(.prob-high) { color: #d97777; color: color-mix(in srgb, var(--el-color-danger, #f56c6c) 72%, var(--text-color-primary)); font-weight: 500; }
:deep(.prob-low) { color: #5eab48; color: color-mix(in srgb, var(--el-color-success, #67c23a) 72%, var(--text-color-primary)); font-weight: 500; }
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
