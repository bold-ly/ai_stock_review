<template>
  <div class="popularity-page">
    <!-- ======== 顶部标题栏 ======== -->
    <div class="page-header">
      <div class="header-main">
        <span class="header-flame">&#128293;</span>
        <h1 class="page-title">A股人气龙头监控</h1>
        <div class="header-divider"></div>
        <span class="header-sub">短线情绪 · 人气排行 · 实时追踪</span>
      </div>

      <div class="header-stats">
        <div class="stat-item stat-up">
          <span class="stat-arrow">&#9650;</span>
          <span class="stat-num">{{ totalUp }}</span>
          <span class="stat-label">上涨</span>
        </div>
        <div class="stat-divider"></div>
        <div class="stat-item stat-down">
          <span class="stat-arrow">&#9660;</span>
          <span class="stat-num">{{ totalDown }}</span>
          <span class="stat-label">下跌</span>
        </div>
        <div class="stat-divider"></div>
        <div class="stat-item stat-time">
          <span class="pulse-dot" :class="{ active: !loading }"></span>
          <span class="stat-label">{{ updateTime || '加载中..' }}</span>
        </div>
      </div>

      <div class="header-actions">
        <el-radio-group v-model="activeView" size="small" class="view-toggle">
          <el-radio-button value="dual">双栏</el-radio-button>
          <el-radio-button value="ths">同花顺</el-radio-button>
          <el-radio-button value="em">东方财富</el-radio-button>
        </el-radio-group>
        <el-select v-model="sortBy" size="small" class="sort-select" @change="applySort">
          <el-option label="按排名" value="rank" />
          <el-option label="涨幅降" value="change_desc" />
          <el-option label="跌幅升" value="change_asc" />
        </el-select>
        <el-button size="small" class="refresh-btn" :loading="loading" @click="refreshAll(true)">
          <el-icon><Refresh /></el-icon>
          <span style="margin-left:4px">刷新</span>
        </el-button>
      </div>
    </div>

    <!-- ======== 双栏主内容 ======== -->
    <div class="rank-columns" :class="`view-${activeView}`">
      <!-- ======== 双栏模式：同花顺 vs 东方财富 ======== -->
      <template v-if="activeView === 'dual'">
        <div class="rank-panel">
          <div class="panel-header panel-ths">
            <div class="panel-title-row">
              <span class="panel-icon">&#127991;</span>
              <span class="panel-title">同花顺人气榜</span>
              <el-tag size="small" class="panel-badge" effect="dark" round>Top 100</el-tag>
              <span class="panel-subtitle-inline">
                <span>共 <b>{{ thsDisplay.length }}</b> 只</span>
                <span class="sub-sep">|</span>
                <span class="sub-up">涨 <b>{{ thsUpCount }}</b></span>
                <span class="sub-sep">|</span>
                <span class="sub-down">跌 <b>{{ thsDownCount }}</b></span>
              </span>
            </div>
          </div>
          <StockListPanel :items="thsDisplay" :selectedCode="selectedCode" :emptyMsg="'暂无同花顺人气数据'" :loading="loading" :prefix="'ths'" @select="onSelect" />
        </div>
        <div class="rank-panel">
          <div class="panel-header panel-em">
            <div class="panel-title-row">
              <span class="panel-icon">&#127760;</span>
              <span class="panel-title">东方财富人气榜</span>
              <el-tag size="small" class="panel-badge em-badge" effect="dark" round>Top 100</el-tag>
              <span class="panel-subtitle-inline">
                <span>共 <b>{{ emDisplay.length }}</b> 只</span>
                <span class="sub-sep">|</span>
                <span class="sub-up">涨 <b>{{ emUpCount }}</b></span>
                <span class="sub-sep">|</span>
                <span class="sub-down">跌 <b>{{ emDownCount }}</b></span>
              </span>
            </div>
          </div>
          <StockListPanel :items="emDisplay" :selectedCode="selectedCode" :emptyMsg="'暂无东方财富人气数据'" :loading="loading" :prefix="'em'" @select="onSelect" />
        </div>
      </template>

      <!-- ======== 单栏模式：涨跌分栏 ======== -->
      <template v-if="activeView === 'ths'">
        <div class="rank-panel">
          <div class="panel-header panel-ths">
            <div class="panel-title-row">
              <span class="panel-icon">&#128200;</span>
              <span class="panel-title">同花顺 · 上涨</span>
              <span class="panel-subtitle-inline">
                <span class="sub-up">共 <b>{{ thsUpCount }}</b> 只</span>
              </span>
            </div>
          </div>
          <StockListPanel :items="thsRise" :selectedCode="selectedCode" :emptyMsg="'暂无上涨股票'" :loading="loading" :prefix="'ths-r'" @select="onSelect" />
        </div>
        <div class="rank-panel">
          <div class="panel-header panel-em">
            <div class="panel-title-row">
              <span class="panel-icon">&#128201;</span>
              <span class="panel-title">同花顺 · 下跌</span>
              <span class="panel-subtitle-inline">
                <span class="sub-down">共 <b>{{ thsDownCount }}</b> 只</span>
              </span>
            </div>
          </div>
          <StockListPanel :items="thsFall" :selectedCode="selectedCode" :emptyMsg="'暂无下跌股票'" :loading="loading" :prefix="'ths-f'" @select="onSelect" />
        </div>
      </template>

      <template v-if="activeView === 'em'">
        <div class="rank-panel">
          <div class="panel-header panel-ths">
            <div class="panel-title-row">
              <span class="panel-icon">&#128200;</span>
              <span class="panel-title">东方财富 · 上涨</span>
              <span class="panel-subtitle-inline">
                <span class="sub-up">共 <b>{{ emUpCount }}</b> 只</span>
              </span>
            </div>
          </div>
          <StockListPanel :items="emRise" :selectedCode="selectedCode" :emptyMsg="'暂无上涨股票'" :loading="loading" :prefix="'em-r'" @select="onSelect" />
        </div>
        <div class="rank-panel">
          <div class="panel-header panel-em">
            <div class="panel-title-row">
              <span class="panel-icon">&#128201;</span>
              <span class="panel-title">东方财富 · 下跌</span>
              <span class="panel-subtitle-inline">
                <span class="sub-down">共 <b>{{ emDownCount }}</b> 只</span>
              </span>
            </div>
          </div>
          <StockListPanel :items="emFall" :selectedCode="selectedCode" :emptyMsg="'暂无下跌股票'" :loading="loading" :prefix="'em-f'" @select="onSelect" />
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import { getAllPopularityRank } from '@/api/popularity'
import StockListPanel from '@/components/PopularityRank/StockListPanel.vue'

const loading = ref(false)
const activeView = ref('dual')
const sortBy = ref('rank')
const selectedCode = ref('')
const updateTime = ref('')
const thsScrollRef = ref(null)
const emScrollRef = ref(null)

const thsRaw = ref([])
const emRaw = ref([])
const totalUp = ref(0)
const totalDown = ref(0)

let silentTimer = null

// ── 排序后的展示列表 ──
const thsDisplay = computed(() => sortData(thsRaw.value))
const emDisplay = computed(() => sortData(emRaw.value))

// ── 涨跌分割列表 ──
const thsRise = computed(() => thsDisplay.value.filter(s => s.changePct > 0))
const thsFall = computed(() => thsDisplay.value.filter(s => s.changePct < 0))
const emRise = computed(() => emDisplay.value.filter(s => s.changePct > 0))
const emFall = computed(() => emDisplay.value.filter(s => s.changePct < 0))

const thsUpCount = computed(() => thsRaw.value.filter(s => s.changePct > 0).length)
const thsDownCount = computed(() => thsRaw.value.filter(s => s.changePct < 0).length)
const emUpCount = computed(() => emRaw.value.filter(s => s.changePct > 0).length)
const emDownCount = computed(() => emRaw.value.filter(s => s.changePct < 0).length)

// ── 排序逻辑 ──
function sortData(data) {
  const arr = [...data]
  switch (sortBy.value) {
    case 'change_desc':
      return arr.sort((a, b) => (b.changePct || 0) - (a.changePct || 0))
    case 'change_asc':
      return arr.sort((a, b) => (a.changePct || 0) - (b.changePct || 0))
    default:
      return arr.sort((a, b) => (a.rank || 999) - (b.rank || 999))
  }
}

function applySort() {}

function onSelect(code) {
  selectedCode.value = code
}

// ── 格式化 ──
function fmtPrice(val) {
  if (val == null) return '--'
  return parseFloat(val).toFixed(2)
}

function fmtChange(val) {
  if (val == null) return '--'
  const v = parseFloat(val)
  return (v > 0 ? '+' : '') + v.toFixed(2) + '%'
}

function barWidth(pct) {
  if (pct == null) return '0%'
  const v = Math.abs(parseFloat(pct))
  return Math.min(v * 8, 100) + '%'
}

function splitTags(concept) {
  if (!concept) return []
  return concept.split(',').filter(Boolean)
}

// ── 样式辅助 ──
function rankColorClass(rank) {
  if (rank === 1) return 'rank-1'
  if (rank === 2) return 'rank-2'
  if (rank === 3) return 'rank-3'
  return 'rank-normal'
}

function boardTagClass(status) {
  if (!status) return ''
  if (status.includes('涨停')) return 'tag-zt'
  if (status.includes('跌停')) return 'tag-dt'
  if (status.includes('天') || status.includes('连板')) return 'tag-lb'
  return 'tag-other'
}

// ── 数据获取 ──
async function refreshAll(force = false) {
  loading.value = true
  const isForce = force === true
  try {
    const res = await getAllPopularityRank({ force_refresh: isForce })
    if (res.success && res.data) {
      const d = res.data
      thsRaw.value = (d.tonghuashun || []).map(normalizeStock)
      emRaw.value = (d.eastmoney || []).map(normalizeStock)
      totalUp.value = d.totalUp || 0
      totalDown.value = d.totalDown || 0
      updateTime.value = d.updateTime || ''
    }
  } catch (err) {
    console.error('获取人气排行榜失败:', err)
  } finally {
    loading.value = false
  }
}

function normalizeStock(item) {
  return {
    ...item,
    price: parseFloat(item.price) || 0,
    changePct: parseFloat(item.changePct) || 0,
    changeAmount: parseFloat(item.changeAmount) || 0,
    rank: parseInt(item.rank) || 999,
  }
}

async function silentRefresh() {
  try {
    const res = await getAllPopularityRank()
    if (res.success && res.data) {
      const d = res.data
      thsRaw.value = (d.tonghuashun || []).map(normalizeStock)
      emRaw.value = (d.eastmoney || []).map(normalizeStock)
      totalUp.value = d.totalUp || 0
      totalDown.value = d.totalDown || 0
      updateTime.value = d.updateTime || ''
    }
  } catch {}
}

onMounted(() => {
  refreshAll()
  // 5 分钟静默刷新
  silentTimer = setInterval(silentRefresh, 5 * 60 * 1000)
})

onUnmounted(() => {
  if (silentTimer) clearInterval(silentTimer)
})
</script>

<style scoped>
/* ================================================================
   PAGE LAYOUT
   ================================================================ */
.popularity-page {
  min-height: 100vh;
  background: var(--page-bg-color);
  padding: 20px 24px 40px;
  font-family: -apple-system, 'PingFang SC', 'Microsoft YaHei', 'Helvetica Neue', sans-serif;
}

/* ================================================================
   TOP HEADER
   ================================================================ */
.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  background: var(--capital-surface-bg);
  border-radius: 10px;
  padding: 16px 24px;
  margin-bottom: 16px;
  border: 1px solid var(--border-color-lighter);
  box-shadow: 0 1px 4px rgba(0,0,0,0.04);
  flex-wrap: wrap;
  gap: 12px;
}

.header-main {
  display: flex;
  align-items: center;
  gap: 10px;
}

.header-flame {
  font-size: 22px;
  animation: flameFlicker 2s ease-in-out infinite;
}

@keyframes flameFlicker {
  0%, 100% { transform: scale(1); }
  25% { transform: scale(1.15); }
  50% { transform: scale(0.95); }
  75% { transform: scale(1.1); }
}

.page-title {
  font-size: 22px;
  font-weight: 800;
  color: var(--text-color-primary);
  letter-spacing: 0.5px;
  margin: 0;
  white-space: nowrap;
}

.header-divider {
  width: 1px;
  height: 20px;
  background: var(--border-color-lighter);
}

.header-sub {
  font-size: 14px;
  color: var(--text-color-secondary);
  font-weight: 500;
}

/* stats */
.header-stats {
  display: flex;
  align-items: center;
  gap: 14px;
}

.stat-item {
  display: flex;
  align-items: center;
  gap: 4px;
}

.stat-arrow {
  font-size: 13px;
}

.stat-num {
  font-size: 20px;
  font-weight: 700;
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
}

.stat-up .stat-num,
.stat-up .stat-arrow { color: #f56c6c; }

.stat-down .stat-num,
.stat-down .stat-arrow { color: #67c23a; }

.stat-label {
  font-size: 12px;
  color: var(--text-color-secondary);
}

.stat-divider {
  width: 1px;
  height: 18px;
  background: var(--border-color-lighter);
}

.stat-time {
  gap: 6px;
}

.pulse-dot {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #c0c4cc;
  transition: background 0.3s;
}

.pulse-dot.active {
  background: #67C23A;
  animation: dotPulse 2s infinite;
}

@keyframes dotPulse {
  0%, 100% { opacity: 1; transform: scale(1); }
  50% { opacity: 0.4; transform: scale(1.4); }
}

/* header actions */
.header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}

.view-toggle .el-button {
  font-size: 13px;
  padding: 6px 14px;
}

.sort-select {
  width: 100px;
}

.refresh-btn {
  border: 1px solid var(--border-color-lighter);
  background: var(--dash-tab-bg);
  color: var(--text-color-regular);
  transition: transform 0.3s;
}

.refresh-btn:active {
  transform: rotate(180deg);
}

/* ================================================================
   DUAL COLUMNS
   ================================================================ */
.rank-columns {
  display: grid;
  gap: 16px;
}

.rank-columns.view-dual {
  grid-template-columns: 1fr 1fr;
}

.rank-columns.view-ths,
.rank-columns.view-em {
  grid-template-columns: 1fr 1fr;
}

/* ================================================================
   PANEL
   ================================================================ */
.rank-panel {
  background: var(--capital-surface-bg);
  border-radius: 10px;
  border: 1px solid var(--border-color-lighter);
  overflow: hidden;
  box-shadow: 0 1px 6px rgba(0,0,0,0.03);
  transition: box-shadow 0.3s;
  display: flex;
  flex-direction: column;
  max-height: calc(100vh - 160px);
}

.rank-panel:hover {
  box-shadow: 0 4px 20px rgba(0,0,0,0.06);
}

/* panel header */
.panel-header {
  padding: 14px 20px;
  border-bottom: 1px solid var(--border-color-lighter);
  flex-shrink: 0;
}

.panel-ths {
  background: var(--dash-box-bg);
}

.panel-em {
  background: var(--dash-box-bg);
}

.panel-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.panel-icon {
  font-size: 20px;
}

.panel-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-color-primary);
}

.panel-badge {
  font-size: 12px;
  letter-spacing: 0.3px;
}

.panel-ths .panel-badge {
  background: linear-gradient(135deg, #f56c6c, #ff8989);
  border-color: transparent;
}

.em-badge {
  background: linear-gradient(135deg, #409EFF, #69b1ff);
  border-color: transparent;
}

.panel-subtitle-inline {
  margin-left: auto;
  font-size: 14px;
  color: var(--text-color-secondary);
  display: flex;
  align-items: center;
  gap: 6px;
}

.panel-subtitle-inline b {
  color: var(--text-color-primary);
  font-weight: 700;
}

.sub-sep { color: var(--border-color-lighter); }
.sub-up { color: #f56c6c; }
.sub-down { color: #67c23a; }

/* ── stock-row / column / rank styles → now in StockListPanel.vue ── */

/* ================================================================
   RESPONSIVE
   ================================================================ */
@media (min-width: 1800px) {
  /* Large screen styles moved to StockListPanel.vue */
}

@media (max-width: 1400px) {
  /* Responsive styles moved to StockListPanel.vue */
}

@media (max-width: 1100px) {
  .rank-columns.view-dual {
    grid-template-columns: 1fr;
  }
  .page-header {
    flex-direction: column;
    align-items: flex-start;
  }
}

@media (max-width: 768px) {
  .popularity-page { padding: 12px 8px; }
  .page-header { padding: 12px 16px; }
  .header-stats { order: 3; }
  .header-actions { order: 2; }
}
</style>
