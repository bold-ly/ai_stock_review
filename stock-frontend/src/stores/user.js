import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { resetTabsState } from '@/composables/useTabs'
import { abortPendingRequests } from '@/utils/request'
import { useRefreshStore } from '@/stores/refresh'
import { useWatchlistStore } from '@/stores/watchlist'
import { usePreferencesStore } from '@/stores/preferences'
import { logoutApi } from '@/api/auth'

export const useUserStore = defineStore('user', () => {
  let logoutMuteTimer = null

  // state
  const token = ref(localStorage.getItem('auth_token') || '')
  const refreshToken = ref(localStorage.getItem('refresh_token') || '')
  const userInfo = ref(JSON.parse(localStorage.getItem('auth_user') || 'null'))

  // getters
  const isLoggedIn = computed(() => !!token.value)
  const isVip = computed(() => userInfo.value?.vip_level > 0)

  // actions
  function setToken(newToken, newRefreshToken = null) {
    token.value = newToken
    localStorage.setItem('auth_token', newToken)
    if (newRefreshToken) {
      refreshToken.value = newRefreshToken
      localStorage.setItem('refresh_token', newRefreshToken)
    }
  }

  function setUserInfo(info) {
    userInfo.value = info
    localStorage.setItem('auth_user', JSON.stringify(info))
  }

  function login(data) {
    if (logoutMuteTimer) {
      clearTimeout(logoutMuteTimer)
      logoutMuteTimer = null
    }
    window.__LOGGING_OUT__ = false
    const prevUserId = userInfo.value?.id
    const nextUserId = data?.user?.id
    if (prevUserId && nextUserId && prevUserId !== nextUserId) {
      resetTabsState()
    } else if (!prevUserId) {
      resetTabsState()
    }
    setToken(data.token.access_token, data.token.refresh_token)
    setUserInfo(data.user)
  }

  async function logout({ revoke = true } = {}) {
    const previousToken = token.value
    window.__LOGGING_OUT__ = true
    if (logoutMuteTimer) clearTimeout(logoutMuteTimer)
    logoutMuteTimer = setTimeout(() => {
      window.__LOGGING_OUT__ = false
      logoutMuteTimer = null
    }, 1500)

    token.value = ''
    refreshToken.value = ''
    userInfo.value = null
    localStorage.removeItem('auth_token')
    localStorage.removeItem('refresh_token')
    localStorage.removeItem('auth_user')
    abortPendingRequests()
    try {
      useRefreshStore().resetOnLogout()
    } catch (_) {}
    try {
      useWatchlistStore().resetOnLogout()
    } catch (_) {}
    try {
      usePreferencesStore().resetOnLogout()
    } catch (_) {}
    resetTabsState()
    if (revoke && previousToken) {
      const response = await logoutApi(previousToken)
      if (!response.success) throw new Error('会话注销未完成')
    }
  }

  return {
    token,
    userInfo,
    isLoggedIn,
    isVip,
    setToken,
    setUserInfo,
    login,
    logout
  }
})
