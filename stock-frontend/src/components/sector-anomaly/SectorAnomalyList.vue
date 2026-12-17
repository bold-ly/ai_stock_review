<template>
  <section class="sa-card sa-list-card">
    <div class="sa-card-head">
      <div class="sa-card-title-row">
        <span class="sa-card-title">板块异动榜</span>
        <el-tooltip content="基于东财实时板块异动流与行情快照按规则计算异动强度评分（满分10分）" placement="top">
          <el-icon class="sa-help-icon"><InfoFilled /></el-icon>
        </el-tooltip>
      </div>
      <span class="sa-total-chip">共 {{ total }} 个</span>
    </div>

    <!-- 四种筛选标签 -->
    <div class="sa-filter-pills">
      <button
        v-for="tab in filterTabs"
        :key="tab.key"
        type="button"
        class="sa-pill"
        :class="{ active: filterType === tab.key }"
        @click="$emit('update:filterType', tab.key)"
      >
        {{ tab.label }}({{ counts[tab.key] ?? 0 }})
      </button>
    </div>

    <!-- 搜索、异动类型与排序 -->
    <div class="sa-toolbar">
      <el-input
        :model-value="keyword"
        size="small"
        clearable
        placeholder="搜索板块名称/代码"
        @update:model-value="$emit('update:keyword', $event)"
      />
      <el-select
        :model-value="anomalyType"
        size="small"
        style="width: 96px"
        @update:model-value="$emit('update:anomalyType', $event)"
      >
        <el-option label="全部类型" value="all" />
        <el-option label="快速拉升" value="rapid_rise" />
        <el-option label="持续走强" value="sustained_strong" />
        <el-option label="资金涌入" value="capital_inflow" />
        <el-option label="涨停聚集" value="limit_up_cluster" />
        <el-option label="异动预警" value="warning" />
      </el-select>
      <el-select
        :model-value="sortBy"
        size="small"
        style="width: 88px"
        @update:model-value="$emit('update:sortBy', $event)"
      >
        <el-option label="按强度" value="anomaly_score" />
        <el-option label="按涨幅" value="change_pct" />
        <el-option label="按成交额" value="turnover" />
      </el-select>
    </div>

    <!-- 板块列表 -->
    <div v-loading="loading" class="sa-list-scroll">
      <el-empty v-if="!loading && items.length === 0" description="暂无符合条件的异动板块" :image-size="64" />
      <table v-else class="sa-table">
        <colgroup>
          <col />
          <col style="width: 66px" />
          <col style="width: 74px" />
          <col style="width: 62px" />
        </colgroup>
        <thead>
          <tr>
            <th>板块名称</th>
            <th class="num">涨跌幅</th>
            <th class="num">成交额</th>
            <th class="num">异动强度</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="row in items"
            :key="row.sector_code"
            class="sa-row"
            :class="{ selected: row.sector_code === selectedCode }"
            @click="$emit('select', row)"
          >
            <td class="name-col">
              <span class="rank-badge" :class="{ top3: row.rank <= 3 }">{{ row.rank }}</span>
              <div class="name-meta">
                <span class="sector-name">{{ row.sector_name }}</span>
                <span class="sector-sub">
                  {{ row.first_alert_at ? row.first_alert_at + ' · ' : '' }}{{ row.anomaly_label }}
                  <template v-if="row.turnover_change_pct != null">
                    · 量变 {{ row.turnover_change_pct >= 0 ? '+' : '' }}{{ row.turnover_change_pct }}%
                  </template>
                </span>
              </div>
            </td>
            <td class="num" :class="row.change_pct >= 0 ? 'rise' : 'fall'">
              {{ row.change_pct == null ? '--' : (row.change_pct >= 0 ? '+' : '') + Number(row.change_pct).toFixed(2) + '%' }}
            </td>
            <td class="num">
              {{ row.turnover_yi != null ? `${Number(row.turnover_yi).toFixed(2)}亿` : '--' }}
            </td>
            <td class="num">
              <div class="score-bars" :title="`评分 ${row.anomaly_score}/10`">
                <span
                  v-for="n in 5"
                  :key="n"
                  class="score-bar"
                  :class="{ filled: n <= Math.ceil((row.anomaly_score || 0) / 2), warn: row.change_pct < 0 }"
                />
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- 分页 -->
    <div v-if="total > pageSize" class="sa-pager">
      <el-pagination
        small
        layout="prev, pager, next"
        :total="total"
        :page-size="pageSize"
        :current-page="page"
        @current-change="$emit('update:page', $event)"
      />
    </div>
  </section>
</template>

<script setup>
import { InfoFilled } from '@element-plus/icons-vue'

defineProps({
  items: { type: Array, default: () => [] },
  total: { type: Number, default: 0 },
  page: { type: Number, default: 1 },
  pageSize: { type: Number, default: 30 },
  counts: { type: Object, default: () => ({}) },
  loading: { type: Boolean, default: false },
  selectedCode: { type: String, default: '' },
  filterType: { type: String, default: 'realtime' },
  anomalyType: { type: String, default: 'all' },
  keyword: { type: String, default: '' },
  sortBy: { type: String, default: 'anomaly_score' },
})

defineEmits([
  'select',
  'update:filterType',
  'update:anomalyType',
  'update:keyword',
  'update:sortBy',
  'update:page',
])

const filterTabs = [
  { key: 'realtime', label: '实时异动' },
  { key: 'sustained_strong', label: '持续走强' },
  { key: 'rapid_rise', label: '快速拉升' },
  { key: 'warning', label: '异动预警' },
]
</script>

<style scoped>
.sa-card {
  background: var(--dash-surface-card, var(--el-bg-color));
  border: 1px solid var(--dash-border, var(--el-border-color-lighter));
  border-radius: 12px;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.sa-list-card {
  height: 100%;
  min-height: 360px;
  box-sizing: border-box;
  overflow: hidden;
}
.sa-card-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.sa-card-title-row {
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
.sa-total-chip {
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}
.sa-filter-pills {
  display: flex;
  flex-wrap: nowrap;
  gap: 5px;
}
.sa-pill {
  flex: 1 1 auto;
  border: 1px solid var(--dash-border, var(--el-border-color));
  background: var(--dash-surface-subtle, var(--el-fill-color-light));
  color: var(--dash-text-secondary, var(--el-text-color-regular));
  font-size: 11.5px;
  padding: 4px 6px;
  border-radius: 7px;
  cursor: pointer;
  white-space: nowrap;
  text-align: center;
}
.sa-pill.active {
  background: #2563eb;
  border-color: #2563eb;
  color: #ffffff;
  font-weight: 600;
}
.sa-toolbar {
  display: flex;
  flex-wrap: nowrap;
  align-items: center;
  min-width: 0;
  gap: 6px;
}
.sa-toolbar :deep(.el-input) {
  flex: 1 1 110px;
  min-width: 0;
}
.sa-list-scroll {
  flex: 1;
  min-height: 200px;
  overflow-y: auto;
  overflow-x: hidden;
}
.sa-table {
  width: 100%;
  table-layout: fixed;
  border-collapse: collapse;
  font-size: 12px;
}
.sa-table th {
  position: sticky;
  top: 0;
  z-index: 1;
  background: var(--dash-table-sticky-bg, var(--dash-surface-card, var(--el-bg-color)));
  color: var(--dash-text-primary, var(--el-text-color-primary));
  font-weight: 600;
  text-align: left;
  padding: 7px 6px;
  border-bottom: 1px solid var(--dash-border, var(--el-border-color-lighter));
}
.sa-table th.num,
.sa-table td.num {
  text-align: right;
  white-space: nowrap;
}
.sa-row {
  cursor: pointer;
  border-bottom: 1px solid var(--dash-border, var(--el-border-color-extra-light));
  transition: background 0.15s;
}
.sa-row:hover {
  background: var(--dash-surface-subtle, var(--el-fill-color-light));
}
.sa-row.selected {
  background: rgba(37, 99, 235, 0.12);
}
.sa-row td {
  padding: 8px 6px;
  color: var(--dash-text-primary, var(--el-text-color-primary));
}
.name-col {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
  overflow: hidden;
}
.rank-badge {
  width: 18px;
  height: 18px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: var(--dash-surface-subtle, var(--el-fill-color));
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
  flex-shrink: 0;
}
.rank-badge.top3 {
  background: #ef4444;
  color: #ffffff;
}
.name-meta {
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.sector-name {
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.sector-sub {
  font-size: 11px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}
.rise {
  color: #ef4444;
  font-weight: 600;
}
.fall {
  color: #10b981;
  font-weight: 600;
}
.score-bars {
  display: inline-flex;
  gap: 2px;
  align-items: center;
}
.score-bar {
  width: 7px;
  height: 11px;
  border-radius: 2px;
  background: var(--dash-border, var(--el-border-color));
}
.score-bar.filled {
  background: #ef4444;
}
.score-bar.filled.warn {
  background: #10b981;
}
.sa-pager {
  display: flex;
  justify-content: center;
  padding-top: 4px;
}
</style>
