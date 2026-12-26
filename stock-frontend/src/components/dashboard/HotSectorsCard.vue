<template>
  <el-card class="hot-sectors-card" shadow="hover" :body-style="{ padding: '16px 20px 20px' }">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <div class="icon-halo">
            <el-icon style="color: var(--el-color-primary)" :size="18"><Lightning /></el-icon>
          </div>
          <span class="card-title">热点题材</span>
          <ChartTitleTip
            label="热点题材"
            text="按当日板块涨幅排行展示领涨概念题材、涨停家数与龙头股。用于快速定位当日资金聚集的核心热点方向。"
          />
          <span class="live-tag">
            <span class="pulse-dot"></span>
            主线梯队
          </span>
        </div>
        <div class="header-right">
          <CardRefreshControl
            :loading="buttonLoading"
            :status="refreshStatus"
            :updated-at="lastUpdatedAt || updateTime"
            title="刷新热点题材"
            @refresh="handleRefresh"
          />
          <el-button type="primary" link size="small" @click="goToAllSectors" class="detail-link">
            概念题材 >
          </el-button>
        </div>
      </div>
    </template>

    <div class="card-content">
      <CardRefreshOverlay :visible="overlayLoading" />
      <!-- 头部精选 TOP 3 题材卡片 (TOP 3 Hero Cards) -->
      <div class="top-hero-container" v-if="topThreeSectors.length > 0">
        <div
          v-for="(sector, idx) in topThreeSectors"
          :key="sector.sectorName"
          class="hero-card"
          :class="`hero-rank-${idx + 1}`"
          @click="openSectorLeader(sector)"
        >
          <div class="hero-card-header">
            <div class="hero-rank-badge">TOP {{ idx + 1 }}</div>
            <span class="strength-pill" :class="strengthClass(sector.strength)">
              {{ sector.strength || '强势' }}
            </span>
          </div>

          <div class="hero-name" :title="sector.sectorName">
            {{ sector.sectorName }}
          </div>

          <div class="hero-change" :class="sector.avgChange >= 0 ? 'rise' : 'fall'">
            <span class="change-num">{{ fmtChange(sector.avgChange) }}</span>
            <span class="limit-count-tag" v-if="sector.limitUpCount > 0">
              <span class="fire-icon">🔥</span>
              {{ sector.limitUpCount }}家涨停
            </span>
          </div>

          <div class="hero-leader-info" v-if="sector.leaderStock">
            <span class="leader-prefix">领涨龙头</span>
            <span class="leader-name-text">{{ sector.leaderStock }}</span>
            <span class="leader-change-text" v-if="sector.leaderChange">
              +{{ parseFloat(sector.leaderChange).toFixed(1) }}%
            </span>
          </div>
        </div>
      </div>

      <!-- 梯队列表表格 (Ranking Table) -->
      <div class="sectors-table-container">
        <!-- 表头 -->
        <div class="table-header">
          <div class="th th-rank">排名</div>
          <div class="th th-name">题材板块</div>
          <div class="th th-change">板块涨幅</div>
          <div class="th th-limit">涨停/上涨</div>
          <div class="th th-leader">领涨龙头</div>
          <div class="th th-strength">强度状态</div>
        </div>

        <!-- 列表内容 -->
        <div class="sectors-scroll" v-if="sectorList.length > 0">
          <TransitionGroup name="sector-list" tag="div" class="sectors-table">
            <div
              class="sector-row"
              v-for="(item, index) in sectorList"
              :key="item.sectorName"
              :class="{ 'is-top-three': index < 3 }"
            >
              <!-- Rank -->
              <div class="td td-rank">
                <span class="rank-number" :class="`rank-badge-${index + 1}`">
                  {{ index < 9 ? `0${index + 1}` : index + 1 }}
                </span>
              </div>

              <!-- Sector Name -->
              <div class="td td-name">
                <span class="sector-name-text" :title="item.sectorName">{{ item.sectorName }}</span>
              </div>

              <!-- Change % with mini progress bar -->
              <div class="td td-change" :class="item.avgChange >= 0 ? 'rise' : 'fall'">
                <div class="change-main">
                  <span class="change-value">{{ fmtChange(item.avgChange) }}</span>
                  <div class="change-glow-bar">
                    <div
                      class="bar-fill"
                      :style="{ width: changeBarWidth(item.avgChange) }"
                    ></div>
                  </div>
                </div>
              </div>

              <!-- Limit-up & Up/Down count -->
              <div class="td td-limit">
                <div class="limit-cell-wrapper">
                  <span v-if="item.limitUpCount > 0" class="limit-chip">
                    <span class="chip-dot"></span>
                    {{ item.limitUpCount }}板
                  </span>
                  <span v-else class="limit-zero">-</span>
                  <span class="up-count-sub" v-if="item.upCount != null && item.upCount > 0">
                    {{ item.upCount }}涨
                  </span>
                </div>
              </div>

              <!-- Leader Stock -->
              <div class="td td-leader">
                <div v-if="item.leaderStock && item.leaderCode" class="wb-stock-cell">
                  <a
                    href="javascript:void(0)"
                    @click.prevent.stop="openStockDiagnosis?.(item.leaderCode, item.leaderStock, leaderContextList)"
                    class="stock-leader-pill"
                    title="点击查看个股详情"
                    style="cursor: pointer;"
                  >
                    <span class="leader-bolt">⚡</span>
                    <span class="leader-name">{{ item.leaderStock }}</span>
                    <span class="leader-code tabular">({{ formatCode(item.leaderCode) }})</span>
                  </a>
                  <button
                    type="button"
                    class="wb-star-inline"
                    :class="{ starred: watchlistStore.has(item.leaderCode) }"
                    :title="watchlistStore.has(item.leaderCode) ? '移出自选' : '加入自选'"
                    @click.prevent.stop="toggleSectorLeaderWatchlist(item)"
                  >
                    {{ watchlistStore.has(item.leaderCode) ? '★' : '☆' }}
                  </button>
                </div>
                <span v-else class="leader-none">-</span>
              </div>

              <!-- Strength Tag -->
              <div class="td td-strength">
                <span class="strength-tag" :class="strengthClass(item.strength)">
                  {{ item.strength || '轮动' }}
                </span>
              </div>
            </div>
          </TransitionGroup>
        </div>

        <el-empty v-else description="暂无热点板块数据，请点击刷新" :image-size="60" />
      </div>

      <!-- AI 智能题材研判舱 -->
      <div class="ai-analysis-box" v-if="sectorList.length > 0">
        <div class="ai-chip-badge">
          <el-icon class="ai-icon"><Opportunity /></el-icon>
          <span>AI 题材研判</span>
        </div>
        <span class="ai-text">{{ aiDescription }}</span>
        <div class="ai-disclaimer">注：以上内容由 AI 自动生成，仅供投研参考，不构成任何投资建议。</div>
      </div>
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, inject } from 'vue'
import { Opportunity, Lightning } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getHotSectors } from '@/api/hotSectors'
import { useDataSource } from '@/components/common/DataSourceMixin.js'
import ChartTitleTip from './ChartTitleTip.vue'
import CardRefreshControl from './CardRefreshControl.vue'
import CardRefreshOverlay from './CardRefreshOverlay.vue'
import { useCardRefresh } from '@/composables/useCardRefresh'
import { useTabs } from '@/composables/useTabs'
import { useWatchlistStore } from '@/stores/watchlist'
import { AI_BRIEF_PENDING_TEXT, DASHBOARD_AI_BRIEF_KEY, pickCardAiBrief } from './dashboardAiBrief'

const openStockDiagnosis = inject('openStockDiagnosis', null)
const watchlistStore = useWatchlistStore()
const dashboardAiBrief = inject(DASHBOARD_AI_BRIEF_KEY, null)
const { addTab } = useTabs()

const CACHE_KEY = 'hot_sectors_cache_v2'
const CACHE_TTL = 30 * 60 * 1000 // 30分钟过期
const router = useRouter()
const { dataSourceInfo, loading, fetchWithFallback } = useDataSource()
const sectorList = ref([])
const updateTime = ref('')
let silentTimer = null

const {
  buttonLoading,
  overlayLoading,
  refreshStatus,
  lastUpdatedAt,
  triggerManualRefresh,
  runExposedRefresh,
  setUpdatedAt,
} = useCardRefresh({
  externalLoading: loading,
  resolveTimeLabel: (result) => result?.timeLabel || updateTime.value,
})

const topThreeSectors = computed(() => {
  return sectorList.value.slice(0, 3)
})

const leaderContextList = computed(() =>
  sectorList.value
    .filter((s) => s.leaderCode)
    .map((s) => ({ code: s.leaderCode, name: s.leaderStock || '' }))
)

async function toggleSectorLeaderWatchlist(item) {
  const res = await watchlistStore.toggle(item.leaderCode, item.leaderStock || '')
  if (res.success) {
    ElMessage.success(res.inWatchlist ? '已加入自选' : '已移出自选')
  }
}

const aiDescription = computed(() => pickCardAiBrief(dashboardAiBrief, 'hotSectors') || AI_BRIEF_PENDING_TEXT)

function fmtChange(val) {
  if (val == null) return '-'
  const v = parseFloat(val)
  return (v > 0 ? '+' : '') + v.toFixed(2) + '%'
}

function formatCode(code) {
  if (!code || code.length < 6) return code
  return code.slice(0, 6)
}

function strengthClass(val) {
  if (!val) return 'tag-rotate'
  const map = {
    '极强': 'tag-extreme',
    '强势': 'tag-strong',
    '较强': 'tag-warm',
    '关注': 'tag-watch',
    '轮动': 'tag-rotate',
  }
  return map[val] || 'tag-rotate'
}

function changeBarWidth(pct) {
  if (pct == null) return '0%'
  const v = Math.max(0, Math.min(Math.abs(parseFloat(pct)) * 12, 100))
  return v + '%'
}

function openSectorLeader(sector) {
  if (sector.leaderCode && openStockDiagnosis) {
    openStockDiagnosis(sector.leaderCode, sector.leaderStock, leaderContextList.value)
  } else {
    goToAllSectors()
  }
}

// --- data loading ---
function loadCache() {
  try {
    const raw = localStorage.getItem(CACHE_KEY)
    if (raw) {
      const cache = JSON.parse(raw)
      if (cache.timestamp && (Date.now() - cache.timestamp > CACHE_TTL)) {
        localStorage.removeItem(CACHE_KEY)
        return false
      }
      if (cache.data && cache.data.length > 0) {
        sectorList.value = cache.data.slice(0, 6)
        updateTime.value = cache.updateTime || ''
        if (updateTime.value) setUpdatedAt(updateTime.value)
        return true
      }
    }
  } catch {}
  return false
}

function saveCache(data, time) {
  try {
    localStorage.setItem(CACHE_KEY, JSON.stringify({ data, updateTime: time, timestamp: Date.now() }))
  } catch {}
}

async function fetchHotSectors(silent = false) {
  if (!silent && sectorList.value.length === 0) {
    loading.value = true
  }

  try {
    const res = await getHotSectors({ limit: 6 })
    if (res && res.success && Array.isArray(res.data)) {
      const list = res.data.slice(0, 6)
      const now = new Date()
      const todayStr = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`
      const dataDate = String(list[0]?.tradeDate || '').slice(0, 10)
      const clockStr = now.toLocaleString('zh-CN', {
        hour: '2-digit', minute: '2-digit', second: '2-digit'
      })
      const timeLabel = dataDate && dataDate !== todayStr ? `归档 ${dataDate.slice(5, 10)}` : clockStr
      if (list.length > 0) {
        sectorList.value = list
        saveCache(list, timeLabel)
      }
      updateTime.value = timeLabel
      dataSourceInfo.value = dataDate && dataDate !== todayStr ? `归档 ${dataDate}` : '最新数据'
      return { timeLabel }
    }
    return false
  } catch (err) {
    if (err?.code !== 'ERR_CANCELED' && !err?.isAuthCanceled) {
      console.error('获取热点题材失败:', err)
    }
    return false
  } finally {
    loading.value = false
  }
}

async function handleRefresh() {
  await triggerManualRefresh(() => fetchHotSectors(false))
}

async function refreshData(silent = false) {
  await runExposedRefresh(silent, (isSilent) => fetchHotSectors(isSilent))
}

function silentLoad() {
  runExposedRefresh(true, () => fetchHotSectors(true))
}

onMounted(() => {
  const hasCache = loadCache()
  if (!hasCache) {
    refreshData(false)
  }
  silentTimer = setInterval(silentLoad, 300000) // 5分钟静默更新
})

onUnmounted(() => {
  if (silentTimer) clearInterval(silentTimer)
})

function goToAllSectors() {
  addTab({ path: '/theme-concept', meta: { title: '概念题材' } })
  router.push('/theme-concept')
}

defineExpose({ refreshData })
</script>

<style scoped>
.hot-sectors-card {
  height: 100%;
  min-height: 0;
  border-radius: 8px;
  border: 1px solid var(--border-color-light, rgba(255, 255, 255, 0.08));
  background: var(--card-bg, #ffffff);
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  /* 表格列定义 */
  --sector-cols: 42px minmax(90px, 1.8fr) minmax(80px, 1.4fr) minmax(80px, 1.2fr) minmax(130px, 2fr) 68px;
  --sector-col-gap: 10px;
}

html.dark .hot-sectors-card {
  border-color: rgba(0, 240, 255, 0.15);
  background: linear-gradient(180deg, rgba(15, 23, 42, 0.85) 0%, rgba(10, 15, 30, 0.95) 100%);
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
}

.hot-sectors-card:hover {
  transform: translateY(-2px);
  box-shadow: 0 8px 25px rgba(0, 0, 0, 0.08);
}

html.dark .hot-sectors-card:hover {
  box-shadow: 0 8px 30px rgba(0, 240, 255, 0.12);
  border-color: rgba(0, 240, 255, 0.3);
}

.hot-sectors-card :deep(.el-card__body) {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

/* ============ Header ============ */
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
  background: rgba(0, 240, 255, 0.1);
  border: 1px solid rgba(0, 240, 255, 0.25);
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
  font-size: 12px;
  padding: 2px 7px;
  border-radius: 10px;
  background: rgba(0, 240, 255, 0.08);
  color: #00F0FF;
  border: 1px solid rgba(0, 240, 255, 0.2);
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
  background: #00F0FF;
  box-shadow: 0 0 6px #00F0FF;
  animation: pulse-glow 1.8s infinite;
}

html[data-theme="minimal"] .pulse-dot {
  background: #2563EB;
  box-shadow: 0 0 6px #2563EB;
}

@keyframes pulse-glow {
  0% { transform: scale(0.9); opacity: 0.6; }
  50% { transform: scale(1.3); opacity: 1; box-shadow: 0 0 10px #00F0FF; }
  100% { transform: scale(0.9); opacity: 0.6; }
}

.header-right {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
}

.update-time-badge {
  font-size: 12px;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  color: var(--text-color-secondary, #94A3B8);
  background: var(--dash-box-bg, rgba(255, 255, 255, 0.04));
  padding: 2px 6px;
  border-radius: 4px;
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

.card-content {
  position: relative;
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

/* ============ TOP 3 Hero Cards ============ */
.top-hero-container {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
  margin-bottom: 14px;
  flex-shrink: 0;
}

.hero-card {
  position: relative;
  background: var(--dash-box-bg, rgba(255, 255, 255, 0.03));
  border: 1px solid var(--border-color-lighter, rgba(255, 255, 255, 0.08));
  border-radius: 8px;
  padding: 10px 12px;
  cursor: pointer;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
  display: flex;
  flex-direction: column;
  gap: 4px;
  overflow: hidden;
}

.hero-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2px;
  opacity: 0.8;
}

.hero-rank-1::before {
  background: linear-gradient(90deg, #FF4D4F, #FFA39E);
}
.hero-rank-2::before {
  background: linear-gradient(90deg, #FA8C16, #FFD591);
}
.hero-rank-3::before {
  background: linear-gradient(90deg, #00F0FF, #91D5FF);
}

.hero-card:hover {
  transform: translateY(-2px);
  border-color: rgba(0, 240, 255, 0.35);
  box-shadow: 0 4px 16px rgba(0, 240, 255, 0.1);
}

html.dark .hero-card {
  background: linear-gradient(135deg, rgba(30, 41, 59, 0.6) 0%, rgba(15, 23, 42, 0.8) 100%);
}

.hero-card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.hero-rank-badge {
  font-size: 12px;
  font-weight: 800;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  padding: 1px 6px;
  border-radius: 4px;
  letter-spacing: 0.5px;
}

.hero-rank-1 .hero-rank-badge {
  color: #FF4D4F;
  background: rgba(255, 77, 79, 0.15);
  border: 1px solid rgba(255, 77, 79, 0.3);
}

.hero-rank-2 .hero-rank-badge {
  color: #FA8C16;
  background: rgba(250, 140, 22, 0.15);
  border: 1px solid rgba(250, 140, 22, 0.3);
}

.hero-rank-3 .hero-rank-badge {
  color: #00F0FF;
  background: rgba(0, 240, 255, 0.15);
  border: 1px solid rgba(0, 240, 255, 0.3);
}

.strength-pill {
  font-size: 12px;
  padding: 1px 6px;
  border-radius: 4px;
}

.hero-name {
  font-size: 13px;
  font-weight: 700;
  color: var(--text-color-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin-top: 2px;
}

.hero-change {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 6px;
}

.hero-change .change-num {
  font-size: 17px;
  font-weight: 800;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  line-height: 1.1;
}

.hero-change.rise .change-num {
  color: #FF4D4F;
  text-shadow: 0 0 8px rgba(255, 77, 79, 0.35);
}

.hero-change.fall .change-num {
  color: #00E676;
  text-shadow: 0 0 8px rgba(0, 230, 118, 0.35);
}

.limit-count-tag {
  font-size: 12px;
  color: #FA8C16;
  background: rgba(250, 140, 22, 0.12);
  border: 1px solid rgba(250, 140, 22, 0.25);
  padding: 1px 5px;
  border-radius: 4px;
  display: inline-flex;
  align-items: center;
  gap: 2px;
  white-space: nowrap;
}

.fire-icon {
  font-size: 12px;
}

.hero-leader-info {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--text-color-secondary, #94A3B8);
  margin-top: 2px;
  background: rgba(0, 0, 0, 0.15);
  padding: 3px 6px;
  border-radius: 4px;
  overflow: hidden;
}

.leader-prefix {
  font-size: 12px;
  color: var(--dash-text-sub, #64748B);
  flex-shrink: 0;
}

.leader-name-text {
  color: var(--text-color-primary);
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.leader-change-text {
  color: #FF4D4F;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  font-weight: 700;
  font-size: 12px;
  margin-left: auto;
  flex-shrink: 0;
}

/* ============ Table Container ============ */
.sectors-table-container {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  background: var(--dash-box-bg, rgba(255, 255, 255, 0.02));
  border: 1px solid var(--border-color-lighter, rgba(255, 255, 255, 0.06));
  border-radius: 8px;
  overflow: hidden;
}

.table-header {
  display: grid;
  grid-template-columns: var(--sector-cols);
  column-gap: var(--sector-col-gap);
  align-items: center;
  padding: 8px 14px;
  background: var(--dash-header-bg, rgba(255, 255, 255, 0.04));
  border-bottom: 1px solid var(--border-color-lighter, rgba(255, 255, 255, 0.08));
  font-size: 12px;
  font-weight: 600;
  color: var(--text-color-secondary, #94A3B8);
  letter-spacing: 0.3px;
  flex-shrink: 0;
}

.th { text-align: center; white-space: nowrap; }
.th-rank { text-align: center; }
.th-name { text-align: left; }
.th-change { text-align: left; }
.th-leader { text-align: left; }

.sectors-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  scrollbar-width: thin;
}

.sectors-scroll::-webkit-scrollbar {
  width: 4px;
}

.sectors-scroll::-webkit-scrollbar-thumb {
  background: var(--border-color-lighter, rgba(255, 255, 255, 0.15));
  border-radius: 2px;
}

.sectors-table {
  display: flex;
  flex-direction: column;
}

.sector-row {
  display: grid;
  grid-template-columns: var(--sector-cols);
  column-gap: var(--sector-col-gap);
  align-items: center;
  min-height: 44px;
  padding: 6px 14px;
  border-bottom: 1px solid var(--border-color-lighter, rgba(255, 255, 255, 0.04));
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
  position: relative;
}

.sector-row:last-child {
  border-bottom: none;
}

.sector-row:hover {
  background: var(--dash-row-hover, rgba(0, 240, 255, 0.04));
  transform: translateX(3px);
  box-shadow: inset 3px 0 0 #00F0FF;
}

html[data-theme="minimal"] .sector-row:hover {
  box-shadow: inset 3px 0 0 #2563EB;
}

/* Rank badges */
.td-rank {
  display: flex;
  align-items: center;
  justify-content: center;
}

.rank-number {
  font-size: 12px;
  font-weight: 800;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  width: 24px;
  height: 20px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 4px;
  color: var(--text-color-secondary, #94A3B8);
  background: rgba(148, 163, 184, 0.1);
}

.rank-badge-1 {
  color: #FF4D4F;
  background: rgba(255, 77, 79, 0.15);
  border: 1px solid rgba(255, 77, 79, 0.3);
}

.rank-badge-2 {
  color: #FA8C16;
  background: rgba(250, 140, 22, 0.15);
  border: 1px solid rgba(250, 140, 22, 0.3);
}

.rank-badge-3 {
  color: #00F0FF;
  background: rgba(0, 240, 255, 0.15);
  border: 1px solid rgba(0, 240, 255, 0.3);
}

/* Name */
.td-name {
  display: flex;
  align-items: center;
  min-width: 0;
}

.sector-name-text {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-color-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* Change % */
.td-change {
  display: flex;
  align-items: center;
}

.change-main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  width: 100%;
}

.change-value {
  font-size: 13px;
  font-weight: 700;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.rise .change-value {
  color: #FF4D4F;
}

.fall .change-value {
  color: #00E676;
}

.change-glow-bar {
  width: 100%;
  height: 3px;
  background: rgba(0, 0, 0, 0.2);
  border-radius: 2px;
  overflow: hidden;
}

.rise .bar-fill {
  height: 100%;
  background: linear-gradient(90deg, #FF7A45, #FF4D4F);
  box-shadow: 0 0 6px rgba(255, 77, 79, 0.6);
  border-radius: 2px;
  transition: width 0.6s ease;
}

.fall .bar-fill {
  height: 100%;
  background: linear-gradient(90deg, #00A870, #00E676);
  box-shadow: 0 0 6px rgba(0, 230, 118, 0.6);
  border-radius: 2px;
  transition: width 0.6s ease;
}

/* Limit up count & Up count */
.td-limit {
  display: flex;
  align-items: center;
  justify-content: center;
}

.limit-cell-wrapper {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1px;
}

.limit-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  font-weight: 700;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  color: #FF4D4F;
  background: rgba(255, 77, 79, 0.12);
  border: 1px solid rgba(255, 77, 79, 0.25);
  padding: 0 6px;
  border-radius: 8px;
}

.chip-dot {
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: #FF4D4F;
}

.limit-zero {
  color: var(--text-color-secondary, #94A3B8);
  font-size: 12px;
}

.up-count-sub {
  font-size: 12px;
  color: var(--dash-text-sub, #64748B);
}

/* Leader stock link */
.td-leader {
  display: flex;
  align-items: center;
  min-width: 0;
}

.stock-leader-pill {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  text-decoration: none;
  background: var(--dash-box-bg, rgba(255, 255, 255, 0.04));
  border: 1px solid var(--border-color-lighter, rgba(255, 255, 255, 0.1));
  padding: 2px 8px;
  border-radius: 6px;
  transition: all 0.2s;
  max-width: 100%;
}

.stock-leader-pill:hover {
  background: rgba(0, 240, 255, 0.1);
  border-color: rgba(0, 240, 255, 0.4);
  transform: translateY(-1px);
}

.leader-bolt {
  color: #FA8C16;
  font-size: 12px;
  flex-shrink: 0;
}

.leader-name {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-color-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.leader-code {
  font-size: 12px;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  color: var(--text-color-secondary, #94A3B8);
  flex-shrink: 0;
}

.leader-none {
  color: var(--text-color-secondary, #94A3B8);
  font-size: 12px;
}

/* Strength Tags */
.td-strength {
  display: flex;
  justify-content: center;
  align-items: center;
}

.strength-tag {
  font-size: 12px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 10px;
  white-space: nowrap;
}

.tag-extreme {
  background: rgba(255, 77, 79, 0.15);
  color: #FF4D4F;
  border: 1px solid rgba(255, 77, 79, 0.3);
}

.tag-strong {
  background: rgba(250, 140, 22, 0.15);
  color: #FA8C16;
  border: 1px solid rgba(250, 140, 22, 0.3);
}

.tag-warm {
  background: rgba(0, 240, 255, 0.12);
  color: #00F0FF;
  border: 1px solid rgba(0, 240, 255, 0.25);
}

.tag-watch {
  background: rgba(59, 130, 246, 0.12);
  color: #60A5FA;
  border: 1px solid rgba(59, 130, 246, 0.25);
}

.tag-rotate {
  background: rgba(148, 163, 184, 0.12);
  color: #94A3B8;
  border: 1px solid rgba(148, 163, 184, 0.2);
}

/* Transitions */
.sector-list-enter-active {
  transition: all 0.4s cubic-bezier(0.4, 0, 0.2, 1);
}

.sector-list-leave-active {
  transition: all 0.25s ease;
}

.sector-list-enter-from {
  opacity: 0;
  transform: translateX(-15px);
}

.sector-list-leave-to {
  opacity: 0;
  transform: translateX(15px);
}

.sector-list-move {
  transition: transform 0.3s ease;
}

/* ================= AI 研判舱 ================= */
.ai-disclaimer {
  flex-basis: 100%;
  font-size: 12px;
  line-height: 1.4;
  color: var(--dash-text-muted, var(--el-text-color-secondary));
}
.ai-analysis-box {
  background: var(--dash-ai-bg, rgba(0, 240, 255, 0.03));
  border-radius: 8px;
  padding: 10px 14px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
  border: 1px solid var(--border-color-lighter, rgba(0, 240, 255, 0.15));
  margin-top: 12px;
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
  font-size: 12px;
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
  font-size: 12px;
  color: var(--text-color-primary, #E2E8F0);
  line-height: 1.4;
  letter-spacing: 0.2px;
}

/* 响应式适配 */
@media (max-width: 1200px) {
  .top-hero-container {
    grid-template-columns: 1fr;
    gap: 8px;
  }

  .hot-sectors-card {
    --sector-cols: 36px minmax(80px, 1.6fr) minmax(70px, 1.2fr) minmax(60px, 1fr) minmax(90px, 1.4fr) 56px;
  }
}
</style>

