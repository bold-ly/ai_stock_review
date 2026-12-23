import { defineStore } from 'pinia'
import { ref } from 'vue'
import { addWatchlist, getWatchlist, removeWatchlist } from '@/api/watchlist'
import { normalizeStockCode } from '@/utils/stockUtils'

export const useWatchlistStore = defineStore('watchlist', () => {
  const codeSet = ref(new Set())
  const loaded = ref(false)
  const loading = ref(false)
  let inFlightPromise = null

  function has(code) {
    const clean = normalizeStockCode(code)
    return clean ? codeSet.value.has(clean) : false
  }

  function mark(code, inList) {
    const clean = normalizeStockCode(code)
    if (!clean) return
    const next = new Set(codeSet.value)
    if (inList) {
      next.add(clean)
    } else {
      next.delete(clean)
    }
    codeSet.value = next
  }

  function syncFromItems(items) {
    if (!Array.isArray(items)) return
    const next = new Set()
    for (const item of items) {
      const clean = normalizeStockCode(item?.code || item?.stockCode)
      if (clean) next.add(clean)
    }
    codeSet.value = next
    loaded.value = true
  }

  async function ensureLoaded(force = false) {
    if (!localStorage.getItem('auth_token')) return
    if (loaded.value && !force) return
    if (inFlightPromise && !force) return inFlightPromise

    loading.value = true
    inFlightPromise = getWatchlist()
      .then((res) => {
        if (res?.success && Array.isArray(res.data?.items)) {
          syncFromItems(res.data.items)
        }
      })
      .catch(() => {
        // 静默兜底，避免影响壳层主渲染
      })
      .finally(() => {
        loading.value = false
        inFlightPromise = null
      })

    return inFlightPromise
  }

  async function toggle(code, name = '', groupName = '主线核心') {
    const clean = normalizeStockCode(code)
    if (!clean) return { success: false, inWatchlist: false }

    if (has(clean)) {
      const res = await removeWatchlist(clean)
      if (res?.success) {
        mark(clean, false)
        return { success: true, inWatchlist: false }
      }
      return { success: false, inWatchlist: true }
    }

    const res = await addWatchlist({ code: clean, name, group_name: groupName })
    if (res?.success) {
      mark(clean, true)
      return { success: true, inWatchlist: true }
    }
    return { success: false, inWatchlist: false }
  }

  function resetOnLogout() {
    codeSet.value = new Set()
    loaded.value = false
    loading.value = false
    inFlightPromise = null
  }

  return {
    codeSet,
    loaded,
    loading,
    has,
    mark,
    syncFromItems,
    ensureLoaded,
    toggle,
    resetOnLogout,
  }
})
