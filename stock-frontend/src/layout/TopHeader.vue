<template>
  <div class="top-header">
    <div class="header-left">
      <!-- 移动端汉堡菜单按钮 -->
      <div v-if="isMobile" class="hamburger" @click="$emit('toggle-drawer')">
        <el-icon :size="22"><Expand /></el-icon>
      </div>
    </div>
    
    <!-- 顶部核心指数行情跑马灯 / 水平列表 -->
    <div class="top-indices-container">
      <div class="top-indices-scroll">
        <div 
          v-for="(item, index) in indicesData" 
          :key="index"
          class="index-item"
          @click="goToTHS(item.name)"
          title="点击查看同花顺行情"
        >
          <span class="index-name">{{ item.name }}</span>
          <span class="index-price" :class="getPriceColor(item.change)">
            {{ item.price ? item.price : '--' }}
          </span>
          <span class="index-change" :class="getPriceColor(item.change)">
            {{ item.change > 0 ? '+' : '' }}{{ item.change }} {{ item.changePct > 0 ? '+' : '' }}{{ item.changePct }}%
          </span>
        </div>
      </div>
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
import { ArrowDown, Expand } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import ThemeSwitcher from '@/components/ThemeSwitcher.vue'
import AutoRefreshControl from '@/components/AutoRefreshControl.vue'
import LoginModal from '@/components/LoginModal.vue'
import axios from 'axios'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const userStore = useUserStore()
const isMobile = inject('isMobile', false)
const indicesData = ref([])
const loginModalRef = ref(null)
let timer = null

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
    '微盘股': 'http://q.10jqka.com.cn/thshy/detail/code/883418/'
  }
  const url = urlMap[name]
  if (url) {
    window.open(url, '_blank')
  }
}

const fetchIndices = async () => {
  try {
    const res = await axios.get('/api/v1/sh-index/topbar-indices')
    if (res.data && res.data.success && Array.isArray(res.data.data)) {
      // 过滤隐藏微盘股指标（防御旧缓存与接口返回污染）
      indicesData.value = res.data.data.filter(item => item && item.name !== '微盘股')
    }
  } catch (error) {
    console.error('获取顶部导航指数失败:', error)
  }
}

onMounted(() => {
  fetchIndices()
  // 10秒轮询，后端有60秒强缓存，不怕并发
  timer = setInterval(fetchIndices, 10000)
})

onUnmounted(() => {
  if (timer) clearInterval(timer)
})

const handleCommand = (command) => {
  if (command === 'logout') {
    userStore.logout()
    ElMessage.success('已退出登录')
    router.push('/login')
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
  overflow: hidden;
  margin: 0 20px;
  display: flex;
  align-items: center;
}

.top-indices-scroll {
  display: flex;
  gap: 20px;
  white-space: nowrap;
  animation: scroll 30s linear infinite;
  align-items: center;
}

.top-indices-scroll:hover {
  animation-play-state: paused;
}

.index-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  font-size: 14px;
  font-family: 'Inter', system-ui, -apple-system, sans-serif;
  background: transparent;
  padding: 4px 12px;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.2s ease;
}

.index-item:hover {
  transform: translateY(-1px);
  background: var(--bg-color-hover, rgba(0,0,0,0.06));
}

.index-name {
  color: var(--text-color-regular);
  font-size: 13px;
  font-weight: 500;
}

.index-price {
  font-weight: bold;
  font-size: 16px;
  line-height: 1.2;
}

.index-change {
  font-size: 12px;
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

@keyframes scroll {
  0% {
    transform: translateX(0);
  }
  100% {
    transform: translateX(-50%);
  }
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

