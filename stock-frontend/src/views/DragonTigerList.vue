<template>
  <div class="dragon-tiger-page" :class="{ 'is-preview': isPreview }">
    <header class="page-header">
      <div class="page-header-inner">
        <div class="header-left">
          <h1 class="page-title">龙虎榜数据</h1>
          <span v-if="isPreview" class="preview-badge">示例龙虎榜预览</span>
          <span class="page-subtitle">席位追踪 · 机构与活跃复盘</span>
        </div>

        <div v-if="!isPreview" class="header-right">
          <div class="tab-switcher" role="tablist" aria-label="龙虎榜功能标签">
            <button
              v-for="tab in tabs"
              :key="tab.key"
              type="button"
              role="tab"
              :aria-selected="activeTab === tab.key"
              class="tab-btn"
              :class="{ active: activeTab === tab.key }"
              @click="switchTab(tab.key)"
            >
              {{ tab.label }}
            </button>
          </div>

          <button class="header-action-btn" @click="refreshCurrentTab(false)">
            <el-icon><Refresh /></el-icon>
            刷新当前页
          </button>
        </div>
      </div>
    </header>

    <div v-if="isPreview" class="tab-stage">
      <LhbDataTab :is-preview="true" ref="dataTabRef" />
    </div>

    <div v-else class="tab-stage">
      <LhbDataTab
        v-if="visitedTabs.has('data')"
        v-show="activeTab === 'data'"
        ref="dataTabRef"
      />
      <LhbStocksTab
        v-if="visitedTabs.has('stocks')"
        v-show="activeTab === 'stocks'"
        ref="stocksTabRef"
      />
      <LhbAnalyticsTab
        v-if="visitedTabs.has('analytics')"
        v-show="activeTab === 'analytics'"
        ref="analyticsTabRef"
      />
    </div>
  </div>
</template>

<script setup>
import { nextTick, reactive, ref } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import LhbDataTab from '@/components/lhb/LhbDataTab.vue'
import LhbStocksTab from '@/components/lhb/LhbStocksTab.vue'
import LhbAnalyticsTab from '@/components/lhb/LhbAnalyticsTab.vue'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false,
  },
})

const tabs = [
  { key: 'data', label: '龙虎榜数据' },
  { key: 'stocks', label: '龙虎榜个股' },
  { key: 'analytics', label: '活跃分析' },
]

const activeTab = ref('data')
const visitedTabs = reactive(new Set(['data']))

const dataTabRef = ref(null)
const stocksTabRef = ref(null)
const analyticsTabRef = ref(null)

async function switchTab(key) {
  activeTab.value = key
  visitedTabs.add(key)
  if (key === 'analytics') {
    await nextTick()
    analyticsTabRef.value?.resize?.()
  }
}

function refreshCurrentTab(silent = false) {
  if (activeTab.value === 'data') {
    return dataTabRef.value?.refresh?.(silent)
  }
  if (activeTab.value === 'stocks') {
    return stocksTabRef.value?.refresh?.(silent)
  }
  if (activeTab.value === 'analytics') {
    return analyticsTabRef.value?.refresh?.(silent)
  }
  return undefined
}

// 仅在页面激活时按自动刷新周期刷新当前可见标签，不刷新未激活标签
useAutoRefresh('DragonTigerList', (silent = true) => {
  if (props.isPreview) return undefined
  return refreshCurrentTab(silent)
})
</script>

<style scoped lang="scss">
.dragon-tiger-page {
  flex-shrink: 0;
  width: 100%;
  min-height: auto;
  padding: 20px 24px 32px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  display: flex;
  flex-direction: column;
  gap: 16px;
  box-sizing: border-box;
}

.page-header {
  flex-shrink: 0;
  border: 2px solid var(--dash-grid-border-accent, var(--dash-grid-border));
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.1),
    0 2px 12px rgba(59, 113, 255, 0.08);
}

.page-header-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 68px;
  padding: 14px 20px;
  flex-wrap: wrap;
  gap: 12px;
  box-sizing: border-box;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.page-title {
  margin: 0;
  font-size: var(--dash-card-title, 18px);
  font-weight: 700;
  color: var(--text-color-primary);
}

.page-subtitle {
  font-size: 13px;
  color: var(--dash-text-sub);
  padding-left: 12px;
  border-left: 2px solid var(--dash-grid-divider, var(--dash-grid-border));
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
  margin-left: auto;
}

.tab-switcher {
  display: inline-flex;
  align-items: center;
  padding: 3px;
  border-radius: 8px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  gap: 4px;
}

.tab-btn {
  height: 32px;
  padding: 0 16px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: var(--dash-text-label);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.18s;
}

.tab-btn:hover {
  color: var(--dash-link);
}

.tab-btn.active {
  background: var(--dash-link);
  color: #fff;
}

.header-action-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 34px;
  padding: 0 14px;
  border-radius: 8px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  color: var(--dash-link);
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
}

.header-action-btn:hover {
  border-color: var(--dash-link);
  background: var(--dash-box-hover);
}

.preview-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 600;
  color: var(--dash-link);
  background: rgba(59, 113, 255, 0.1);
  border: 1px solid rgba(59, 113, 255, 0.25);
}

.dragon-tiger-page.is-preview {
  padding: 8px 12px;
  gap: 12px;
}

.dragon-tiger-page.is-preview .page-header-inner {
  min-height: 52px;
  padding: 10px 14px;
}

:deep(.el-table th.el-table__cell .cell) {
  white-space: nowrap;
}

:deep(.el-table th.el-table__cell.is-sortable .cell) {
  display: inline-flex;
  align-items: center;
  justify-content: flex-start;
  flex-wrap: nowrap;
  white-space: nowrap;
}

:deep(.el-table th.el-table__cell.is-right.is-sortable .cell) {
  justify-content: flex-end;
}

:deep(.el-table th.el-table__cell.is-center.is-sortable .cell) {
  justify-content: center;
}

:deep(.el-table th.el-table__cell .caret-wrapper) {
  flex-shrink: 0;
  vertical-align: middle;
}

@media (max-width: 768px) {
  .dragon-tiger-page {
    padding: 12px;
  }
  .header-right {
    margin-left: 0;
    width: 100%;
    justify-content: space-between;
  }
}
</style>
