<template>
  <el-card class="core-leader-card" shadow="never">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <span class="flame-icon">&#128293;</span>
          <span class="card-title">核心龙头榜</span>
          <span class="update-badge" v-if="updateTime">
            <span class="pulse-dot"></span>{{ updateTime }}
          </span>
        </div>
        <div class="header-right">
          <el-button
            :icon="Refresh"
            circle
            size="small"
            :loading="loading"
            @click="fetchData"
            class="refresh-btn"
          />
          <el-button type="primary" link size="small" class="more-btn" @click="viewDetails">
            更多龙头
            <el-icon><ArrowRight /></el-icon>
          </el-button>
        </div>
      </div>
    </template>

    <!-- Loading -->
    <div v-if="loading" class="card-content loading-state">
      <el-skeleton animated :rows="5" />
    </div>

    <!-- Empty -->
    <div v-else-if="!leaders.length" class="card-content empty-state">
      <div class="empty-icon">📊</div>
      <p>暂无核心龙头数据</p>
      <span class="empty-hint">等待下一交易日数据更新</span>
    </div>

    <!-- Leader List -->
    <div v-else class="card-content">
      <div class="leader-list">
        <a
          class="leader-item stock-link"
          style="text-decoration: none; color: inherit; display: flex;"
          :href="getEastMoneyUrl(item.code)"
          target="_blank"
          v-for="item in leaders.slice(0, 5)"
          :key="item.code"
          :class="[
            `rank-tier-${getRankTier(item.rank)}`,
            { 'is-yizi': item.isYizi }
          ]"
        >
        <!-- Rank -->
        <div class="rank-col" :class="`rank-color-${getRankTier(item.rank)}`">
          <span class="rank-num">{{ item.rank }}</span>
        </div>

        <!-- Info -->
        <div class="info-col">
          <div class="name-row">
            <span class="stock-name">{{ item.name }}</span>
            <span class="stock-code">{{ formatCode(item.code) }}</span>
          </div>
          <div class="tag-row">
            <span class="leader-label" :class="labelClass(item.leaderType)">
              {{ item.label }}
            </span>
            <span v-if="item.titleStats" class="stat-badge">
              {{ item.titleStats }}
            </span>
            <span v-if="item.isNewHigh" class="new-high-badge">新高</span>
          </div>
        </div>

        <!-- Metrics -->
        <div class="metrics-col">
          <div class="metric-item board-count">
            <span class="metric-value">{{ item.boardCount }}板</span>
            <span class="metric-label">连板</span>
          </div>
          <div class="metric-item">
            <span class="metric-value">{{ formatTurnover(item.turnover) }}</span>
            <span class="metric-label">成交额</span>
          </div>
          <div class="metric-item" v-if="item.turnoverRate != null">
            <span class="metric-value">{{ formatTurnoverRate(item.turnoverRate) }}%</span>
            <span class="metric-label">换手</span>
          </div>
        </div>

        <!-- Change -->
        <div class="change-col">
          <span class="change-pct" :class="changeClass(item.changePct)">
            {{ formatChange(item.changePct) }}
          </span>
          <span class="seal-time" v-if="item.sealTime && !item.isYizi">
            {{ item.sealTime }}
          </span>
          <span class="seal-time yizi-badge" v-else-if="item.isYizi">
            一字板
          </span>
        </div>
        </a>
      </div>

      <!-- Review -->
      <div class="review-section" v-if="review">
        <div class="review-dot"></div>
        <div class="review-text">{{ review }}</div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch } from 'vue'
import { ArrowRight, Refresh } from '@element-plus/icons-vue'
import { getCoreLeaderAnalysis } from '@/api/coreLeader'
import { useDataSource } from '@/components/common/DataSourceMixin.js'
import { getEastMoneyUrl } from '@/utils/stockUtils'

const props = defineProps({
  tradeDate: {
    type: String,
    default: ''
  },
  autoRefresh: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['update'])

const { dataSourceInfo, loading, fetchWithFallback } = useDataSource()
const leaders = ref([])
const review = ref('')
const updateTime = ref('')
let refreshTimer = null

function formatCode(code) {
  if (!code || code.length < 6) return code
  return code.slice(0, 6)
}

function formatChange(pct) {
  if (pct == null) return '--'
  const sign = pct > 0 ? '+' : ''
  return `${sign}${pct.toFixed(2)}%`
}

function changeClass(pct) {
  if (pct > 0) return 'up'
  if (pct < 0) return 'down'
  return 'flat'
}

function formatTurnover(val) {
  if (!val && val !== 0) return '--'
  if (val >= 10000) return `${(val / 10000).toFixed(1)}万亿`
  if (val >= 1) return `${val.toFixed(1)}亿`
  return `${(val * 10000).toFixed(0)}万`
}

function formatTurnoverRate(val) {
  if (val == null) return '--'
  return Number(val).toFixed(2)
}

function getRankTier(rank) {
  if (rank === 1) return 1
  if (rank === 2) return 2
  if (rank === 3) return 3
  return 4
}

function labelClass(type) {
  if (type === '总龙头') return 'label-super'
  if (type === '题材龙头') return 'label-theme'
  if (type === '中军') return 'label-mid'
  return 'label-normal'
}

async function fetchData() {
  const processLeaderData = (data, isFromDatabase) => {
    leaders.value = data.leaders || []
    review.value = data.review || ''
    updateTime.value = formatUpdateTime(data.updateTime)
    emit('update', data)
    return data
  }

  const params = {}
  if (props.tradeDate) params.trade_date = props.tradeDate

  return await fetchWithFallback(
    // primaryFetch: 实时API（后台静默刷新）
    () => getCoreLeaderAnalysis(params),
    // fallbackFetch: 同接口（服务层内部已是DB优先+30s内存缓存）
    () => getCoreLeaderAnalysis(params),
    processLeaderData
  )
}

function formatUpdateTime(timeStr) {
  if (!timeStr) return ''
  try {
    const parts = timeStr.split(' ')
    if (parts.length >= 2) {
      return parts[1].substring(0, 5)
    }
    return timeStr
  } catch {
    return timeStr
  }
}

function startAutoRefresh() {
  if (!props.autoRefresh) return
  stopAutoRefresh()
  refreshTimer = setInterval(fetchData, 60000)
}

function stopAutoRefresh() {
  if (refreshTimer) {
    clearInterval(refreshTimer)
    refreshTimer = null
  }
}

watch(() => props.tradeDate, () => {
  fetchData()
})

onMounted(() => {
  // 不再自行加载数据，等待父组件 Dashboard 调用 refreshData
})

onUnmounted(() => {
  stopAutoRefresh()
})

import { useRouter } from 'vue-router'
const router = useRouter()

function viewDetails() {
  router.push('/leader-consecutive')
}

defineExpose({ refreshData: fetchData })
</script>

<style scoped>
.core-leader-card {
  height: 100%;
  min-height: 0;
  border-radius: 8px;
  border: none;
  background: var(--card-bg-color);
  transition: box-shadow 0.3s ease;
}

.core-leader-card:hover {
  box-shadow: none;
}

.core-leader-card :deep(.el-card__header) {
  padding: 16px 20px 12px;
  border-bottom: 2px solid var(--dash-grid-border);
}

.core-leader-card :deep(.el-card__body) {
  padding: 8px 16px 12px;
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.card-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

/* Header */
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.flame-icon {
  font-size: 20px;
  filter: drop-shadow(0 2px 4px rgba(255, 107, 0, 0.3));
}

.card-title {
  font-size: var(--dash-card-title);
  font-weight: 700;
  color: var(--text-color-primary);
  letter-spacing: 0.5px;
}

.update-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: var(--dash-content-sm);
  color: var(--dash-text-sub);
  background: var(--dash-tab-bg);
  padding: 2px 8px;
  border-radius: 10px;
}

.pulse-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #67C23A;
  animation: pulse 2s infinite;
}

@keyframes pulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.5; transform: scale(1.3); }
}

.more-btn {
  font-size: var(--dash-content);
  color: #409EFF;
  transition: color 0.2s;
}

.more-btn:hover {
  color: #337ECC;
}

/* Loading & Empty */
.loading-state {
  padding: 20px 0;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 60px 0;
  color: var(--text-color-secondary);
}

.empty-icon {
  font-size: 40px;
  margin-bottom: 12px;
  opacity: 0.6;
}

.empty-state p {
  margin: 0 0 6px;
  font-size: var(--dash-content);
  color: var(--text-color-regular);
}

.empty-hint {
  font-size: var(--dash-content-sm);
  color: var(--text-color-placeholder);
}

/* Leader List */
.leader-list {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
}

.leader-item {
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 52px;
  padding: 8px 8px;
  border-bottom: 2px solid var(--dash-grid-border);
  transition: all 0.25s ease;
  cursor: pointer;
  position: relative;
}

.leader-item:last-child {
  border-bottom: none;
}

.leader-item:hover {
  background: var(--dash-row-hover);
  transform: translateX(2px);
}

.leader-item.rank-tier-1:hover {
  background: var(--surface-muted-bg);
}

.leader-item.is-yizi {
  opacity: 0.85;
}

/* Rank column */
.rank-col {
  width: 26px;
  height: 26px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  font-weight: 800;
  font-size: var(--dash-content);
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
}

.rank-color-1 {
  background: linear-gradient(135deg, #ff4444, #ff6b6b);
  color: #fff;
  box-shadow: 0 2px 8px rgba(255, 68, 68, 0.25);
}

.rank-color-2 {
  background: linear-gradient(135deg, #ff8c00, #ffa940);
  color: #fff;
  box-shadow: 0 2px 8px rgba(255, 140, 0, 0.25);
}

.rank-color-3 {
  background: linear-gradient(135deg, #409EFF, #69b1ff);
  color: #fff;
  box-shadow: 0 2px 8px rgba(64, 158, 255, 0.25);
}

.rank-color-4 {
  background: #e8eaed;
  color: var(--text-color-secondary);
}

.rank-num {
  line-height: 1;
}

/* Info column */
.info-col {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.name-row {
  display: flex;
  align-items: baseline;
  gap: 6px;
}

.stock-name {
  font-size: var(--dash-content);
  font-weight: 600;
  color: var(--text-color-primary);
  white-space: nowrap;
}

.stock-code {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-code);
  font-family: 'Consolas', 'Courier New', monospace;
}

.tag-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.leader-label {
  font-size: var(--dash-content-sm);
  padding: 2px 8px;
  border-radius: 10px;
  font-weight: 500;
  white-space: nowrap;
  letter-spacing: 0.3px;
}

.label-super {
  background: linear-gradient(135deg, #fff1f0, #fff7f0);
  color: #e8422d;
  border: 1px solid rgba(232, 66, 45, 0.2);
  box-shadow: 0 1px 4px rgba(232, 66, 45, 0.12);
}

.label-theme {
  background: linear-gradient(135deg, #fff7e6, #fffbf0);
  color: #d46b08;
  border: 1px solid rgba(212, 107, 8, 0.2);
  box-shadow: 0 1px 4px rgba(212, 107, 8, 0.10);
}

.label-mid {
  background: linear-gradient(135deg, #e6f7ff, #f0f5ff);
  color: #096dd9;
  border: 1px solid rgba(9, 109, 217, 0.18);
  box-shadow: 0 1px 4px rgba(9, 109, 217, 0.08);
}

.label-normal {
  background: var(--dash-tab-bg);
  color: var(--text-color-regular);
  border: 1px solid #e8eaed;
}

.stat-badge {
  font-size: var(--dash-content-sm);
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--dash-box-hover);
  color: var(--dash-text-sub);
  white-space: nowrap;
}

.new-high-badge {
  font-size: var(--dash-content-sm);
  padding: 1px 6px;
  border-radius: 4px;
  background: linear-gradient(135deg, #fff1f0, #fff2f0);
  color: #e8422d;
  font-weight: 600;
  white-space: nowrap;
  animation: newHighPulse 2s ease-in-out infinite;
}

@keyframes newHighPulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.7; }
}

/* Metrics column */
.metrics-col {
  display: flex;
  gap: 12px;
  flex-shrink: 0;
}

.metric-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  min-width: 48px;
}

.metric-value {
  font-size: var(--dash-content);
  font-weight: 600;
  color: var(--text-color-primary);
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
  white-space: nowrap;
}

.board-count .metric-value {
  color: #e8422d;
  font-weight: 700;
  font-size: var(--dash-content);
}

.metric-label {
  font-size: var(--dash-label);
  color: var(--dash-text-label);
  margin-top: 1px;
}

/* Change column */
.change-col {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  min-width: 72px;
  flex-shrink: 0;
}

.change-pct {
  font-size: var(--dash-number-unit);
  font-weight: 700;
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
  transition: all 0.3s ease;
}

.change-pct.up {
  color: #e8422d;
  text-shadow: 0 0 8px rgba(232, 66, 45, 0.08);
}

.change-pct.down {
  color: #2E9E44;
}

.change-pct.flat {
  color: var(--dash-text-sub);
}

.seal-time {
  font-size: 12px;
  color: var(--dash-text-sub);
  margin-top: 2px;
}

.yizi-badge {
  color: #e8422d;
  font-weight: 600;
}

/* Review */
.review-section {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-top: auto;
  flex-shrink: 0;
  padding: 12px 14px;
  background: linear-gradient(135deg, #fdf6ec, #fef9f0);
  border-radius: 8px;
  border-left: 4px solid #e8422d;
  border-top: 3px solid var(--dash-grid-divider);
}

.review-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #e8422d;
  flex-shrink: 0;
  margin-top: 5px;
}

.review-text {
  font-size: 14px;
  color: var(--dash-text-sub);
  line-height: 1.6;
  letter-spacing: 0.2px;
}

/* Responsive - large screens */
@media (min-width: 1600px) {
  .stock-name { font-size: 17px; }
  .change-pct { font-size: 18px; }
  .metric-value { font-size: 15px; }
  .leader-item { padding: 12px 10px; }
}
</style>
