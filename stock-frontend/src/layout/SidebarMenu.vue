<template>
  <div class="sidebar-menu" :class="{ collapsed }">
    <!-- Logo 区域 -->
    <div class="sidebar-logo" @click="$router.push('/')">
      <KeppleLogo size="sm" :show-text="!collapsed" />
      <transition name="logo-text">
        <div v-show="!collapsed" class="logo-text">
          <span class="logo-divider"></span>
          <span class="logo-title">开宝乐</span>
        </div>
      </transition>
    </div>

    <!-- 折叠按钮 -->
    <div class="collapse-btn" @click="toggleCollapse">
      <el-icon :size="16">
        <DArrowLeft v-if="!collapsed" />
        <DArrowRight v-else />
      </el-icon>
    </div>

    <!-- 菜单 -->
    <el-scrollbar class="menu-scrollbar">
      <el-menu
        :default-active="activeMenu"
        :collapse="collapsed"
        :collapse-transition="true"
        router
        class="sidebar-el-menu"
        @select="onMenuSelect"
      >
        <template v-for="item in menuConfig" :key="item.id">
          <!-- 叶子菜单 -->
          <el-menu-item v-if="!item.children" :index="item.path">
            <el-icon :size="20">
              <component :is="getIcon(item.icon)" />
            </el-icon>
            <template #title>
              {{ item.label }}
              <el-icon v-if="isMenuLocked(item.path)" class="menu-lock-icon" :size="14"><Lock /></el-icon>
            </template>
          </el-menu-item>

          <!-- 分组菜单 -->
          <el-sub-menu v-else :index="item.id">
            <template #title>
              <el-icon :size="20">
                <component :is="getIcon(item.icon)" />
              </el-icon>
              <span>{{ item.label }}</span>
            </template>
            <el-menu-item
              v-for="child in item.children"
              :key="child.id"
              :index="child.path"
            >
              <el-icon v-if="child.icon" :size="18">
                <component :is="getIcon(child.icon)" />
              </el-icon>
              <template #title>
                {{ child.label }}
                <el-icon v-if="isMenuLocked(child.path)" class="menu-lock-icon" :size="14"><Lock /></el-icon>
              </template>
            </el-menu-item>
          </el-sub-menu>
        </template>
      </el-menu>
    </el-scrollbar>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { DArrowLeft, DArrowRight, TrendCharts, Lock } from '@element-plus/icons-vue'
import KeppleLogo from '@/components/KeppleLogo.vue'
import { useMenu } from '@/composables/useMenu'
import { useTabs } from '@/composables/useTabs'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const route = useRoute()
const { menuConfig, collapsed, toggleCollapse, getIcon, findMenuItem } = useMenu()
const { addTab } = useTabs()
const userStore = useUserStore()

const activeMenu = computed(() => route.path)
const emit = defineEmits(['close-drawer'])

function onMenuSelect(index) {
  const item = findMenuItem(index)
  addTab({ path: index, meta: { title: item?.label || index } })
  emit('close-drawer')
}

// 提取所有路由的 requiredVip
const routeVipMap = computed(() => {
  const map = {}
  router.getRoutes().forEach(r => {
    map[r.path] = r.meta?.requiredVip || 0
  })
  return map
})

const isMenuLocked = (path) => {
  const reqVip = routeVipMap.value[path] || 0
  const userVip = userStore.userInfo?.is_admin ? 99 : (userStore.userInfo?.vip_level || 0)
  return userVip < reqVip
}
</script>

<style scoped>
.menu-lock-icon {
  margin-left: 6px;
  color: #e6a23c;
  vertical-align: middle;
}
.sidebar-menu {
  width: 236px;
  height: 100vh;
  background: var(--sidebar-bg-color);
  display: flex;
  flex-direction: column;
  border-right: 1px solid var(--sidebar-border-color);
  transition: width 0.3s cubic-bezier(0.4, 0, 0.2, 1), background-color 0.3s ease;
  position: fixed;
  left: 0;
  top: 0;
  z-index: 100;
  overflow: hidden;
}

.sidebar-menu.collapsed {
  width: 64px;
}

/* Logo */
.sidebar-logo {
  display: flex;
  align-items: center;
  height: 60px;
  padding: 0 16px;
  cursor: pointer;
  border-bottom: 1px solid var(--sidebar-divider-color);
  flex-shrink: 0;
  overflow: hidden;
  white-space: nowrap;
}

.logo-icon {
  width: 32px;
  height: 32px;
  background: linear-gradient(135deg, #00f0ff 0%, #38bdf8 45%, #2563eb 100%);
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  box-shadow: 0 0 12px rgba(0, 240, 255, 0.4);
}

.logo-icon-char {
  color: #070a13;
  font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  font-size: 19px;
  font-weight: 900;
  line-height: 1;
  letter-spacing: -0.5px;
}

.logo-text {
  margin-left: 8px;
  overflow: hidden;
  display: flex;
  align-items: center;
  gap: 8px;
  white-space: nowrap;
}

.logo-divider {
  width: 1px;
  height: 15px;
  background: rgba(148, 163, 184, 0.45);
  flex-shrink: 0;
}

.logo-title {
  font-size: 17px;
  font-weight: 800;
  background: linear-gradient(90deg, #00f0ff 0%, #38bdf8 50%, #3b82f6 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  color: transparent;
  letter-spacing: 0.8px;
  filter: drop-shadow(0 0 8px rgba(0, 240, 255, 0.25));
}

.logo-text-enter-active,
.logo-text-leave-active {
  transition: opacity 0.2s;
}

.logo-text-enter-from,
.logo-text-leave-to {
  opacity: 0;
}

/* Collapse button */
.collapse-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 36px;
  margin: 8px 12px;
  border-radius: 6px;
  cursor: pointer;
  color: var(--text-color-secondary);
  transition: all 0.2s;
  flex-shrink: 0;
}

.collapse-btn:hover {
  background: var(--sidebar-hover-bg);
  color: var(--el-color-primary);
}

.collapsed .collapse-btn {
  margin: 8px 10px;
}

/* Menu scroll area */
.menu-scrollbar {
  flex: 1;
  overflow-y: auto;
}

.sidebar-el-menu {
  border-right: none !important;
  background: transparent !important;
}

/* Customize el-menu styles */
.sidebar-el-menu :deep(.el-menu-item),
.sidebar-el-menu :deep(.el-sub-menu__title) {
  margin: 2px 8px;
  border-radius: 8px;
  transition: all 0.2s;
}

.sidebar-el-menu > :deep(.el-menu-item),
.sidebar-el-menu :deep(.el-sub-menu__title) {
  height: 46px;
  line-height: 46px;
  font-size: 17px;
  color: var(--sidebar-text-color);
  font-weight: 600;
}

.sidebar-el-menu :deep(.el-sub-menu .el-menu-item) {
  height: 44px;
  line-height: 44px;
  font-size: 16px;
  color: var(--sidebar-text-sub-color);
  font-weight: 500;
}

.sidebar-el-menu :deep(.el-menu-item .el-icon),
.sidebar-el-menu :deep(.el-sub-menu__title .el-icon) {
  color: inherit;
  font-size: 20px;
  margin-right: 10px;
}

.sidebar-el-menu :deep(.el-sub-menu .el-menu-item .el-icon) {
  font-size: 18px;
}

.sidebar-el-menu :deep(.el-sub-menu__icon-arrow) {
  font-size: 14px;
}

.sidebar-el-menu :deep(.el-menu-item:hover),
.sidebar-el-menu :deep(.el-sub-menu__title:hover) {
  background: var(--sidebar-hover-bg);
  color: var(--sidebar-active-color);
}

.sidebar-el-menu :deep(.el-menu-item:hover .menu-nav-icon),
.sidebar-el-menu :deep(.el-sub-menu__title:hover .menu-nav-icon) {
  transform: scale(1.1) translateY(-0.5px);
}

.sidebar-el-menu :deep(.el-menu-item:hover .duotone-fill),
.sidebar-el-menu :deep(.el-sub-menu__title:hover .duotone-fill) {
  opacity: 0.28;
}

.sidebar-el-menu :deep(.el-menu-item.is-active),
.sidebar-el-menu :deep(.el-sub-menu.is-active > .el-sub-menu__title) {
  color: var(--sidebar-active-color);
}

.sidebar-el-menu :deep(.el-menu-item.is-active) {
  background: var(--sidebar-active-bg);
  font-weight: 700;
}

.sidebar-el-menu :deep(.el-menu-item.is-active .menu-nav-icon),
.sidebar-el-menu :deep(.el-sub-menu.is-active > .el-sub-menu__title .menu-nav-icon) {
  filter: drop-shadow(0 0 6px rgba(56, 189, 248, 0.35));
}

.sidebar-el-menu :deep(.el-menu-item.is-active .duotone-fill),
.sidebar-el-menu :deep(.el-sub-menu.is-active > .el-sub-menu__title .duotone-fill) {
  opacity: 0.34;
}

/* Collapsed state adjustments */
.collapsed .sidebar-logo {
  padding: 0;
  justify-content: center;
}

.collapsed .sidebar-el-menu :deep(.el-menu-item),
.collapsed .sidebar-el-menu :deep(.el-sub-menu__title) {
  margin: 2px 6px;
  padding: 0 !important;
  justify-content: center;
}

.collapsed .sidebar-el-menu :deep(.el-tooltip__trigger) {
  padding: 0 !important;
  justify-content: center;
}

.collapsed .sidebar-el-menu :deep(.el-icon) {
  margin: 0 !important;
}

.collapsed .collapse-btn .el-icon {
  margin: 0 !important;
}
</style>
