<template>
  <div class="lhb-synced-table-shell" ref="shellRef">
    <div v-show="hasHorizontalOverflow" class="top-scroll-bar-row">
      <button
        type="button"
        class="scroll-step-btn"
        title="向左滚动"
        @click="stepScroll(-360)"
      >
        ‹
      </button>
      <div
        ref="topScrollRef"
        class="top-scroll-track"
        @scroll="onTopScroll"
      >
        <div class="top-scroll-spacer" :style="{ width: `${scrollWidth}px` }"></div>
      </div>
      <button
        type="button"
        class="scroll-step-btn"
        title="向右滚动"
        @click="stepScroll(360)"
      >
        ›
      </button>
    </div>

    <div class="table-slot-wrap">
      <slot />
    </div>
  </div>
</template>

<script setup>
import { nextTick, onMounted, onUnmounted, ref, watch } from 'vue'

const props = defineProps({
  watchKey: {
    type: [Number, String, Boolean],
    default: 0,
  },
})

const shellRef = ref(null)
const topScrollRef = ref(null)
const scrollWidth = ref(0)
const hasHorizontalOverflow = ref(false)

let tableWrapEl = null
let resizeObserver = null
let syncingFromTop = false
let syncingFromTable = false

function findTableScrollWrap() {
  if (!shellRef.value) return null
  return shellRef.value.querySelector('.el-table__body-wrapper .el-scrollbar__wrap')
    || shellRef.value.querySelector('.el-table__body-wrapper')
}

function measure() {
  const wrap = findTableScrollWrap()
  if (!wrap) return
  if (wrap !== tableWrapEl) {
    if (tableWrapEl) {
      tableWrapEl.removeEventListener('scroll', onTableScroll)
    }
    tableWrapEl = wrap
    tableWrapEl.addEventListener('scroll', onTableScroll, { passive: true })
  }
  const sw = tableWrapEl.scrollWidth || 0
  const cw = tableWrapEl.clientWidth || 0
  scrollWidth.value = sw
  hasHorizontalOverflow.value = sw > cw + 2
  if (topScrollRef.value && Math.abs(topScrollRef.value.scrollLeft - tableWrapEl.scrollLeft) > 1) {
    topScrollRef.value.scrollLeft = tableWrapEl.scrollLeft
  }
}

function onTopScroll() {
  if (syncingFromTable || !topScrollRef.value || !tableWrapEl) return
  syncingFromTop = true
  tableWrapEl.scrollLeft = topScrollRef.value.scrollLeft
  requestAnimationFrame(() => {
    syncingFromTop = false
  })
}

function onTableScroll() {
  if (syncingFromTop || !topScrollRef.value || !tableWrapEl) return
  syncingFromTable = true
  topScrollRef.value.scrollLeft = tableWrapEl.scrollLeft
  requestAnimationFrame(() => {
    syncingFromTable = false
  })
}

function stepScroll(delta) {
  if (!tableWrapEl) return
  const target = Math.max(0, tableWrapEl.scrollLeft + delta)
  tableWrapEl.scrollTo({ left: target, behavior: 'smooth' })
}

function setupObserver() {
  resizeObserver?.disconnect()
  resizeObserver = new ResizeObserver(() => measure())
  if (shellRef.value) resizeObserver.observe(shellRef.value)
  const wrap = findTableScrollWrap()
  if (wrap) {
    resizeObserver.observe(wrap)
    const bodyTable = wrap.querySelector('.el-table__body')
    if (bodyTable) resizeObserver.observe(bodyTable)
  }
}

watch(
  () => props.watchKey,
  async () => {
    await nextTick()
    measure()
    setupObserver()
  }
)

onMounted(async () => {
  await nextTick()
  measure()
  setupObserver()
  window.addEventListener('resize', measure)
})

onUnmounted(() => {
  window.removeEventListener('resize', measure)
  resizeObserver?.disconnect()
  if (tableWrapEl) {
    tableWrapEl.removeEventListener('scroll', onTableScroll)
  }
})
</script>

<style scoped lang="scss">
.lhb-synced-table-shell {
  display: flex;
  flex-direction: column;
  gap: 6px;
  width: 100%;
  min-width: 0;
}

.top-scroll-bar-row {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 2px 4px;
  border-radius: 6px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
}

.scroll-step-btn {
  flex-shrink: 0;
  width: 22px;
  height: 18px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid var(--dash-grid-border);
  border-radius: 4px;
  background: var(--card-bg-color);
  color: var(--dash-link);
  font-size: 14px;
  line-height: 1;
  cursor: pointer;
  padding: 0;
}

.scroll-step-btn:hover {
  border-color: var(--dash-link);
  background: var(--dash-box-hover);
}

.top-scroll-track {
  flex: 1;
  min-width: 0;
  overflow-x: auto;
  overflow-y: hidden;
  height: 14px;
  scrollbar-width: thin;
  scrollbar-color: var(--dash-link) transparent;
}

.top-scroll-track::-webkit-scrollbar {
  height: 10px;
}

.top-scroll-track::-webkit-scrollbar-track {
  background: transparent;
  border-radius: 5px;
}

.top-scroll-track::-webkit-scrollbar-thumb {
  background: var(--dash-grid-border);
  border-radius: 5px;
}

.top-scroll-track::-webkit-scrollbar-thumb:hover {
  background: var(--dash-link);
}

.top-scroll-spacer {
  height: 1px;
}

.table-slot-wrap {
  width: 100%;
  min-width: 0;
}
</style>
