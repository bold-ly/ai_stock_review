<template>
  <div class="table-module">
    <div class="panel-header">
      <div class="header-main">
        <h3 class="panel-title">重点监控池</h3>
        <span class="header-meta num">共 {{ total }} 只证券处于监控期</span>
      </div>
      <el-button
        v-if="hasMore"
        class="view-all-btn"
        link
        type="primary"
        @click="drawerVisible = true"
      >
        查看全部 ({{ total }})
      </el-button>
    </div>

    <div class="table-wrap">
      <el-table
        :data="previewList"
        class="pool-table"
        style="width: 100%"
      >
        <el-table-column label="股票代码" min-width="96">
          <template #default="{ row }">
            <a href="javascript:void(0)" class="col-code num" @click.prevent.stop="handleStockClick(row)">{{ row.code }}</a>
          </template>
        </el-table-column>
        <el-table-column label="股票名称" min-width="100" show-overflow-tooltip>
          <template #default="{ row }">
            <a href="javascript:void(0)" class="col-name" @click.prevent.stop="handleStockClick(row)">{{ row.name }}</a>
          </template>
        </el-table-column>
        <el-table-column label="监控区间" min-width="170" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="col-date num">{{ row.startDate }} ~ {{ row.endDate }}</span>
          </template>
        </el-table-column>
        <el-table-column label="剩余天数" min-width="96" align="center">
          <template #default="{ row }">
            <span class="status-pill num" :class="remainingTagClass(row.endDate)">
              {{ remainingText(row.endDate) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="状态" min-width="120" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="col-status" :title="row.reason || ''">{{ row.status || '--' }}</span>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-drawer
      v-model="drawerVisible"
      :title="`重点监控池 · 全部 (${total})`"
      direction="rtl"
      :size="poolDrawerSize"
      destroy-on-close
      class="pool-drawer"
      :class="{ 'is-resizing-drawer': isPoolResizing }"
    >
      <DrawerResizeHandle
        side="right"
        :active="isPoolResizing"
        :value="poolDrawerWidth"
        :min="poolMinWidth"
        :max="poolMaxWidth"
        label="拖拽调整重点监控池侧栏宽度"
        @resize-start="startPoolResize"
        @reset="resetPoolWidth"
        @keydown="handlePoolResizeKeydown"
      />
      <div class="drawer-toolbar">
        <el-input
          v-model="drawerKeyword"
          size="small"
          clearable
          placeholder="搜索代码 / 名称 / 异动原因"
          style="width: 260px"
        />
      </div>
      <div class="drawer-table-wrap">
        <el-table
          :data="filteredDrawerList"
          class="pool-table drawer-pool-table"
          style="width: 100%"
          max-height="calc(100vh - 170px)"
        >
          <el-table-column label="股票代码" min-width="96">
            <template #default="{ row }">
              <a href="javascript:void(0)" class="col-code num" @click.prevent.stop="handleStockClick(row)">{{ row.code }}</a>
            </template>
          </el-table-column>
          <el-table-column label="股票名称" min-width="100" show-overflow-tooltip>
            <template #default="{ row }">
              <a href="javascript:void(0)" class="col-name" @click.prevent.stop="handleStockClick(row)">{{ row.name }}</a>
            </template>
          </el-table-column>
          <el-table-column label="监控区间" min-width="170" show-overflow-tooltip>
            <template #default="{ row }">
              <span class="col-date num">{{ row.startDate }} ~ {{ row.endDate }}</span>
            </template>
          </el-table-column>
          <el-table-column label="剩余天数" min-width="96" align="center">
            <template #default="{ row }">
              <span class="status-pill num" :class="remainingTagClass(row.endDate)">
                {{ remainingText(row.endDate) }}
              </span>
            </template>
          </el-table-column>
          <el-table-column prop="reason" label="异动原因" min-width="200" show-overflow-tooltip>
            <template #default="{ row }">
              <span>{{ row.reason || '--' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="状态" min-width="120" show-overflow-tooltip>
            <template #default="{ row }">
              <span class="col-status">{{ row.status || '--' }}</span>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, computed, inject } from 'vue'
import { normalizeStockCode } from '@/utils/stockUtils'
import DrawerResizeHandle from '@/components/DrawerResizeHandle.vue'
import { useResizableDrawer } from '@/composables/useResizableDrawer'

const {
  drawerWidth: poolDrawerWidth,
  drawerSize: poolDrawerSize,
  isResizing: isPoolResizing,
  minWidth: poolMinWidth,
  maxWidth: poolMaxWidth,
  startResize: startPoolResize,
  resetWidth: resetPoolWidth,
  handleResizeKeydown: handlePoolResizeKeydown,
} = useResizableDrawer({
  storageKey: 'kepple_drawer_width_monitor_pool',
  defaultWidth: 780,
  minWidth: 520,
  maxWidth: 1240,
  side: 'right',
})

const openStockDiagnosis = inject('openStockDiagnosis', null)

const props = defineProps({
  list: {
    type: Array,
    default: () => [],
  },
  total: {
    type: Number,
    default: 0,
  },
  previewCount: {
    type: Number,
    default: 5,
  },
})

const drawerVisible = ref(false)
const drawerKeyword = ref('')

const previewList = computed(() => props.list.slice(0, props.previewCount))
const hasMore = computed(() => props.total > props.previewCount)

const filteredDrawerList = computed(() => {
  const kw = drawerKeyword.value.trim().toLowerCase()
  if (!kw) return props.list
  return props.list.filter(
    (item) =>
      String(item.code || '').toLowerCase().includes(kw) ||
      String(item.name || '').toLowerCase().includes(kw) ||
      String(item.reason || '').toLowerCase().includes(kw)
  )
})

function handleStockClick(row) {
  const code = normalizeStockCode(row?.code)
  if (code && typeof openStockDiagnosis === 'function') {
    openStockDiagnosis(code, row.name)
  }
}

function calcDaysDiff(endDate) {
  if (!endDate) return null
  const target = new Date(`${String(endDate).slice(0, 10)}T00:00:00`)
  if (Number.isNaN(target.getTime())) return null
  const now = new Date()
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
  return Math.ceil((target.getTime() - today.getTime()) / (1000 * 60 * 60 * 24))
}

function remainingText(endDate) {
  const days = calcDaysDiff(endDate)
  if (days === null) return '--'
  if (days > 0) return `剩 ${days} 天`
  if (days === 0) return '今日到期'
  return '已到期'
}

function remainingTagClass(endDate) {
  const days = calcDaysDiff(endDate)
  if (days === null) return 'tag-neutral'
  if (days < 0) return 'tag-danger'
  if (days <= 2) return 'tag-warn'
  return 'tag-neutral'
}
</script>

<style scoped lang="scss">
.table-module {
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  min-height: 56px;
  padding: 16px 24px;
  border-bottom: 1px solid var(--dash-panel-border-color);
}

.header-main {
  display: flex;
  align-items: baseline;
  gap: 12px;
  flex-wrap: wrap;
  min-width: 0;
}

.panel-title {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  line-height: 1.5;
  color: var(--text-color-primary);
}

.header-meta {
  font-size: 12px;
  color: var(--dash-text-sub);
  white-space: nowrap;
}

.table-wrap {
  min-width: 0;
  overflow-x: auto;
  padding: 0 16px 16px;
}

.pool-table {
  --el-table-bg-color: var(--card-bg-color);
  --el-table-tr-bg-color: var(--card-bg-color);
  --el-table-header-bg-color: var(--dash-box-bg);
  --el-table-row-hover-bg-color: var(--dash-row-hover);
  --el-table-border-color: var(--dash-grid-border);
  --el-table-text-color: var(--dash-number);
  --el-table-header-text-color: var(--dash-text-sub);
}

.pool-table :deep(.el-table__header th) {
  font-size: 12px;
  font-weight: 600;
  height: 47px;
  background-color: var(--dash-box-bg) !important;
  color: var(--dash-text-sub) !important;
  border-bottom: 1px solid var(--dash-grid-border) !important;
}

.pool-table :deep(.el-table__body td) {
  font-size: 14px;
  height: 46px;
  padding: 0 8px;
  background-color: var(--card-bg-color);
  color: var(--dash-number);
  border-bottom: 1px solid var(--dash-grid-border) !important;
}

.pool-table :deep(.el-table__body tr:last-child td) {
  border-bottom: none !important;
}

.pool-table :deep(.el-table__body tr:hover > td) {
  background-color: var(--dash-row-hover) !important;
}

.col-code {
  color: var(--dash-link);
  font-weight: 600;
}

.col-name {
  color: var(--dash-number);
  font-weight: 600;
}

.col-date,
.col-status {
  color: var(--dash-text-label);
}

.col-status {
  font-weight: 600;
}

.status-pill {
  display: inline-flex;
  align-items: center;
  font-size: 12px;
  line-height: 1.4;
  padding: 0 8px;
  border-radius: 2px;
  border: 1px solid transparent;
  white-space: nowrap;

  &.tag-neutral {
    color: var(--anomaly-tag-neutral-text);
    background: var(--anomaly-tag-neutral-bg);
    border-color: var(--dash-panel-border-color);
  }

  &.tag-warn {
    color: var(--anomaly-warn);
    background: var(--anomaly-warn-bg);
    border-color: var(--anomaly-warn);
  }

  &.tag-danger {
    color: var(--anomaly-tag-triggered-text);
    background: var(--anomaly-tag-triggered-bg);
    border-color: var(--anomaly-tag-triggered-text);
  }
}

.view-all-btn {
  flex-shrink: 0;
  font-size: 12px;
  font-weight: 600;
  padding: 0;
}

.drawer-toolbar {
  margin-bottom: 16px;
}

.drawer-table-wrap {
  padding: 0 4px;
}

.pool-drawer :deep(.el-drawer__header) {
  margin-bottom: 0;
  padding: 16px 24px;
  border-bottom: 1px solid var(--dash-panel-border-color);
}

.pool-drawer :deep(.el-drawer__title) {
  font-size: 16px;
  font-weight: 600;
  color: var(--text-color-primary);
}

.pool-drawer :deep(.el-drawer__body) {
  padding: 16px 24px;
}
</style>
