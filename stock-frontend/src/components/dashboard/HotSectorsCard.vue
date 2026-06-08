<template>
  <el-card class="hot-sectors-card" shadow="never">
    <template #header>
      <div class="card-header">
        <div class="header-left">
          <span class="header-icon">&#128200;</span>
          <span class="card-title">热门题材</span>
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
            @click="refreshData"
            class="refresh-btn"
          />
          <el-link type="primary" :underline="false" class="all-link" @click="goToAllSectors">
            全部板块 <el-icon><ArrowRight /></el-icon>
          </el-link>
        </div>
      </div>
    </template>

    <div v-loading="loading" class="card-content">
      <!-- 表头 -->
      <div class="table-header">
        <div class="th th-name">题材板块</div>
        <div class="th th-change">涨跌幅</div>
        <div class="th th-limit">涨停</div>
        <div class="th th-leader">龙头股</div>
        <div class="th th-strength">强度</div>
      </div>

      <!-- 板块列表 -->
      <div class="sectors-scroll" v-if="sectorList.length > 0">
        <TransitionGroup name="sector-list" tag="div" class="sectors-table">
          <div
            class="sector-row"
            v-for="(item, index) in sectorList"
            :key="item.sectorName"
            :class="[
              `rank-tier-${getRankTier(index + 1)}`,
              { 'is-hot': isHotStrength(item.strength) }
            ]"
          >
            <!-- Rank -->
            <div class="td td-name">
              <span class="row-rank" :class="`rank-color-${getRankTier(index + 1)}`">
                {{ index + 1 }}
              </span>
              <span class="sector-name-text">{{ item.sectorName }}</span>
              <span v-if="isHotStrength(item.strength)" class="hot-dot"></span>
            </div>

            <!-- Change % -->
            <div class="td td-change" :class="item.avgChange >= 0 ? 'rise' : 'fall'">
              <span class="change-value">{{ fmtChange(item.avgChange) }}</span>
              <div class="mini-bar-bg">
                <div
                  class="mini-bar-fill"
                  :class="item.avgChange >= 0 ? 'bar-up' : 'bar-down'"
                  :style="{ width: changeBarWidth(item.avgChange) }"
                ></div>
              </div>
            </div>

            <!-- Limit-up count -->
            <div class="td td-limit">
              <span class="limit-num">{{ item.limitUpCount }}</span>
              <span class="limit-unit">家</span>
            </div>

            <!-- Leader stock -->
            <div class="td td-leader">
              <span class="leader-name">{{ item.leaderStock || '-' }}</span>
              <span v-if="item.leaderCode" class="leader-code">{{ formatCode(item.leaderCode) }}</span>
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

      <el-empty v-else description="暂无数据，请点击刷新" :image-size="70" />
    </div>
  </el-card>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import { Refresh, ArrowRight } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { getHotSectors } from '@/api/hotSectors'
import { useDataSource } from '@/components/common/DataSourceMixin.js'

const CACHE_KEY = 'hot_sectors_cache_v2'
const CACHE_TTL = 30 * 60 * 1000 // 30分钟过期
const router = useRouter()
const { dataSourceInfo, loading, fetchWithFallback } = useDataSource()
const sectorList = ref([])
const updateTime = ref('')
let silentTimer = null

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
  const processSectorsData = (data, isFromDatabase) => {
    const time = new Date().toLocaleString('zh-CN', {
      hour: '2-digit', minute: '2-digit', second: '2-digit'
    })
    const list = data.slice(0, 5)
    sectorList.value = list
    updateTime.value = time
    saveCache(list, time)
    return list
  }

  return await fetchWithFallback(
    () => getHotSectors({ limit: 5, refresh: true }),
    () => loadCache() ? Promise.resolve({ success: true, data: sectorList.value }) : Promise.reject(new Error('无缓存')),
    processSectorsData
  )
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
  router.push('/sectors')
}

defineExpose({ refreshData })
</script>

<style scoped>
/* ============ Card ============ */
.hot-sectors-card {
  border-radius: 8px;
  border: 1px solid #e8eaed;
  background: #ffffff;
  transition: box-shadow 0.3s ease;
  min-height: 460px;
}

.hot-sectors-card:hover {
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.06);
}

.hot-sectors-card :deep(.el-card__header) {
  padding: 16px 20px 12px;
  border-bottom: 1px solid #f0f2f5;
}

.hot-sectors-card :deep(.el-card__body) {
  padding: 8px 16px 12px;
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
  font-size: 18px;
  filter: drop-shadow(0 2px 4px rgba(64, 158, 255, 0.3));
}

.card-title {
  font-size: 16px;
  font-weight: 700;
  color: #1a1a2e;
  letter-spacing: 0.5px;
}

.update-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: #909399;
  background: #f5f7fa;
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
  font-size: 12px;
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
  display: flex;
  align-items: center;
  padding: 8px 12px;
  background: #fafbfc;
  border-radius: 6px;
  margin-bottom: 4px;
  font-size: 11px;
  font-weight: 600;
  color: #909399;
  text-transform: uppercase;
  letter-spacing: 0.3px;
}

.th { text-align: center; }
.th-name { flex: 1.6; text-align: left; padding-left: 4px; }
.th-change { width: 70px; }
.th-limit { width: 52px; }
.th-leader { flex: 1.2; }
.th-strength { width: 56px; }

/* ============ Scroll container ============ */
.sectors-scroll {
  max-height: 440px;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: #e8eaed transparent;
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
  display: flex;
  align-items: center;
  padding: 9px 12px;
  border-radius: 6px;
  border-bottom: 1px solid #f7f8fa;
  transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
  cursor: pointer;
  position: relative;
}

.sector-row:last-child {
  border-bottom: none;
}

.sector-row:hover {
  background: linear-gradient(90deg, #f8faff 0%, #fafbfe 100%);
  transform: translateX(3px);
  box-shadow: inset 3px 0 0 #409EFF;
}

/* Hot sector glow */
.sector-row.is-hot {
  background: linear-gradient(90deg, #fffbf5 0%, #fffefa 100%);
}

.sector-row.is-hot:hover {
  background: linear-gradient(90deg, #fff8f0 0%, #fffbf5 100%);
  box-shadow: inset 3px 0 0 #e8422d;
}

/* ============ Rank ============ */
.td-name {
  flex: 1.6;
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
  font-size: 12px;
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
  color: #909399;
}

.sector-name-text {
  font-size: 13px;
  font-weight: 600;
  color: #1a1a2e;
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
  width: 70px;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
}

.change-value {
  font-size: 13px;
  font-weight: 700;
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
}

.rise .change-value {
  color: #e8422d;
}

.fall .change-value {
  color: #2E9E44;
}

.mini-bar-bg {
  width: 50px;
  height: 3px;
  background: #f0f2f5;
  border-radius: 1.5px;
  overflow: hidden;
}

.mini-bar-fill {
  height: 100%;
  border-radius: 1.5px;
  transition: width 0.8s cubic-bezier(0.4, 0, 0.2, 1);
}

.bar-up {
  background: linear-gradient(90deg, #ffa39e, #e8422d);
}

.bar-down {
  background: linear-gradient(90deg, #a7e8b8, #2E9E44);
  margin-left: auto;
}

/* ============ Limit-up count ============ */
.td-limit {
  width: 52px;
  display: flex;
  align-items: baseline;
  justify-content: center;
  gap: 1px;
}

.limit-num {
  font-size: 14px;
  font-weight: 700;
  color: #e8422d;
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
}

.limit-unit {
  font-size: 11px;
  color: #909399;
}

/* ============ Leader stock ============ */
.td-leader {
  flex: 1.2;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 1px;
  min-width: 0;
}

.leader-name {
  font-size: 13px;
  font-weight: 700;
  color: #1a1a2e;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 100%;
}

.leader-code {
  font-size: 10px;
  color: #c0c4cc;
  font-family: 'Consolas', 'Courier New', monospace;
}

/* ============ Strength tags ============ */
.td-strength {
  width: 56px;
  display: flex;
  justify-content: center;
}

.strength-tag {
  font-size: 11px;
  font-weight: 600;
  padding: 3px 10px;
  border-radius: 10px;
  white-space: nowrap;
  letter-spacing: 0.3px;
  transition: all 0.3s ease;
}

/* 极强 - red glow */
.tag-extreme {
  background: linear-gradient(135deg, #fff1f0, #fff7f0);
  color: #e8422d;
  border: 1px solid rgba(232, 66, 45, 0.2);
  box-shadow: 0 0 8px rgba(232, 66, 45, 0.10);
  animation: extremeGlow 2s ease-in-out infinite;
}

@keyframes extremeGlow {
  0%, 100% { box-shadow: 0 0 6px rgba(232, 66, 45, 0.08); }
  50% { box-shadow: 0 0 14px rgba(232, 66, 45, 0.20); }
}

/* 强势 - orange */
.tag-strong {
  background: linear-gradient(135deg, #fff7e6, #fffbf0);
  color: #d46b08;
  border: 1px solid rgba(212, 107, 8, 0.2);
}

/* 较强 - warm */
.tag-warm {
  background: linear-gradient(135deg, #fef3e2, #fffaf0);
  color: #d48806;
  border: 1px solid rgba(212, 136, 6, 0.15);
}

/* 关注 - blue */
.tag-watch {
  background: linear-gradient(135deg, #e6f7ff, #f0f5ff);
  color: #096dd9;
  border: 1px solid rgba(9, 109, 217, 0.15);
}

/* 轮动 - gray */
.tag-rotate {
  background: #f5f7fa;
  color: #909399;
  border: 1px solid #e8eaed;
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

/* ============ Responsive ============ */
@media (min-width: 1600px) {
  .sector-name-text { font-size: 14px; }
  .change-value { font-size: 14px; }
  .limit-num { font-size: 15px; }
  .leader-name { font-size: 14px; }
  .sector-row { padding: 11px 14px; }
}

@media (max-width: 1200px) {
  .th-leader { display: none; }
  .td-leader { display: none; }
}
</style>
