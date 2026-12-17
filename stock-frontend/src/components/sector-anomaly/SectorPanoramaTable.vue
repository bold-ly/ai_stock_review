<template>
  <section class="sa-card sa-panorama-card">
    <div class="sp-toolbar">
      <div class="sp-pills">
        <button
          v-for="tab in filterTabs"
          :key="tab.key"
          type="button"
          class="sp-pill"
          :class="{ active: filterType === tab.key }"
          @click="$emit('update:filterType', tab.key)"
        >
          {{ tab.label }}({{ counts[tab.key] ?? 0 }})
        </button>
      </div>

      <div class="sp-controls">
        <el-input
          :model-value="keyword"
          size="small"
          clearable
          placeholder="搜索板块名称/代码"
          style="width: 170px"
          @update:model-value="$emit('update:keyword', $event)"
        />
        <div class="sp-switch-wrap">
          <el-switch
            :model-value="excludeBroad"
            size="small"
            inline-prompt
            @update:model-value="$emit('update:excludeBroad', $event)"
          />
          <span class="sp-switch-label">过滤宽泛池</span>
          <el-tooltip
            content="排除融资融券、深沪股通、富时罗素、昨日高振幅/连续亏损等宽泛属性标签，聚焦真实题材主线"
            placement="top"
          >
            <el-icon class="sp-help-icon"><InfoFilled /></el-icon>
          </el-tooltip>
        </div>
        <el-select
          :model-value="sortBy"
          size="small"
          style="width: 138px"
          @update:model-value="$emit('update:sortBy', $event)"
        >
          <el-option label="按异动总次数" value="total_changes" />
          <el-option label="按主力净流入" value="main_net_inflow_wan" />
          <el-option label="按涨跌幅" value="change_pct" />
          <el-option label="按成交额" value="turnover" />
          <el-option label="按综合强度" value="anomaly_score" />
        </el-select>
        <span class="sp-total-chip">共 {{ total }} 个</span>
      </div>
    </div>

    <div v-loading="loading" class="sp-table-wrap">
      <el-empty
        v-if="!loading && items.length === 0"
        description="暂无符合条件的板块异动记录"
        :image-size="72"
      />
      <el-table
        v-else
        :data="items"
        size="small"
        border
        stripe
        class="sp-table"
      >
        <el-table-column label="序号" width="54" align="center" fixed="left">
          <template #default="{ row }">
            <span class="sp-rank" :class="{ top3: row.rank <= 3 }">{{ row.rank }}</span>
          </template>
        </el-table-column>

        <el-table-column label="板块名称" min-width="148" fixed="left">
          <template #default="{ row }">
            <div class="sp-sector-cell">
              <button
                type="button"
                class="sp-sector-link"
                title="点击进入工作台查看该板块分时/K线与成分股"
                @click="$emit('select-sector', row)"
              >
                {{ row.sector_name }}
              </button>
              <span v-if="!excludeBroad && row.is_broad_pool" class="sp-broad-badge">属性池</span>
            </div>
          </template>
        </el-table-column>

        <el-table-column label="涨跌幅" width="88" align="right">
          <template #default="{ row }">
            <span class="num" :class="(row.change_pct || 0) >= 0 ? 'rise' : 'fall'">
              {{ row.change_pct == null ? '—' : `${row.change_pct >= 0 ? '+' : ''}${Number(row.change_pct).toFixed(2)}%` }}
            </span>
          </template>
        </el-table-column>

        <el-table-column label="主力净流入(万元)" width="132" align="right">
          <template #default="{ row }">
            <span class="num" :class="(row.main_net_inflow_wan || 0) >= 0 ? 'rise' : 'fall'">
              {{ formatInflow(row.main_net_inflow_wan) }}
            </span>
          </template>
        </el-table-column>

        <el-table-column label="成交额" width="96" align="right">
          <template #default="{ row }">
            <span class="num">{{ row.turnover_yi != null ? `${Number(row.turnover_yi).toFixed(2)}亿` : '—' }}</span>
          </template>
        </el-table-column>

        <el-table-column label="异动总次数" width="96" align="right">
          <template #default="{ row }">
            <b class="num">{{ row.total_changes ?? '—' }}</b>
          </template>
        </el-table-column>

        <el-table-column label="最频繁个股及类型" min-width="154" align="center">
          <template #default="{ row }">
            <div v-if="row.top_stock?.name" class="sp-top-stock">
              <button
                type="button"
                class="sp-stock-link"
                @click="handleOpenStock(row.top_stock)"
              >
                {{ row.top_stock.name }}
              </button>
              <span
                v-if="row.top_stock.type"
                class="sp-stock-type"
                :class="row.top_stock.direction === 1 ? 'rise' : row.top_stock.direction === -1 ? 'fall' : ''"
              >
                ({{ row.top_stock.type }})
              </span>
            </div>
            <span v-else class="sp-muted">—</span>
          </template>
        </el-table-column>

        <el-table-column label="板块具体异动类型列表及出现次数（红多绿空）" min-width="520">
          <template #default="{ row }">
            <div v-if="row.top_types?.length" class="sp-types-cell">
              <div class="sp-chips-row">
                <span
                  v-for="(item, idx) in row.top_types.slice(0, 7)"
                  :key="`${row.sector_code}-${idx}`"
                  class="sp-type-chip"
                  :class="item.direction === 1 ? 'bull' : item.direction === -1 ? 'bear' : 'neutral'"
                >
                  {{ item.name }}<span>({{ item.count }}次)</span>
                </span>
                <el-popover
                  v-if="row.top_types.length > 7"
                  placement="left"
                  :width="360"
                  trigger="hover"
                >
                  <template #reference>
                    <button type="button" class="sp-more-btn">... (+{{ row.top_types.length - 7 }})</button>
                  </template>
                  <div class="sp-popover-title">{{ row.sector_name }} · 全部异动分布</div>
                  <div class="sp-popover-grid">
                    <span
                      v-for="(item, idx) in row.top_types"
                      :key="`all-${idx}`"
                      class="sp-type-chip"
                      :class="item.direction === 1 ? 'bull' : item.direction === -1 ? 'bear' : 'neutral'"
                    >
                      {{ item.name }}<span>({{ item.count }}次)</span>
                    </span>
                  </div>
                </el-popover>
              </div>

              <div v-if="row.bullish_ratio != null" class="sp-dir-bar-row">
                <div class="sp-dir-track" :title="`做多异动 ${row.bullish_count} 次 / 做空回落 ${row.bearish_count} 次`">
                  <div class="sp-dir-bull" :style="{ width: `${row.bullish_ratio}%` }" />
                  <div class="sp-dir-bear" :style="{ width: `${100 - row.bullish_ratio}%` }" />
                </div>
                <span class="sp-dir-text num">
                  多 {{ row.bullish_count }} / 空 {{ row.bearish_count }} ({{ row.bullish_ratio }}%)
                </span>
              </div>
            </div>
            <span v-else class="sp-muted">暂无细分异动统计</span>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <div v-if="total > pageSize" class="sp-pager">
      <el-pagination
        small
        layout="total, prev, pager, next"
        :total="total"
        :page-size="pageSize"
        :current-page="page"
        @current-change="$emit('update:page', $event)"
      />
    </div>
  </section>
</template>

<script setup>
import { inject } from 'vue'
import { InfoFilled } from '@element-plus/icons-vue'

defineProps({
  items: { type: Array, default: () => [] },
  total: { type: Number, default: 0 },
  page: { type: Number, default: 1 },
  pageSize: { type: Number, default: 30 },
  counts: { type: Object, default: () => ({}) },
  loading: { type: Boolean, default: false },
  filterType: { type: String, default: 'realtime' },
  keyword: { type: String, default: '' },
  sortBy: { type: String, default: 'total_changes' },
  excludeBroad: { type: Boolean, default: false },
})

const emit = defineEmits([
  'select-sector',
  'update:filterType',
  'update:keyword',
  'update:sortBy',
  'update:excludeBroad',
  'update:page',
])

const openStockDiagnosis = inject('openStockDiagnosis', null)

const filterTabs = [
  { key: 'realtime', label: '实时异动' },
  { key: 'sustained_strong', label: '持续走强' },
  { key: 'rapid_rise', label: '快速拉升' },
  { key: 'warning', label: '异动预警' },
]

const formatInflow = (val) => {
  if (val == null || Number.isNaN(Number(val))) return '—'
  const n = Number(val)
  return n.toFixed(2)
}

const handleOpenStock = (stock) => {
  if (!stock?.code) return
  if (typeof openStockDiagnosis === 'function') {
    openStockDiagnosis(stock.code, stock.name || '')
  }
}
</script>

<style scoped>
.sa-card {
  background: var(--dash-surface-card, var(--el-bg-color));
  border: 1px solid var(--dash-border, var(--el-border-color-lighter));
  border-radius: 12px;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.sp-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}
.sp-pills {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.sp-pill {
  border: 1px solid var(--dash-border, var(--el-border-color));
  background: var(--dash-surface-subtle, var(--el-fill-color-light));
  color: var(--dash-text-secondary, var(--el-text-color-regular));
  font-size: 12px;
  padding: 5px 10px;
  border-radius: 8px;
  cursor: pointer;
  white-space: nowrap;
}
.sp-pill.active {
  background: #2563eb;
  border-color: #2563eb;
  color: #ffffff;
  font-weight: 600;
}
.sp-controls {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.sp-switch-wrap {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-regular));
}
.sp-help-icon {
  font-size: 14px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
  cursor: help;
}
.sp-total-chip {
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}
.sp-table-wrap {
  width: 100%;
}
.sp-rank {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 20px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 700;
  background: var(--dash-surface-subtle, var(--el-fill-color));
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}
.sp-rank.top3 {
  background: #ef4444;
  color: #ffffff;
}
.sp-sector-cell {
  display: flex;
  align-items: center;
  gap: 6px;
}
.sp-sector-link,
.sp-stock-link {
  border: 0;
  padding: 0;
  background: transparent;
  color: var(--dash-link, #2563eb);
  font-weight: 600;
  font-size: 12.5px;
  cursor: pointer;
  text-align: left;
}
.sp-sector-link:hover,
.sp-stock-link:hover {
  text-decoration: underline;
}
.sp-broad-badge {
  font-size: 10px;
  padding: 1px 4px;
  border-radius: 4px;
  background: var(--dash-surface-subtle, var(--el-fill-color));
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}
.sp-top-stock {
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  line-height: 1.3;
}
.sp-stock-type {
  font-size: 11px;
}
.sp-types-cell {
  display: flex;
  flex-direction: column;
  gap: 5px;
}
.sp-chips-row {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  align-items: center;
}
.sp-type-chip {
  font-size: 11.5px;
  line-height: 1.35;
  padding: 1px 6px;
  border-radius: 4px;
  white-space: nowrap;
}
.sp-type-chip.bull {
  color: #dc2626;
  background: rgba(239, 68, 68, 0.08);
}
.sp-type-chip.bear {
  color: #059669;
  background: rgba(16, 185, 129, 0.09);
}
.sp-type-chip.neutral {
  color: var(--dash-text-secondary, var(--el-text-color-regular));
  background: var(--dash-surface-subtle, var(--el-fill-color-light));
}
.sp-more-btn {
  border: 1px solid var(--dash-border, var(--el-border-color));
  background: transparent;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
  border-radius: 4px;
  font-size: 11px;
  padding: 0 6px;
  cursor: pointer;
}
.sp-more-btn:hover {
  color: var(--dash-link, #2563eb);
  border-color: var(--dash-link, #2563eb);
}
.sp-dir-bar-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.sp-dir-track {
  width: 110px;
  height: 4px;
  border-radius: 999px;
  overflow: hidden;
  display: flex;
  background: var(--dash-surface-subtle, var(--el-fill-color));
}
.sp-dir-bull {
  background: #ef4444;
  height: 100%;
}
.sp-dir-bear {
  background: #10b981;
  height: 100%;
}
.sp-dir-text {
  font-size: 11px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}
.sp-popover-title {
  font-size: 12.5px;
  font-weight: 700;
  margin-bottom: 8px;
}
.sp-popover-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.sp-muted {
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}
.sp-pager {
  display: flex;
  justify-content: center;
  padding-top: 4px;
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
</style>
