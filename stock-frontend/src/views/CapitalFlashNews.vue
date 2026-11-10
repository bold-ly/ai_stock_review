<template>
  <div class="flash-news-page">
    <header class="page-header">
      <div>
        <h1 class="page-title">快讯要闻</h1>
        <p class="page-sub">按数据源分列，互不影响</p>
      </div>
      <span class="page-hint" v-if="pageHint">{{ pageHint }}</span>
    </header>

    <div class="board-scroll">
      <section
        v-for="col in columns"
        :key="col.id"
        class="source-col"
        :data-source="col.id"
      >
        <div class="col-head">
          <div class="col-title-row">
            <span class="col-name">{{ col.name }}</span>
            <span v-if="col.badge" class="col-badge">{{ col.badge }}</span>
          </div>
          <span class="col-status" :class="'st-' + col.status">{{ statusText(col.status) }}</span>
        </div>
        <div class="col-body">
          <div v-if="!col.items || col.items.length === 0" class="col-empty">
            {{ emptyText(col.status) }}
          </div>
          <article
            v-for="item in col.items"
            :key="item.id || item.title"
            class="news-item"
            :class="{ clickable: !!item.url }"
            @click="openUrl(item.url)"
          >
            <div class="item-time">{{ formatTime(item.publish_time) }}</div>
            <div class="item-title">{{ item.title || item.content }}</div>
            <div v-if="item.title && item.content && item.content !== item.title" class="item-content">
              {{ item.content }}
            </div>
            <div v-if="item.stocks && item.stocks.length" class="item-stocks">
              <span v-for="(stk, idx) in item.stocks.slice(0, 4)" :key="idx" class="stock-tag">
                {{ stockLabel(stk) }}
              </span>
            </div>
          </article>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { getFlashNewsBoard } from '@/api/flashNews'
import { useAutoRefresh } from '@/composables/useAutoRefresh'

const FALLBACK_COLUMNS = [
  { id: 'jin10', name: '金十数据', badge: '', status: 'empty', items: [] },
  { id: 'cls', name: '财联社', badge: '', status: 'empty', items: [] },
  { id: 'wscn', name: '华尔街见闻', badge: '', status: 'empty', items: [] },
  { id: 'sina', name: '新浪财经', badge: '', status: 'empty', items: [] },
  { id: 'xueqiu', name: '雪球', badge: '', status: 'not_connected', items: [] },
  { id: 'kr36', name: '36氪', badge: '热榜', status: 'empty', items: [] },
]

const columns = ref(FALLBACK_COLUMNS.map((c) => ({ ...c })))
const pageHint = ref('')

function statusText(status) {
  const map = {
    ok: '正常',
    empty: '暂无数据',
    error: '源异常',
    not_connected: '源未接入',
    updating: '更新中',
  }
  return map[status] || '暂无数据'
}

function emptyText(status) {
  if (status === 'not_connected') return '本期未接入'
  if (status === 'error') return '该源暂时不可用'
  return '暂无快讯'
}

function formatTime(value) {
  if (!value) return ''
  const text = String(value).replace('T', ' ')
  return text.length >= 16 ? text.slice(5, 16) : text
}

function stockLabel(stk) {
  if (typeof stk === 'string') return stk
  return stk?.name || stk?.code || ''
}

function openUrl(url) {
  if (!url) return
  window.open(url, '_blank')
}

function markColumnsError() {
  columns.value = FALLBACK_COLUMNS.map((c) => ({
    ...c,
    status: c.id === 'xueqiu' ? 'not_connected' : 'error',
    items: [],
  }))
}

async function loadBoard() {
  try {
    const res = await getFlashNewsBoard()
    const list = res?.data?.columns
    if (Array.isArray(list) && list.length) {
      columns.value = list
      pageHint.value = ''
    } else {
      markColumnsError()
      pageHint.value = '看板暂无数据，列已降级'
    }
  } catch (e) {
    markColumnsError()
    pageHint.value = '接口不可用，六列已降级，不影响其他页面'
  }
}

useAutoRefresh('capital-flash-news', loadBoard)
onMounted(() => {
  loadBoard()
})
</script>

<style scoped>
.flash-news-page {
  height: 100%;
  display: flex;
  flex-direction: column;
  min-height: 0;
  padding: 12px 16px 16px;
  box-sizing: border-box;
}

.page-header {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  margin-bottom: 12px;
  gap: 12px;
}

.page-title {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.page-sub {
  margin: 4px 0 0;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.page-hint {
  font-size: 12px;
  color: var(--el-color-warning);
}

.board-scroll {
  flex: 1;
  min-height: 0;
  display: flex;
  gap: 10px;
  overflow-x: auto;
}

.source-col {
  flex: 1 0 240px;
  max-width: 320px;
  min-width: 220px;
  display: flex;
  flex-direction: column;
  min-height: 0;
  border-radius: 10px;
  background: var(--el-bg-color-overlay);
  border: 1px solid var(--el-border-color-lighter);
  overflow: hidden;
}

.col-head {
  padding: 10px 12px 8px;
  border-bottom: 1px solid var(--el-border-color-extra-light);
}

.col-title-row {
  display: flex;
  align-items: center;
  gap: 6px;
}

.col-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--el-text-color-primary);
}

.col-badge {
  font-size: 10px;
  padding: 1px 6px;
  border-radius: 8px;
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
}

.col-status {
  display: inline-block;
  margin-top: 4px;
  font-size: 11px;
  color: var(--el-text-color-secondary);
}

.st-ok { color: var(--el-color-success); }
.st-error { color: var(--el-color-danger); }
.st-not_connected { color: var(--el-text-color-placeholder); }
.st-empty { color: var(--el-text-color-secondary); }

.source-col[data-source='jin10'] .col-head { border-top: 3px solid #3b82f6; }
.source-col[data-source='cls'] .col-head { border-top: 3px solid #0d9488; }
.source-col[data-source='wscn'] .col-head { border-top: 3px solid #16a34a; }
.source-col[data-source='sina'] .col-head { border-top: 3px solid #dc2626; }
.source-col[data-source='xueqiu'] .col-head { border-top: 3px solid #65a30d; }
.source-col[data-source='kr36'] .col-head { border-top: 3px solid #1d4ed8; }

.col-body {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 8px;
}

.col-empty {
  padding: 24px 8px;
  text-align: center;
  font-size: 12px;
  color: var(--el-text-color-placeholder);
}

.news-item {
  padding: 8px 6px;
  border-bottom: 1px solid var(--el-border-color-extra-light);
}

.news-item.clickable {
  cursor: pointer;
}

.news-item.clickable:hover {
  background: var(--el-fill-color-light);
}

.item-time {
  font-size: 11px;
  color: var(--el-text-color-secondary);
  margin-bottom: 4px;
}

.item-title {
  font-size: 13px;
  line-height: 1.45;
  color: var(--el-text-color-primary);
}

.item-content {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.45;
  color: var(--el-text-color-regular);
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.item-stocks {
  margin-top: 6px;
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.stock-tag {
  font-size: 11px;
  padding: 0 6px;
  border-radius: 4px;
  background: var(--el-fill-color);
  color: $color-rise;
}
</style>
