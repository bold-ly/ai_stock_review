<template>
  <section class="focus-guide-section" aria-label="看盘速览">
    <div class="focus-guide-header">
      <div class="header-left">
        <div class="header-title-group">
          <span class="title-accent"></span>
          <h2 class="section-title">看盘速览</h2>
        </div>
        <div class="flow-steps" aria-label="推荐看盘动线">
          <span class="flow-step">看大盘</span>
          <span class="flow-arrow">→</span>
          <span class="flow-step">看行业</span>
          <span class="flow-arrow">→</span>
          <span class="flow-step">看新闻</span>
          <span class="flow-arrow">→</span>
          <span class="flow-step">看明天</span>
          <span class="flow-arrow">→</span>
          <span class="flow-step">看异动</span>
        </div>
      </div>

      <div class="header-right">
        <CardRefreshControl
          :loading="buttonLoading"
          :status="refreshStatus"
          :updated-at="lastUpdatedAt || updatedAtDisplay"
          title="刷新导览摘要"
          @refresh="handleRefresh"
        />
      </div>
    </div>

    <div class="focus-guide-grid">
      <CardRefreshOverlay :visible="hasLoadedOnce && buttonLoading" />
      <div
        v-for="mod in displayModules"
        :key="mod.id"
        role="link"
        tabindex="0"
        class="guide-card"
        :class="[`tone-${getTone(mod.id)}`, { 'is-locked': !mod.unlocked }]"
        @click="handleCardClick(mod)"
        @keydown.enter.prevent="handleCardClick(mod)"
        @keydown.space.prevent="handleCardClick(mod)"
      >
        <!-- 顶部：图标 + 名称 + 阶段/权限标签 -->
        <div class="card-top">
          <div class="card-title-row">
            <div class="icon-box">
              <el-icon :size="16"><component :is="getIcon(mod.id)" /></el-icon>
            </div>
            <div class="title-stack">
              <span class="mod-title">{{ mod.title }}</span>
              <span class="mod-phase">
                <span class="phase-num tabular">{{ mod.step }}</span>
                <span>{{ mod.phase }}</span>
              </span>
            </div>
          </div>

          <span v-if="!mod.unlocked && mod.requiredVip > 0" class="badge-pill is-vip">
            <el-icon :size="11"><Lock /></el-icon>
            VIP{{ mod.requiredVip }}
          </span>
          <span v-else-if="mod.requiredVip === 0" class="badge-pill is-free">
            全员
          </span>
          <span v-else-if="mod.dataDate" class="badge-pill is-date tabular">
            {{ shortDate(mod.dataDate) }}
          </span>
        </div>

        <!-- 一句看盘指引 -->
        <p class="card-guide">{{ mod.guide }}</p>

        <!-- 摘要内容区 -->
        <div class="card-summary">
          <!-- 未解锁脱敏态 -->
          <div v-if="!mod.unlocked" class="locked-summary">
            <el-icon :size="14" class="locked-icon"><Lock /></el-icon>
            <span class="locked-text">{{ mod.lockedHint || `升级 VIP${mod.requiredVip} 查看完整内容` }}</span>
          </div>

          <!-- 加载中骨架 -->
          <div v-else-if="loading && !hasLoadedOnce" class="summary-skeleton">
            <el-skeleton animated :rows="2" />
          </div>

          <!-- 01 市场分析 -->
          <template v-else-if="mod.id === 'market_analysis' && mod.summary">
            <div class="kpi-mini-grid">
              <div class="kpi-mini">
                <span class="kpi-label">涨停家数</span>
                <span class="kpi-value rise tabular">{{ mod.summary.limitUp }}<small>家</small></span>
              </div>
              <div class="kpi-mini">
                <span class="kpi-label">最高连板</span>
                <span class="kpi-value accent tabular">{{ mod.summary.maxBoard }}<small>板</small></span>
              </div>
              <div class="kpi-mini">
                <span class="kpi-label">资金进攻</span>
                <span
                  class="kpi-value tabular"
                  :class="mod.summary.attackRatio !== null ? (mod.summary.attackRatio >= 50 ? 'rise' : 'fall') : ''"
                >
                  {{ mod.summary.attackRatio !== null ? `${mod.summary.attackRatio}%` : '--' }}
                </span>
              </div>
            </div>
            <div v-if="mod.summary.stocks?.length" class="inline-stock-row">
              <span class="row-prefix">高度龙头</span>
              <button
                type="button"
                class="stock-chip"
                @click.prevent.stop="handleStockClick(mod.summary.stocks[0])"
              >
                {{ mod.summary.stocks[0].name }}
              </button>
            </div>
          </template>

          <!-- 02 行业全景 -->
          <template v-else-if="mod.id === 'industry_panorama' && mod.summary?.topSectors?.length">
            <div class="sector-mini-list">
              <div
                v-for="(sec, idx) in mod.summary.topSectors.slice(0, 2)"
                :key="sec.name"
                class="sector-mini-row"
              >
                <span class="rank-dot" :class="`r-${idx + 1}`">{{ idx + 1 }}</span>
                <span class="sec-name" :title="sec.name">{{ sec.name }}</span>
                <span class="sec-pct tabular" :class="sec.pct >= 0 ? 'rise' : 'fall'">
                  {{ formatSignedPct(sec.pct) }}
                </span>
              </div>
            </div>
            <div v-if="mod.summary.topSectors[0]?.leader" class="inline-sub-note">
              领涨代表：{{ mod.summary.topSectors[0].leader }}
              <span v-if="mod.summary.sectorCount" class="dot-sep">·</span>
              <span v-if="mod.summary.sectorCount" class="tabular">共 {{ mod.summary.sectorCount }} 行业</span>
            </div>
          </template>

          <!-- 03 AI新闻分析 -->
          <template v-else-if="mod.id === 'news_analysis' && mod.summary">
            <div class="ai-meta-row">
              <span v-if="mod.summary.cycleStage" class="cycle-tag">{{ mod.summary.cycleStage }}</span>
              <span class="sentiment-ratio tabular">
                <span class="rise">偏多 {{ mod.summary.positivePct }}%</span>
                <span class="dot-sep">/</span>
                <span class="fall">偏空 {{ mod.summary.negativePct }}%</span>
              </span>
            </div>
            <p class="ai-headline" :title="mod.summary.headline">
              {{ mod.summary.headline || `已完成 ${mod.summary.totalCount} 条新闻 AI 研判` }}
            </p>
          </template>

          <!-- 04 明天炒什么 -->
          <template v-else-if="mod.id === 'hot_tomorrow' && mod.summary?.items?.length">
            <div class="hot-mini-list">
              <div
                v-for="item in mod.summary.items.slice(0, 2)"
                :key="item.rank + '-' + item.title"
                class="hot-mini-row"
              >
                <span class="hot-rank tabular" :class="{ 'is-top': item.rank <= 3 }">{{ item.rank || '·' }}</span>
                <span class="hot-title" :title="item.title">{{ item.title }}</span>
                <span class="hot-heat tabular">{{ item.heat != null ? `${item.heat}万` : '--' }}</span>
              </div>
            </div>
          </template>

          <!-- 05 严重异动监控 -->
          <template v-else-if="mod.id === 'anomaly_monitor' && mod.summary">
            <div class="kpi-mini-grid">
              <div class="kpi-mini">
                <span class="kpi-label">已触发</span>
                <span class="kpi-value tabular" :class="mod.summary.triggeredCount > 0 ? 'rise' : ''">
                  {{ mod.summary.triggeredCount }}<small>只</small>
                </span>
              </div>
              <div class="kpi-mini">
                <span class="kpi-label">临界预警</span>
                <span class="kpi-value warn tabular">{{ mod.summary.warningCount }}<small>只</small></span>
              </div>
              <div class="kpi-mini">
                <span class="kpi-label">监控池</span>
                <span class="kpi-value accent tabular">{{ mod.summary.poolTotal }}<small>只</small></span>
              </div>
            </div>
            <div v-if="mod.summary.stocks?.length" class="inline-stock-row">
              <span class="row-prefix">异动样本</span>
              <div class="stock-chip-group">
                <button
                  v-for="st in mod.summary.stocks.slice(0, 2)"
                  :key="st.code"
                  type="button"
                  class="stock-chip is-alert"
                  :title="`点击查看 ${st.name}（${st.code}）个股详情`"
                  @click.prevent.stop="handleStockClick(st)"
                >
                  {{ st.name }}
                </button>
              </div>
            </div>
          </template>

          <!-- 无数据兜底 -->
          <div v-else class="empty-summary">
            <span>{{ isPreview ? '登录后查看实时汇总摘要' : '暂无缓存摘要，点击进入查看实时数据' }}</span>
          </div>
        </div>

        <!-- 底部操作指引 -->
        <div class="card-footer">
          <span class="footer-meta tabular">
            <template v-if="mod.dataDate && isOldData(mod.dataDate)">
              归档 {{ shortDate(mod.dataDate) }}
            </template>
            <template v-else-if="mod.unlocked && mod.summary">
              点击直达详情
            </template>
            <template v-else-if="!mod.unlocked">
              权限专享
            </template>
          </span>
          <span class="footer-cta">
            {{ mod.unlocked ? mod.cta : '前往解锁' }}
            <span class="cta-arrow">→</span>
          </span>
        </div>
      </div>
    </div>

    <!-- AI 内容合规备注（当展示已解锁 AI 新闻摘要时呈现） -->
    <div v-if="showAiDisclaimer" class="ai-disclaimer-line">
      注：以上 AI 新闻分析摘要由 AI 自动生成，仅供投研参考，不构成任何投资建议。
    </div>
  </section>
</template>

<script setup>
import { ref, computed, inject } from 'vue'
import { useRouter } from 'vue-router'
import {
  TrendCharts,
  DataBoard,
  Cpu,
  Aim,
  WarningFilled,
  Lock,
} from '@element-plus/icons-vue'
import { getDashboardFocusGuide } from '@/api/focusGuide'
import CardRefreshControl from './CardRefreshControl.vue'
import CardRefreshOverlay from './CardRefreshOverlay.vue'
import { useCardRefresh } from '@/composables/useCardRefresh'
import { useTabs } from '@/composables/useTabs'
import { useUserStore } from '@/stores/user'
import { normalizeStockCode } from '@/utils/stockUtils'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false,
  },
})

const router = useRouter()
const { addTab } = useTabs()
const userStore = useUserStore()
const openStockDiagnosis = inject('openStockDiagnosis', null)

const DEFAULT_MODULES = [
  {
    id: 'market_analysis',
    step: '01',
    phase: '看大盘',
    title: '市场分析',
    path: '/market-analysis',
    requiredVip: 1,
    guide: '看清连板高度与席位资金攻防节奏',
    cta: '进入市场分析',
    unlocked: true,
    hasData: false,
    dataDate: '',
    updatedAt: '',
    lockedHint: '',
    summary: null,
  },
  {
    id: 'industry_panorama',
    step: '02',
    phase: '看行业',
    title: '行业全景',
    path: '/industry-panorama',
    requiredVip: 1,
    guide: '追踪 90 个一级行业领涨主线与资金流向',
    cta: '查看行业全景',
    unlocked: true,
    hasData: false,
    dataDate: '',
    updatedAt: '',
    lockedHint: '',
    summary: null,
  },
  {
    id: 'news_analysis',
    step: '03',
    phase: '看新闻',
    title: 'AI新闻分析',
    path: '/news-analysis',
    requiredVip: 2,
    guide: '提炼消息面情绪倾向与 AI 核心主线',
    cta: '查看 AI 研判',
    unlocked: true,
    hasData: false,
    dataDate: '',
    updatedAt: '',
    lockedHint: '',
    summary: null,
  },
  {
    id: 'hot_tomorrow',
    step: '04',
    phase: '看明天',
    title: '明天炒什么',
    path: '/hot-tomorrow',
    requiredVip: 3,
    guide: '追踪次日预期题材与资金催化',
    cta: '查看明日预期',
    unlocked: true,
    hasData: false,
    dataDate: '',
    updatedAt: '',
    lockedHint: '',
    summary: null,
  },
  {
    id: 'anomaly_monitor',
    step: '05',
    phase: '看异动',
    title: '严重异动监控',
    path: '/anomaly-monitor',
    requiredVip: 0,
    guide: '紧盯 10 日偏离红线与监管重点监控池',
    cta: '查看异动监控',
    unlocked: true,
    hasData: false,
    dataDate: '',
    updatedAt: '',
    lockedHint: '',
    summary: null,
  },
]

const loading = ref(false)
const hasLoadedOnce = ref(false)
const serverDate = ref('')
const updatedAt = ref('')
const modules = ref([])

const {
  buttonLoading,
  refreshStatus,
  lastUpdatedAt,
  triggerManualRefresh,
  runExposedRefresh,
} = useCardRefresh({ externalLoading: loading })

const userVip = computed(() =>
  userStore.userInfo?.is_admin ? 99 : Number(userStore.userInfo?.vip_level || 0)
)

const displayModules = computed(() => {
  if (modules.value.length > 0) return modules.value
  return DEFAULT_MODULES.map((m) => ({
    ...m,
    unlocked: props.isPreview ? true : userVip.value >= m.requiredVip,
  }))
})

const updatedAtDisplay = computed(() => {
  if (!updatedAt.value) return ''
  const ts = String(updatedAt.value)
  if (ts.length >= 16) return ts.slice(11, 16)
  return ts
})

const showAiDisclaimer = computed(() =>
  displayModules.value.some((m) => m.id === 'news_analysis' && m.unlocked && m.summary)
)

const ICON_MAP = {
  market_analysis: TrendCharts,
  industry_panorama: DataBoard,
  news_analysis: Cpu,
  hot_tomorrow: Aim,
  anomaly_monitor: WarningFilled,
}

const TONE_MAP = {
  market_analysis: 'blue',
  industry_panorama: 'cyan',
  news_analysis: 'purple',
  hot_tomorrow: 'orange',
  anomaly_monitor: 'red',
}

function getIcon(id) {
  return ICON_MAP[id] || TrendCharts
}

function getTone(id) {
  return TONE_MAP[id] || 'blue'
}

function shortDate(dateStr) {
  if (!dateStr) return ''
  return String(dateStr).slice(5, 10)
}

function isOldData(dateStr) {
  if (!dateStr || !serverDate.value) return false
  return String(dateStr).slice(0, 10) < String(serverDate.value).slice(0, 10)
}

function formatSignedPct(val) {
  const num = Number(val)
  if (!Number.isFinite(num)) return '--'
  return `${num >= 0 ? '+' : ''}${num.toFixed(2)}%`
}

function handleCardClick(mod) {
  if (!mod?.path || props.isPreview) return
  addTab({ path: mod.path, meta: { title: mod.title } })
  router.push(mod.path)
}

function handleStockClick(stock) {
  if (props.isPreview) return
  const code = normalizeStockCode(stock?.code)
  if (!code || typeof openStockDiagnosis !== 'function') return
  openStockDiagnosis(code, stock?.name || '')
}

async function fetchGuide(silent = false) {
  if (props.isPreview) return true
  if (!localStorage.getItem('auth_token')) return true
  if (!silent) {
    loading.value = true
  }
  try {
    const res = await getDashboardFocusGuide()
    if (res?.success && res.data && Array.isArray(res.data.modules)) {
      modules.value = res.data.modules
      updatedAt.value = res.data.updatedAt || ''
      serverDate.value = res.data.serverDate || ''
      hasLoadedOnce.value = true
      return true
    }
    return false
  } catch {
    // 保持上次成功状态，返回 false 让手动刷新感知失败
    return false
  } finally {
    if (!silent) {
      loading.value = false
    }
  }
}

async function handleRefresh() {
  await triggerManualRefresh(() => fetchGuide(false))
}

async function refreshData(silent = false) {
  await runExposedRefresh(silent, (isSilent) => fetchGuide(isSilent))
}

defineExpose({
  refreshData,
})
</script>

<style scoped>
.focus-guide-section {
  margin-bottom: 20px;
  font-family: var(--font-family-sans);
}

.tabular {
  font-variant-numeric: tabular-nums;
}

.focus-guide-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  min-width: 0;
}

.header-title-group {
  display: flex;
  align-items: center;
  gap: 8px;
}

.title-accent {
  width: 4px;
  height: 16px;
  border-radius: 2px;
  background: var(--dash-link);
}

.section-title {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
  color: var(--dash-text-label);
  line-height: 1.2;
}

.flow-steps {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 10px;
  border-radius: 999px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-metric-border);
  font-size: 12px;
  color: var(--dash-text-sub);
}

.flow-step {
  white-space: nowrap;
}

.flow-arrow {
  opacity: 0.45;
  font-size: 11px;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.updated-text {
  font-size: 12px;
  color: var(--dash-text-sub);
}

.refresh-btn {
  border-color: var(--dash-metric-border);
  background: var(--dash-metric-bg);
  color: var(--dash-text-sub);
}

.focus-guide-grid {
  position: relative;
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 12px;
}

.guide-card {
  --tone-color: var(--el-color-primary);
  --tone-soft: var(--el-color-primary-light-9);

  display: flex;
  flex-direction: column;
  min-width: 0;
  padding: 14px 15px 12px;
  border-radius: 10px;
  background: var(--card-bg-color);
  border: 1px solid var(--dash-panel-border-color, var(--dash-metric-border));
  box-shadow: var(--dash-panel-shadow, 0 1px 4px rgba(0, 21, 41, 0.06));
  cursor: pointer;
  transition: transform 0.16s ease, border-color 0.16s ease, box-shadow 0.16s ease;
  position: relative;
  overflow: hidden;
}

.guide-card::before {
  content: '';
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 2.5px;
  background: var(--tone-color);
  opacity: 0.85;
}

.guide-card:hover,
.guide-card:focus-visible {
  transform: translateY(-2px);
  border-color: var(--tone-color);
  box-shadow: 0 8px 20px rgba(0, 0, 0, 0.12);
  outline: none;
}

.guide-card.tone-blue {
  --tone-color: #3b71ff;
  --tone-soft: rgba(59, 113, 255, 0.13);
}

.guide-card.tone-cyan {
  --tone-color: #06b6d4;
  --tone-soft: rgba(6, 182, 212, 0.14);
}

.guide-card.tone-purple {
  --tone-color: #8b5cf6;
  --tone-soft: rgba(139, 92, 246, 0.14);
}

.guide-card.tone-orange {
  --tone-color: #f59e0b;
  --tone-soft: rgba(245, 158, 11, 0.15);
}

.guide-card.tone-red {
  --tone-color: #ef4444;
  --tone-soft: rgba(239, 68, 68, 0.14);
}

.card-top {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 8px;
}

.card-title-row {
  display: flex;
  align-items: center;
  gap: 9px;
  min-width: 0;
}

.icon-box {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: var(--tone-soft);
  color: var(--tone-color);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.title-stack {
  display: flex;
  flex-direction: column;
  min-width: 0;
  gap: 1px;
}

.mod-title {
  font-size: 14.5px;
  font-weight: 700;
  color: var(--dash-text-label);
  line-height: 1.2;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.mod-phase {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: var(--dash-text-sub);
}

.phase-num {
  color: var(--tone-color);
  font-weight: 700;
}

.badge-pill {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 2px 7px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}

.badge-pill.is-vip {
  background: rgba(245, 158, 11, 0.15);
  color: #d97706;
}

.badge-pill.is-free {
  background: rgba(16, 185, 129, 0.14);
  color: #059669;
}

.badge-pill.is-date {
  background: var(--dash-box-bg);
  color: var(--dash-text-sub);
  border: 1px solid var(--dash-metric-border);
}

:global(html.dark) .badge-pill.is-vip {
  color: #fbbf24;
}

:global(html.dark) .badge-pill.is-free {
  color: #34d399;
}

.card-guide {
  margin: 0 0 10px;
  font-size: 12px;
  line-height: 1.45;
  color: var(--dash-text-sub);
  display: -webkit-box;
  -webkit-line-clamp: 1;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.card-summary {
  flex: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 8px;
  padding: 9px 11px;
  border-radius: 8px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-metric-border);
  min-height: 74px;
}

.locked-summary {
  display: flex;
  align-items: center;
  gap: 7px;
  color: var(--dash-text-sub);
  font-size: 12px;
  line-height: 1.45;
}

.locked-icon {
  color: #d97706;
  flex-shrink: 0;
}

:global(html.dark) .locked-icon {
  color: #fbbf24;
}

.empty-summary {
  font-size: 12px;
  color: var(--dash-text-sub);
  text-align: center;
}

.kpi-mini-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
}

.kpi-mini {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.kpi-label {
  font-size: 11px;
  color: var(--dash-text-sub);
  white-space: nowrap;
}

.kpi-value {
  font-size: 14px;
  font-weight: 700;
  color: var(--dash-number);
  line-height: 1.2;
  white-space: nowrap;
}

.kpi-value small {
  font-size: 11px;
  font-weight: 500;
  margin-left: 1px;
  opacity: 0.85;
}

.rise {
  color: #ef4444;
}

.fall {
  color: #10b981;
}

.accent {
  color: var(--dash-link);
}

.warn {
  color: #f59e0b;
}

.inline-stock-row {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  padding-top: 4px;
  border-top: 1px dashed var(--dash-grid-border);
}

.row-prefix {
  font-size: 11px;
  color: var(--dash-text-sub);
  white-space: nowrap;
  flex-shrink: 0;
}

.stock-chip-group {
  display: flex;
  align-items: center;
  gap: 5px;
  min-width: 0;
  overflow: hidden;
}

.stock-chip {
  padding: 1px 7px;
  border-radius: 4px;
  border: 1px solid var(--dash-metric-border);
  background: var(--dash-metric-bg);
  color: var(--dash-link);
  font-family: var(--font-family-sans);
  font-size: 11.5px;
  font-weight: 600;
  line-height: 1.5;
  cursor: pointer;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  transition: border-color 0.15s ease, background 0.15s ease;
}

.stock-chip:hover {
  border-color: var(--dash-link);
  background: var(--dash-box-hover);
}

.stock-chip.is-alert {
  color: #ef4444;
}

.sector-mini-list,
.hot-mini-list {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.sector-mini-row,
.hot-mini-row {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  font-size: 12px;
}

.rank-dot,
.hot-rank {
  width: 16px;
  height: 16px;
  border-radius: 4px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 10.5px;
  font-weight: 700;
  flex-shrink: 0;
  background: var(--dash-tab-hover);
  color: var(--dash-text-sub);
}

.rank-dot.r-1,
.hot-rank.is-top {
  background: rgba(239, 68, 68, 0.15);
  color: #ef4444;
}

.rank-dot.r-2 {
  background: rgba(245, 158, 11, 0.15);
  color: #d97706;
}

.sec-name,
.hot-title {
  flex: 1;
  min-width: 0;
  color: var(--dash-text-label);
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.hot-title {
  font-weight: 500;
}

.sec-pct,
.hot-heat {
  font-weight: 700;
  font-size: 12px;
  white-space: nowrap;
  flex-shrink: 0;
}

.hot-heat {
  color: #f59e0b;
}

.inline-sub-note {
  font-size: 11px;
  color: var(--dash-text-sub);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  padding-top: 4px;
  border-top: 1px dashed var(--dash-grid-border);
}

.dot-sep {
  margin: 0 4px;
  opacity: 0.5;
}

.ai-meta-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  flex-wrap: nowrap;
}

.cycle-tag {
  padding: 1px 6px;
  border-radius: 4px;
  background: rgba(139, 92, 246, 0.15);
  color: #7c3aed;
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

:global(html.dark) .cycle-tag {
  color: #c4b5fd;
}

.sentiment-ratio {
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
  flex-shrink: 0;
}

.ai-headline {
  margin: 0;
  font-size: 11.5px;
  line-height: 1.45;
  color: var(--dash-ai-text);
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.card-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 10px;
  font-size: 11.5px;
}

.footer-meta {
  color: var(--dash-text-sub);
  opacity: 0.85;
  white-space: nowrap;
}

.footer-cta {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  color: var(--tone-color);
  font-weight: 600;
  white-space: nowrap;
}

.cta-arrow {
  transition: transform 0.15s ease;
}

.guide-card:hover .cta-arrow {
  transform: translateX(3px);
}

.ai-disclaimer-line {
  margin-top: 8px;
  font-size: 11.5px;
  line-height: 1.45;
  color: var(--dash-text-sub);
  opacity: 0.85;
}

.summary-skeleton :deep(.el-skeleton__item) {
  height: 12px;
  margin-top: 6px;
}

/* 响应式 */
@media (max-width: 1480px) {
  .focus-guide-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 980px) {
  .focus-guide-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .flow-steps {
    display: none;
  }
}

@media (max-width: 620px) {
  .focus-guide-grid {
    grid-template-columns: 1fr;
  }
}
</style>
