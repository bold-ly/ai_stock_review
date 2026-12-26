<template>
  <div class="flash-news-page">
    <header class="page-header">
      <div class="title-group">
        <h1 class="page-title">快讯要闻</h1>
        <p class="page-sub">按数据源分列，互不影响</p>
      </div>
      <div class="header-right">
        <span class="page-hint" v-if="pageHint">{{ pageHint }}</span>
        <span class="snapshot-flag num" v-if="latestOkAt">最新更新 {{ fmtClock(latestOkAt) }}</span>
      </div>
    </header>

    <div class="toolbar">
      <div class="search-box" :class="{ 'has-value': !!keyword }">
        <input
          v-model="keyword"
          type="text"
          placeholder="搜索全部快讯关键词 / 个股"
          aria-label="搜索快讯"
        />
        <button type="button" class="clear-btn" title="清空" @click="keyword = ''">×</button>
      </div>

      <div class="segmented" role="group" aria-label="时间窗">
        <button
          v-for="opt in timeOptions"
          :key="opt.value"
          type="button"
          :class="{ active: timeWindow === opt.value }"
          @click="timeWindow = opt.value"
        >{{ opt.label }}</button>
      </div>

      <span class="toolbar-label">视图</span>
      <div class="segmented" role="group" aria-label="视图模式">
        <button
          v-for="opt in viewOptions"
          :key="opt.value"
          type="button"
          :class="{ active: !focusSource && viewMode === opt.value }"
          @click="switchView(opt.value)"
        >{{ opt.label }}</button>
      </div>

      <div class="toolbar-spacer"></div>
      <div class="source-chips">
        <button
          v-for="col in columns"
          :key="col.id"
          type="button"
          class="chip"
          :class="hiddenSources.has(col.id) ? 'off' : 'on'"
          @click="toggleSource(col.id)"
        >
          <span class="dot" :style="{ background: sourceColor(col.id) }"></span>
          {{ col.name }}
        </button>
      </div>
    </div>

    <div class="status-strip">
      <span class="status-strip-title">源状态</span>
      <span class="status-pill">
        <span class="st-dot"></span>
        <b>{{ okCount }}/{{ columns.length }} 正常</b>
        <template v-if="latestOkAt"> · 最新 {{ relTime(latestOkAt) }}更新</template>
      </span>
      <span
        v-for="col in columns"
        :key="`st-${col.id}`"
        class="status-pill"
        :class="columnStatus(col).cls"
        :title="[col.last_ok_at, col.last_error].filter(Boolean).join(' · ')"
      >
        <span class="dot" :style="{ background: sourceColor(col.id) }"></span>
        {{ col.name }}
        <b v-if="columnStatus(col).cls">{{ columnStatus(col).label }}</b>
      </span>
    </div>

    <div class="result-note num">
      显示 {{ totalDisplayed }} 条快讯 · {{ visibleColumns.length }} 个源
      <template v-if="keyword"> · 关键词「{{ keyword }}」</template>
      <template v-if="timeWindow === 'today'"> · 今日</template>
      <template v-else-if="timeWindow === '1h'"> · 近1小时</template>
    </div>

    <div class="board-wrap">
      <div class="board" :class="focusSource ? 'v1' : viewMode">
        <section
          v-for="col in visibleColumns"
          :key="col.id"
          class="source-col"
          :data-source="col.id"
        >
          <div class="col-head">
            <div class="col-title-row">
              <div class="col-name-wrap">
                <span class="dot" :style="{ background: sourceColor(col.id) }"></span>
                <span class="col-name">{{ col.name }}</span>
                <span v-if="col.badge" class="col-badge">
                  {{ col.badge === '热榜' ? '热榜 · 非实时' : col.badge }}
                </span>
              </div>
              <span class="col-count num">{{ displayItems(col).length }} / {{ (col.items || []).length }}</span>
            </div>
            <div class="col-meta">
              <span class="col-status" :class="columnStatus(col).cls">
                <span class="st-dot"></span>
                {{ columnStatus(col).label }}
                <template v-if="col.last_ok_at"> · {{ relTime(col.last_ok_at) }}更新</template>
              </span>
              <span class="col-actions">
                <button
                  type="button"
                  class="link-btn"
                  @click="toggleFocus(col.id)"
                >{{ focusSource === col.id ? '返回多列' : '聚焦' }}</button>
              </span>
            </div>
          </div>

          <div class="col-body">
            <div v-if="!displayItems(col).length" class="col-empty">
              {{ emptyText(col, keyword, timeWindow) }}
            </div>
            <article
              v-for="(item, idx) in displayItems(col)"
              :key="item.id || `${col.id}-${idx}`"
              class="news-item"
              :class="{ fresh: isFreshTime(item.publish_time) && !keyword && timeWindow === 'all' }"
            >
              <div class="item-top">
                <div class="item-time num">
                  {{ fmtClock(item.publish_time) }}
                  <span class="rel">{{ relTime(item.publish_time) }}</span>
                  <span v-if="isFreshTime(item.publish_time) && !keyword" class="new-tag">新</span>
                </div>
              </div>
              <div
                class="item-main clamped"
                v-html="highlight(item.text, keyword)"
                @click="openDetail(col, item)"
              ></div>
              <div v-if="item.dedup" class="item-dedup">{{ item.dedup }}</div>
              <div class="item-foot">
                <div class="item-stocks">
                  <template v-for="(stk, sIdx) in (item.stocks || []).slice(0, 4)" :key="sIdx">
                    <button
                      v-if="diagnosisCode(stk)"
                      type="button"
                      class="stock-tag"
                      @click.stop="openStockDiagnosis?.(diagnosisCode(stk), stockLabel(stk))"
                    >{{ stockLabel(stk) }}</button>
                    <span v-else class="stock-tag static">{{ stockLabel(stk) }}</span>
                  </template>
                </div>
                <div class="item-links">
                  <a
                    v-if="item.url"
                    :href="item.url"
                    class="link-btn small"
                    target="_blank"
                    rel="noopener noreferrer"
                  >原文</a>
                  <button type="button" class="link-btn small" @click="openDetail(col, item)">详情</button>
                </div>
              </div>
            </article>
          </div>
        </section>
      </div>
    </div>

    <teleport to="body">
      <div v-if="detail" class="fn-overlay" @click.self="closeDetail">
        <div class="fn-dialog" role="dialog" aria-modal="true">
          <div class="dialog-head">
            <div class="dialog-title">
              <span class="dot" :style="{ background: sourceColor(detail.col.id) }"></span>
              <span>{{ detail.col.name }}{{ detail.col.badge === '热榜' ? ' · 热榜（非实时）' : '' }}</span>
            </div>
            <button type="button" class="dialog-close" title="关闭" @click="closeDetail">×</button>
          </div>
          <div class="dialog-body">
            <div class="dialog-meta num">
              {{ fmtClock(detail.item.publish_time) }} · {{ relTime(detail.item.publish_time) }}
              <template v-if="detail.item.dedup"> · {{ detail.item.dedup }}</template>
            </div>
            <div class="dialog-text">{{ detail.item.text }}</div>
            <div class="dialog-foot">
              <template v-for="(stk, sIdx) in (detail.item.stocks || [])" :key="sIdx">
                <button
                  v-if="diagnosisCode(stk)"
                  type="button"
                  class="stock-tag"
                  @click="openStockDiagnosis?.(diagnosisCode(stk), stockLabel(stk))"
                >{{ stockLabel(stk) }}</button>
                <span v-else class="stock-tag static">{{ stockLabel(stk) }}</span>
              </template>
              <a
                v-if="detail.item.url"
                :href="detail.item.url"
                class="btn primary"
                target="_blank"
                rel="noopener noreferrer"
              >打开原文</a>
            </div>
          </div>
        </div>
      </div>
    </teleport>
  </div>
</template>

<script setup>
import { ref, computed, inject, onMounted, onUnmounted } from 'vue'
import { getFlashNewsBoard } from '@/api/flashNews'
import { useAutoRefresh } from '@/composables/useAutoRefresh'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const SOURCE_COLORS = {
  jin10: '#4ea8ff',
  cls: '#2dd4bf',
  wscn: '#34d399',
  sina: '#f87171',
  xueqiu: '#a3e635',
  kr36: '#93c5fd',
}

const FALLBACK_COLUMNS = [
  { id: 'jin10', name: '金十数据', badge: '', status: 'empty', items: [] },
  { id: 'cls', name: '财联社', badge: '', status: 'empty', items: [] },
  { id: 'wscn', name: '华尔街见闻', badge: '', status: 'empty', items: [] },
  { id: 'sina', name: '新浪财经', badge: '', status: 'empty', items: [] },
  { id: 'xueqiu', name: '雪球', badge: '', status: 'empty', items: [] },
  { id: 'kr36', name: '36氪', badge: '热榜', status: 'empty', items: [] },
]

const timeOptions = [
  { label: '全部', value: 'all' },
  { label: '今日', value: 'today' },
  { label: '近1小时', value: '1h' },
]
const viewOptions = [
  { label: '3列宽版', value: 'v3' },
  { label: '6列全览', value: 'v6' },
  { label: '单源聚焦', value: 'v1' },
]

const columns = ref(FALLBACK_COLUMNS.map((c) => ({ ...c })))
const pageHint = ref('')
const keyword = ref('')
const timeWindow = ref('all')
const viewMode = ref('v3')
const hiddenSources = ref(new Set())
const focusSource = ref('')
const nowMs = ref(Date.now())
const detail = ref(null)
let boardFingerprint = ''

function sourceColor(id) {
  return SOURCE_COLORS[id] || 'var(--dash-link)'
}

function parseTime(value) {
  if (!value) return null
  const d = new Date(String(value).replace(' ', 'T'))
  return Number.isNaN(d.getTime()) ? null : d
}

function relTime(value) {
  const d = parseTime(value)
  if (!d) return ''
  const diff = Math.max(0, (nowMs.value - d.getTime()) / 60000)
  if (diff < 1) return '刚刚'
  if (diff < 60) return `${Math.round(diff)}分钟前`
  if (diff < 1440) return `${Math.floor(diff / 60)}小时前`
  return `${Math.floor(diff / 1440)}天前`
}

function fmtClock(value) {
  if (!value) return ''
  const text = String(value).replace('T', ' ')
  return text.length >= 19 ? text.slice(5, 19) : (text.length >= 16 ? text.slice(5, 16) : text)
}

function escapeHtml(value) {
  return String(value || '').replace(/[&<>"']/g, (c) => ({
    '&': '&amp;',
    '<': '&lt;',
    '>': '&gt;',
    '"': '&quot;',
    "'": '&#39;',
  }[c]))
}

function highlight(text, kw) {
  const safe = escapeHtml(text)
  const term = String(kw || '').trim()
  if (!term) return safe
  const escaped = escapeHtml(term).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
  return safe.replace(new RegExp(escaped, 'gi'), (m) => `<mark>${m}</mark>`)
}

// P0：标题与正文去重，收敛「无标题」与重复包裹
function normalize(raw) {
  const title = String(raw.title || '').trim()
  const content = String(raw.content || '').trim()
  const noTitle = !title || title === '无标题'
  const plainTitle = title.replace(/^【|】$/g, '').trim()
  let text = content || title
  let dedup = ''
  if (!noTitle) {
    if (
      content &&
      (content.includes(plainTitle) ||
        content.startsWith(title) ||
        title.startsWith(content.slice(0, Math.min(content.length, title.length))))
    ) {
      text = content.length >= title.length ? content : title
      dedup = '已收敛重复标题'
    } else if (!content) {
      text = title
    } else {
      text = `${title}　${content}`
      dedup = '标题与正文合并'
    }
  } else if (!content) {
    text = '（该条正文暂缺，可查看原文）'
  }
  return { ...raw, text, dedup, isNoTitle: noTitle }
}

function inWindow(publishTime) {
  if (timeWindow.value === 'all') return true
  const d = parseTime(publishTime)
  if (!d) return false
  const now = new Date(nowMs.value)
  if (timeWindow.value === 'today') return d.toDateString() === now.toDateString()
  return (now.getTime() - d.getTime()) / 60000 <= 60
}

function matchKeyword(item) {
  const term = String(keyword.value || '').trim().toLowerCase()
  if (!term) return true
  return String(item.text || '').toLowerCase().includes(term) ||
    (item.stocks || []).some((s) => stockLabel(s).toLowerCase().includes(term))
}

function diagnosisCode(stk) {
  const raw = typeof stk === 'string' ? '' : (stk?.code || '')
  const match = String(raw).trim().match(/^(?:(?:sh|sz|bj)?(\d{6}))$/i)
  return match ? match[1] : ''
}

function stockLabel(stk) {
  if (typeof stk === 'string') return stk
  return stk?.name || diagnosisCode(stk) || stk?.code || ''
}

function isFreshTime(value) {
  const d = parseTime(value)
  if (!d) return false
  return (nowMs.value - d.getTime()) / 60000 <= 15
}

function columnStatus(col) {
  const status = col.status
  if (status === 'error') return { cls: 'error', label: '源异常' }
  if (status === 'not_connected') return { cls: 'error', label: '未接入' }
  const rel = relTime(col.last_ok_at)
  const stale = rel.includes('小时') || rel.includes('天')
  if (stale) return { cls: 'stale', label: '延迟' }
  return { cls: '', label: status === 'ok' ? '正常' : '暂无数据' }
}

function emptyText(col, kw, windowKey) {
  if (col.status === 'error') return '该源暂时不可用'
  if (col.status === 'not_connected') return '本期未接入'
  if (kw || windowKey !== 'all') return '当前筛选下无匹配快讯'
  return '暂无快讯'
}

function displayItems(col) {
  return (col.items || [])
    .map(normalize)
    .filter((it) => inWindow(it.publish_time) && matchKeyword(it))
}

const visibleColumns = computed(() =>
  columns.value.filter((c) => !hiddenSources.value.has(c.id) && (!focusSource.value || c.id === focusSource.value))
)

const totalDisplayed = computed(() =>
  visibleColumns.value.reduce((sum, col) => sum + displayItems(col).length, 0)
)

const okCount = computed(() => columns.value.filter((c) => c.status === 'ok').length)

const latestOkAt = computed(() => {
  const times = columns.value.map((c) => c.last_ok_at).filter(Boolean).sort()
  return times.length ? times[times.length - 1] : ''
})

function switchView(mode) {
  viewMode.value = mode
  focusSource.value = ''
}

function toggleSource(id) {
  const next = new Set(hiddenSources.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  hiddenSources.value = next
}

function toggleFocus(id) {
  focusSource.value = focusSource.value === id ? '' : id
}

function openDetail(col, item) {
  detail.value = { col, item }
}

function closeDetail() {
  detail.value = null
}

function onKeydown(e) {
  if (e.key === 'Escape') closeDetail()
}

function markColumnsError() {
  columns.value = FALLBACK_COLUMNS.map((c) => ({ ...c, status: 'error', items: [] }))
}

function boardFingerprintOf(list) {
  return list.map((c) =>
    `${c.id}:${c.status}:${c.last_ok_at || ''}:${(c.items || []).map((i) => i.id || i.publish_time || '').join(',')}`
  ).join('|')
}

async function loadBoard() {
  nowMs.value = Date.now()
  try {
    const res = await getFlashNewsBoard()
    const list = res?.data?.columns
    if (Array.isArray(list) && list.length) {
      const nextFingerprint = boardFingerprintOf(list)
      if (nextFingerprint !== boardFingerprint) {
        columns.value = list
        boardFingerprint = nextFingerprint
      }
      pageHint.value = ''
    } else {
      boardFingerprint = ''
      markColumnsError()
      pageHint.value = '看板暂无数据，列已降级'
    }
  } catch (e) {
    boardFingerprint = ''
    markColumnsError()
    pageHint.value = '接口不可用，六列已降级，不影响其他页面'
  }
}

useAutoRefresh('capital-flash-news', loadBoard, { intervalSeconds: 15 })
onMounted(() => {
  loadBoard()
  window.addEventListener('keydown', onKeydown)
})
onUnmounted(() => {
  window.removeEventListener('keydown', onKeydown)
})
</script>

<style scoped>
.flash-news-page {
  --fn-bg: var(--page-bg-color);
  --fn-panel: var(--dash-metric-bg);
  --fn-panel-2: var(--dash-box-bg);
  --fn-hover: var(--dash-box-hover);
  --fn-border: var(--dash-panel-border-color);
  --fn-border-soft: var(--dash-grid-divider);
  --fn-text: var(--dash-text-label);
  --fn-muted: var(--dash-text-sub);
  --fn-sub: var(--el-text-color-placeholder);
  --fn-link: var(--dash-link);
  --fn-link-bg: var(--dash-tab-hover);
  --fn-rise: var(--color-rise);
  --fn-fall: var(--color-fall);
  --fn-warn: var(--el-color-warning);
  --fn-shadow: var(--dash-panel-shadow);
  --fn-mark: var(--dash-table-sticky-selected-bg);
  --fn-radius: 8px;

  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  padding: 14px 20px 16px;
  box-sizing: border-box;
  font-family: 'Microsoft YaHei', 'PingFang SC', 'Arial', sans-serif;
  color: var(--fn-text);
}

.num { font-variant-numeric: tabular-nums; }

/* 页头 */
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 16px;
  margin-bottom: 12px;
}

.title-group h1 {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  color: var(--fn-text);
}

.page-sub {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--fn-muted);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.page-hint {
  font-size: 12px;
  color: var(--fn-warn);
}

.snapshot-flag {
  font-size: 12px;
  color: var(--fn-muted);
  border: 1px solid var(--fn-border);
  border-radius: 4px;
  padding: 4px 8px;
  background: var(--fn-panel);
}

/* 工具条 */
.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  padding: 10px 14px;
  border: 1px solid var(--fn-border);
  border-radius: var(--fn-radius);
  background: var(--fn-panel);
  margin-bottom: 10px;
}

.search-box {
  position: relative;
  width: 260px;
}

.search-box input {
  width: 100%;
  height: 30px;
  padding: 0 28px 0 10px;
  border: 1px solid var(--fn-border);
  border-radius: 6px;
  background: var(--fn-panel-2);
  color: var(--fn-text);
  font-family: inherit;
  font-size: 12px;
  outline: none;
  box-sizing: border-box;
}

.search-box input:focus {
  border-color: var(--fn-link);
}

.clear-btn {
  position: absolute;
  right: 4px;
  top: 4px;
  width: 22px;
  height: 22px;
  border: none;
  background: transparent;
  color: var(--fn-sub);
  font-size: 15px;
  line-height: 1;
  display: none;
  cursor: pointer;
}

.search-box.has-value .clear-btn { display: block; }

.segmented {
  display: inline-flex;
  border: 1px solid var(--fn-border);
  border-radius: 6px;
  overflow: hidden;
}

.segmented button {
  height: 30px;
  padding: 0 12px;
  border: none;
  border-right: 1px solid var(--fn-border);
  background: var(--fn-panel);
  color: var(--fn-muted);
  font-family: inherit;
  font-size: 12px;
  cursor: pointer;
}

.segmented button:last-child { border-right: none; }
.segmented button:hover { background: var(--fn-hover); }
.segmented button.active {
  background: var(--fn-link-bg);
  color: var(--fn-link);
  font-weight: 600;
}

.toolbar-label {
  font-size: 12px;
  color: var(--fn-sub);
  margin-left: 4px;
}

.toolbar-spacer { flex: 1; }

.source-chips {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  align-items: center;
}

.chip {
  height: 26px;
  padding: 0 8px;
  border: 1px solid var(--fn-border);
  border-radius: 4px;
  background: var(--fn-panel-2);
  color: var(--fn-muted);
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-family: inherit;
  font-size: 12px;
  cursor: pointer;
}

.chip.on {
  color: var(--fn-text);
  background: var(--fn-panel);
}

.chip.off { opacity: 0.45; }

.dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  display: inline-block;
  flex: none;
}

/* 新鲜度状态条 */
.status-strip {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  padding: 8px 14px;
  border: 1px solid var(--fn-border);
  border-radius: var(--fn-radius);
  background: var(--fn-panel);
  margin-bottom: 8px;
}

.status-strip-title {
  font-size: 12px;
  color: var(--fn-sub);
  margin-right: 2px;
}

.status-pill {
  font-size: 12px;
  color: var(--fn-muted);
  border: 1px solid var(--fn-border-soft);
  border-radius: 4px;
  padding: 3px 8px;
  background: var(--fn-panel-2);
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.status-pill .st-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--fn-fall);
}

.status-pill.stale .st-dot { background: var(--fn-warn); }
.status-pill.error .st-dot { background: var(--fn-rise); }
.status-pill b { color: var(--fn-text); font-weight: 600; }

.result-note {
  font-size: 12px;
  color: var(--fn-muted);
  margin-bottom: 8px;
}

/* 看板 */
.board-wrap {
  flex: 1;
  min-height: 0;
  display: flex;
}

.board {
  flex: 1;
  min-height: 0;
  display: grid;
  gap: 12px;
  align-items: stretch;
}

.board.v3 { grid-template-columns: repeat(3, minmax(0, 1fr)); }
.board.v6 { grid-template-columns: repeat(6, minmax(240px, 1fr)); overflow-x: auto; }
.board.v1 { grid-template-columns: minmax(0, 960px); justify-content: center; }

.source-col {
  border: 1px solid var(--fn-border);
  border-radius: var(--fn-radius);
  background: var(--fn-panel);
  box-shadow: var(--fn-shadow);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  min-width: 0;
  height: calc(100vh - 270px);
  min-height: 480px;
}

.col-head {
  padding: 11px 14px 10px;
  border-bottom: 1px solid var(--fn-border);
  background: var(--fn-panel);
}

.col-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.col-name-wrap {
  display: flex;
  align-items: center;
  gap: 7px;
  min-width: 0;
}

.col-name {
  font-size: 14px;
  font-weight: 600;
  white-space: nowrap;
  color: var(--fn-text);
}

.col-badge {
  font-size: 12px;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--fn-link-bg);
  color: var(--fn-link);
  white-space: nowrap;
}

.col-count {
  font-size: 12px;
  color: var(--fn-sub);
  white-space: nowrap;
}

.col-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-top: 6px;
  font-size: 12px;
  color: var(--fn-sub);
}

.col-status {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.col-status .st-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--fn-fall);
}

.col-status.stale .st-dot { background: var(--fn-warn); }
.col-status.error .st-dot { background: var(--fn-rise); }

.link-btn {
  border: none;
  background: transparent;
  color: var(--fn-link);
  padding: 0;
  font-family: inherit;
  font-size: 12px;
  text-decoration: none;
  cursor: pointer;
}

.link-btn:hover { text-decoration: underline; }
.link-btn.small { color: var(--fn-sub); }
.link-btn.small:hover { color: var(--fn-link); }

.col-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 0 12px;
}

.col-empty {
  padding: 32px 8px;
  text-align: center;
  font-size: 12px;
  color: var(--fn-sub);
}

.news-item {
  padding: 10px 4px;
  border-bottom: 1px solid var(--fn-border-soft);
}

.news-item:last-child { border-bottom: none; }

.news-item.fresh {
  background: var(--fn-panel-2);
}

.item-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 5px;
}

.item-time {
  font-size: 12px;
  color: var(--fn-sub);
  display: flex;
  align-items: center;
  gap: 6px;
}

.item-time .rel { color: var(--fn-muted); }

.new-tag {
  font-size: 12px;
  padding: 0 4px;
  border-radius: 3px;
  background: var(--fn-link-bg);
  color: var(--fn-link);
}

.item-main {
  font-size: 13px;
  line-height: 1.55;
  color: var(--fn-text);
  cursor: pointer;
}

.item-main:hover { color: var(--fn-link); }

.item-main.clamped {
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.item-main :deep(mark) {
  background: var(--fn-mark);
  color: inherit;
  border-radius: 2px;
  padding: 0 1px;
}

.item-dedup {
  font-size: 12px;
  color: var(--fn-sub);
  margin-top: 4px;
}

.item-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 7px;
}

.item-stocks {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.stock-tag {
  font-size: 12px;
  padding: 1px 6px;
  border-radius: 4px;
  border: 1px solid var(--fn-border);
  background: var(--fn-panel-2);
  color: var(--fn-rise);
  font-family: inherit;
  cursor: pointer;
}

button.stock-tag:hover { background: var(--fn-hover); }
.stock-tag.static { cursor: default; }

.item-links {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
}

/* 详情弹层 */
.fn-overlay {
  --fn-panel: var(--dash-metric-bg);
  --fn-panel-2: var(--dash-box-bg);
  --fn-border: var(--dash-panel-border-color);
  --fn-border-soft: var(--dash-grid-divider);
  --fn-text: var(--dash-text-label);
  --fn-muted: var(--dash-text-sub);
  --fn-sub: var(--el-text-color-placeholder);
  --fn-link: var(--dash-link);
  --fn-link-bg: var(--dash-tab-hover);
  --fn-rise: var(--color-rise);
  --fn-shadow: var(--dash-panel-shadow);
  --fn-radius: 8px;

  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.55);
  z-index: 2000;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.fn-dialog {
  width: min(680px, 100%);
  max-height: 82vh;
  overflow: auto;
  border: 1px solid var(--fn-border);
  border-radius: var(--fn-radius);
  background: var(--fn-panel);
  box-shadow: var(--fn-shadow);
}

.dialog-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 14px 18px;
  border-bottom: 1px solid var(--fn-border);
}

.dialog-title {
  font-size: 14px;
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--fn-text);
}

.dialog-close {
  border: 1px solid var(--fn-border);
  border-radius: 4px;
  background: var(--fn-panel-2);
  color: var(--fn-muted);
  width: 26px;
  height: 26px;
  line-height: 1;
  cursor: pointer;
}

.dialog-body { padding: 16px 18px; }

.dialog-meta {
  font-size: 12px;
  color: var(--fn-sub);
  margin-bottom: 10px;
}

.dialog-text {
  font-size: 14px;
  line-height: 1.75;
  color: var(--fn-text);
  white-space: pre-wrap;
}

.dialog-foot {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid var(--fn-border-soft);
}

.btn {
  height: 30px;
  padding: 0 12px;
  border: 1px solid var(--fn-border);
  border-radius: 6px;
  background: var(--fn-panel);
  color: var(--fn-text);
  font-family: inherit;
  font-size: 12px;
  text-decoration: none;
  display: inline-flex;
  align-items: center;
  cursor: pointer;
}

.btn.primary {
  margin-left: auto;
  background: var(--fn-link-bg);
  border-color: var(--fn-link);
  color: var(--fn-link);
}

@media (max-width: 1100px) {
  .board.v3 { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
