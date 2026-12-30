<template>
  <div class="table-module">
    <div class="panel-header">
      <div class="header-main">
        <h3 class="panel-title">密集异动雷达 · 10日频率榜</h3>
        <span class="header-meta num">共 {{ list.length }} 条上榜记录</span>
      </div>
      <el-button
        v-if="hasMore"
        class="view-all-btn"
        link
        type="primary"
        @click="drawerVisible = true"
      >
        查看全部 ({{ list.length }})
      </el-button>
    </div>

    <div class="table-wrap">
      <el-table
        :data="previewList"
        class="radar-table"
        style="width: 100%"
      >
        <el-table-column label="排名" min-width="64" align="center">
          <template #default="{ row }">
            <span class="rank-badge num" :class="rankClass(row.rank)">{{ row.rank ?? '--' }}</span>
          </template>
        </el-table-column>
        <el-table-column label="股票代码" min-width="92">
          <template #default="{ row }">
            <a href="javascript:void(0)" class="col-code num" @click.prevent.stop="handleStockClick(row)">{{ row.code }}</a>
          </template>
        </el-table-column>
        <el-table-column label="股票名称" min-width="96" show-overflow-tooltip>
          <template #default="{ row }">
            <a href="javascript:void(0)" class="col-name" @click.prevent.stop="handleStockClick(row)">{{ row.name }}</a>
          </template>
        </el-table-column>
        <el-table-column label="涨幅" min-width="84" align="right">
          <template #default="{ row }">
            <span class="col-gain num" :class="changeClass(row.gain)">{{ formatPercent(row.gain) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="现价" min-width="80" align="right">
          <template #default="{ row }">
            <span class="col-price num">{{ formatPrice(row.price) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="10日最大偏离" min-width="116" align="right">
          <template #default="{ row }">
            <span class="col-deviation num" :class="changeClass(row.maxDeviation)">{{ formatPercent(row.maxDeviation) }}</span>
          </template>
        </el-table-column>
        <el-table-column label="异动次数" min-width="92" align="center">
          <template #default="{ row }">
            <span class="abnormal-tag num">{{ row.abnormalCount == null ? '--' : `${row.abnormalCount} 次` }}</span>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-drawer
      v-model="drawerVisible"
      :title="`密集异动雷达 · 10日频率榜全部 (${list.length})`"
      direction="rtl"
      :size="radarDrawerSize"
      destroy-on-close
      class="pool-drawer"
      :class="{ 'is-resizing-drawer': isRadarResizing }"
    >
      <DrawerResizeHandle
        side="right"
        :active="isRadarResizing"
        :value="radarDrawerWidth"
        :min="radarMinWidth"
        :max="radarMaxWidth"
        label="拖拽调整异动雷达侧栏宽度"
        @resize-start="startRadarResize"
        @reset="resetRadarWidth"
        @keydown="handleRadarResizeKeydown"
      />
      <div class="drawer-toolbar">
        <el-input
          v-model="drawerKeyword"
          size="small"
          clearable
          placeholder="搜索股票代码 / 名称"
          style="width: 240px"
        />
      </div>
      <div class="drawer-table-wrap">
        <el-table
          :data="filteredList"
          class="radar-table"
          style="width: 100%"
          max-height="calc(100vh - 170px)"
        >
          <el-table-column label="排名" min-width="64" align="center">
            <template #default="{ row }">
              <span class="rank-badge num" :class="rankClass(row.rank)">{{ row.rank ?? '--' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="股票代码" min-width="92">
            <template #default="{ row }">
              <a href="javascript:void(0)" class="col-code num" @click.prevent.stop="handleStockClick(row)">{{ row.code }}</a>
            </template>
          </el-table-column>
          <el-table-column label="股票名称" min-width="96" show-overflow-tooltip>
            <template #default="{ row }">
              <a href="javascript:void(0)" class="col-name" @click.prevent.stop="handleStockClick(row)">{{ row.name }}</a>
            </template>
          </el-table-column>
          <el-table-column label="涨幅" min-width="84" align="right">
            <template #default="{ row }">
              <span class="col-gain num" :class="changeClass(row.gain)">{{ formatPercent(row.gain) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="现价" min-width="80" align="right">
            <template #default="{ row }">
              <span class="col-price num">{{ formatPrice(row.price) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="10日最大偏离" min-width="116" align="right">
            <template #default="{ row }">
              <span class="col-deviation num" :class="changeClass(row.maxDeviation)">{{ formatPercent(row.maxDeviation) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="异动次数" min-width="92" align="center">
            <template #default="{ row }">
              <span class="abnormal-tag num">{{ row.abnormalCount == null ? '--' : `${row.abnormalCount} 次` }}</span>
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
  drawerWidth: radarDrawerWidth,
  drawerSize: radarDrawerSize,
  isResizing: isRadarResizing,
  minWidth: radarMinWidth,
  maxWidth: radarMaxWidth,
  startResize: startRadarResize,
  resetWidth: resetRadarWidth,
  handleResizeKeydown: handleRadarResizeKeydown,
} = useResizableDrawer({
  storageKey: 'kepple_drawer_width_abnormal_radar',
  defaultWidth: 760,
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
  previewCount: {
    type: Number,
    default: 5,
  },
})

const drawerVisible = ref(false)
const drawerKeyword = ref('')

const previewList = computed(() => props.list.slice(0, props.previewCount))
const hasMore = computed(() => props.list.length > props.previewCount)
const filteredList = computed(() => {
  const kw = drawerKeyword.value.trim().toLowerCase()
  if (!kw) return props.list
  return props.list.filter(
    (item) =>
      String(item.code || '').toLowerCase().includes(kw) ||
      String(item.name || '').toLowerCase().includes(kw)
  )
})

function handleStockClick(row) {
  const code = normalizeStockCode(row?.code)
  if (code && typeof openStockDiagnosis === 'function') {
    openStockDiagnosis(code, row.name)
  }
}

function rankClass(rank) {
  return Number(rank) <= 3 ? 'rank-top' : ''
}

function changeClass(val) {
  if (typeof val !== 'number' || Number.isNaN(val)) return ''
  return val > 0 ? 'value-rise' : (val < 0 ? 'value-fall' : '')
}

function formatPercent(val) {
  if (typeof val !== 'number' || Number.isNaN(val)) return '--'
  const fixed = val.toFixed(2)
  return val > 0 ? `+${fixed}%` : `${fixed}%`
}

function formatPrice(val) {
  if (typeof val !== 'number' || Number.isNaN(val)) return '--'
  return `¥${val.toFixed(2)}`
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

.radar-table {
  --el-table-bg-color: var(--card-bg-color);
  --el-table-tr-bg-color: var(--card-bg-color);
  --el-table-header-bg-color: var(--dash-box-bg);
  --el-table-row-hover-bg-color: var(--dash-row-hover);
  --el-table-border-color: var(--dash-grid-border);
  --el-table-text-color: var(--dash-number);
  --el-table-header-text-color: var(--dash-text-sub);
}

.radar-table :deep(.el-table__header th) {
  font-size: 12px;
  font-weight: 600;
  height: 47px;
  background-color: var(--dash-box-bg) !important;
  color: var(--dash-text-sub) !important;
  border-bottom: 1px solid var(--dash-grid-border) !important;
}

.radar-table :deep(.el-table__body td) {
  font-size: 14px;
  height: 46px;
  padding: 0 8px;
  background-color: var(--card-bg-color);
  color: var(--dash-number);
  border-bottom: 1px solid var(--dash-grid-border) !important;
}

.radar-table :deep(.el-table__body tr:last-child td) {
  border-bottom: none !important;
}

.radar-table :deep(.el-table__body tr:hover > td) {
  background-color: var(--dash-row-hover) !important;
}

.rank-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border-radius: 2px;
  font-size: 12px;
  font-weight: 600;
  color: var(--anomaly-tag-neutral-text);
  background: var(--anomaly-tag-neutral-bg);

  &.rank-top {
    color: var(--anomaly-tag-warning-text);
    background: var(--anomaly-tag-warning-bg);
  }
}

.col-code {
  color: var(--dash-link);
  font-weight: 600;
}

.col-name {
  color: var(--dash-number);
  font-weight: 600;
}

.col-gain {
  font-size: 14px;
  font-weight: 600;
}

.value-rise {
  color: var(--color-rise);
}

.value-fall {
  color: var(--color-fall);
}

.col-price,
.col-deviation {
  color: var(--dash-number);
  font-weight: 600;
}

.abnormal-tag {
  display: inline-flex;
  align-items: center;
  font-size: 12px;
  line-height: 1.4;
  padding: 0 8px;
  border-radius: 2px;
  border: 1px solid var(--anomaly-tag-warning-text);
  color: var(--anomaly-tag-warning-text);
  background: var(--anomaly-tag-warning-bg);
  white-space: nowrap;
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
