<template>
  <el-container class="admin-layout">
    <el-aside width="240px" class="admin-sidebar">
      <div class="logo-area">
        <el-icon class="logo-icon"><Platform /></el-icon>
        <span class="logo-text">管理后台</span>
      </div>
      <el-menu
        :default-active="route.path"
        class="admin-menu"
        router
      >
        <el-menu-item index="/admin/dashboard">
          <el-icon><DataBoard /></el-icon>
          <span>概览</span>
        </el-menu-item>
        <el-sub-menu index="user">
          <template #title>
            <el-icon><User /></el-icon>
            <span>用户管理</span>
          </template>
          <el-menu-item index="/admin/users">用户列表</el-menu-item>
          <el-menu-item index="/admin/cdks">卡密生成</el-menu-item>
          <el-menu-item index="/admin/referrals">推荐拉新管理</el-menu-item>
        </el-sub-menu>
        <el-sub-menu index="log">
          <template #title>
            <el-icon><Document /></el-icon>
            <span>系统日志</span>
          </template>
          <el-menu-item index="/admin/logs">登录与使用记录</el-menu-item>
        </el-sub-menu>
        <el-sub-menu index="ai">
          <template #title>
            <el-icon><Cpu /></el-icon>
            <span>大模型监控</span>
          </template>
          <el-menu-item index="/admin/token-usage">Token用量统计</el-menu-item>
        </el-sub-menu>
      </el-menu>
    </el-aside>
    <el-container class="admin-main-container">
      <el-header class="admin-header">
        <div class="header-left">
          <el-breadcrumb separator="/">
            <el-breadcrumb-item :to="{ path: '/admin/dashboard' }">首页</el-breadcrumb-item>
            <el-breadcrumb-item>{{ currentRouteTitle }}</el-breadcrumb-item>
          </el-breadcrumb>
        </div>
        <div class="header-right">
          <ThemeSwitcher variant="header" />
          <el-button type="primary" link @click="goHome">返回前台</el-button>
          <el-dropdown>
            <span class="user-dropdown">
              <el-avatar :size="32" :src="adminAvatarSrc" />
              <span class="username">Admin <el-icon><CaretBottom /></el-icon></span>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item @click="goToProfile">个人中心</el-dropdown-item>
                <el-dropdown-item @click="logout">退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </el-header>
      <el-main class="admin-main">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup>
import { ElMessage } from "element-plus"
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Platform, DataBoard, User, Document, CaretBottom, Cpu } from '@element-plus/icons-vue'
import { useUserStore } from '@/stores/user'
import { resolveUserAvatar } from '@/utils/profileCenter'
import ThemeSwitcher from '@/components/ThemeSwitcher.vue'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()

const adminAvatarSrc = computed(() => resolveUserAvatar(userStore.userInfo?.avatar))

const currentRouteTitle = computed(() => route.meta.title || '概览')

const goHome = () => {
  router.push('/')
}

const goToProfile = () => {
  router.push('/profile')
}

const logout = () => {
  userStore.logout().catch(() => ElMessage.warning("本机已退出，服务端未确认会话注销"))
  router.push('/login')
}
</script>

<style scoped>
.admin-layout {
  height: 100vh;
  width: 100vw;
  overflow: hidden;
  background-color: var(--bg-color, #f0f2f5);
  color: var(--text-color-primary, #303133);
}

.admin-sidebar {
  background-color: var(--sidebar-bg-color, #ffffff);
  border-right: 1px solid var(--sidebar-border-color, #e8eaed);
  display: flex;
  flex-direction: column;
  transition: width 0.3s, background-color 0.25s ease;
}

.logo-area {
  height: 60px;
  display: flex;
  align-items: center;
  padding: 0 24px;
  color: var(--logo-title-color, #1a1a2e);
  font-size: 18px;
  font-weight: bold;
  border-bottom: 1px solid var(--sidebar-divider-color, #f0f2f5);
  box-sizing: border-box;
}

.logo-icon {
  font-size: 24px;
  margin-right: 12px;
  color: var(--el-color-primary, #409eff);
}

.admin-menu {
  border-right: none;
  flex: 1;
  background-color: transparent;
  --el-menu-bg-color: transparent;
  --el-menu-text-color: var(--sidebar-text-color, #303133);
  --el-menu-hover-bg-color: var(--sidebar-hover-bg, rgba(64, 158, 255, 0.06));
  --el-menu-active-color: var(--sidebar-active-color, #409eff);
}

.admin-menu :deep(.el-menu-item),
.admin-menu :deep(.el-sub-menu__title) {
  color: var(--sidebar-text-color, #303133);
}

.admin-menu :deep(.el-menu-item:hover),
.admin-menu :deep(.el-sub-menu__title:hover) {
  background-color: var(--sidebar-hover-bg, rgba(64, 158, 255, 0.06));
}

.admin-menu :deep(.el-menu-item.is-active) {
  background-color: var(--sidebar-active-bg, rgba(64, 158, 255, 0.08));
  color: var(--sidebar-active-color, #409eff) !important;
  font-weight: 600;
}

.admin-header {
  height: 60px;
  background-color: var(--header-bg-color, #ffffff);
  border-bottom: 1px solid var(--border-color-light, #e4e7ed);
  box-shadow: var(--dash-panel-shadow, 0 1px 4px rgba(0, 21, 41, 0.08));
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  z-index: 10;
}

.admin-header :deep(.el-breadcrumb__inner),
.admin-header :deep(.el-breadcrumb__separator) {
  color: var(--text-color-regular, #606266);
}

.admin-header :deep(.el-breadcrumb__item:last-child .el-breadcrumb__inner) {
  color: var(--text-color-primary, #303133);
}

.header-right {
  display: flex;
  align-items: center;
  gap: 20px;
}

.user-dropdown {
  display: flex;
  align-items: center;
  cursor: pointer;
  color: var(--text-color-regular, #606266);
}

.username {
  margin-left: 8px;
  font-size: 14px;
  display: flex;
  align-items: center;
  gap: 4px;
}

.admin-main {
  padding: 24px;
  box-sizing: border-box;
  overflow-y: auto;
  overflow-x: hidden;
}
</style>
