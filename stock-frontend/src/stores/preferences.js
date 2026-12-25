import { defineStore } from 'pinia'
import { computed, ref, watch } from 'vue'
import { getUserPreferences, updateUserPreferences } from '@/api/auth'
import { useUserStore } from '@/stores/user'
import { normalizeStockCode } from '@/utils/stockUtils'
import { resolveLandingPath } from '@/utils/profileCenter'

const MAX_FAVORITE_MENUS = 8
const MAX_RECENT_STOCKS = 6

function getFavStorageKey(userId) {
  return `ai_stock_menu_favorites_${userId || 'guest'}`
}

function getRecentStorageKey(userId) {
  return `ai_stock_recent_stocks_${userId || 'guest'}`
}

function getExtraStorageKey(userId) {
  return `ai_stock_extra_prefs_${userId || 'guest'}`
}

function readLocalObj(key) {
  try {
    const raw = localStorage.getItem(key)
    const parsed = raw ? JSON.parse(raw) : {}
    return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : {}
  } catch {
    return {}
  }
}

function writeLocalJson(key, val) {
  try {
    localStorage.setItem(key, JSON.stringify(val))
  } catch {
    // ignore storage quota errors
  }
}

function readLocalList(key) {
  try {
    const raw = localStorage.getItem(key)
    const parsed = raw ? JSON.parse(raw) : []
    return Array.isArray(parsed) ? parsed : []
  } catch {
    return []
  }
}

function writeLocalList(key, list) {
  try {
    localStorage.setItem(key, JSON.stringify(list))
  } catch {
    // ignore storage quota errors
  }
}

function sanitizeFavoriteMenus(items) {
  if (!Array.isArray(items)) return []
  const seen = new Set()
  const out = []
  for (const raw of items) {
    const path = String(raw || '').trim()
    if (!path || !path.startsWith('/') || path.length > 80 || seen.has(path)) continue
    seen.add(path)
    out.push(path)
    if (out.length >= MAX_FAVORITE_MENUS) break
  }
  return out
}

function sanitizeRecentStocks(items) {
  if (!Array.isArray(items)) return []
  const seen = new Set()
  const out = []
  for (const item of items) {
    const cleanCode = normalizeStockCode(item?.code)
    if (!cleanCode || seen.has(cleanCode)) continue
    seen.add(cleanCode)
    out.push({
      code: cleanCode,
      name: String(item?.name || '').trim().slice(0, 40),
    })
    if (out.length >= MAX_RECENT_STOCKS) break
  }
  return out
}

export const usePreferencesStore = defineStore('preferences', () => {
  const userStore = useUserStore()
  const currentUserId = computed(() => userStore.userInfo?.id || 'guest')

  const favoriteMenus = ref([])
  const recentStocks = ref([])
  const extra = ref({})
  const loadedForUserId = ref('')
  const syncing = ref(false)

  let syncEpoch = 0
  let inFlightLoad = null
  let favMutatedDuringFetch = false
  let recentMutatedDuringFetch = false
  let extraMutatedDuringFetch = false
  let recentSaveTimer = null
  let favWriteSeq = 0
  let extraWriteSeq = 0

  function loadLocalForUser(uid) {
    favoriteMenus.value = sanitizeFavoriteMenus(readLocalList(getFavStorageKey(uid)))
    recentStocks.value = sanitizeRecentStocks(readLocalList(getRecentStorageKey(uid)))
    extra.value = readLocalObj(getExtraStorageKey(uid))
  }

  function persistLocal(uid) {
    writeLocalList(getFavStorageKey(uid), favoriteMenus.value)
    writeLocalList(getRecentStorageKey(uid), recentStocks.value)
    writeLocalJson(getExtraStorageKey(uid), extra.value)
  }

  async function ensureLoaded(force = false) {
    const uid = currentUserId.value
    const token = localStorage.getItem('auth_token')
    if (!token || !uid || uid === 'guest') return
    if (loadedForUserId.value === String(uid) && !force) return
    if (inFlightLoad && !force) return inFlightLoad

    const epochAtStart = syncEpoch
    const uidAtStart = String(uid)
    favMutatedDuringFetch = false
    recentMutatedDuringFetch = false
    extraMutatedDuringFetch = false
    syncing.value = true

    inFlightLoad = getUserPreferences()
      .then(async (res) => {
        if (epochAtStart !== syncEpoch || String(currentUserId.value) !== uidAtStart) return
        if (!res?.success || !res.data) return

        const { has_record, favorite_menus, recent_stocks, extra: serverExtra } = res.data
        if (has_record) {
          // 服务端已有记录：以服务端为准覆盖本地（避免异地删除后死灰复燃）
          if (!favMutatedDuringFetch) {
            favoriteMenus.value = sanitizeFavoriteMenus(favorite_menus)
          }
          if (!recentMutatedDuringFetch) {
            recentStocks.value = sanitizeRecentStocks(recent_stocks)
          }
          if (!extraMutatedDuringFetch && serverExtra && typeof serverExtra === 'object') {
            extra.value = { ...serverExtra }
          }
          persistLocal(uidAtStart)
        } else if (
          favoriteMenus.value.length > 0 ||
          recentStocks.value.length > 0 ||
          Object.keys(extra.value).length > 0
        ) {
          // 首次升级迁移：服务端尚无记录而本地已有收藏/足迹/扩展设置，自动迁移上传一次
          await updateUserPreferences({
            favorite_menus: favoriteMenus.value,
            recent_stocks: recentStocks.value,
            extra: extra.value,
          }).catch(() => {})
        }
        loadedForUserId.value = uidAtStart
      })
      .catch(() => {
        // 网络异常时保留本地缓存，不阻断页面交互
      })
      .finally(() => {
        if (epochAtStart === syncEpoch) {
          syncing.value = false
          inFlightLoad = null
        }
      })

    return inFlightLoad
  }

  watch(
    currentUserId,
    (uid) => {
      syncEpoch += 1
      inFlightLoad = null
      loadedForUserId.value = ''
      if (recentSaveTimer) {
        clearTimeout(recentSaveTimer)
        recentSaveTimer = null
      }
      loadLocalForUser(uid)
      if (uid && uid !== 'guest' && localStorage.getItem('auth_token')) {
        ensureLoaded()
      }
    },
    { immediate: true }
  )

  function isFavoriteMenu(path) {
    return favoriteMenus.value.includes(path)
  }

  async function toggleFavoriteMenu(path) {
    const cleanPath = String(path || '').trim()
    if (!cleanPath || !cleanPath.startsWith('/')) return

    const uid = String(currentUserId.value)
    if (favoriteMenus.value.includes(cleanPath)) {
      favoriteMenus.value = favoriteMenus.value.filter((p) => p !== cleanPath)
    } else {
      favoriteMenus.value = sanitizeFavoriteMenus([cleanPath, ...favoriteMenus.value])
    }
    favMutatedDuringFetch = true
    writeLocalList(getFavStorageKey(uid), favoriteMenus.value)

    if (uid !== 'guest' && localStorage.getItem('auth_token')) {
      const snapshot = [...favoriteMenus.value]
      const seq = ++favWriteSeq
      const epochAtWrite = syncEpoch
      try {
        const res = await updateUserPreferences({ favorite_menus: snapshot })
        if (
          seq === favWriteSeq &&
          epochAtWrite === syncEpoch &&
          res?.success &&
          Array.isArray(res.data?.favorite_menus)
        ) {
          favoriteMenus.value = sanitizeFavoriteMenus(res.data.favorite_menus)
          writeLocalList(getFavStorageKey(uid), favoriteMenus.value)
        }
      } catch {
        // 本地已写入，下次联网/刷新可继续使用本地兜底
      }
    }
  }

  function recordRecentStock(code, name = '') {
    const clean = normalizeStockCode(code)
    if (!clean) return
    const uid = String(currentUserId.value)
    const cleanName = String(name || '').trim().slice(0, 40)
    const existing = recentStocks.value.find((item) => item.code === clean)
    const nextName = cleanName || existing?.name || ''
    recentStocks.value = sanitizeRecentStocks([
      { code: clean, name: nextName },
      ...recentStocks.value.filter((item) => item.code !== clean),
    ])
    recentMutatedDuringFetch = true
    writeLocalList(getRecentStorageKey(uid), recentStocks.value)

    if (uid !== 'guest' && localStorage.getItem('auth_token')) {
      if (recentSaveTimer) clearTimeout(recentSaveTimer)
      const epochAtSchedule = syncEpoch
      recentSaveTimer = setTimeout(() => {
        recentSaveTimer = null
        if (epochAtSchedule !== syncEpoch || String(currentUserId.value) !== uid) return
        updateUserPreferences({ recent_stocks: [...recentStocks.value] }).catch(() => {})
      }, 450)
    }
  }

  async function removeRecentStock(code) {
    const clean = normalizeStockCode(code)
    if (!clean) return
    const uid = String(currentUserId.value)
    recentStocks.value = recentStocks.value.filter((item) => item.code !== clean)
    recentMutatedDuringFetch = true
    writeLocalList(getRecentStorageKey(uid), recentStocks.value)

    if (uid !== 'guest' && localStorage.getItem('auth_token')) {
      if (recentSaveTimer) {
        clearTimeout(recentSaveTimer)
        recentSaveTimer = null
      }
      await updateUserPreferences({ recent_stocks: [...recentStocks.value] }).catch(() => {})
    }
  }

  async function clearRecentStocks() {
    const uid = String(currentUserId.value)
    recentStocks.value = []
    recentMutatedDuringFetch = true
    writeLocalList(getRecentStorageKey(uid), [])

    if (uid !== 'guest' && localStorage.getItem('auth_token')) {
      if (recentSaveTimer) {
        clearTimeout(recentSaveTimer)
        recentSaveTimer = null
      }
      await updateUserPreferences({ recent_stocks: [] }).catch(() => {})
    }
  }

  async function updateExtra(patch) {
    if (!patch || typeof patch !== 'object') return
    const uid = String(currentUserId.value)
    extra.value = { ...extra.value, ...patch }
    extraMutatedDuringFetch = true
    writeLocalJson(getExtraStorageKey(uid), extra.value)

    if (uid !== 'guest' && localStorage.getItem('auth_token')) {
      const seq = ++extraWriteSeq
      const epochAtWrite = syncEpoch
      try {
        const res = await updateUserPreferences({ extra: patch })
        if (
          seq === extraWriteSeq &&
          epochAtWrite === syncEpoch &&
          res?.success &&
          res.data?.extra &&
          typeof res.data.extra === 'object'
        ) {
          extra.value = { ...res.data.extra }
          writeLocalJson(getExtraStorageKey(uid), extra.value)
        }
      } catch {
        // 本地已写入
      }
    }
  }

  function resetOnLogout() {
    syncEpoch += 1
    inFlightLoad = null
    loadedForUserId.value = ''
    syncing.value = false
    if (recentSaveTimer) {
      clearTimeout(recentSaveTimer)
      recentSaveTimer = null
    }
    favoriteMenus.value = []
    recentStocks.value = []
    extra.value = {}
  }

  const landingPath = computed(() => resolveLandingPath(extra.value))

  async function getResolvedLandingPath(timeoutMs = 1500) {
    const token = localStorage.getItem('auth_token')
    if (token && currentUserId.value !== 'guest') {
      try {
        await Promise.race([
          ensureLoaded(),
          new Promise((resolve) => setTimeout(resolve, timeoutMs)),
        ])
      } catch {
        // 回退本地已加载偏好
      }
    }
    return resolveLandingPath(extra.value)
  }

  return {
    favoriteMenus,
    recentStocks,
    extra,
    landingPath,
    syncing,
    ensureLoaded,
    getResolvedLandingPath,
    isFavoriteMenu,
    toggleFavoriteMenu,
    recordRecentStock,
    removeRecentStock,
    clearRecentStocks,
    updateExtra,
    resetOnLogout,
  }
})
