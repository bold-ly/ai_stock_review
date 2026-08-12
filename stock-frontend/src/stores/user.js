import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useUserStore = defineStore('user', () => {
  // state
  const token = ref(localStorage.getItem('auth_token') || '')
  const userInfo = ref(JSON.parse(localStorage.getItem('auth_user') || 'null'))

  // getters
  const isLoggedIn = computed(() => !!token.value)
  const isVip = computed(() => userInfo.value?.vip_level > 0)

  // actions
  function setToken(newToken) {
    token.value = newToken
    localStorage.setItem('auth_token', newToken)
  }

  function setUserInfo(info) {
    userInfo.value = info
    localStorage.setItem('auth_user', JSON.stringify(info))
  }

  function login(data) {
    setToken(data.token.access_token)
    setUserInfo(data.user)
  }

  function logout() {
    token.value = ''
    userInfo.value = null
    localStorage.removeItem('auth_token')
    localStorage.removeItem('auth_user')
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
