<template>
  <teleport to="body">
    <transition name="cmd-fade">
      <div
        v-if="visible"
        class="cmd-backdrop"
        role="dialog"
        aria-modal="true"
        aria-label="全局快速搜索"
        @click.self="close"
      >
        <div class="cmd-panel" @keydown.stop="handleKeydown">
          <!-- 搜索输入栏 -->
          <div class="cmd-input-row">
            <el-icon class="cmd-search-icon" :size="18"><Search /></el-icon>
            <input
              ref="inputRef"
              v-model="keyword"
              type="text"
              class="cmd-input"
              placeholder="搜索股票代码/名称/拼音、概念题材或功能页面..."
              autocomplete="off"
              spellcheck="false"
            />
            <span v-if="searching" class="cmd-status-chip">检索中...</span>
            <button v-else-if="keyword" type="button" class="cmd-clear-btn" @click="keyword = ''">
              清空
            </button>
            <kbd class="cmd-esc-kbd" @click="close">ESC</kbd>
          </div>

          <!-- 结果列表 -->
          <div ref="listRef" class="cmd-body">
            <!-- 空输入：最近查看 + 快捷菜单 -->
            <template v-if="!trimmedKeyword">
              <div v-if="recentStocks.length" class="cmd-group">
                <div class="cmd-group-title">最近查看个股</div>
                <div
                  v-for="(item, idx) in recentStocks"
                  :key="`recent-${item.code}`"
                  class="cmd-item"
                  :class="{ active: activeIndex === idx }"
                  @mouseenter="activeIndex = idx"
                  @click="executeFlatItem(flatItems[idx])"
                >
                  <div class="cmd-item-left">
                    <span class="cmd-badge cmd-badge-stock">个股</span>
                    <span class="cmd-item-title">{{ item.name || item.code }}</span>
                    <span class="cmd-item-code tabular">{{ item.code }}</span>
                  </div>
                  <div class="cmd-item-right">
                    <button
                      type="button"
                      class="cmd-star-btn"
                      :class="{ starred: watchlistStore.has(item.code) }"
                      :title="watchlistStore.has(item.code) ? '移出自选' : '加入自选'"
                      @click.stop="toggleStockWatchlist(item.code, item.name)"
                    >
                      {{ watchlistStore.has(item.code) ? '★' : '☆' }}
                    </button>
                    <span class="cmd-enter-hint">详情 ↵</span>
                  </div>
                </div>
              </div>

              <div v-if="quickRoutes.length" class="cmd-group">
                <div class="cmd-group-title">快捷功能入口</div>
                <div
                  v-for="(item, idx) in quickRoutes"
                  :key="`quick-${item.path}`"
                  class="cmd-item"
                  :class="{ active: activeIndex === recentStocks.length + idx }"
                  @mouseenter="activeIndex = recentStocks.length + idx"
                  @click="executeFlatItem(flatItems[recentStocks.length + idx])"
                >
                  <div class="cmd-item-left">
                    <span class="cmd-badge cmd-badge-page">页面</span>
                    <span class="cmd-item-title">{{ item.label }}</span>
                    <span v-if="item.category" class="cmd-item-sub">{{ item.category }}</span>
                  </div>
                  <div class="cmd-item-right">
                    <span v-if="isRouteLocked(item.path)" class="cmd-vip-pill">
                      VIP{{ routeVipMap[item.path] }}
                    </span>
                    <span class="cmd-enter-hint">跳转 ↵</span>
                  </div>
                </div>
              </div>
            </template>

            <!-- 有输入：股票 + 概念题材 + 功能页面 -->
            <template v-else>
              <div v-if="matchedStocks.length" class="cmd-group">
                <div class="cmd-group-title">个股直达（打开个股详情）</div>
                <div
                  v-for="(stock, idx) in matchedStocks"
                  :key="`stock-${stock.code}`"
                  class="cmd-item"
                  :class="{ active: activeIndex === idx }"
                  @mouseenter="activeIndex = idx"
                  @click="executeFlatItem(flatItems[idx])"
                >
                  <div class="cmd-item-left">
                    <span class="cmd-badge cmd-badge-stock">个股</span>
                    <span class="cmd-item-title">{{ stock.name }}</span>
                    <span class="cmd-item-code tabular">{{ stock.code }}</span>
                  </div>
                  <div class="cmd-item-right">
                    <span v-if="stock.price" class="cmd-quote tabular" :class="quoteClass(stock.changePct)">
                      {{ Number(stock.price).toFixed(2) }}
                      ({{ Number(stock.changePct) > 0 ? '+' : '' }}{{ Number(stock.changePct || 0).toFixed(2) }}%)
                    </span>
                    <button
                      type="button"
                      class="cmd-star-btn"
                      :class="{ starred: watchlistStore.has(stock.code) }"
                      :title="watchlistStore.has(stock.code) ? '移出自选' : '加入自选'"
                      @click.stop="toggleStockWatchlist(stock.code, stock.name)"
                    >
                      {{ watchlistStore.has(stock.code) ? '★' : '☆' }}
                    </button>
                  </div>
                </div>
              </div>

              <div v-if="matchedConcepts.length" class="cmd-group">
                <div class="cmd-group-title">概念题材（直达题材搜索）</div>
                <div
                  v-for="(concept, idx) in matchedConcepts"
                  :key="`concept-${concept}`"
                  class="cmd-item"
                  :class="{ active: activeIndex === matchedStocks.length + idx }"
                  @mouseenter="activeIndex = matchedStocks.length + idx"
                  @click="executeFlatItem(flatItems[matchedStocks.length + idx])"
                >
                  <div class="cmd-item-left">
                    <span class="cmd-badge cmd-badge-theme">题材</span>
                    <span class="cmd-item-title">{{ concept }}</span>
                  </div>
                  <div class="cmd-item-right">
                    <span class="cmd-enter-hint">查成分股 ↵</span>
                  </div>
                </div>
              </div>

              <div v-if="matchedRoutes.length" class="cmd-group">
                <div class="cmd-group-title">功能页面</div>
                <div
                  v-for="(routeItem, idx) in matchedRoutes"
                  :key="`route-${routeItem.path}`"
                  class="cmd-item"
                  :class="{ active: activeIndex === matchedStocks.length + matchedConcepts.length + idx }"
                  @mouseenter="activeIndex = matchedStocks.length + matchedConcepts.length + idx"
                  @click="executeFlatItem(flatItems[matchedStocks.length + matchedConcepts.length + idx])"
                >
                  <div class="cmd-item-left">
                    <span class="cmd-badge cmd-badge-page">页面</span>
                    <span class="cmd-item-title">{{ routeItem.label }}</span>
                    <span v-if="routeItem.category" class="cmd-item-sub">{{ routeItem.category }}</span>
                  </div>
                  <div class="cmd-item-right">
                    <span v-if="isRouteLocked(routeItem.path)" class="cmd-vip-pill">
                      VIP{{ routeVipMap[routeItem.path] }}
                    </span>
                    <span class="cmd-enter-hint">跳转 ↵</span>
                  </div>
                </div>
              </div>

              <div v-if="!searching && !flatItems.length" class="cmd-empty">
                未找到与“{{ trimmedKeyword }}”相关的股票、题材或页面
              </div>
            </template>
          </div>

          <!-- 底部键盘提示 -->
          <div class="cmd-footer">
            <span><kbd>↑</kbd> <kbd>↓</kbd> 选择</span>
            <span><kbd>Enter</kbd> 确认</span>
            <span><kbd>Ctrl</kbd>+<kbd>K</kbd> 唤起</span>
            <span><kbd>Esc</kbd> 关闭</span>
          </div>
        </div>
      </div>
    </transition>
  </teleport>
</template>

<script setup>
import { computed, inject, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Search } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { searchWatchlistStocks } from '@/api/watchlist'
import { getConceptSuggest } from '@/api/themeSearch'
import { useMenu } from '@/composables/useMenu'
import { useTabs } from '@/composables/useTabs'
import { useRecentStocks } from '@/composables/useRecentStocks'
import { useUserStore } from '@/stores/user'
import { useWatchlistStore } from '@/stores/watchlist'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
})
const emit = defineEmits(['update:modelValue'])

const router = useRouter()
const userStore = useUserStore()
const watchlistStore = useWatchlistStore()
const { allMenuItems, favoriteItems } = useMenu()
const { addTab } = useTabs()
const { recentStocks } = useRecentStocks()
const openStockDiagnosis = inject('openStockDiagnosis', null)

const visible = computed({
  get: () => props.modelValue,
  set: (v) => emit('update:modelValue', v),
})

const keyword = ref('')
const trimmedKeyword = computed(() => keyword.value.trim())
const inputRef = ref(null)
const listRef = ref(null)
const activeIndex = ref(0)
const searching = ref(false)
const matchedStocks = ref([])
const matchedConcepts = ref([])

let debounceTimer = null
let searchSeq = 0

const routeVipMap = computed(() => {
  const map = {}
  router.getRoutes().forEach((r) => {
    map[r.path] = r.meta?.requiredVip || 0
  })
  return map
})

function isRouteLocked(path) {
  const reqVip = routeVipMap.value[path] || 0
  const userVip = userStore.userInfo?.is_admin ? 99 : (userStore.userInfo?.vip_level || 0)
  return userVip < reqVip
}

const searchableRoutes = computed(() => {
  const extras = [
    { path: '/member-center', label: '会员中心', category: '用户' },
    { path: '/profile', label: '个人中心', category: '用户' },
  ]
  const seen = new Set()
  const list = []
  for (const item of [...allMenuItems.value, ...extras]) {
    if (!item?.path || seen.has(item.path)) continue
    seen.add(item.path)
    list.push(item)
  }
  return list
})

const quickRoutes = computed(() => {
  if (favoriteItems.value.length) return favoriteItems.value.slice(0, 6)
  return searchableRoutes.value.slice(0, 6)
})

const matchedRoutes = computed(() => {
  const q = trimmedKeyword.value.toLowerCase()
  if (!q) return []
  return searchableRoutes.value
    .filter((item) => {
      const label = String(item.label || '').toLowerCase()
      const cat = String(item.category || '').toLowerCase()
      const path = String(item.path || '').toLowerCase()
      return label.includes(q) || cat.includes(q) || path.includes(q)
    })
    .slice(0, 8)
})

const flatItems = computed(() => {
  if (!trimmedKeyword.value) {
    return [
      ...recentStocks.value.map((s) => ({ type: 'stock', payload: s })),
      ...quickRoutes.value.map((r) => ({ type: 'route', payload: r })),
    ]
  }
  return [
    ...matchedStocks.value.map((s) => ({ type: 'stock', payload: s })),
    ...matchedConcepts.value.map((c) => ({ type: 'concept', payload: c })),
    ...matchedRoutes.value.map((r) => ({ type: 'route', payload: r })),
  ]
})

function quoteClass(changePct) {
  const v = Number(changePct || 0)
  if (v > 0) return 'is-rise'
  if (v < 0) return 'is-fall'
  return ''
}

function close() {
  visible.value = false
}

function executeFlatItem(entry) {
  if (!entry) return
  if (entry.type === 'stock') {
    const list = matchedStocks.value.length ? matchedStocks.value : recentStocks.value
    close()
    openStockDiagnosis?.(entry.payload.code, entry.payload.name, list)
    return
  }
  if (entry.type === 'concept') {
    close()
    // 勿在此处前置 addTab：避免 useTabs 的 watch(activeTab) 并发 push 无 query 路径覆盖 keyword
    router.push({ path: '/theme-search', query: { keyword: entry.payload } })
    return
  }
  if (entry.type === 'route') {
    const { path, label } = entry.payload
    close()
    addTab({ path, meta: { title: label } })
    router.push(path)
  }
}

async function toggleStockWatchlist(code, name) {
  const res = await watchlistStore.toggle(code, name)
  if (res.success) {
    ElMessage.success(res.inWatchlist ? '已加入自选' : '已移出自选')
  }
}

function handleKeydown(e) {
  if (e.key === 'Escape') {
    e.preventDefault()
    close()
    return
  }
  if (!flatItems.value.length) return
  if (e.key === 'ArrowDown') {
    e.preventDefault()
    activeIndex.value = (activeIndex.value + 1) % flatItems.value.length
    scrollActiveIntoView()
  } else if (e.key === 'ArrowUp') {
    e.preventDefault()
    activeIndex.value = (activeIndex.value - 1 + flatItems.value.length) % flatItems.value.length
    scrollActiveIntoView()
  } else if (e.key === 'Enter') {
    e.preventDefault()
    executeFlatItem(flatItems.value[activeIndex.value])
  }
}

function scrollActiveIntoView() {
  nextTick(() => {
    const el = listRef.value?.querySelector('.cmd-item.active')
    el?.scrollIntoView({ block: 'nearest' })
  })
}

watch(trimmedKeyword, (q) => {
  activeIndex.value = 0
  if (debounceTimer) clearTimeout(debounceTimer)
  if (!q) {
    matchedStocks.value = []
    matchedConcepts.value = []
    searching.value = false
    return
  }
  const currentSeq = ++searchSeq
  searching.value = true
  debounceTimer = setTimeout(async () => {
    try {
      const [stockRes, conceptRes] = await Promise.allSettled([
        searchWatchlistStocks(q),
        getConceptSuggest(q, 6),
      ])
      if (currentSeq !== searchSeq) return
      matchedStocks.value =
        stockRes.status === 'fulfilled' && stockRes.value?.success && Array.isArray(stockRes.value.data)
          ? stockRes.value.data.slice(0, 8)
          : []
      matchedConcepts.value =
        conceptRes.status === 'fulfilled' && conceptRes.value?.success && Array.isArray(conceptRes.value.data)
          ? conceptRes.value.data.slice(0, 6)
          : []
    } finally {
      if (currentSeq === searchSeq) searching.value = false
    }
  }, 180)
})

watch(visible, async (open) => {
  if (open) {
    keyword.value = ''
    activeIndex.value = 0
    matchedStocks.value = []
    matchedConcepts.value = []
    watchlistStore.ensureLoaded()
    await nextTick()
    inputRef.value?.focus()
  } else if (debounceTimer) {
    clearTimeout(debounceTimer)
    debounceTimer = null
  }
})

function onGlobalShortcut(e) {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
    e.preventDefault()
    visible.value = !visible.value
  }
}

onMounted(() => {
  window.addEventListener('keydown', onGlobalShortcut)
})

onUnmounted(() => {
  window.removeEventListener('keydown', onGlobalShortcut)
  if (debounceTimer) clearTimeout(debounceTimer)
})
</script>

<style scoped>
.cmd-backdrop {
  position: fixed;
  inset: 0;
  z-index: 3000;
  background: rgba(9, 14, 26, 0.56);
  backdrop-filter: blur(4px);
  display: flex;
  justify-content: center;
  align-items: flex-start;
  padding-top: min(12vh, 96px);
}

.cmd-panel {
  width: min(640px, 92vw);
  background: var(--surface-bg-color);
  border: 1px solid var(--border-color-base);
  border-radius: 12px;
  box-shadow: 0 20px 48px rgba(0, 0, 0, 0.28);
  overflow: hidden;
  display: flex;
  flex-direction: column;
  font-family: var(--font-family-sans);
}

.cmd-input-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--border-color-light);
  background: var(--surface-muted-bg);
}

.cmd-search-icon {
  color: var(--el-color-primary);
  flex-shrink: 0;
}

.cmd-input {
  flex: 1;
  min-width: 0;
  border: none;
  outline: none;
  background: transparent;
  color: var(--text-color-primary);
  font-family: var(--font-family-sans);
  font-size: 15px;
}

.cmd-input::placeholder {
  color: var(--text-color-placeholder);
}

.cmd-status-chip {
  font-size: 12px;
  color: var(--text-color-secondary);
}

.cmd-clear-btn {
  border: none;
  background: transparent;
  color: var(--text-color-secondary);
  font-size: 12px;
  cursor: pointer;
  padding: 2px 6px;
  border-radius: 4px;
}

.cmd-clear-btn:hover {
  color: var(--text-color-primary);
  background: var(--surface-hover-bg);
}

.cmd-esc-kbd,
.cmd-footer kbd {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 11px;
  font-family: var(--font-family-sans);
  background: var(--surface-bg-color);
  border: 1px solid var(--border-color-base);
  color: var(--text-color-secondary);
}

.cmd-esc-kbd {
  cursor: pointer;
}

.cmd-body {
  max-height: min(60vh, 460px);
  overflow-y: auto;
  padding: 8px;
}

.cmd-group + .cmd-group {
  margin-top: 8px;
  padding-top: 8px;
  border-top: 1px solid var(--border-color-lighter);
}

.cmd-group-title {
  padding: 4px 10px 6px;
  font-size: 11px;
  font-weight: 600;
  color: var(--text-color-secondary);
  letter-spacing: 0.3px;
}

.cmd-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 10px;
  border-radius: 8px;
  cursor: pointer;
  transition: background-color 0.12s ease;
}

.cmd-item.active {
  background: var(--surface-hover-bg);
}

.cmd-item-left {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.cmd-badge {
  font-size: 11px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 4px;
  flex-shrink: 0;
}

.cmd-badge-stock {
  background: var(--el-color-primary-light-9);
  color: var(--el-color-primary);
}

.cmd-badge-theme {
  background: rgba(217, 119, 6, 0.12);
  color: #f59e0b;
}

.cmd-badge-page {
  background: var(--surface-muted-bg);
  color: var(--text-color-secondary);
  border: 1px solid var(--border-color-light);
}

.cmd-item-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-color-primary);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.cmd-item-code,
.cmd-item-sub {
  font-size: 12px;
  color: var(--text-color-secondary);
  flex-shrink: 0;
}

.cmd-item-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.cmd-quote {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-color-regular);
}

.cmd-quote.is-rise {
  color: var(--color-rise);
}

.cmd-quote.is-fall {
  color: var(--color-fall);
}

.cmd-star-btn {
  border: none;
  background: transparent;
  color: var(--text-color-secondary);
  font-size: 15px;
  line-height: 1;
  cursor: pointer;
  padding: 2px 4px;
  border-radius: 4px;
}

.cmd-star-btn:hover,
.cmd-star-btn.starred {
  color: #f59e0b;
}

.cmd-vip-pill {
  font-size: 10px;
  font-weight: 700;
  padding: 1px 5px;
  border-radius: 4px;
  background: rgba(245, 158, 11, 0.14);
  color: #f59e0b;
}

.cmd-enter-hint {
  font-size: 11px;
  color: var(--text-color-placeholder);
}

.cmd-item.active .cmd-enter-hint {
  color: var(--el-color-primary);
}

.cmd-empty {
  padding: 36px 16px;
  text-align: center;
  font-size: 13px;
  color: var(--text-color-secondary);
}

.cmd-footer {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 8px 14px;
  border-top: 1px solid var(--border-color-light);
  background: var(--surface-muted-bg);
  font-size: 11px;
  color: var(--text-color-secondary);
}

.tabular {
  font-variant-numeric: tabular-nums;
}

.cmd-fade-enter-active,
.cmd-fade-leave-active {
  transition: opacity 0.15s ease;
}

.cmd-fade-enter-from,
.cmd-fade-leave-to {
  opacity: 0;
}
</style>
