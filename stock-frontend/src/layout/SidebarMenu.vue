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
    <div class="collapse-btn" :title="collapsed ? '展开菜单' : '收起菜单'" @click="toggleCollapse">
      <el-icon :size="15">
        <DArrowLeft v-if="!collapsed" />
        <DArrowRight v-else />
      </el-icon>
      <span v-show="!collapsed" class="collapse-label">收起导航</span>
    </div>

    <!-- 菜单 -->
    <el-scrollbar class="menu-scrollbar">
      <!-- 常用收藏置顶区 -->
      <div v-if="!collapsed && favoriteItems.length" class="fav-section">
        <div class="fav-header">
          <span>★ 常用直达</span>
          <span class="fav-count tabular">{{ favoriteItems.length }}</span>
        </div>
        <div
          v-for="fav in favoriteItems"
          :key="`fav-${fav.path}`"
          class="fav-item"
          :class="{ 'is-active': activeMenu === fav.path }"
          @click="navigateToItem(fav)"
        >
          <span class="fav-item-label">{{ fav.label }}</span>
          <button
            type="button"
            class="pin-btn pinned"
            title="取消置顶"
            @click.stop="toggleFavorite(fav.path)"
          >
            ★
          </button>
        </div>
      </div>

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
            <el-icon :size="18">
              <component :is="getIcon(item.icon)" />
            </el-icon>
            <template #title>
              <div class="menu-title-row">
                <span class="menu-label-text">{{ item.label }}</span>
                <span class="menu-right-meta">
                  <span v-if="isMenuLocked(item.path)" class="menu-vip-pill">
                    VIP{{ routeVipMap[item.path] }}
                  </span>
                  <button
                    type="button"
                    class="pin-btn"
                    :class="{ pinned: isFavorite(item.path) }"
                    :title="isFavorite(item.path) ? '取消置顶' : '置顶到常用'"
                    @click.stop.prevent="toggleFavorite(item.path)"
                  >
                    {{ isFavorite(item.path) ? '★' : '☆' }}
                  </button>
                </span>
              </div>
            </template>
          </el-menu-item>

          <!-- 分组菜单 -->
          <el-sub-menu v-else :index="item.id" popper-class="sidebar-menu-popup">
            <template #title>
              <el-icon :size="18">
                <component :is="getIcon(item.icon)" />
              </el-icon>
              <span>{{ item.label }}</span>
            </template>
            <el-menu-item
              v-for="child in item.children"
              :key="child.id"
              :index="child.path"
            >
              <el-icon v-if="child.icon" :size="16">
                <component :is="getIcon(child.icon)" />
              </el-icon>
              <template #title>
                <div class="menu-title-row">
                  <span class="menu-label-text">{{ child.label }}</span>
                  <span class="menu-right-meta">
                    <span v-if="isMenuLocked(child.path)" class="menu-vip-pill">
                      VIP{{ routeVipMap[child.path] }}
                    </span>
                    <button
                      type="button"
                      class="pin-btn"
                      :class="{ pinned: isFavorite(child.path) }"
                      :title="isFavorite(child.path) ? '取消置顶' : '置顶到常用'"
                      @click.stop.prevent="toggleFavorite(child.path)"
                    >
                      {{ isFavorite(child.path) ? '★' : '☆' }}
                    </button>
                  </span>
                </div>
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
import { DArrowLeft, DArrowRight } from '@element-plus/icons-vue'
import KeppleLogo from '@/components/KeppleLogo.vue'
import { useMenu } from '@/composables/useMenu'
import { useTabs } from '@/composables/useTabs'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const route = useRoute()
const {
  menuConfig,
  favoriteItems,
  isFavorite,
  toggleFavorite,
  collapsed,
  toggleCollapse,
  getIcon,
  findMenuItem,
} = useMenu()
const { addTab } = useTabs()
const userStore = useUserStore()

const activeMenu = computed(() => route.path)
const emit = defineEmits(['close-drawer'])

function onMenuSelect(index) {
  const item = findMenuItem(index)
  addTab({ path: index, meta: { title: item?.label || index } })
  emit('close-drawer')
}

function navigateToItem(item) {
  if (!item?.path) return
  addTab({ path: item.path, meta: { title: item.label } })
  router.push(item.path)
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
.sidebar-menu {
  width: 264px;
  height: 100vh;
  background: var(--sidebar-bg-color);
  display: flex;
  flex-direction: column;
  border-right: 1px solid var(--sidebar-border-color);
  transition: width 0.25s cubic-bezier(0.4, 0, 0.2, 1), background-color 0.25s ease;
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
  height: 52px;
  padding: 0 14px;
  cursor: pointer;
  border-bottom: 1px solid var(--sidebar-divider-color);
  flex-shrink: 0;
  overflow: hidden;
  white-space: nowrap;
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
  height: 14px;
  background: var(--border-color-base);
  flex-shrink: 0;
}

.logo-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--logo-title-color);
  letter-spacing: 0.5px;
}

.logo-text-enter-active,
.logo-text-leave-active {
  transition: opacity 0.18s;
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
  gap: 6px;
  height: 30px;
  margin: 6px 10px 4px;
  border-radius: 6px;
  cursor: pointer;
  color: var(--text-color-secondary);
  font-size: 12px;
  border: 1px solid transparent;
  transition: all 0.18s;
  flex-shrink: 0;
}

.collapse-btn:hover {
  background: var(--sidebar-hover-bg);
  color: var(--sidebar-active-color);
  border-color: var(--border-color-lighter);
}

.collapsed .collapse-btn {
  margin: 6px 10px 4px;
}

/* 常用收藏区 */
.fav-section {
  margin: 4px 8px 8px;
  padding: 6px;
  border-radius: 8px;
  background: var(--surface-muted-bg);
  border: 1px solid var(--border-color-lighter);
}

.fav-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 2px 6px 5px;
  font-size: 12px;
  font-weight: 600;
  color: var(--text-color-secondary);
}

.fav-count {
  font-size: 12px;
  opacity: 0.8;
}

.fav-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  padding: 6px 8px;
  border-radius: 6px;
  font-size: 16px;
  color: var(--sidebar-text-color);
  cursor: pointer;
  transition: background-color 0.15s, color 0.15s;
}

.fav-item:hover {
  background: var(--sidebar-hover-bg);
  color: var(--sidebar-active-color);
}

.fav-item.is-active {
  background: var(--sidebar-active-bg);
  color: var(--sidebar-active-color);
  font-weight: 600;
}

.fav-item-label {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* Menu scroll area */
.menu-scrollbar {
  flex: 1;
  overflow-y: auto;
}

.sidebar-el-menu {
  border-right: none !important;
  background: transparent !important;
  padding-bottom: 12px;
}

/* Customize el-menu styles */
.sidebar-el-menu :deep(.el-menu-item),
.sidebar-el-menu :deep(.el-sub-menu__title) {
  margin: 2px 8px;
  border-radius: 7px;
  transition: background-color 0.16s, color 0.16s;
}

.sidebar-el-menu > :deep(.el-menu-item),
.sidebar-el-menu :deep(.el-sub-menu__title) {
  height: 46px;
  line-height: 46px;
  font-size: 16px;
  color: var(--sidebar-text-color);
  font-weight: 600;
}

.sidebar-el-menu :deep(.el-sub-menu .el-menu-item) {
  height: 46px;
  line-height: 46px;
  font-size: 16px;
  color: var(--sidebar-text-sub-color);
  font-weight: 500;
  padding-left: 30px !important;
  padding-right: 8px !important;
}

.sidebar-el-menu :deep(.el-menu-item .el-icon),
.sidebar-el-menu :deep(.el-sub-menu__title .el-icon) {
  color: inherit;
  font-size: 18px;
  margin-right: 9px;
}

.sidebar-el-menu :deep(.el-sub-menu .el-menu-item .el-icon) {
  font-size: 15px;
  margin-right: 8px;
}

.sidebar-el-menu :deep(.el-sub-menu__icon-arrow) {
  font-size: 12px;
}

.menu-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  width: 100%;
  min-width: 0;
}

.menu-label-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.menu-right-meta {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

.menu-vip-pill {
  font-size: 12px;
  line-height: 1.3;
  font-weight: 700;
  padding: 1px 4px;
  border-radius: 4px;
  background: rgba(245, 158, 11, 0.14);
  color: #f59e0b;
}

.pin-btn {
  border: none;
  background: transparent;
  padding: 0 2px;
  font-size: 13px;
  line-height: 1;
  color: var(--text-color-placeholder);
  cursor: pointer;
  opacity: 0;
  transition: opacity 0.15s, color 0.15s;
}

.sidebar-el-menu :deep(.el-menu-item:hover) .pin-btn,
.fav-item:hover .pin-btn,
.pin-btn.pinned {
  opacity: 1;
}

.pin-btn.pinned,
.pin-btn:hover {
  color: #f59e0b;
}

.sidebar-el-menu :deep(.el-menu-item:hover),
.sidebar-el-menu :deep(.el-sub-menu__title:hover) {
  background: var(--sidebar-hover-bg);
  color: var(--sidebar-active-color);
}

.sidebar-el-menu :deep(.el-menu-item.is-active),
.sidebar-el-menu :deep(.el-sub-menu.is-active > .el-sub-menu__title) {
  color: var(--sidebar-active-color);
}

.sidebar-el-menu :deep(.el-menu-item.is-active) {
  background: var(--sidebar-active-bg);
  font-weight: 600;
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

.tabular {
  font-variant-numeric: tabular-nums;
}

:global(.sidebar-menu-popup .el-menu-item) {
  height: 46px;
  line-height: 46px;
  font-size: 16px;
}
</style>
