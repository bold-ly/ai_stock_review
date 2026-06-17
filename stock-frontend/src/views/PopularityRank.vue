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
        <div class="stat-item stat-down">
          <span class="stat-arrow">&#9660;</span>
          <span class="stat-num">{{ totalDown }}</span>
          <span class="stat-label">下跌</span>
        </div>
        <div class="stat-divider"></div>
        <div class="stat-item stat-time">
          <span class="pulse-dot" :class="{ active: !loading }"></span>
          <span class="stat-label">{{ updateTime || '加载中...' }}</span>
        </div>
      </div>

      <div class="header-actions">
        <el-button-group class="view-toggle">
          <el-button
            :type="activeView === 'dual' ? 'primary' : ''"
            size="small"
            @click="activeView = 'dual'"
          >双栏</el-button>
          <el-button
            :type="activeView === 'ths' ? 'primary' : ''"
            size="small"
            @click="activeView = 'ths'"
          >同花顺</el-button>
          <el-button
            :type="activeView === 'em' ? 'primary' : ''"
            size="small"
            @click="activeView = 'em'"
          >东方财富</el-button>
        </el-button-group>

        <el-select v-model="sortBy" size="small" class="sort-select" @change="applySort">
          <el-option label="按排名" value="rank" />
          <el-option label="涨幅↓" value="change_desc" />
          <el-option label="跌幅↑" value="change_asc" />
        </el-select>

        <el-button
          :icon="Refresh"
          circle
          size="small"
          :loading="loading"
          @click="() => refreshAll(true)"
          class="refresh-btn"
        />
      </div>
    </div>

    <!-- ======== 双栏主内容 ======== -->
    <div class="rank-columns" :class="`view-${activeView}`">
      <!-- 左栏: 同花顺人气榜 -->
      <div class="rank-panel" v-show="activeView === 'dual' || activeView === 'ths'">
        <div class="panel-header panel-ths">
          <div class="panel-title-row">
            <span class="panel-icon">&#127991;</span>
            <span class="panel-title">同花顺人气榜</span>
            <el-tag size="small" class="panel-badge" effect="dark" round>Top 100</el-tag>
          </div>
          <div class="panel-subtitle">
            <span>共 <b>{{ thsDisplay.length }}</b> 只</span>
            <span class="sub-sep">|</span>
            <span class="sub-up">涨 <b>{{ thsUpCount }}</b></span>
            <span class="sub-sep">|</span>
            <span class="sub-down">跌 <b>{{ thsDownCount }}</b></span>
          </div>
        </div>

        <div class="stock-scroll" ref="thsScrollRef">
          <div v-if="thsDisplay.length === 0 && !loading" class="empty-hint">
            <el-empty description="暂无同花顺人气数据" :image-size="60" />
            <p class="empty-tip">请点击右上角刷新按钮获取实时数据</p>
          </div>
          <TransitionGroup name="stock-list" tag="div" class="stock-list">
            <div
              class="stock-row"
              v-for="item in thsDisplay"
              :key="`ths-${item.code}`"
              :class="{
                'row-selected': selectedCode === item.code,
                'row-up': item.changePct > 0,
                'row-down': item.changePct < 0,
              }"
              @click="selectedCode = selectedCode === item.code ? '' : item.code"
            >
              <!-- Rank -->
              <div class="col-rank">
                <span class="rank-badge" :class="rankColorClass(item.rank)">
                  {{ item.rank }}
                </span>
              </div>

              <!-- Name & Code -->
              <div class="col-info">
                <div class="stock-name">
                  {{ item.name }}
                  <span v-if="item.status" class="board-tag" :class="boardTagClass(item.status)">
                    {{ item.status }}
                  </span>
                </div>
                <div class="stock-code">{{ item.code }}</div>
              </div>

              <!-- Concepts -->
              <div class="col-concepts">
                <span
                  v-for="tag in splitTags(item.concept).slice(0, 3)"
                  :key="tag"
                  class="concept-tag"
                >{{ tag }}</span>
              </div>

              <!-- Price -->
              <div class="col-price">
                <span class="price-val">{{ fmtPrice(item.price) }}</span>
              </div>

              <!-- Change% -->
              <div class="col-change">
                <div class="change-row" :class="item.changePct >= 0 ? 'rise' : 'fall'">
                  <span class="change-arrow">{{ item.changePct >= 0 ? '▲' : '▼' }}</span>
                  <span class="change-val">{{ fmtChange(item.changePct) }}</span>
                </div>
                <div class="mini-bar-bg">
                  <div
                    class="mini-bar-fill"
                    :class="item.changePct >= 0 ? 'bar-up' : 'bar-down'"
                    :style="{ width: barWidth(item.changePct) }"
                  ></div>
                </div>
              </div>
            </div>
          </TransitionGroup>
        </div>
      </div>

      <!-- 右栏: 东方财富人气榜 -->
      <div class="rank-panel" v-show="activeView === 'dual' || activeView === 'em'">
        <div class="panel-header panel-em">
          <div class="panel-title-row">
            <span class="panel-icon">&#127760;</span>
            <span class="panel-title">东方财富人气榜</span>
            <el-tag size="small" class="panel-badge em-badge" effect="dark" round>Top 100</el-tag>
          </div>
          <div class="panel-subtitle">
            <span>共 <b>{{ emDisplay.length }}</b> 只</span>
            <span class="sub-sep">|</span>
            <span class="sub-up">涨 <b>{{ emUpCount }}</b></span>
            <span class="sub-sep">|</span>
            <span class="sub-down">跌 <b>{{ emDownCount }}</b></span>
          </div>
        </div>

        <div class="stock-scroll" ref="emScrollRef">
          <div v-if="emDisplay.length === 0 && !loading" class="empty-hint">
            <el-empty description="暂无东方财富人气数据" :image-size="60" />
            <p class="empty-tip">请点击右上角刷新按钮获取实时数据</p>
          </div>
          <TransitionGroup name="stock-list" tag="div" class="stock-list">
            <div
              class="stock-row"
              v-for="item in emDisplay"
              :key="`em-${item.code}`"
              :class="{
                'row-selected': selectedCode === item.code,
                'row-up': item.changePct > 0,
                'row-down': item.changePct < 0,
              }"
              @click="selectedCode = selectedCode === item.code ? '' : item.code"
            >
              <!-- Rank -->
              <div class="col-rank">
                <span class="rank-badge" :class="rankColorClass(item.rank)">
                  {{ item.rank }}
                </span>
              </div>

              <!-- Name & Code -->
              <div class="col-info">
                <div class="stock-name">
                  {{ item.name }}
                  <span v-if="item.status" class="board-tag" :class="boardTagClass(item.status)">
                    {{ item.status }}
                  </span>
                </div>
                <div class="stock-code">{{ item.code }}</div>
              </div>

              <!-- Concepts -->
              <div class="col-concepts">
                <span
                  v-for="tag in splitTags(item.concept).slice(0, 3)"
                  :key="tag"
                  class="concept-tag"
                >{{ tag }}</span>
              </div>

              <!-- Price -->
              <div class="col-price">
                <span class="price-val">{{ fmtPrice(item.price) }}</span>
              </div>

              <!-- Change% -->
              <div class="col-change">
                <div class="change-row" :class="item.changePct >= 0 ? 'rise' : 'fall'">
                  <span class="change-arrow">{{ item.changePct >= 0 ? '▲' : '▼' }}</span>
                  <span class="change-val">{{ fmtChange(item.changePct) }}</span>
                </div>
                <div class="mini-bar-bg">
                  <div
                    class="mini-bar-fill"
                    :class="item.changePct >= 0 ? 'bar-up' : 'bar-down'"
                    :style="{ width: barWidth(item.changePct) }"
                  ></div>
                </div>
              </div>
            </div>
          </TransitionGroup>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import { getAllPopularityRank } from '@/api/popularity'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})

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

// ── 生命周期 ──
onMounted(() => {
  if (props.isPreview) return
  refreshAll()
  // 每5分钟静默刷新
  silentTimer = setInterval(silentRefresh, 300000)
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
  background: #f0f2f5;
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
  background: #fff;
  border-radius: 10px;
  padding: 16px 24px;
  margin-bottom: 16px;
  border: 1px solid #e8eaed;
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
  font-size: 20px;
  font-weight: 800;
  color: #1a1a2e;
  letter-spacing: 0.5px;
  margin: 0;
  white-space: nowrap;
}

.header-divider {
  width: 1px;
  height: 20px;
  background: #dcdfe6;
}

.header-sub {
  font-size: 13px;
  color: #909399;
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
  font-size: 11px;
}

.stat-num {
  font-size: 18px;
  font-weight: 700;
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
}

.stat-up .stat-num,
.stat-up .stat-arrow { color: #e8422d; }

.stat-down .stat-num,
.stat-down .stat-arrow { color: #2E9E44; }

.stat-label {
  font-size: 11px;
  color: #909399;
}

.stat-divider {
  width: 1px;
  height: 18px;
  background: #dcdfe6;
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
  font-size: 12px;
  padding: 5px 12px;
}

.sort-select {
  width: 100px;
}

.refresh-btn {
  border: 1px solid #e8eaed;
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
  grid-template-columns: 1fr;
  max-width: 900px;
  margin: 0 auto;
}

/* ================================================================
   PANEL
   ================================================================ */
.rank-panel {
  background: #fff;
  border-radius: 10px;
  border: 1px solid #e8eaed;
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
  border-bottom: 1px solid #f0f2f5;
  flex-shrink: 0;
}

.panel-ths {
  background: linear-gradient(135deg, #fffbf5 0%, #fffaef 100%);
}

.panel-em {
  background: linear-gradient(135deg, #f5f8ff 0%, #fafbfe 100%);
}

.panel-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}

.panel-icon {
  font-size: 18px;
}

.panel-title {
  font-size: 15px;
  font-weight: 700;
  color: #1a1a2e;
}

.panel-badge {
  font-size: 11px;
  letter-spacing: 0.3px;
}

.panel-ths .panel-badge {
  background: linear-gradient(135deg, #e8422d, #ff6b6b);
  border-color: transparent;
}

.em-badge {
  background: linear-gradient(135deg, #409EFF, #69b1ff);
  border-color: transparent;
}

.panel-subtitle {
  font-size: 11px;
  color: #909399;
  display: flex;
  align-items: center;
  gap: 6px;
}

.panel-subtitle b {
  color: #606266;
  font-weight: 700;
}

.sub-sep { color: #dcdfe6; }
.sub-up { color: #e8422d; }
.sub-down { color: #2E9E44; }

/* ================================================================
   SCROLL CONTAINER
   ================================================================ */
.stock-scroll {
  flex: 1;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: #e8eaed transparent;
}

.stock-scroll::-webkit-scrollbar {
  width: 4px;
}

.stock-scroll::-webkit-scrollbar-thumb {
  background: #e8eaed;
  border-radius: 2px;
}

.stock-list {
  padding: 4px 0;
}

/* ================================================================
   STOCK ROW
   ================================================================ */
.stock-row {
  display: flex;
  align-items: center;
  padding: 10px 16px;
  border-bottom: 1px solid #f7f8fa;
  cursor: pointer;
  transition: all 0.22s cubic-bezier(0.4, 0, 0.2, 1);
  position: relative;
  gap: 6px;
}

.stock-row:hover {
  background: linear-gradient(90deg, #f8faff 0%, #f5f6fa 100%);
  transform: translateX(3px);
  box-shadow: inset 3px 0 0 #409EFF;
}

.stock-row.row-selected {
  background: linear-gradient(90deg, #e6f0ff 0%, #f0f5ff 100%);
  box-shadow: inset 3px 0 0 #409EFF;
}

.stock-row.row-up {
  border-left: 2px solid transparent;
}

.stock-row.row-up:hover {
  border-left-color: rgba(232,66,45,0.3);
}

.stock-row.row-down {
  border-left: 2px solid transparent;
}

.stock-row.row-down:hover {
  border-left-color: rgba(46,158,68,0.3);
}

/* ================================================================
   COLUMN: RANK
   ================================================================ */
.col-rank {
  width: 38px;
  flex-shrink: 0;
  display: flex;
  justify-content: center;
}

.rank-badge {
  width: 26px;
  height: 26px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 800;
  color: #fff;
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
  flex-shrink: 0;
}

.rank-1 {
  background: linear-gradient(135deg, #ff4444, #ff6b6b);
  box-shadow: 0 2px 8px rgba(255,68,68,0.25);
  font-size: 13px;
}

.rank-2 {
  background: linear-gradient(135deg, #ff8c00, #ffa940);
  box-shadow: 0 2px 6px rgba(255,140,0,0.2);
}

.rank-3 {
  background: linear-gradient(135deg, #409EFF, #69b1ff);
  box-shadow: 0 2px 6px rgba(64,158,255,0.2);
}

.rank-normal {
  background: #dcdfe3;
  color: #909399;
  font-size: 11px;
}

/* ================================================================
   COLUMN: INFO
   ================================================================ */
.col-info {
  flex: 1.4;
  min-width: 0;
}

.stock-name {
  font-size: 13px;
  font-weight: 700;
  color: #1a1a2e;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  display: flex;
  align-items: center;
  gap: 6px;
}

.stock-code {
  font-size: 10px;
  color: #c0c4cc;
  font-family: 'Consolas', 'Courier New', monospace;
  margin-top: 1px;
}

/* board status tag */
.board-tag {
  font-size: 10px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 3px;
  white-space: nowrap;
  flex-shrink: 0;
}

.tag-zt {
  background: #fff1f0;
  color: #e8422d;
  border: 1px solid rgba(232,66,45,0.2);
}

.tag-dt {
  background: #f0fff4;
  color: #2E9E44;
  border: 1px solid rgba(46,158,68,0.2);
}

.tag-lb {
  background: #fff7e6;
  color: #d46b08;
  border: 1px solid rgba(212,107,8,0.2);
  animation: lbGlow 2s ease-in-out infinite;
}

@keyframes lbGlow {
  0%, 100% { box-shadow: 0 0 4px rgba(212,107,8,0.1); }
  50% { box-shadow: 0 0 8px rgba(212,107,8,0.25); }
}

.tag-other {
  background: #e6f7ff;
  color: #096dd9;
  border: 1px solid rgba(9,109,217,0.15);
}

/* ================================================================
   COLUMN: CONCEPTS
   ================================================================ */
.col-concepts {
  flex: 1.2;
  display: flex;
  flex-wrap: wrap;
  gap: 3px;
  min-width: 0;
}

.concept-tag {
  font-size: 10px;
  padding: 2px 7px;
  border-radius: 3px;
  background: #f5f7fa;
  color: #606266;
  white-space: nowrap;
  font-weight: 500;
  border: 1px solid #e8eaed;
  transition: all 0.2s;
}

.concept-tag:hover {
  background: #e6f0ff;
  color: #409EFF;
  border-color: rgba(64,158,255,0.3);
}

/* ================================================================
   COLUMN: PRICE
   ================================================================ */
.col-price {
  width: 68px;
  text-align: right;
  flex-shrink: 0;
}

.price-val {
  font-size: 13px;
  font-weight: 700;
  color: #1a1a2e;
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
}

/* ================================================================
   COLUMN: CHANGE%
   ================================================================ */
.col-change {
  width: 82px;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 3px;
  flex-shrink: 0;
}

.change-row {
  display: flex;
  align-items: center;
  gap: 3px;
  font-size: 13px;
  font-weight: 700;
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
}

.change-row.rise {
  color: #e8422d;
}

.change-row.fall {
  color: #2E9E44;
}

.change-arrow {
  font-size: 10px;
}

.mini-bar-bg {
  width: 54px;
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

/* ================================================================
   EMPTY
   ================================================================ */
.empty-hint {
  padding: 60px 20px;
  text-align: center;
}

.empty-tip {
  font-size: 12px;
  color: #c0c4cc;
  margin-top: 8px;
}

/* ================================================================
   TRANSITIONS
   ================================================================ */
.stock-list-enter-active {
  transition: all 0.5s cubic-bezier(0.4, 0, 0.2, 1);
}

.stock-list-leave-active {
  transition: all 0.3s ease;
}

.stock-list-enter-from {
  opacity: 0;
  transform: translateX(-20px);
}

.stock-list-leave-to {
  opacity: 0;
  transform: translateX(20px);
}

.stock-list-move {
  transition: transform 0.4s ease;
}

/* ================================================================
   RESPONSIVE
   ================================================================ */
@media (min-width: 1800px) {
  .stock-name { font-size: 14px; }
  .change-row { font-size: 14px; }
  .price-val { font-size: 14px; }
  .stock-row { padding: 12px 20px; }
  .rank-badge { width: 30px; height: 30px; font-size: 13px; }
}

@media (max-width: 1400px) {
  .col-concepts { display: none; }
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
  .stock-row { padding: 8px 12px; }
  .col-price { width: 56px; }
  .col-change { width: 68px; }
}
</style>
