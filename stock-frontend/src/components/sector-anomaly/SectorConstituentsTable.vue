<template>
  <section class="sa-card">
    <div class="sa-card-head">
      <div class="sc-title-group">
        <span class="sa-card-title">板块成分股</span>
        <el-tooltip v-if="hasContribution" content="贡献度公式：个股(流通市值 × 涨跌幅) 占全部成分股绝对影响总和的百分比" placement="top">
          <el-icon class="sa-help-icon"><InfoFilled /></el-icon>
        </el-tooltip>
      </div>
      <div class="sc-actions">
        <el-select v-model="filterMode" size="small" style="width: 102px">
          <el-option label="全部成分" value="all" />
          <el-option label="只看上涨" value="up" />
          <el-option label="只看下跌" value="down" />
          <el-option label="只看东财异动" value="anomaly" />
        </el-select>
        <el-button link type="primary" size="small" @click="drawerOpen = true">更多 &gt;</el-button>
      </div>
    </div>

    <p v-if="!loading && coverageNote" class="sc-coverage">{{ coverageNote }}</p>
    <div v-loading="loading" class="sc-table-wrap">
      <el-empty v-if="!loading && previewRows.length === 0" :description="filterMode === 'anomaly' ? missingEventLabel : '暂无匹配成分股'" :image-size="56" />
      <el-table v-else :data="previewRows" size="small" stripe max-height="306" @sort-change="onSortChange">
        <el-table-column label="股票简称" min-width="76">
          <template #default="{ row }">
            <a
              href="javascript:void(0)"
              class="stock-link"
              @click.prevent.stop="openStockDiagnosis?.(row.stock_code, row.stock_name)"
            >
              {{ row.stock_name }}
            </a>
          </template>
        </el-table-column>
        <el-table-column prop="change_pct" label="涨跌幅" align="right" sortable="custom" min-width="70">
          <template #default="{ row }">
            <span :class="(row.change_pct || 0) >= 0 ? 'rise' : 'fall'">
              {{ row.change_pct != null ? `${row.change_pct >= 0 ? '+' : ''}${Number(row.change_pct).toFixed(2)}%` : '--' }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="turnover_rate" label="换手/市值" align="right" sortable="custom" min-width="76">
          <template #default="{ row }">
            <div class="sc-dual-cell">
              <span>{{ row.turnover_rate != null ? `${row.turnover_rate}%` : '--' }}</span>
              <span class="sc-sub-cap">{{ row.circulating_market_cap_yi != null ? `${row.circulating_market_cap_yi}亿` : '--' }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column v-if="hasContribution" prop="contribution_pct" label="贡献度" align="right" min-width="64">
          <template #default="{ row }">
            <span>{{ row.contribution_pct != null ? `${row.contribution_pct}%` : '--' }}</span>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 更多成分股抽屉 -->
    <el-drawer
      v-model="drawerOpen"
      :title="`${sectorName} · 成分股（当前显示 ${filteredRows.length} 只）`"
      :size="scDrawerSize"
      :class="{ 'is-resizing-drawer': isScResizing }"
    >
      <DrawerResizeHandle
        side="right"
        :active="isScResizing"
        :value="scDrawerWidth"
        :min="scMinWidth"
        :max="scMaxWidth"
        label="拖拽调整成分股侧栏宽度"
        @resize-start="startScResize"
        @reset="resetScWidth"
        @keydown="handleScResizeKeydown"
      />
      <p v-if="coverageNote" class="sc-coverage">{{ coverageNote }}</p>
      <p class="sc-coverage">{{ anomalyNote }}</p>
      <el-table :data="filteredRows" size="small" stripe max-height="620">
        <el-table-column label="股票代码" width="90">
          <template #default="{ row }">
            <a href="javascript:void(0)" class="stock-link" @click.prevent="openStockDiagnosis?.(row.stock_code, row.stock_name)">
              {{ row.stock_code }}
            </a>
          </template>
        </el-table-column>
        <el-table-column label="股票名称" min-width="100">
          <template #default="{ row }">
            <a href="javascript:void(0)" class="stock-link" @click.prevent="openStockDiagnosis?.(row.stock_code, row.stock_name)">
              {{ row.stock_name }}
            </a>
          </template>
        </el-table-column>
        <el-table-column prop="latest_price" label="最新价" align="right" width="80" />
        <el-table-column prop="change_pct" label="涨跌幅" align="right" width="90" sortable>
          <template #default="{ row }">
            <span :class="(row.change_pct || 0) >= 0 ? 'rise' : 'fall'">
              {{ row.change_pct != null ? `${row.change_pct >= 0 ? '+' : ''}${Number(row.change_pct).toFixed(2)}%` : '--' }}
            </span>
          </template>
        </el-table-column>
        <el-table-column prop="turnover_rate" label="换手率" align="right" width="80" sortable>
          <template #default="{ row }">{{ row.turnover_rate != null ? `${row.turnover_rate}%` : '--' }}</template>
        </el-table-column>
        <el-table-column v-if="hasContribution" prop="contribution_pct" label="贡献度" align="right" width="80">
          <template #default="{ row }">{{ row.contribution_pct != null ? `${row.contribution_pct}%` : '--' }}</template>
        </el-table-column>
        <el-table-column label="东财盘口异动" min-width="125" align="center">
          <template #default="{ row }">
            <div v-if="row.anomaly_event" class="sc-event">
              <el-tag size="small" :type="row.anomaly_event.direction < 0 ? 'success' : 'danger'" effect="plain">
                {{ row.anomaly_event.label }}
              </el-tag>
              <span class="sc-event-time">{{ row.anomaly_event.time }}</span>
            </div>
            <span v-else class="sc-event-time">{{ missingEventLabel }}</span>
          </template>
        </el-table-column>
      </el-table>
    </el-drawer>
  </section>
</template>

<script setup>
import { ref, computed, inject, watch } from 'vue'
import { InfoFilled } from '@element-plus/icons-vue'
import DrawerResizeHandle from '@/components/DrawerResizeHandle.vue'
import { useResizableDrawer } from '@/composables/useResizableDrawer'

const {
  drawerWidth: scDrawerWidth,
  drawerSize: scDrawerSize,
  isResizing: isScResizing,
  minWidth: scMinWidth,
  maxWidth: scMaxWidth,
  startResize: startScResize,
  resetWidth: resetScWidth,
  handleResizeKeydown: handleScResizeKeydown,
} = useResizableDrawer({
  storageKey: 'kepple_drawer_width_sector_constituents',
  defaultWidth: 680,
  minWidth: 480,
  maxWidth: 1200,
  side: 'right',
})

const openStockDiagnosis = inject('openStockDiagnosis', null)

const props = defineProps({
  constituents: { type: Array, default: () => [] },
  coverage: { type: Object, default: null },
  anomalyFeed: { type: Object, default: null },
  sectorName: { type: String, default: '' },
  loading: { type: Boolean, default: false },
})

const emit = defineEmits(['retry-anomaly-feed'])

const hasContribution = computed(() => props.coverage?.contribution_available === true)
const coverageNote = computed(() => {
  const coverage = props.coverage
  if (!coverage || hasContribution.value) return ''
  if (coverage.total == null) return `已取得 ${coverage.received} 只成分股，源总数未知，贡献度暂不可用`
  if (!coverage.complete) return `成分股覆盖 ${coverage.received}/${coverage.total}，全量数据不足，贡献度暂不可用`
  return coverage.total > 0 ? '缺少有效的全量计算指标，贡献度暂不可用' : ''
})

const missingEventLabel = computed(() => {
  if (props.loading) return '查询中'
  const status = props.anomalyFeed?.status
  if (status === 'outside_session') return '当日尚无采样'
  if (status === 'pending') return '正在补查'
  return status === 'available' || status === 'partial' ? '当前数据未收录' : '异动源暂不可用'
})
const anomalyNote = computed(() => {
  const feed = props.anomalyFeed
  if (feed?.status === 'outside_session') return '东财盘口异动 · 尚无当前交易日采样'
  if (!feed?.observed_at) return `东财盘口异动 · ${missingEventLabel.value}`
  const sampledAt = feed.observed_at.slice(0, 19).replace('T', ' ')
  const suffix = feed.status === 'partial' ? ' · 部分事件类型可用' :
    feed.status === 'unavailable' ? ' · 回源失败，保留上次样本' : ''
  const coverage = feed.total_types != null ? ` · 完整读取 ${feed.complete_types}/${feed.total_types} 类` : ''
  return `东方财富盘口异动 · 采集 ${sampledAt}${coverage} · 每股展示匹配的最近一条${suffix}`
})

const filterMode = ref('all')
const sortProp = ref('change_pct')
const sortOrder = ref('descending')
const drawerOpen = ref(false)

watch(
  [drawerOpen, () => props.anomalyFeed?.status, () => props.sectorName],
  ([open, status], _, cleanup) => {
    if (!open || status !== 'pending') return
    let retries = 0
    const timer = setInterval(() => {
      if (!document.hidden) emit('retry-anomaly-feed')
      if (++retries >= 5) clearInterval(timer)
    }, 2500)
    cleanup(() => clearInterval(timer))
  },
)

const filteredRows = computed(() => {
  let rows = [...(props.constituents || [])]
  if (filterMode.value === 'up') rows = rows.filter((r) => (r.change_pct || 0) > 0)
  else if (filterMode.value === 'down') rows = rows.filter((r) => (r.change_pct || 0) < 0)
  else if (filterMode.value === 'anomaly') rows = rows.filter((r) => !!r.anomaly_event)

  const dir = sortOrder.value === 'ascending' ? 1 : -1
  rows.sort((a, b) => (Number(a[sortProp.value] ?? -999) - Number(b[sortProp.value] ?? -999)) * dir)
  return rows
})

const previewRows = computed(() => filteredRows.value.slice(0, 20))

const onSortChange = ({ prop, order }) => {
  if (prop) sortProp.value = prop
  sortOrder.value = order || 'descending'
}
</script>

<style scoped>
.sc-event {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 4px 6px;
  flex-wrap: wrap;
}

.sc-event-time {
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
  font-size: 12px;
  white-space: nowrap;
}

.sc-coverage {
  margin: 0 0 8px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
  font-size: 12px;
}

.sa-card {
  background: var(--dash-surface-card, var(--el-bg-color));
  border: 1px solid var(--dash-border, var(--el-border-color-lighter));
  border-radius: 12px;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  height: 100%;
  overflow: hidden;
  box-sizing: border-box;
}
.sc-table-wrap {
  flex: 1;
  min-height: 0;
}
.sc-dual-cell {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  line-height: 1.25;
}
.sc-sub-cap {
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}
.sa-card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
.sc-title-group {
  display: flex;
  align-items: center;
  gap: 6px;
}
.sa-card-title {
  font-size: 15px;
  font-weight: 700;
  color: var(--dash-text-primary, var(--el-text-color-primary));
}
.sa-help-icon {
  font-size: 14px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
  cursor: help;
}
.sc-actions {
  display: flex;
  align-items: center;
  gap: 6px;
}
.stock-link {
  color: var(--dash-text-primary, var(--el-text-color-primary));
  font-weight: 600;
  text-decoration: none;
}
.stock-link:hover {
  color: #2563eb;
  text-decoration: underline;
}
.rise { color: #ef4444; font-weight: 600; }
.fall { color: #10b981; font-weight: 600; }
</style>
