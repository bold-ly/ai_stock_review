<template>
  <div id="app">
    <!-- 全局顶部导航栏 -->
    <el-header class="app-header">
      <div class="header-left">
        <h1 class="system-title" @click="$router.push('/')">股市复盘系统</h1>
        <el-tabs v-model="activeTab" class="nav-tabs">
          <el-tab-pane label="首页" name="home"></el-tab-pane>
          <el-tab-pane label="新闻词云图" name="news"></el-tab-pane>
          <el-tab-pane label="AI新闻分析" name="news-analysis"></el-tab-pane>
          <el-tab-pane label="A股人气排行" name="popularity-rank"></el-tab-pane>
          <el-tab-pane label="严重异动监控" name="anomaly-monitor"></el-tab-pane>
          <el-tab-pane label="自定义模块" name="custom"></el-tab-pane>
        </el-tabs>
      </div>
      <div class="header-right">
        <el-button
          v-if="showRefresh"
          type="primary"
          :icon="Refresh"
          :loading="isRefreshing"
          @click="handleRefresh"
        >
          {{ isRefreshing ? '刷新中...' : '刷新数据' }}
        </el-button>
        <span class="update-time">{{ currentTime }}</span>
        <el-dropdown>
          <el-avatar :size="32" src="/avatar.png" />
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item>个人设置</el-dropdown-item>
              <el-dropdown-item>退出登录</el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </el-header>
    <router-view v-slot="{ Component }">
      <keep-alive>
        <component :is="Component" />
      </keep-alive>
    </router-view>
  </div>
</template>

<script setup>
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { Refresh } from '@element-plus/icons-vue'

const router = useRouter()
const route = useRoute()

// 是否显示刷新按钮
const showRefresh = computed(() => route.path === '/' || route.path === '/news')
// 当前页面名称
const currentPage = computed(() => route.path === '/' ? 'home' : 'news')

// 刷新状态（通过事件总线与子页面通信）
const isRefreshing = ref(false)

// 刷新处理
const handleRefresh = () => {
  isRefreshing.value = true
  const page = currentPage.value
  window.dispatchEvent(new CustomEvent(`${page}-refresh`, {
    detail: { done: () => { isRefreshing.value = false } }
  }))
}

// 根据当前路由设置激活的 tab
const routeToTab = {
  '/': 'home',
  '/news': 'news',
  '/news-analysis': 'news-analysis',
  '/popularity-rank': 'popularity-rank',
  '/anomaly-monitor': 'anomaly-monitor',
  '/custom': 'custom'
}
const activeTab = ref(routeToTab[route.path] || 'home')

// 监听路由变化，同步 tab 状态
watch(() => route.path, (path) => {
  activeTab.value = routeToTab[path] || 'home'
})

// 监听 tab 切换，跳转路由
watch(activeTab, (val) => {
  const tabToRoute = {
    home: '/',
    news: '/news',
    'news-analysis': '/news-analysis',
    'popularity-rank': '/popularity-rank',
    'anomaly-monitor': '/anomaly-monitor',
    custom: '/custom'
  }
  const targetPath = tabToRoute[val] || '/'
  if (route.path !== targetPath) {
    router.push(targetPath)
  }
})

// 时间显示
const currentTime = ref('')
let timer = null
const updateTime = () => {
  const now = new Date()
  currentTime.value = now.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}
onMounted(() => {
  updateTime()
  timer = setInterval(updateTime, 60000)
})
onUnmounted(() => {
  if (timer) clearInterval(timer)
})
</script>

<style>
#app {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, 'Helvetica Neue', sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  color: #2c3e50;
  min-height: 100vh;
}

* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  background-color: #f5f7fa;
}

.app-header {
  background: white;
  border-bottom: 1px solid #e4e7ed;
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 0 24px;
  height: 64px;
  position: sticky;
  top: 0;
  z-index: 100;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 32px;
}

.system-title {
  margin: 0;
  font-size: 20px;
  font-weight: 600;
  color: #303133;
  cursor: pointer;
  white-space: nowrap;
}

.nav-tabs {
  margin-bottom: 0;
}

.nav-tabs :deep(.el-tabs__header) {
  margin: 0;
}

.nav-tabs :deep(.el-tabs__nav-wrap::after) {
  display: none;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 16px;
}

.header-right .el-button {
  transition: all 0.3s ease;
}

.header-right .el-button:not(.is-link):hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.3);
}

.update-time {
  font-size: 14px;
  color: #909399;
}

@media (max-width: 768px) {
  .header-left {
    gap: 16px;
  }
  .system-title {
    font-size: 16px;
  }
}
</style>
