<template>
  <div class="table-module">
    <div class="panel-header">
      <div class="header-main">
        <h3 class="panel-title">
          <span class="title-bar"></span>
          重点监控池
        </h3>
        <span class="header-meta">共 {{ total }} 只证券处于监控期</span>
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
        stripe
        class="pool-table"
        style="width: 100%"
      >
        <el-table-column prop="code" label="股票代码" min-width="90" align="center">
          <template #default="{ row }">
            <a href="javascript:void(0)" class="col-code stock-link" @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)" style="cursor: pointer;">{{ row.code }}</a>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="股票名称" min-width="90" align="center" show-overflow-tooltip>
          <template #default="{ row }">
            <a href="javascript:void(0)" class="col-name stock-link" @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)" style="cursor: pointer;">{{ row.name }}</a>
          </template>
        </el-table-column>
        <el-table-column label="监控区间" min-width="155" align="center" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="col-date">{{ row.startDate }} ~ {{ row.endDate }}</span>
          </template>
        </el-table-column>
        <el-table-column label="剩余天数" min-width="80" align="center">
          <template #default="{ row }">
            <el-tag size="small" :type="remainingTagType(row.endDate)" effect="plain">
              {{ remainingText(row.endDate) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="状态" min-width="88" align="center">
          <template #default="{ row }">
            <span class="col-status" :title="row.reason || ''">{{ row.status }}</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="70" align="center">
          <template #default="{ row }">
            <el-button link type="primary" size="small" @click.stop="goWorkbench(row.code)">工作台</el-button>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <el-drawer
      v-model="drawerVisible"
      :title="`重点监控池 · 全部 (${total})`"
      direction="rtl"
      size="780px"
      destroy-on-close
      class="pool-drawer"
    >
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
          stripe
          class="pool-table drawer-pool-table"
          style="width: 100%"
          max-height="calc(100vh - 170px)"
        >
          <el-table-column prop="code" label="股票代码" min-width="90" align="center">
            <template #default="{ row }">
              <a href="javascript:void(0)" class="col-code stock-link" @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)" style="cursor: pointer;">{{ row.code }}</a>
            </template>
          </el-table-column>
          <el-table-column prop="name" label="股票名称" min-width="90" align="center" show-overflow-tooltip>
            <template #default="{ row }">
              <a href="javascript:void(0)" class="col-name stock-link" @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)" style="cursor: pointer;">{{ row.name }}</a>
            </template>
          </el-table-column>
          <el-table-column label="监控区间" min-width="175" align="center" show-overflow-tooltip>
            <template #default="{ row }">
              <span class="col-date">{{ row.startDate }} ~ {{ row.endDate }}</span>
            </template>
          </el-table-column>
          <el-table-column label="剩余天数" min-width="85" align="center">
            <template #default="{ row }">
              <el-tag size="small" :type="remainingTagType(row.endDate)" effect="plain">
                {{ remainingText(row.endDate) }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="reason" label="异动原因" min-width="180" show-overflow-tooltip>
            <template #default="{ row }">
              <span>{{ row.reason || '--' }}</span>
            </template>
          </el-table-column>
          <el-table-column label="状态" min-width="96" align="center">
            <template #default="{ row }">
              <span class="col-status">{{ row.status }}</span>
            </template>
          </el-table-column>
          <el-table-column label="操作" width="76" align="center">
            <template #default="{ row }">
              <el-button link type="primary" size="small" @click.stop="goWorkbench(row.code)">工作台</el-button>
            </template>
          </el-table-column>
        </el-table>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { ref, computed, inject } from 'vue'
import { useRouter } from 'vue-router'
import { normalizeStockCode } from '@/utils/stockUtils'

const openStockDiagnosis = inject('openStockDiagnosis', null)
const router = useRouter()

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

function remainingTagType(endDate) {
  const days = calcDaysDiff(endDate)
  if (days === null) return 'info'
  if (days <= 2 && days >= 0) return 'warning'
  if (days > 2) return 'danger'
  return 'info'
}

function goWorkbench(rawCode) {
  const code = normalizeStockCode(rawCode)
  drawerVisible.value = false
  router.push({ path: '/anomaly-workbench', query: code ? { code } : {} })
}
</script>

<style scoped>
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
  padding: 14px 18px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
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
  font-size: calc(var(--dash-card-title) + 4px);
  font-weight: 700;
  color: var(--text-color-primary);
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.header-meta {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  font-weight: 600;
  white-space: nowrap;
}

.title-bar {
  display: inline-block;
  width: 4px;
  height: 28px;
  background: var(--dash-link);
  border-radius: 2px;
  flex-shrink: 0;
}

.table-wrap {
  min-width: 0;
  overflow-x: auto;
  padding: 0 12px 14px;
}

.pool-table {
  --el-table-bg-color: var(--card-bg-color);
  --el-table-tr-bg-color: var(--card-bg-color);
  --el-table-header-bg-color: var(--dash-box-bg);
  --el-table-row-hover-bg-color: var(--dash-box-hover);
  --el-table-border-color: transparent;
  --el-table-text-color: var(--text-color-primary);
  --el-table-header-text-color: var(--text-color-primary);
}

.pool-table :deep(.el-table__header th) {
  background-color: var(--dash-box-bg) !important;
  color: var(--text-color-primary) !important;
  font-size: var(--dash-content);
  font-weight: 700;
  height: 48px;
  border-bottom: 1px dashed var(--dash-link) !important;
}

.pool-table :deep(.el-table__body td) {
  font-size: var(--dash-content);
  font-weight: 600;
  height: 44px;
  padding: 0 8px;
  background-color: var(--card-bg-color);
  color: var(--text-color-primary);
  border-bottom: 1px dashed var(--dash-link) !important;
}

.pool-table :deep(.el-table__body tr:last-child td) {
  border-bottom: none !important;
}

.pool-table :deep(.el-table__body tr:hover > td) {
  background-color: var(--dash-box-hover) !important;
  border-bottom-color: var(--dash-grid-border-accent) !important;
}

.col-code {
  color: var(--dash-link);
  font-weight: 700;
}

.col-name {
  color: var(--text-color-primary);
  font-weight: 700;
}

.col-date {
  color: var(--dash-text-label);
  font-weight: 600;
}

.col-status {
  color: #f56c6c;
  font-weight: 700;
}

.view-all-btn {
  flex-shrink: 0;
  font-size: var(--dash-content-sm);
  font-weight: 700;
  color: var(--dash-link) !important;
  padding: 0;
}

.drawer-table-wrap {
  padding: 0 4px;
}

.pool-drawer :deep(.el-drawer__header) {
  margin-bottom: 0;
  padding: 18px 20px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.pool-drawer :deep(.el-drawer__title) {
  font-size: calc(var(--dash-card-title) + 2px);
  font-weight: 700;
  color: var(--text-color-primary);
}

.pool-drawer :deep(.el-drawer__body) {
  padding: 16px 20px;
}
</style>
