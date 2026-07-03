<template>
  <div class="sidebar-menu" :class="{ collapsed }">
    <!-- Logo 区域 -->
    <div class="sidebar-logo" @click="$router.push('/')">
      <div class="logo-icon">
        <el-icon :size="collapsed ? 24 : 22"><TrendCharts /></el-icon>
      </div>
      <transition name="logo-text">
        <div v-show="!collapsed" class="logo-text">
          <span class="logo-title">股市复盘系统</span>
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
            <template #title>{{ item.label }}</template>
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
              <template #title>{{ child.label }}</template>
            </el-menu-item>
          </el-sub-menu>
        </template>
      </el-menu>
    </el-scrollbar>

    <!-- 底部：主题切换 -->
    <div class="sidebar-footer" v-show="!collapsed">
      <ThemeSwitcher />
    </div>
    <div class="sidebar-footer-collapsed" v-show="collapsed">
      <ThemeSwitcher compact />
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { DArrowLeft, DArrowRight, TrendCharts } from '@element-plus/icons-vue'
import { useMenu } from '@/composables/useMenu'
import { useTabs } from '@/composables/useTabs'
import ThemeSwitcher from '@/components/ThemeSwitcher.vue'

const route = useRoute()
const { menuConfig, collapsed, toggleCollapse, getIcon, findMenuItem } = useMenu()
const { addTab } = useTabs()

const activeMenu = computed(() => route.path)

function onMenuSelect(index) {
  const item = findMenuItem(index)
  addTab({ path: index, meta: { title: item?.label || index } })
}
</script>

<style scoped>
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
  background: linear-gradient(135deg, var(--logo-gradient-start), var(--logo-gradient-end));
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  flex-shrink: 0;
}

.logo-text {
  margin-left: 10px;
  overflow: hidden;
}

.logo-title {
  font-size: 20px;
  font-weight: 700;
  color: var(--logo-title-color);
  letter-spacing: 0.5px;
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

.sidebar-el-menu :deep(.el-menu-item.is-active) {
  background: var(--sidebar-active-bg);
  color: var(--sidebar-active-color);
  font-weight: 700;
}

/* Footer */
.sidebar-footer {
  padding: 14px 16px 16px;
  border-top: 1px solid var(--sidebar-divider-color);
  flex-shrink: 0;
}

.sidebar-footer-collapsed {
  padding: 12px 0;
  border-top: 1px solid var(--sidebar-divider-color);
  flex-shrink: 0;
  display: flex;
  justify-content: center;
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
