<template>
  <div class="sa-panel sa-history-panel">
    <div class="sa-panel-header">
      <div class="sa-panel-title-wrap">
        <span class="sa-panel-title">历史追踪</span>
        <el-tooltip
          placement="top"
          content="使用东方财富日 K 或 MySQL 归档收盘点位，按交易日计算后续表现"
        >
          <el-icon class="sa-info-icon"><InfoFilled /></el-icon>
        </el-tooltip>
      </div>
      <div class="sa-tab-pills">
        <button
          v-for="tab in tabs"
          :key="tab.key"
          type="button"
          class="sa-pill-btn"
          :class="{ 'is-active': activeTab === tab.key }"
          @click="activeTab = tab.key"
        >
          {{ tab.label }}
        </button>
      </div>
    </div>

    <div v-if="loading" class="sa-skeleton-wrap">
      <el-skeleton :rows="4" animated />
    </div>

    <template v-else>
      <p v-if="history?.source" class="sa-notice-bar">来源 {{ history.source }}</p>
      <div v-if="history?.notice" class="sa-notice-bar">
        <el-icon><WarningFilled /></el-icon>
        <span>{{ history.notice }}</span>
      </div>

      <!-- Tab 1: 历史异动记录 -->
      <div v-if="activeTab === 'records'" class="sa-tab-body">
        <div v-if="!records.length" class="sa-empty-box">
          <el-empty description="暂无历史异动记录（样本积累中）" :image-size="56" />
        </div>
        <div v-else class="sa-table-scroll">
          <table class="sa-mini-table">
            <thead>
              <tr>
                <th>日期</th>
                <th>类型</th>
                <th class="is-num">当日</th>
                <th class="is-num">次日</th>
                <th class="is-num">3日</th>
                <th class="is-num">5日</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="(row, idx) in records"
                :key="`${row.event_time}-${idx}`"
                class="sa-clickable-row"
                @click="openRecordDetail(row)"
              >
                <td class="sa-date-cell">{{ formatShortDate(row.event_time) }}</td>
                <td>
                  <el-tag size="small" effect="plain">{{ row.event_type || '异动' }}</el-tag>
                </td>
                <td class="is-num" :class="pctClass(row.change_pct)">{{ formatPct(row.change_pct) }}</td>
                <td class="is-num" :class="pctClass(row.return_1d)">{{ formatPct(row.return_1d) }}</td>
                <td class="is-num" :class="pctClass(row.return_3d)">{{ formatPct(row.return_3d) }}</td>
                <td class="is-num" :class="pctClass(row.return_5d)">{{ formatPct(row.return_5d) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>

      <!-- Tab 2: 板块历史表现 -->
      <div v-else-if="activeTab === 'performance'" class="sa-tab-body">
        <div v-if="!performance || !performance.sample_count" class="sa-empty-box">
          <el-empty description="暂无足够历史样本计算均值表现" :image-size="56" />
        </div>
        <div v-else class="sa-perf-wrap">
          <div class="sa-perf-grid">
            <div class="sa-perf-card">
              <div class="sa-perf-label">次日平均表现</div>
              <div class="sa-perf-val" :class="pctClass(performance.avg_1d)">
                {{ formatPct(performance.avg_1d) }}
              </div>
            </div>
            <div class="sa-perf-card">
              <div class="sa-perf-label">3日平均表现</div>
              <div class="sa-perf-val" :class="pctClass(performance.avg_3d)">
                {{ formatPct(performance.avg_3d) }}
              </div>
            </div>
            <div class="sa-perf-card">
              <div class="sa-perf-label">5日平均表现</div>
              <div class="sa-perf-val" :class="pctClass(performance.avg_5d)">
                {{ formatPct(performance.avg_5d) }}
              </div>
            </div>
            <div class="sa-perf-card">
              <div class="sa-perf-label">10日平均表现</div>
              <div class="sa-perf-val" :class="pctClass(performance.avg_10d)">
                {{ formatPct(performance.avg_10d) }}
              </div>
            </div>
          </div>
          <div class="sa-perf-foot">
            统计口径：基于 {{ sectorName || '当前板块' }} 近 {{ performance.sample_count }} 次显著异动后区间收益均值
          </div>
        </div>
      </div>

      <!-- Tab 3: 历史相似案例 -->
      <div v-else class="sa-tab-body">
        <div v-if="!similarCases.length" class="sa-empty-box">
          <el-empty description="暂无匹配的相似异动案例" :image-size="56" />
        </div>
        <div v-else class="sa-case-list">
          <div
            v-for="(item, idx) in similarCases"
            :key="`${item.sector_code}-${item.event_time}-${idx}`"
            class="sa-case-item"
            @click="openRecordDetail(item)"
          >
            <div class="sa-case-top">
              <span class="sa-case-title">
                {{ item.sector_name || sectorName }} · {{ formatDate(item.event_time) }}
              </span>
              <span class="sa-case-chg" :class="pctClass(item.change_pct)">
                当日 {{ formatPct(item.change_pct) }}
              </span>
            </div>
            <div class="sa-case-desc">
              {{ item.event_description || item.event_type || '同类型量价异动特征匹配' }}
            </div>
            <div class="sa-case-returns">
              <span>次日: <b :class="pctClass(item.return_1d)">{{ formatPct(item.return_1d) }}</b></span>
              <span>3日: <b :class="pctClass(item.return_3d)">{{ formatPct(item.return_3d) }}</b></span>
              <span>5日: <b :class="pctClass(item.return_5d)">{{ formatPct(item.return_5d) }}</b></span>
              <span>10日: <b :class="pctClass(item.return_10d)">{{ formatPct(item.return_10d) }}</b></span>
            </div>
          </div>
        </div>
      </div>
    </template>

    <!-- 历史记录详情弹窗 -->
    <el-dialog
      v-model="detailVisible"
      :title="`${selectedRecord?.sector_name || sectorName || ''} 历史异动详情`"
      width="460px"
      append-to-body
    >
      <div v-if="selectedRecord" class="sa-dialog-body">
        <div class="sa-dialog-row">
          <span class="sa-dialog-label">发生日期：</span>
          <span>{{ formatDate(selectedRecord.event_time) }}</span>
        </div>
        <div class="sa-dialog-row">
          <span class="sa-dialog-label">异动类型：</span>
          <span>{{ selectedRecord.event_type || '板块异动' }}</span>
        </div>
        <div class="sa-dialog-row">
          <span class="sa-dialog-label">当日涨跌幅：</span>
          <span :class="pctClass(selectedRecord.change_pct)">{{ formatPct(selectedRecord.change_pct) }}</span>
        </div>
        <div class="sa-dialog-row">
          <span class="sa-dialog-label">后续表现：</span>
          <span>
            次日 {{ formatPct(selectedRecord.return_1d) }} /
            3日 {{ formatPct(selectedRecord.return_3d) }} /
            5日 {{ formatPct(selectedRecord.return_5d) }} /
            10日 {{ formatPct(selectedRecord.return_10d) }}
          </span>
        </div>
        <div class="sa-dialog-desc">
          <div class="sa-dialog-label">事件说明：</div>
          <p>{{ selectedRecord.event_description || '当日触发板块量价异动阈值，记录已纳入历史回溯样本。' }}</p>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { InfoFilled, WarningFilled } from '@element-plus/icons-vue'

const props = defineProps({
  history: {
    type: Object,
    default: () => ({}),
  },
  sectorName: {
    type: String,
    default: '',
  },
  loading: {
    type: Boolean,
    default: false,
  },
})

const tabs = [
  { key: 'records', label: '历史异动记录' },
  { key: 'performance', label: '板块历史表现' },
  { key: 'similar', label: '历史相似案例' },
]

const activeTab = ref('records')
const detailVisible = ref(false)
const selectedRecord = ref(null)

const records = computed(() => props.history?.records || [])
const performance = computed(() => props.history?.performance || null)
const similarCases = computed(() => props.history?.similar_cases || [])

const openRecordDetail = (row) => {
  selectedRecord.value = row
  detailVisible.value = true
}

const pctClass = (val) => {
  if (val === null || val === undefined) return 'is-flat'
  const n = Number(val)
  if (!Number.isFinite(n) || n === 0) return 'is-flat'
  return n > 0 ? 'is-up' : 'is-down'
}

const formatPct = (val) => {
  if (val === null || val === undefined) return '--'
  const n = Number(val)
  if (!Number.isFinite(n)) return '--'
  return `${n > 0 ? '+' : ''}${n.toFixed(2)}%`
}

const formatDate = (val) => {
  if (!val) return '--'
  return String(val).slice(0, 10)
}

const formatShortDate = (val) => {
  if (!val) return '--'
  const full = String(val).slice(0, 10)
  return full.length === 10 ? full.slice(5) : full
}
</script>

<style scoped>
.sa-panel {
  background: var(--dash-card-bg, var(--el-bg-color));
  border: 1px solid var(--dash-border, var(--el-border-color-light));
  border-radius: 10px;
  padding: 12px 12px;
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
  box-sizing: border-box;
}

.sa-panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 10px;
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

.sa-tab-pills {
  display: flex;
  gap: 4px;
  background: var(--dash-surface-subtle, var(--el-fill-color-light));
  padding: 2px;
  border-radius: 6px;
}

.sa-pill-btn {
  border: none;
  background: transparent;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
  font-size: 11px;
  padding: 4px 8px;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.2s;
}

.sa-pill-btn.is-active {
  background: var(--el-color-primary);
  color: #fff;
  font-weight: 500;
}

.sa-notice-bar {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  color: var(--el-color-warning);
  background: rgba(245, 158, 11, 0.1);
  padding: 6px 10px;
  border-radius: 6px;
  margin-bottom: 8px;
}

.sa-tab-body {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.sa-table-scroll {
  overflow-x: auto;
  overflow-y: auto;
  flex: 1;
  min-height: 0;
}

.sa-mini-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 10.5px;
}

.sa-mini-table th {
  position: sticky;
  top: 0;
  z-index: 2;
  background: var(--dash-card-bg, var(--el-bg-color));
  text-align: left;
  padding: 5px 2px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
  font-weight: 500;
  border-bottom: 1px solid var(--dash-border-subtle, var(--el-border-color-lighter));
  white-space: nowrap;
}

.sa-mini-table td {
  padding: 5px 2px;
  border-bottom: 1px solid var(--dash-border-subtle, var(--el-border-color-lighter));
  color: var(--dash-text-primary, var(--el-text-color-primary));
  white-space: nowrap;
}

.sa-mini-table :deep(.el-tag--small) {
  padding: 0 4px;
  height: 19px;
  font-size: 10.5px;
}

.sa-mini-table th.is-num,
.sa-mini-table td.is-num {
  text-align: right;
  font-variant-numeric: tabular-nums;
}

.sa-clickable-row {
  cursor: pointer;
  transition: background-color 0.15s;
}

.sa-clickable-row:hover {
  background: var(--dash-hover-bg, var(--el-fill-color-light));
}

.sa-date-cell {
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
  font-variant-numeric: tabular-nums;
}

.is-up {
  color: #ef4444 !important;
}

.is-down {
  color: #10b981 !important;
}

.is-flat {
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sa-perf-wrap {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-top: 4px;
}

.sa-perf-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 10px;
}

.sa-perf-card {
  padding: 12px;
  border-radius: 8px;
  border: 1px solid var(--dash-border-subtle, var(--el-border-color-lighter));
  background: var(--dash-surface-subtle, var(--el-fill-color-blank));
}

.sa-perf-label {
  font-size: 12px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
  margin-bottom: 4px;
}

.sa-perf-val {
  font-size: 18px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
}

.sa-perf-foot {
  font-size: 11px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sa-case-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  overflow-y: auto;
  flex: 1;
}

.sa-case-item {
  padding: 9px 10px;
  border-radius: 8px;
  border: 1px solid var(--dash-border-subtle, var(--el-border-color-lighter));
  cursor: pointer;
  transition: border-color 0.2s;
}

.sa-case-item:hover {
  border-color: var(--el-color-primary);
}

.sa-case-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 4px;
}

.sa-case-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--dash-text-primary, var(--el-text-color-primary));
}

.sa-case-chg {
  font-size: 12px;
  font-weight: 600;
}

.sa-case-desc {
  font-size: 12px;
  color: var(--dash-text-regular, var(--el-text-color-regular));
  margin-bottom: 6px;
}

.sa-case-returns {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  font-size: 11px;
  color: var(--dash-text-secondary, var(--el-text-color-secondary));
}

.sa-empty-box {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: center;
}

.sa-dialog-body {
  display: flex;
  flex-direction: column;
  gap: 10px;
  font-size: 13px;
}

.sa-dialog-row {
  display: flex;
  gap: 8px;
}

.sa-dialog-label {
  color: var(--el-text-color-secondary);
  flex-shrink: 0;
}

.sa-dialog-desc p {
  margin: 4px 0 0;
  line-height: 1.6;
}
</style>
