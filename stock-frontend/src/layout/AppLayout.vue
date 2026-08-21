<template>
  <div class="app-layout">
    <!-- 左侧导航栏 (Desktop) -->
    <SidebarMenu v-if="!isMobile" />
    
    <!-- 移动端侧边栏抽屉 -->
    <el-drawer
      v-if="isMobile"
      v-model="drawerVisible"
      direction="ltr"
      :with-header="false"
      size="236px"
      class="mobile-sidebar-drawer"
      append-to-body
    >
      <SidebarMenu @close-drawer="drawerVisible = false" />
    </el-drawer>

    <!-- 右侧内容区 -->
    <div class="layout-right" :class="{ 'sidebar-collapsed': collapsed && !isMobile, 'is-mobile': isMobile }">
      <!-- 顶部操作栏 -->
      <TopHeader @toggle-drawer="drawerVisible = true" />

      <!-- 顶部动态标签栏 -->
      <DynamicTabs />

      <!-- 内容工作区 -->
      <div class="layout-content">
        <LockOverlay :isLocked="isRouteLocked" :requiredVip="currentRequiredVip">
          <router-view v-slot="{ Component }">
            <keep-alive :max="15">
              <component :is="Component" />
            </keep-alive>
          </router-view>
        </LockOverlay>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, provide, watch, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import SidebarMenu from './SidebarMenu.vue'
import TopHeader from './TopHeader.vue'
import DynamicTabs from './DynamicTabs.vue'
import LockOverlay from '@/components/LockOverlay.vue'
import { useMenu } from '@/composables/useMenu'
import { useMobile } from '@/composables/useMobile'
import { useUserStore } from '@/stores/user'

const { collapsed } = useMenu()
const { isMobile } = useMobile()
const drawerVisible = ref(false)
const route = useRoute()
const userStore = useUserStore()

const isRouteLocked = computed(() => {
  const reqVip = route.meta.requiredVip || 0
  const userVip = userStore.userInfo?.is_admin ? 99 : (userStore.userInfo?.vip_level || 0)
  return userVip < reqVip
})

const currentRequiredVip = computed(() => route.meta.requiredVip || 0)

// Provide isMobile to child components if they need it
provide('isMobile', isMobile)

// 全局路由拦截：解决 keep-alive 导致所有包含 ECharts 图表的页面切回时白屏的问题
watch(
  () => route.path,
  async () => {
    await nextTick()
    // 给一点延迟确保从缓存挂载完毕
    setTimeout(() => {
      window.dispatchEvent(new Event('resize'))
    }, 150)
  }
)
</script>

<style scoped>
.app-layout {
  display: flex;
  height: 100vh;
  overflow: hidden;
  background: var(--bg-color);
}

.layout-right {
  margin-left: 236px;
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  overflow: hidden;
  transition: margin-left 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.layout-right.sidebar-collapsed {
  margin-left: 64px;
}

.layout-right.is-mobile {
  margin-left: 0 !important;
}

.layout-content {
  flex: 1;
  min-height: 0;
  overflow-x: hidden;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  background: var(--page-bg-color);
  border-top: 2px solid var(--content-top-border, transparent);
  box-shadow: inset 0 3px 6px var(--content-top-highlight, transparent);
}
</style>
<style>
/* 移动端 Drawer 样式覆盖 */
.mobile-sidebar-drawer .el-drawer__body {
  padding: 0;
}
</style>
