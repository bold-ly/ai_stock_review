<template>
  <el-card class="core-leader-card" shadow="hover" :body-style="{ padding: '16px 20px 20px' }">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <div class="icon-halo">
            <el-icon style="color: var(--color-rise)" :size="18"><Trophy /></el-icon>
          </div>
          <span class="card-title">核心龙头榜</span>
          <ChartTitleTip
            label="核心龙头榜"
            text="按连板高度展示当前市场前排领涨龙头股，点击股票可查看个股详情。用于观察短线空间高度与情绪风向标。"
          />
          <span class="live-tag">
            <span class="pulse-dot"></span>
            空间高度
          </span>
        </div>
        <div class="header-right">
          <CardRefreshControl
            :loading="buttonLoading"
            :status="refreshStatus"
            :updated-at="lastUpdatedAt"
            title="刷新核心龙头榜"
            @refresh="handleRefresh"
          />
          <el-button type="primary" link size="small" class="detail-link" @click="viewDetails">
            连板梯队 >
          </el-button>
        </div>
      </div>
    </template>

    <!-- Initial Loading (仅首次空数据时展示骨架屏，后续刷新保留列表并叠加柔和加载层) -->
    <div v-if="loading && !leaders.length" class="card-content loading-state">
      <el-skeleton animated :rows="6" />
    </div>

    <!-- Empty -->
    <div v-else-if="!leaders.length" class="card-content empty-state">
      <CardRefreshOverlay :visible="overlayLoading" />
      <el-empty description="暂无核心龙头数据，等待交易盘口更新" :image-size="70" />
    </div>

    <!-- Leader Content -->
    <div v-else class="card-content">
      <CardRefreshOverlay :visible="overlayLoading" />
      <div class="leader-list">
        <a
          class="leader-item stock-link"
          href="javascript:void(0)"
          @click.prevent.stop="openStockDiagnosis?.(item.code, item.name, displayLeaders)"
          v-for="item in displayLeaders"
          :key="item.code"
          :class="[
            `rank-tier-${getRankTier(item.rank)}`,
            { 'is-yizi': item.isYizi }
          ]"
          title="点击查看个股详情"
          style="cursor: pointer;"
        >
          <!-- Rank Badge -->
          <div class="rank-col">
            <span class="rank-badge" :class="`rank-color-${getRankTier(item.rank)}`">
              {{ item.rank < 10 ? `0${item.rank}` : item.rank }}
            </span>
          </div>

          <!-- Stock Info & Tags -->
          <div class="info-col">
            <div class="name-row">
              <span class="stock-name">{{ item.name }}</span>
              <span class="stock-code tabular">{{ formatCode(item.code) }}</span>
              <button
                type="button"
                class="wb-star-inline"
                :class="{ starred: watchlistStore.has(item.code) }"
                :title="watchlistStore.has(item.code) ? '移出自选' : '加入自选'"
                @click.prevent.stop="toggleLeaderWatchlist(item)"
              >
                {{ watchlistStore.has(item.code) ? '★' : '☆' }}
              </button>
            </div>
            <div class="tag-row">
              <span class="leader-role-tag" :class="labelClass(item.leaderType)">
                {{ item.label || item.leaderType || '题材核心' }}
              </span>
              <span v-if="item.titleStats" class="stat-badge">
                {{ item.titleStats }}
              </span>
              <span v-if="item.isNewHigh" class="new-high-badge">
                <span class="fire-icon">🔥</span>新高
              </span>
            </div>
          </div>

          <!-- Key Metrics HUD -->
          <div class="metrics-col">
            <div class="metric-item board-count-item">
              <span class="metric-value board-num">{{ item.boardCount }}板</span>
              <span class="metric-label">连板高度</span>
            </div>
            <div class="metric-item">
              <span class="metric-value">{{ formatTurnover(item.turnover) }}</span>
              <span class="metric-label">成交额</span>
            </div>
            <div class="metric-item" v-if="item.turnoverRate != null">
              <span class="metric-value">{{ formatTurnoverRate(item.turnoverRate) }}%</span>
              <span class="metric-label">换手率</span>
            </div>
          </div>

          <!-- Change % & Seal Status -->
          <div class="change-col">
            <span class="change-pct" :class="changeClass(item.changePct)">
              {{ formatChange(item.changePct) }}
            </span>
            <div class="seal-status-wrapper">
              <span class="seal-time yizi-badge" v-if="item.isYizi">
                一字板
              </span>
              <span class="seal-time time-text" v-else-if="item.sealTime">
                <span class="bolt-icon">⚡</span>{{ item.sealTime }}
              </span>
            </div>
          </div>
        </a>
      </div>

      <!-- AI 智能研判舱 -->
      <div class="ai-analysis-box">
        <div class="ai-chip-badge">
          <el-icon class="ai-icon"><Opportunity /></el-icon>
          <span>AI 龙头研判</span>
        </div>
        <span class="ai-text">{{ aiLeaderReview }}</span>
        <div class="ai-disclaimer">注：以上内容由 AI 自动生成，仅供投研参考，不构成任何投资建议。</div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, watch, inject } from 'vue'
import { Trophy, Opportunity } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getCoreLeaderAnalysis } from '@/api/coreLeader'
import { useDataSource } from '@/components/common/DataSourceMixin.js'
import ChartTitleTip from './ChartTitleTip.vue'
import CardRefreshControl from './CardRefreshControl.vue'
import CardRefreshOverlay from './CardRefreshOverlay.vue'
import { useCardRefresh } from '@/composables/useCardRefresh'
import { useWatchlistStore } from '@/stores/watchlist'
import { AI_BRIEF_PENDING_TEXT, DASHBOARD_AI_BRIEF_KEY, pickCardAiBrief } from './dashboardAiBrief'

const openStockDiagnosis = inject('openStockDiagnosis', null)
const watchlistStore = useWatchlistStore()
const dashboardAiBrief = inject(DASHBOARD_AI_BRIEF_KEY, null)

async function toggleLeaderWatchlist(item) {
  const res = await watchlistStore.toggle(item.code, item.name)
  if (res.success) {
    ElMessage.success(res.inWatchlist ? '已加入自选' : '已移出自选')
  }
}
const aiLeaderReview = computed(() => pickCardAiBrief(dashboardAiBrief, 'coreLeader') || AI_BRIEF_PENDING_TEXT)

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
const router = useRouter()

const { dataSourceInfo, loading, fetchWithFallback } = useDataSource()
const {
  buttonLoading,
  overlayLoading,
  refreshStatus,
  lastUpdatedAt,
  triggerManualRefresh,
  runExposedRefresh,
} = useCardRefresh({ externalLoading: loading })
const leaders = ref([])
const review = ref('')
const updateTime = ref('')
let refreshTimer = null

const displayLeaders = computed(() => {
  return leaders.value.slice(0, 5)
})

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
  if (type === '总龙头' || type === '空间总龙头') return 'label-super'
  if (type === '题材龙头' || type === '主线龙头') return 'label-theme'
  if (type === '中军' || type === '容量中军') return 'label-mid'
  return 'label-normal'
}

async function fetchData(silent = false, forceRefresh = false) {
  const processLeaderData = (data) => {
    leaders.value = data.leaders || []
    review.value = data.review || ''
    updateTime.value = formatUpdateTime(data.updateTime)
    emit('update', data)
    return data
  }

  const params = {}
  if (props.tradeDate) params.trade_date = props.tradeDate
  if (forceRefresh) params.force_refresh = true

  return await fetchWithFallback(
    () => getCoreLeaderAnalysis(params),
    () => getCoreLeaderAnalysis(params),
    processLeaderData,
    { showLoading: !silent }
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
  // 数据由父组件通过 refreshData 触发调用
})

onUnmounted(() => {
  stopAutoRefresh()
})

function viewDetails() {
  router.push('/leader-consecutive')
}

async function handleRefresh() {
  await triggerManualRefresh(() => fetchData(false, true))
}

async function refreshData(silent = false) {
  await runExposedRefresh(silent, (isSilent) => fetchData(isSilent, false))
}

defineExpose({ refreshData })
</script>

<style scoped>
.core-leader-card {
  height: 100%;
  min-height: 0;
  border-radius: 8px;
  border: 1px solid var(--border-color-light, rgba(255, 255, 255, 0.08));
  background: var(--card-bg, #ffffff);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

html.dark .core-leader-card {
  border-color: rgba(0, 240, 255, 0.15);
  background: linear-gradient(180deg, rgba(15, 23, 42, 0.85) 0%, rgba(10, 15, 30, 0.95) 100%);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
}

.core-leader-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 25px rgba(0, 0, 0, 0.08);
}

html.dark .core-leader-card:hover {
  box-shadow: 0 8px 30px rgba(0, 240, 255, 0.12);
  border-color: rgba(0, 240, 255, 0.3);
}

.core-leader-card :deep(.el-card__body) {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.card-content {
  position: relative;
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

.icon-halo {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 6px;
  background: rgba(255, 77, 79, 0.12);
  border: 1px solid rgba(255, 77, 79, 0.25);
}

.card-title {
  font-size: var(--dash-card-title, 15px);
  font-weight: 600;
  color: var(--text-color-primary);
  letter-spacing: 0.5px;
}

.live-tag {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 10px;
  background: rgba(255, 77, 79, 0.08);
  color: #FF4D4F;
  border: 1px solid rgba(255, 77, 79, 0.2);
}

html[data-theme="minimal"] .live-tag {
  background: rgba(59, 113, 255, 0.08);
  color: #2563EB;
  border-color: rgba(59, 113, 255, 0.2);
}

.pulse-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #FF4D4F;
  box-shadow: 0 0 6px #FF4D4F;
  animation: pulse-glow 1.8s infinite;
}

html[data-theme="minimal"] .pulse-dot {
  background: #2563EB;
  box-shadow: 0 0 6px #2563EB;
}

@keyframes pulse-glow {
  0% { transform: scale(0.9); opacity: 0.6; }
  50% { transform: scale(1.3); opacity: 1; box-shadow: 0 0 10px #FF4D4F; }
  100% { transform: scale(0.9); opacity: 0.6; }
}

.header-right {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
}

.refresh-btn {
  border: none;
  color: var(--text-color-secondary);
  transition: transform 0.3s ease;
}

.refresh-btn:hover {
  background-color: transparent;
  color: var(--dash-link, #00F0FF);
}

.detail-link {
  font-size: var(--dash-content, 13px);
  color: var(--dash-link, #3B71FF);
}

/* Loading & Empty */
.loading-state {
  padding: 16px 0;
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 30px 0;
}

/* Leader List */
.leader-list {
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 10px;
  flex: 1;
  min-height: 0;
  margin-bottom: 12px;
}

.leader-item {
  display: flex;
  align-items: center;
  gap: 16px;
  flex: 1;
  min-height: 62px;
  padding: 10px 16px;
  border-radius: 8px;
  background: var(--dash-box-bg, rgba(255, 255, 255, 0.02));
  border: 1px solid var(--border-color-lighter, rgba(255, 255, 255, 0.06));
  text-decoration: none;
  color: inherit;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
  cursor: pointer;
  position: relative;
  overflow: hidden;
}

.leader-item:hover {
  background: var(--dash-row-hover, rgba(0, 240, 255, 0.04));
  transform: translateX(3px);
  border-color: rgba(255, 77, 79, 0.35);
  box-shadow: inset 4px 0 0 #FF4D4F, 0 4px 16px rgba(255, 77, 79, 0.1);
}

html.dark .leader-item {
  background: rgba(30, 41, 59, 0.45);
}

html.dark .leader-item:hover {
  background: rgba(30, 41, 59, 0.85);
}

.leader-item.is-yizi {
  border-left: 4px solid #FA8C16;
}

/* Rank column */
.rank-col {
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.rank-badge {
  width: 32px;
  height: 30px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 800;
  font-size: 15px;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  letter-spacing: 0.5px;
}

.rank-color-1 {
  background: linear-gradient(135deg, #FF4D4F, #FF7875);
  color: #fff;
  box-shadow: 0 0 12px rgba(255, 77, 79, 0.45);
}

.rank-color-2 {
  background: linear-gradient(135deg, #FA8C16, #FFC069);
  color: #fff;
  box-shadow: 0 0 12px rgba(250, 140, 22, 0.45);
}

.rank-color-3 {
  background: linear-gradient(135deg, #00F0FF, #69C0FF);
  color: #0A0F1E;
  font-weight: 900;
  box-shadow: 0 0 12px rgba(0, 240, 255, 0.45);
}

.rank-color-4 {
  background: rgba(148, 163, 184, 0.15);
  color: var(--text-color-secondary, #94A3B8);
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
  gap: 8px;
}

.stock-name {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-color-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.stock-code {
  font-size: 12px;
  color: var(--text-color-secondary, #94A3B8);
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.tag-row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.leader-role-tag {
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 4px;
  font-weight: 600;
  white-space: nowrap;
}

.label-super {
  background: rgba(255, 77, 79, 0.15);
  color: #FF4D4F;
  border: 1px solid rgba(255, 77, 79, 0.3);
}

.label-theme {
  background: rgba(250, 140, 22, 0.15);
  color: #FA8C16;
  border: 1px solid rgba(250, 140, 22, 0.3);
}

.label-mid {
  background: rgba(0, 240, 255, 0.12);
  color: #00F0FF;
  border: 1px solid rgba(0, 240, 255, 0.25);
}

.label-normal {
  background: rgba(148, 163, 184, 0.12);
  color: var(--text-color-secondary, #94A3B8);
}

.stat-badge {
  font-size: 11px;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  font-weight: 700;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(255, 255, 255, 0.06);
  color: var(--text-color-primary);
  border: 1px solid var(--border-color-lighter, rgba(255, 255, 255, 0.1));
  white-space: nowrap;
}

.new-high-badge {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(255, 77, 79, 0.12);
  color: #FF4D4F;
  border: 1px solid rgba(255, 77, 79, 0.25);
  font-weight: 600;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  white-space: nowrap;
}

.fire-icon {
  font-size: 10px;
}

/* Metrics column */
.metrics-col {
  display: flex;
  align-items: center;
  gap: 20px;
  flex-shrink: 0;
}

.metric-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  min-width: 50px;
}

.metric-value {
  font-size: 15px;
  font-weight: 700;
  color: var(--text-color-primary);
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.board-count-item .board-num {
  color: #FF4D4F;
  font-weight: 900;
  font-size: 18px;
  text-shadow: 0 0 8px rgba(255, 77, 79, 0.4);
}

.metric-label {
  font-size: 11px;
  color: var(--text-color-secondary, #94A3B8);
  margin-top: 2px;
}

/* Change column */
.change-col {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  min-width: 76px;
  flex-shrink: 0;
}

.change-pct {
  font-size: 18px;
  font-weight: 800;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  line-height: 1.1;
}

.change-pct.up {
  color: #FF4D4F;
  text-shadow: 0 0 8px rgba(255, 77, 79, 0.35);
}

.change-pct.down {
  color: #00E676;
  text-shadow: 0 0 8px rgba(0, 230, 118, 0.35);
}

.change-pct.flat {
  color: var(--text-color-secondary, #94A3B8);
}

.seal-status-wrapper {
  margin-top: 3px;
}

.seal-time {
  font-size: 11px;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.yizi-badge {
  color: #FA8C16;
  background: rgba(250, 140, 22, 0.12);
  border: 1px solid rgba(250, 140, 22, 0.25);
  padding: 1px 5px;
  border-radius: 4px;
  font-weight: 700;
}

.time-text {
  color: var(--text-color-secondary, #94A3B8);
  display: inline-flex;
  align-items: center;
  gap: 2px;
}

.bolt-icon {
  color: #FA8C16;
  font-size: 11px;
}

/* ================= AI 研判舱 ================= */
.ai-disclaimer {
  flex-basis: 100%;
  font-size: 11px;
  line-height: 1.4;
  color: var(--dash-text-muted, var(--el-text-color-secondary));
}
.ai-analysis-box {
  background: var(--dash-ai-bg, rgba(0, 240, 255, 0.03));
  border-radius: 8px;
  padding: 12px 16px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
  border: 1px solid var(--border-color-lighter, rgba(0, 240, 255, 0.15));
  margin-top: 0;
  flex-shrink: 0;
}

html.dark .ai-analysis-box {
  background: linear-gradient(90deg, rgba(0, 240, 255, 0.06) 0%, rgba(59, 130, 246, 0.02) 100%);
  border-color: rgba(0, 240, 255, 0.2);
}

.ai-chip-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 6px;
  background: rgba(0, 240, 255, 0.15);
  color: #00F0FF;
  border: 1px solid rgba(0, 240, 255, 0.3);
  white-space: nowrap;
}

html[data-theme="minimal"] .ai-chip-badge {
  background: rgba(59, 113, 255, 0.1);
  color: #2563EB;
  border-color: rgba(59, 113, 255, 0.25);
}

.ai-icon {
  font-size: 13px;
}

.ai-text {
  flex: 1;
  min-width: 0;
  font-size: 12px;
  color: var(--text-color-primary, #E2E8F0);
  line-height: 1.4;
  letter-spacing: 0.2px;
}

/* Responsive - large screens */
@media (min-width: 1600px) {
  .stock-name { font-size: 17px; }
  .change-pct { font-size: 19px; }
  .metric-value { font-size: 16px; }
  .board-count-item .board-num { font-size: 20px; }
}

@media (max-width: 1200px) {
  .metrics-col {
    gap: 12px;
  }
}
</style>
