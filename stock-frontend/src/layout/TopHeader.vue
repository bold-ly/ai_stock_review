<template>
  <div class="top-header">
    <div v-if="isMobile" class="header-left">
      <!-- 移动端汉堡菜单按钮 -->
      <div class="hamburger" @click="$emit('toggle-drawer')">
        <el-icon :size="22"><Expand /></el-icon>
      </div>
    </div>
    
    <!-- 顶部核心指数行情横向滚动列表 -->
    <div class="top-indices-container">
      <button class="index-scroll-button" type="button" aria-label="向左查看指数" @click="scrollIndices(-420)">
        <el-icon><ArrowLeft /></el-icon>
      </button>
      <div
        ref="indicesScrollRef"
        class="top-indices-scroll"
        tabindex="0"
        aria-label="全球主要指数行情，可横向滚动"
        @mouseenter="isIndicesPaused = true"
        @mouseleave="isIndicesPaused = false"
        @focusin="isIndicesPaused = true"
        @focusout="isIndicesPaused = false"
        @wheel="handleIndicesWheel"
        @keydown.left.prevent="scrollIndices(-240)"
        @keydown.right.prevent="scrollIndices(240)"
      >
        <div
          v-for="copyIndex in 2"
          :key="copyIndex"
          class="indices-loop-group"
          :aria-hidden="copyIndex === 2 ? 'true' : undefined"
        >
          <template v-for="(item, index) in indicesData" :key="`${copyIndex}-${item.name || index}`">
            <span v-if="item.name === '道琼斯'" class="indices-section-label">全球</span>
            <div
              class="index-item"
              @click="goToTHS(item.name)"
              title="点击查看行情详情"
            >
              <span class="index-name">{{ item.name }}</span>
              <span class="index-price" :class="getPriceColor(item.change)">
                {{ item.price ? item.price : '--' }}
              </span>
              <span class="index-change" :class="getPriceColor(item.change)">
                {{ item.change > 0 ? '+' : '' }}{{ item.change }} {{ item.changePct > 0 ? '+' : '' }}{{ item.changePct }}%
              </span>
            </div>
          </template>
        </div>
      </div>
      <button class="index-scroll-button" type="button" aria-label="向右查看指数" @click="scrollIndices(420)">
        <el-icon><ArrowRight /></el-icon>
      </button>
    </div>

    <div class="header-right">
      <button
        type="button"
        class="global-search-trigger"
        title="搜索个股、题材或功能页面 (Ctrl+K)"
        @click="$emit('open-search')"
      >
        <el-icon :size="14"><Search /></el-icon>
        <span class="search-trigger-text">搜个股 / 题材 / 页面</span>
        <kbd class="search-trigger-kbd">Ctrl K</kbd>
      </button>

      <AutoRefreshControl />
      <ThemeSwitcher variant="header" />
      <button
        type="button"
        class="changelog-trigger"
        :class="{ active: route.path === '/changelog' }"
        :title="hasUnreadChangelog ? `更新日志（${latestChangelogVersion} 有新更新）` : '更新日志'"
        aria-label="更新日志"
        @click="openChangelog"
      >
        <el-icon :size="16"><Bell /></el-icon>
        <span v-if="hasUnreadChangelog" class="changelog-dot" aria-hidden="true" />
      </button>

      <!-- 用户信息与下拉 -->
      <template v-if="userStore.isLoggedIn">
        <el-dropdown trigger="click" @command="handleCommand">
          <div class="user-info">
            <span class="phone-number">{{ displayName }}</span>
            <span v-if="userStore.userInfo?.vip_level > 0" class="top-vip-badge" :class="userStore.userInfo.is_trialing ? 'svip' : ''">
              <el-icon><Trophy /></el-icon>
              {{ userStore.userInfo.is_trialing ? 'SVIP(体验中)' : userStore.userInfo.vip_name }}
            </span>

            <el-icon class="el-icon--right"><ArrowDown /></el-icon>
            <el-avatar :size="32" class="user-avatar" :src="avatarSrc">{{ avatarText }}</el-avatar>
          </div>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="profile">个人中心</el-dropdown-item>
              <el-dropdown-item command="member">会员中心</el-dropdown-item>
              <el-dropdown-item command="manual">使用手册</el-dropdown-item>
              <el-dropdown-item command="logout" divided>退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </template>
      <template v-else>
        <el-button type="primary" plain round @click="openLoginModal">登录/注册</el-button>
      </template>
    </div>

    <LoginModal ref="loginModalRef" />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, inject } from 'vue'
import { ArrowDown, ArrowLeft, ArrowRight, Bell, Expand, Search, Trophy } from '@element-plus/icons-vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import ThemeSwitcher from '@/components/ThemeSwitcher.vue'
import AutoRefreshControl from '@/components/AutoRefreshControl.vue'
import LoginModal from '@/components/LoginModal.vue'
import request from '@/utils/request'
import { useUserStore } from '@/stores/user'
import { resolveUserAvatar } from '@/utils/profileCenter'
import { useChangelogReadState } from '@/data/changelog'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const { latestVersion: latestChangelogVersion, hasUnread: hasUnreadChangelog } = useChangelogReadState()

const openChangelog = () => {
  router.push('/changelog')
}
const isMobile = inject('isMobile', false)
const indicesData = ref([])
const indicesScrollRef = ref(null)
const isIndicesPaused = ref(false)
const loginModalRef = ref(null)
let timer = null
let indicesAnimationFrame = null
let lastAnimationTime = 0

defineEmits(['toggle-drawer', 'open-search'])

const displayName = computed(() => {
  return userStore.userInfo?.nickname || userStore.userInfo?.phone || userStore.userInfo?.username || '未设置'
})

const avatarText = computed(() => {
  const name = displayName.value || '用'
  return name.charAt(0).toUpperCase()
})

const avatarSrc = computed(() => resolveUserAvatar(userStore.userInfo?.avatar))

const openLoginModal = () => {
  if (loginModalRef.value) {
    loginModalRef.value.open()
  }
}

const getPriceColor = (change) => {
  if (change > 0) return 'text-red'
  if (change < 0) return 'text-green'
  return 'text-gray'
}

const goToTHS = (name) => {
  const urlMap = {
    '上证指数': 'http://q.10jqka.com.cn/zs/detail/code/1A0001/',
    '深证成指': 'http://q.10jqka.com.cn/zs/detail/code/399001/',
    '创业板指': 'http://q.10jqka.com.cn/zs/detail/code/399006/',
    '上证50': 'http://q.10jqka.com.cn/zs/detail/code/1A0016/',
    '沪深300': 'http://q.10jqka.com.cn/zs/detail/code/1A0300/',
    '科创50': 'http://q.10jqka.com.cn/zs/detail/code/000688/',
    '北证50': 'http://q.10jqka.com.cn/zs/detail/code/899050/',
    '恒生指数': 'https://hk.10jqka.com.cn/HSI/',
    '道琼斯': 'https://quote.eastmoney.com/gb/zsDJIA.html',
    '纳斯达克': 'https://quote.eastmoney.com/gb/zsNDX.html',
    '标普500': 'https://quote.eastmoney.com/gb/zsSPX.html',
    '英国富时100': 'https://quote.eastmoney.com/gb/zsFTSE.html',
    '恒生科技指数': 'https://quote.eastmoney.com/hk/zsHSTECH.html',
    '日经225': 'https://quote.eastmoney.com/gb/zsN225.html',
    '韩国KOSPI': 'https://quote.eastmoney.com/gb/zsKS11.html',
    '微盘股': 'http://q.10jqka.com.cn/thshy/detail/code/883418/'
  }
  const url = urlMap[name]
  if (url) {
    window.open(url, '_blank')
  }
}

const scrollIndices = (distance) => {
  indicesScrollRef.value?.scrollBy({ left: distance, behavior: 'smooth' })
}

const startIndicesAutoScroll = () => {
  if (indicesAnimationFrame) cancelAnimationFrame(indicesAnimationFrame)
  if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return

  const animate = (timestamp) => {
    const container = indicesScrollRef.value
    if (container && !isIndicesPaused.value && container.scrollWidth > container.clientWidth) {
      const elapsed = lastAnimationTime ? Math.min(timestamp - lastAnimationTime, 50) : 0
      container.scrollLeft += elapsed * 0.035

      const firstGroup = container.querySelector('.indices-loop-group')
      const loopWidth = firstGroup?.offsetWidth || container.scrollWidth / 2
      if (container.scrollLeft >= loopWidth) {
        container.scrollLeft -= loopWidth
      }
    }
    lastAnimationTime = timestamp
    indicesAnimationFrame = requestAnimationFrame(animate)
  }

  lastAnimationTime = 0
  indicesAnimationFrame = requestAnimationFrame(animate)
}

let indicesController = null

const pauseIndicesPolling = () => {
  if (timer) {
    clearInterval(timer)
    timer = null
  }
  if (indicesController) {
    indicesController.abort()
    indicesController = null
  }
}

const startIndicesPolling = () => {
  if (timer || document.hidden) return
  timer = setInterval(fetchIndices, 10000)
}

const handleVisibilityChange = () => {
  if (document.hidden) {
    pauseIndicesPolling()
    if (indicesAnimationFrame) cancelAnimationFrame(indicesAnimationFrame)
  } else {
    startIndicesAutoScroll()
    fetchIndices()
    startIndicesPolling()
  }
}

const handleIndicesWheel = (event) => {
  const container = indicesScrollRef.value
  if (!container || container.scrollWidth <= container.clientWidth) return

  const distance = Math.abs(event.deltaX) > Math.abs(event.deltaY)
    ? event.deltaX
    : event.deltaY
  if (!distance) return

  event.preventDefault()
  container.scrollLeft += distance
}

const fetchIndices = async () => {
  if (document.hidden || (!userStore.token && !localStorage.getItem('auth_token'))) {
    return
  }
  if (indicesController) {
    indicesController.abort()
  }
  const call = new AbortController()
  indicesController = call
  try {
    const res = await request({
      url: '/api/v1/sh-index/topbar-indices',
      method: 'get',
      signal: call.signal,
      _silent: true,
    })
    if (indicesController === call && !call.signal.aborted && res && res.success && Array.isArray(res.data)) {
      // 过滤隐藏微盘股指标（防御旧缓存与接口返回污染）
      indicesData.value = res.data.filter(item => item && item.name !== '微盘股')
    }
  } catch (error) {
    if (call.signal.aborted || error?.response?.status === 401) return
    console.error('获取顶部导航指数失败:', error)
  } finally {
    if (indicesController === call) {
      indicesController = null
    }
  }
}

onMounted(() => {
  if (!document.hidden) {
    fetchIndices()
    startIndicesPolling()
  }
  startIndicesAutoScroll()
  document.addEventListener('visibilitychange', handleVisibilityChange)
  window.addEventListener('pagehide', pauseIndicesPolling)
  window.addEventListener('pageshow', startIndicesAutoScroll)
})

onUnmounted(() => {
  pauseIndicesPolling()
  if (indicesAnimationFrame) cancelAnimationFrame(indicesAnimationFrame)
  document.removeEventListener('visibilitychange', handleVisibilityChange)
  window.removeEventListener('pagehide', pauseIndicesPolling)
  window.removeEventListener('pageshow', startIndicesAutoScroll)
})

const handleCommand = async (command) => {
  if (command === 'logout') {
    const logout = userStore.logout()
    router.push('/login')
    try {
      await logout
      ElMessage.success('已退出登录')
    } catch (error) {
      if (error.response?.status === 401) {
        ElMessage.success('会话已失效')
      } else {
        ElMessage.warning('本机已退出，服务端未确认会话注销')
      }
    }
  } else if (command === 'member') {
    router.push('/member-center')
  } else if (command === 'profile') {
    router.push('/profile')
  } else if (command === 'manual') {
    window.open('/user-manual.html', '_blank', 'noopener,noreferrer')
  }
}
</script>

<style scoped>
.top-header {
  height: 52px;
  background-color: var(--header-bg-color);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 16px;
  z-index: 10;
  border-bottom: 1px solid var(--border-color-light);
}

.hamburger {
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-color-primary);
  margin-right: 12px;
}

/* 顶部指数条样式 */
.top-indices-container {
  position: relative;
  flex: 1;
  min-width: 0;
  height: 100%;
  overflow: hidden;
  margin: 0 12px 0 0;
  display: flex;
  align-items: center;
  gap: 4px;
}

.index-scroll-button {
  display: inline-flex;
  flex: 0 0 22px;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 28px;
  padding: 0;
  border: 0;
  border-radius: 6px;
  color: var(--text-color-secondary);
  background: transparent;
  cursor: pointer;
  transition: color 0.18s ease, background 0.18s ease;
  z-index: 2;
}

.index-scroll-button:hover {
  color: var(--el-color-primary);
  background: var(--surface-hover-bg);
}

.top-indices-scroll {
  display: flex;
  gap: 0;
  white-space: nowrap;
  align-items: center;
  flex: 1;
  min-width: 0;
  width: auto;
  height: 100%;
  overflow-x: auto;
  overflow-y: hidden;
  scroll-behavior: auto;
  scrollbar-width: none;
  -ms-overflow-style: none;
  overscroll-behavior-x: contain;
  padding: 0 4px;
}

.top-indices-scroll::-webkit-scrollbar {
  display: none;
  width: 0;
  height: 0;
}

.indices-loop-group {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 12px;
  padding-right: 14px;
}

.top-indices-scroll:focus-visible {
  outline: 1px solid var(--el-color-primary);
  outline-offset: 1px;
}

.index-item {
  display: flex;
  flex: 0 0 auto;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 1px;
  line-height: 1.15;
  font-family: var(--font-family-sans);
  background: transparent;
  padding: 2px 6px;
  border-radius: 5px;
  cursor: pointer;
  transition: background-color 0.18s ease;
}

.indices-section-label {
  flex: 0 0 auto;
  padding: 2px 7px;
  border-radius: 999px;
  color: #ffffff;
  background: var(--el-color-primary);
  font-size: 12px;
  line-height: 1.2;
  font-weight: 600;
}

.index-item:hover {
  background: var(--surface-hover-bg);
}

.index-name {
  color: var(--text-color-secondary);
  font-size: 12px;
  line-height: 1.15;
  font-weight: 500;
}

.index-price {
  font-weight: 700;
  font-size: 13px;
  line-height: 1.15;
  font-variant-numeric: tabular-nums;
}

.index-change {
  font-size: 12px;
  line-height: 1.15;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}

.text-red {
  color: var(--color-rise);
}
.text-green {
  color: var(--color-fall);
}
.text-gray {
  color: var(--color-neutral);
}

.header-right {
  position: relative;
  z-index: 2;
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
  background: var(--header-bg-color);
}

.global-search-trigger {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  height: 30px;
  padding: 0 10px;
  flex-shrink: 0;
  white-space: nowrap;
  border-radius: 8px;
  border: 1px solid var(--border-color-light);
  background: var(--surface-muted-bg);
  color: var(--text-color-secondary);
  font-family: var(--font-family-sans);
  font-size: 12px;
  cursor: pointer;
  transition: border-color 0.18s ease, color 0.18s ease, background-color 0.18s ease;
}

.global-search-trigger:hover {
  border-color: var(--el-color-primary);
  color: var(--text-color-primary);
  background: var(--surface-hover-bg);
}

.search-trigger-text {
  white-space: nowrap;
}

.search-trigger-kbd {
  padding: 1px 5px;
  border-radius: 4px;
  font-size: 12px;
  font-family: var(--font-family-sans);
  background: var(--surface-bg-color);
  border: 1px solid var(--border-color-base);
  color: var(--text-color-secondary);
}

@media (max-width: 1180px) {
  .search-trigger-text,
  .search-trigger-kbd {
    display: none;
  }
}

.changelog-trigger {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  padding: 0;
  flex-shrink: 0;
  border-radius: 9px;
  border: 1px solid var(--header-theme-track-border, var(--border-color-light));
  background: var(--header-theme-track-bg, var(--surface-muted-bg));
  color: var(--text-color-secondary);
  cursor: pointer;
  transition: border-color 0.18s ease, color 0.18s ease, background-color 0.18s ease;
}

.changelog-trigger:hover,
.changelog-trigger.active {
  border-color: var(--el-color-primary);
  color: var(--el-color-primary);
  background: color-mix(in srgb, var(--el-color-primary) 10%, var(--surface-hover-bg));
}

.changelog-dot {
  position: absolute;
  top: 6px;
  right: 6px;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--color-rise, #ef4444);
  box-shadow: 0 0 0 1.5px var(--header-bg-color, var(--card-bg-color));
}

.user-info {
  display: flex;
  align-items: center;
  cursor: pointer;
  color: var(--text-color-primary);
  outline: none;
}

.phone-number {
  font-size: 13px;
  margin-right: 4px;
}

.user-avatar {
  background-color: var(--dash-box-bg, #0d1421);
  color: var(--dash-text-strong, #f8fafc);
  margin-left: 8px;
  font-size: 13px;
  font-weight: 600;
}

/* 消除 dropdown 聚焦时的黑框 */
:deep(.el-tooltip__trigger:focus-visible) {
  outline: none;
}

.top-vip-badge {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 2px 7px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 700;
  margin-left: 6px;
  background: linear-gradient(135deg, #e6d3a8, #d4b572);
  color: #5c4510;
}
.top-vip-badge.svip {
  background: linear-gradient(135deg, #ff9a9e, #fecfef);
  color: #d81b60;
}
</style>

