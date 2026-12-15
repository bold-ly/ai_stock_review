<template>
  <div class="top-header">
    <div class="header-left">
      <!-- 移动端汉堡菜单按钮 -->
      <div v-if="isMobile" class="hamburger" @click="$emit('toggle-drawer')">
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
      <AutoRefreshControl />
      <ThemeSwitcher variant="header" />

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
            <el-avatar v-if="userStore.userInfo?.avatar" :size="32" class="user-avatar" :src="userStore.userInfo.avatar" />
            <el-avatar v-else :size="32" class="user-avatar">{{ avatarText }}</el-avatar>
          </div>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item command="profile">个人中心</el-dropdown-item>
              <el-dropdown-item command="member">会员中心</el-dropdown-item>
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
import { ArrowDown, ArrowLeft, ArrowRight, Expand } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import ThemeSwitcher from '@/components/ThemeSwitcher.vue'
import AutoRefreshControl from '@/components/AutoRefreshControl.vue'
import LoginModal from '@/components/LoginModal.vue'
import request from '@/utils/request'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const userStore = useUserStore()
const isMobile = inject('isMobile', false)
const indicesData = ref([])
const indicesScrollRef = ref(null)
const isIndicesPaused = ref(false)
const loginModalRef = ref(null)
let timer = null
let indicesAnimationFrame = null
let lastAnimationTime = 0

defineEmits(['toggle-drawer'])

const displayName = computed(() => {
  return userStore.userInfo?.nickname || userStore.userInfo?.phone || userStore.userInfo?.username || '未设置'
})

const avatarText = computed(() => {
  const name = displayName.value || '用'
  return name.charAt(0).toUpperCase()
})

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
    if (call.signal.aborted) return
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
  }
}
</script>

<style scoped>
.top-header {
  height: 60px;
  background-color: var(--header-bg-color);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  box-shadow: 0 1px 4px rgba(0, 21, 41, 0.08);
  z-index: 10;
  border-bottom: 1px solid var(--border-color-light);
}

.hamburger {
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-color-primary);
  margin-right: 16px;
}

/* 顶部指数条样式 */
.top-indices-container {
  flex: 1;
  height: 100%;
  overflow: hidden;
  margin: 0 16px;
  display: flex;
  align-items: center;
  gap: 4px;
}

.index-scroll-button {
  display: inline-flex;
  flex: 0 0 24px;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 32px;
  padding: 0;
  border: 0;
  border-radius: 6px;
  color: var(--text-color-secondary, #909399);
  background: transparent;
  cursor: pointer;
  transition: color 0.2s ease, background 0.2s ease;
  z-index: 2;
}

.index-scroll-button:hover {
  color: var(--el-color-primary);
  background: var(--bg-color-hover, rgba(0, 0, 0, 0.06));
}

.top-indices-scroll {
  display: flex;
  gap: 0;
  white-space: nowrap;
  align-items: center;
  width: 100%;
  height: 100%;
  overflow-x: auto;
  overflow-y: hidden;
  scroll-behavior: auto;
  scrollbar-width: none; /* Firefox 隐藏原生滚动条 */
  -ms-overflow-style: none; /* IE/Edge 隐藏原生滚动条 */
  overscroll-behavior-x: contain;
  padding: 0 4px;
}

.top-indices-scroll::-webkit-scrollbar {
  display: none; /* Chrome/Safari/Edge 隐藏原生滚动条 */
  width: 0;
  height: 0;
}

.indices-loop-group {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 16px;
  padding-right: 16px;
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
  font-family: 'Inter', system-ui, -apple-system, sans-serif;
  background: transparent;
  padding: 2px 8px;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.indices-section-label {
  flex: 0 0 auto;
  padding: 2px 8px;
  border-radius: 999px;
  color: #ffffff;
  background: var(--el-color-primary, #409eff);
  font-size: 11px;
  line-height: 1.2;
  font-weight: 600;
}

.index-item:hover {
  transform: translateY(-1px);
  background: var(--bg-color-hover, rgba(0,0,0,0.06));
}

.index-name {
  color: var(--text-color-regular);
  font-size: 11px;
  line-height: 1.2;
  font-weight: 500;
}

.index-price {
  font-weight: bold;
  font-size: 14px;
  line-height: 1.15;
}

.index-change {
  font-size: 11px;
  line-height: 1.15;
  font-weight: 500;
}

.text-red {
  color: #f56c6c;
}
.text-green {
  color: #67c23a;
}
.text-gray {
  color: #909399;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}



.user-info {
  display: flex;
  align-items: center;
  cursor: pointer;
  color: var(--text-color-primary);
  outline: none;
}

.phone-number {
  font-size: var(--font-size-base);
  margin-right: 4px;
}

.user-avatar {
  background-color: var(--el-color-primary);
  color: #fff;
  margin-left: 12px;
  font-size: var(--font-size-md);
  font-weight: 500;
}

/* 消除 dropdown 聚焦时的黑框 */
:deep(.el-tooltip__trigger:focus-visible) {
  outline: none;
}

.top-vip-badge {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  padding: 2px 8px;
  border-radius: 12px;
  font-size: 12px;
  font-weight: bold;
  margin-left: 8px;
  background: linear-gradient(135deg, #e6d3a8, #d4b572);
  color: #5c4510;
}
.top-vip-badge.svip {
  background: linear-gradient(135deg, #ff9a9e, #fecfef);
  color: #d81b60;
}
</style>

