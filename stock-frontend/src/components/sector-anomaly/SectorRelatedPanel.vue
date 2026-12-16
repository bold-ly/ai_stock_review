<template>
  <div class="sa-panel sa-related-panel">
    <div class="sa-panel-header">
      <div class="sa-panel-title-wrap">
        <span class="sa-panel-title">关联板块</span>
        <el-tooltip
          placement="top"
          content="关联度基于成分股重合度（70%）与当日涨跌幅同步性（30%）综合计算，点击可切换主视图板块"
        >
          <el-icon class="sa-info-icon"><InfoFilled /></el-icon>
        </el-tooltip>
      </div>
      <span v-if="items.length" class="sa-panel-sub">共 {{ items.length }} 个联动</span>
    </div>

    <div v-if="loading" class="sa-skeleton-wrap">
      <el-skeleton :rows="4" animated />
    </div>

    <div v-else-if="!items.length" class="sa-empty-box">
      <el-empty description="暂无明显关联板块数据" :image-size="60" />
    </div>

    <div v-else class="sa-related-list">
      <div
        v-for="item in items"
        :key="item.sector_code || item.sector_name"
        class="sa-related-item"
        @click="$emit('select-sector', item)"
      >
        <div class="sa-related-top">
          <div class="sa-related-name-wrap">
            <span class="sa-related-name">{{ item.sector_name }}</span>
            <span
              class="sa-related-chg"
              :class="pctClass(item.change_pct)"
            >
              {{ formatPct(item.change_pct) }}
            </span>
          </div>
          <el-tooltip v-if="item.formula" :content="item.formula" placement="top">
            <span class="sa-rel-score">关联度 {{ formatScore(item.relation_score) }}%</span>
          </el-tooltip>
          <span v-else class="sa-rel-score">关联度 {{ formatScore(item.relation_score) }}%</span>
        </div>

        <div class="sa-bar-track">
          <div
            class="sa-bar-fill"
            :class="pctClass(item.change_pct)"
            :style="{ width: `${Math.min(100, Math.max(8, Number(item.relation_score || 0)))}%` }"
          />
        </div>

        <div class="sa-related-meta">
          <span class="sa-reason" :title="item.relation_reason">
            {{ item.relation_reason || (item.overlap_count ? `重合成分股 ${item.overlap_count} 只` : '板块联动') }}
          </span>
          <span v-if="leaderText(item.leader_stock)" class="sa-leader">
            领涨: {{ leaderText(item.leader_stock) }}
          </span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { InfoFilled } from '@element-plus/icons-vue'

defineProps({
  items: {
    type: Array,
    default: () => [],
  },
  loading: {
    type: Boolean,
    default: false,
  },
})

defineEmits(['select-sector'])

const pctClass = (val) => {
  const n = Number(val)
  if (!Number.isFinite(n) || n === 0) return 'is-flat'
  return n > 0 ? 'is-up' : 'is-down'
}

const formatPct = (val) => {
  const n = Number(val)
  if (!Number.isFinite(n)) return '--'
  return `${n > 0 ? '+' : ''}${n.toFixed(2)}%`
}

const formatScore = (val) => {
  const n = Number(val)
  if (!Number.isFinite(n)) return '--'
  return n.toFixed(0)
}

const leaderText = (leader) => {
  if (!leader) return ''
  if (typeof leader === 'string') return leader
  const name = leader.stock_name || leader.name || ''
  const pct = leader.change_pct != null ? ` (${formatPct(leader.change_pct)})` : ''
  return name ? `${name}${pct}` : ''
}
</script>

<style scoped>
.sa-panel {
  background: var(--dash-card-bg, var(--el-bg-color));
  border: 1px solid var(--dash-border, var(--el-border-color-light));
  border-radius: 10px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  height: 100%;
  box-sizing: border-box;
}

.sa-panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.sa-panel-title-wrap {
  display: flex;
  align-items: center;
  gap: 6px;
}

.sa-panel-title {
  font-size: 15px;
  font-weight: 600;
  color: var(--dash-text-primary, var(--el-text-color-primary));
}

.sa-info-icon {
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
  cursor: help;
  font-size: 14px;
}

.sa-panel-sub {
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sa-related-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  overflow-y: auto;
  flex: 1;
}

.sa-related-item {
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid var(--dash-border-subtle, var(--el-border-color-lighter));
  background: var(--dash-surface-subtle, var(--el-fill-color-blank));
  cursor: pointer;
  transition: border-color 0.2s, transform 0.15s, background-color 0.2s;
}

.sa-related-item:hover {
  border-color: var(--el-color-primary);
  background: var(--dash-hover-bg, var(--el-fill-color-light));
}

.sa-related-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 6px;
}

.sa-related-name-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
}

.sa-related-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--dash-text-primary, var(--el-text-color-primary));
}

.sa-related-chg {
  font-size: 13px;
  font-weight: 600;
  font-variant-numeric: tabular-nums;
}

.sa-related-chg.is-up {
  color: #ef4444;
}

.sa-related-chg.is-down {
  color: #10b981;
}

.sa-related-chg.is-flat {
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sa-rel-score {
  font-size: 11px;
  color: var(--el-color-primary);
  background: rgba(59, 130, 246, 0.12);
  padding: 2px 6px;
  border-radius: 4px;
  font-variant-numeric: tabular-nums;
}

.sa-bar-track {
  height: 6px;
  border-radius: 999px;
  background: var(--dash-border-subtle, var(--el-fill-color));
  overflow: hidden;
  margin-bottom: 6px;
}

.sa-bar-fill {
  height: 100%;
  border-radius: 999px;
  transition: width 0.3s ease;
}

.sa-bar-fill.is-up {
  background: linear-gradient(90deg, #f87171, #ef4444);
}

.sa-bar-fill.is-down {
  background: linear-gradient(90deg, #34d399, #10b981);
}

.sa-bar-fill.is-flat {
  background: var(--el-color-primary);
}

.sa-related-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 11px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sa-reason {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sa-leader {
  flex-shrink: 0;
  color: var(--dash-text-regular, var(--el-text-color-regular));
}

.sa-empty-box {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}
</style>
