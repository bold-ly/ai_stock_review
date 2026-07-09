<template>
  <div class="app-layout">
    <!-- 左侧导航栏 -->
    <SidebarMenu />

    <!-- 右侧内容区 -->
    <div class="layout-right" :class="{ 'sidebar-collapsed': collapsed }">
      <!-- 顶部操作栏 -->
      <TopHeader />

      <!-- 顶部动态标签栏 -->
      <DynamicTabs />

      <!-- 内容工作区 -->
      <div class="layout-content">
        <router-view v-slot="{ Component }">
          <keep-alive :max="15">
            <component :is="Component" />
          </keep-alive>
        </router-view>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import SidebarMenu from './SidebarMenu.vue'
import TopHeader from './TopHeader.vue'
import DynamicTabs from './DynamicTabs.vue'
import { useMenu } from '@/composables/useMenu'

const { collapsed } = useMenu()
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
