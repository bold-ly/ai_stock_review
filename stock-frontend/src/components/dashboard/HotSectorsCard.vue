<template>
  <el-card class="hot-sectors-card" shadow="never">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <el-icon class="header-icon" color="#409EFF"><Menu /></el-icon>
          <span class="card-title">热点题材</span>
        </div>
        <div class="header-right">
          <el-button
            :icon="Refresh"
            circle
            size="small"
            :loading="loading"
            @click="refreshData"
            class="refresh-btn"
          />
          <el-link type="primary" underline="never" class="all-link" @click="goToAllSectors">
            全部题材<el-icon class="el-icon--right"><ArrowRight /></el-icon>
          </el-link>
        </div>
      </div>
    </template>

    <div v-loading="loading" class="card-content">
      <!-- 表头 -->
      <div class="table-header">
        <div class="th th-name">题材板块</div>
        <div class="th th-change">跌涨幅</div>
        <div class="th th-limit">涨停家数</div>
        <div class="th th-leader">龙头股</div>
        <div class="th th-strength">强度</div>
      </div>

      <!-- 板块列表 -->
      <div class="sectors-scroll" v-if="sectorList.length > 0">
        <TransitionGroup name="sector-list" tag="div" class="sectors-table">
          <div
            class="sector-row"
            v-for="item in sectorList"
            :key="item.sectorName"
          >
            <!-- Name -->
            <div class="td td-name">
              <span class="sector-name-text">{{ item.sectorName }}</span>
            </div>

            <!-- Change % -->
            <div class="td td-change" :class="item.avgChange >= 0 ? 'rise' : 'fall'">
              <span class="change-value">{{ fmtChange(item.avgChange) }}</span>
            </div>

            <!-- Limit-up count -->
            <div class="td td-limit">
              <span class="limit-num">{{ item.limitUpCount }}</span>
              <span class="limit-unit">家</span>
            </div>

            <!-- Leader stock -->
            <a
              v-if="item.leaderStock && item.leaderCode"
              :href="getEastMoneyUrl(item.leaderCode)" target="_blank"
              class="td td-leader stock-link"
              style="text-decoration: none; color: inherit; display: flex; flex-direction: column;"
            >
              <span class="leader-name">{{ item.leaderStock }}</span>
              <span class="leader-code">{{ formatCode(item.leaderCode) }}</span>
            </a>
            <div v-else class="td td-leader">
              <span class="leader-name">-</span>
            </div>

            <!-- Strength tag -->
            <div class="td td-strength">
              <span class="strength-tag" :class="strengthClass(item.strength)">
                {{ item.strength || '轮动' }}
              </span>
            </div>
          </div>
        </TransitionGroup>
      </div>

      <!-- AI Analysis Summary -->
      <div class="ai-summary" v-if="sectorList.length > 0">
        <el-icon color="#e6a23c" :size="16"><Opportunity /></el-icon>
        <span class="summary-text">{{ aiDescription }}</span>
      </div>

      <el-empty v-else description="暂无数据，请点击刷新" :image-size="70" />
    </div>
  </el-card>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { ArrowRight, Menu, Opportunity, Refresh } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { getHotSectors } from '@/api/hotSectors'
import { useDataSource } from '@/components/common/DataSourceMixin.js'
import { getEastMoneyUrl } from '@/utils/stockUtils'

const CACHE_KEY = 'hot_sectors_cache_v2'
const CACHE_TTL = 30 * 60 * 1000 // 30分钟过期
const router = useRouter()
const { dataSourceInfo, loading, fetchWithFallback } = useDataSource()
const sectorList = ref([])
const updateTime = ref('')
let silentTimer = null

const aiDescription = computed(() => {
  if (sectorList.value.length >= 2) {
    const s1 = sectorList.value[0]
    const s2 = sectorList.value[1]
    return `资金聚焦: ${s1.sectorName}与${s2.sectorName}形成双主线，当前板块情绪高涨`
  } else if (sectorList.value.length === 1) {
    return `资金聚焦: ${sectorList.value[0].sectorName}成为当前唯一强势主线`
  }
  return '暂无数据分析'
})

function fmtChange(val) {
  if (val == null) return '-'
  const v = parseFloat(val)
  return (v > 0 ? '+' : '') + v.toFixed(2) + '%'
}

function formatCode(code) {
  if (!code || code.length < 6) return code
  return code.slice(0, 6)
}

function getRankTier(rank) {
  if (rank === 1) return 1
  if (rank === 2) return 2
  if (rank === 3) return 3
  return 4
}

function isHotStrength(val) {
  return val === '极强' || val === '强势'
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
  const v = Math.abs(parseFloat(pct))
  return Math.min(v * 8, 100) + '%'
}

// --- data loading ---
function loadCache() {
  try {
    const raw = localStorage.getItem(CACHE_KEY)
    if (raw) {
      const cache = JSON.parse(raw)
      // 检查缓存是否过期
      if (cache.timestamp && (Date.now() - cache.timestamp > CACHE_TTL)) {
        localStorage.removeItem(CACHE_KEY)
        return false
      }
      if (cache.data && cache.data.length > 0) {
        sectorList.value = cache.data.slice(0, 5)
        updateTime.value = cache.updateTime || ''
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

async function refreshData() {
  if (sectorList.value.length === 0) {
    loading.value = true
  }
  
  try {
    const res = await getHotSectors({ limit: 5 })
    if (res.success && res.data) {
      const time = new Date().toLocaleString('zh-CN', {
        hour: '2-digit', minute: '2-digit', second: '2-digit'
      })
      const list = res.data.slice(0, 5)
      sectorList.value = list
      updateTime.value = time
      saveCache(list, time)
      dataSourceInfo.value = '最新数据'
    }
  } finally {
    loading.value = false
  }
}

function silentLoad() {
  getHotSectors({ limit: 5 }).then(res => {
    if (res.success && res.data) {
      const time = new Date().toLocaleString('zh-CN', {
        hour: '2-digit', minute: '2-digit', second: '2-digit'
      })
      saveCache(res.data.slice(0, 5), time)
    }
  }).catch(() => {})
}

onMounted(() => {
  loadCache()
  // 每小时静默刷新缓存
  silentTimer = setInterval(silentLoad, 3600000)
})

onUnmounted(() => {
  if (silentTimer) clearInterval(silentTimer)
})

function goToAllSectors() {
  window.open('https://quote.eastmoney.com/center/boardlist.html#concept_board', '_blank')
}

defineExpose({ refreshData })
</script>

<style scoped>
.card-content {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

/* ============ Card ============ */
.hot-sectors-card {
  height: 100%;
  min-height: 0;
  border-radius: 8px;
  border: none;
  background: var(--card-bg-color);
  transition: box-shadow 0.3s ease;
  /* 表格列：题材 | 涨跌幅 | 涨停家数 | 龙头股 | 强度 */
  --sector-cols: minmax(80px, 2fr) minmax(70px, 1.2fr) minmax(70px, 1.2fr) minmax(90px, 1.8fr) minmax(60px, 1fr);
  --sector-col-gap: 12px;
}

.hot-sectors-card:hover {
  box-shadow: none;
}

.hot-sectors-card :deep(.el-card__header) {
  padding: 16px 20px 12px;
  border-bottom: 2px solid var(--dash-grid-border);
}

.hot-sectors-card :deep(.el-card__body) {
  padding: 8px 16px 12px;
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

.header-icon {
  font-size: 20px;
  filter: drop-shadow(0 2px 4px rgba(64, 158, 255, 0.3));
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
  color: var(--text-color-secondary);
  background: var(--dash-tab-bg);
  padding: 2px 8px;
  border-radius: 10px;
}

.pulse-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #67C23A;
  animation: dotPulse 2s infinite;
}

@keyframes dotPulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.4; transform: scale(1.4); }
}

.header-right {
  display: flex;
  align-items: center;
  gap: 6px;
}

.refresh-btn {
  border: 1px solid #e8eaed;
  transition: transform 0.3s ease;
}

.refresh-btn:active {
  transform: rotate(180deg);
}

.all-link {
  font-size: var(--dash-content);
  display: flex;
  align-items: center;
  gap: 2px;
  color: #409EFF;
  transition: color 0.2s;
}

.all-link:hover {
  color: #337ECC;
}

/* ============ Table header ============ */
.table-header {
  display: grid;
  grid-template-columns: var(--sector-cols);
  column-gap: var(--sector-col-gap);
  align-items: center;
  padding: 10px 12px;
  background: var(--dash-box-bg);
  border-radius: 6px;
  border: 1px solid var(--dash-grid-border);
  border-bottom: 2px solid var(--dash-grid-divider);
  margin-bottom: 0;
  font-size: var(--dash-label);
  font-weight: 600;
  color: var(--dash-text-label);
  letter-spacing: 0.3px;
  flex-shrink: 0;
}

.th { text-align: center; white-space: nowrap; }
.th-name { text-align: left; }

/* ============ Scroll container ============ */
.sectors-scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: var(--dash-grid-divider) transparent;
}

.sectors-scroll::-webkit-scrollbar {
  width: 4px;
}

.sectors-scroll::-webkit-scrollbar-thumb {
  background: #e8eaed;
  border-radius: 2px;
}

/* ============ Table body ============ */
.sectors-table {
  display: flex;
  flex-direction: column;
}

.sector-row {
  display: grid;
  grid-template-columns: var(--sector-cols);
  column-gap: var(--sector-col-gap);
  align-items: center;
  min-height: 52px;
  padding: 8px 12px;
  border-bottom: 2px solid var(--dash-grid-border);
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
  cursor: pointer;
  position: relative;
}

.sector-row:last-child {
  border-bottom: none;
}

.sector-row:hover {
  background: var(--dash-row-hover);
  transform: translateX(3px);
  box-shadow: inset 3px 0 0 #409EFF;
}

/* Hot sector glow */
.sector-row.is-hot {
  background: var(--surface-muted-bg);
}

.sector-row.is-hot:hover {
  background: var(--dash-box-hover);
  box-shadow: inset 3px 0 0 #e8422d;
}

/* ============ Rank ============ */
.td-name {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.row-rank {
  width: 22px;
  height: 22px;
  border-radius: 5px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: var(--dash-content);
  font-weight: 800;
  flex-shrink: 0;
  color: #fff;
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
}

.rank-color-1 {
  background: linear-gradient(135deg, #ff4444, #ff6b6b);
  box-shadow: 0 2px 6px rgba(255, 68, 68, 0.2);
}

.rank-color-2 {
  background: linear-gradient(135deg, #ff8c00, #ffa940);
  box-shadow: 0 2px 6px rgba(255, 140, 0, 0.2);
}

.rank-color-3 {
  background: linear-gradient(135deg, #409EFF, #69b1ff);
  box-shadow: 0 2px 6px rgba(64, 158, 255, 0.2);
}

.rank-color-4 {
  background: #dcdfe3;
  color: var(--text-color-secondary);
}

.sector-name-text {
  font-size: var(--dash-content);
  font-weight: 600;
  color: var(--text-color-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.hot-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #e8422d;
  flex-shrink: 0;
  animation: hotDotPulse 1.2s ease-in-out infinite;
  box-shadow: 0 0 6px rgba(232, 66, 45, 0.4);
}

@keyframes hotDotPulse {
  0%, 100% { opacity: 0.5; transform: scale(0.8); }
  50% { opacity: 1; transform: scale(1.3); }
}

/* ============ Change % ============ */
.td-change {
  display: flex;
  align-items: center;
  justify-content: center;
  text-align: center;
}

.change-value {
  font-size: var(--dash-content);
  font-weight: 500;
}

.rise .change-value {
  color: #e8422d;
}

.fall .change-value {
  color: #2E9E44;
}



/* ============ Limit-up count ============ */
.td-limit {
  display: flex;
  align-items: baseline;
  justify-content: center;
  gap: 2px;
  text-align: center;
}

.limit-num {
  font-size: var(--dash-content);
  font-weight: 500;
  color: #e8422d;
}

.limit-unit {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-sub);
}

/* ============ Leader stock ============ */
.td-leader {
  display: flex;
  flex-direction: row;
  align-items: baseline;
  justify-content: center;
  gap: 6px;
  min-width: 0;
  text-align: center;
}

.leader-name {
  font-size: var(--dash-content);
  color: var(--text-color-primary);
  font-weight: 500;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}

.leader-code {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-code);
}

/* ============ Strength tags ============ */
.td-strength {
  display: flex;
  justify-content: center;
}

.strength-tag {
  font-size: var(--dash-content-sm);
  padding: 4px 12px;
  border-radius: 12px;
  white-space: nowrap;
}

/* 极强 - light red */
.tag-extreme {
  background: #fff0f0;
  color: #f56c6c;
}

/* 强势 - light red/orange */
.tag-strong {
  background: #fff0f0;
  color: #f56c6c;
}

/* 较强 - light blue */
.tag-warm {
  background: #f0f9eb;
  color: #409eff;
}

/* 关注 - light blue */
.tag-watch {
  background: #ecf5ff;
  color: #409eff;
}

/* 轮动 - gray */
.tag-rotate {
  background: #f4f4f5;
  color: var(--dash-text-sub);
}

/* ============ Transition ============ */
.sector-list-enter-active {
  transition: all 0.5s cubic-bezier(0.4, 0, 0.2, 1);
}

.sector-list-leave-active {
  transition: all 0.3s ease;
}

.sector-list-enter-from {
  opacity: 0;
  transform: translateX(-20px);
}

.sector-list-leave-to {
  opacity: 0;
  transform: translateX(20px);
}

.sector-list-move {
  transition: transform 0.4s ease;
}

/* ============ AI Summary ============ */
.ai-summary {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 12px 4px;
  margin-top: auto;
  flex-shrink: 0;
  border-top: 3px solid var(--dash-grid-divider);
}

.summary-text {
  font-size: 15px;
  color: var(--dash-text-sub);
  line-height: 1.4;
}

/* ============ Responsive ============ */
@media (min-width: 1600px) {
  .sector-name-text { font-size: 16px; }
  .change-value { font-size: 16px; }
  .limit-num { font-size: 17px; }
  .leader-name { font-size: 16px; }
  .sector-row { padding: 11px 14px; }
}

@media (max-width: 1200px) {
  .hot-sectors-card {
    --sector-cols: minmax(80px, 2fr) minmax(70px, 1.2fr) minmax(70px, 1.2fr) minmax(60px, 1fr);
  }
  .th-leader,
  .td-leader {
    display: none;
  }
}
</style>
