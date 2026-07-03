<template>
  <div class="dynamic-tabs">
    <div class="tabs-scroll" ref="tabsScrollRef">
      <div class="tabs-list">
        <div
          v-for="tab in tabs"
          :key="tab.path"
          class="tab-item"
          :class="{ active: activeTab === tab.path }"
          @click="onTabClick(tab)"
          @contextmenu.prevent="onContextMenu($event, tab)"
        >
          <span class="tab-label">{{ tab.label }}</span>
          <span
            v-if="tab.closable"
            class="tab-close"
            @click.stop="onTabClose(tab.path)"
          >
            <el-icon :size="12"><Close /></el-icon>
          </span>
        </div>
      </div>
    </div>

    <!-- 右侧操作 -->
    <div class="tabs-actions">
      <el-dropdown trigger="click" @command="onDropdown">
        <span class="action-btn">
          <el-icon :size="14"><ArrowDown /></el-icon>
        </span>
        <template #dropdown>
          <el-dropdown-menu>
            <el-dropdown-item command="close-others">关闭其他</el-dropdown-item>
            <el-dropdown-item command="close-all">关闭全部标签</el-dropdown-item>
          </el-dropdown-menu>
        </template>
      </el-dropdown>
    </div>

    <!-- 右键菜单 -->
    <teleport to="body">
      <div
        v-if="contextMenu.visible"
        class="tab-context-menu"
        :style="{ left: contextMenu.x + 'px', top: contextMenu.y + 'px' }"
        @click.stop
      >
        <div class="context-item" @click="onContextAction('close')">关闭当前</div>
        <div class="context-item" @click="onContextAction('close-others')">关闭其他</div>
        <div class="context-item" @click="onContextAction('close-all')">关闭全部</div>
      </div>
    </teleport>
  </div>
</template>

<script setup>
import { ref, watch, onMounted, onUnmounted } from 'vue'
import { Close, ArrowDown } from '@element-plus/icons-vue'
import { useTabs } from '@/composables/useTabs'

const { tabs, activeTab, setActiveTab, removeTab, closeOtherTabs, closeAllTabs } = useTabs()

const contextMenu = ref({ visible: false, x: 0, y: 0, path: '' })
const tabsScrollRef = ref(null)

function onTabClick(tab) {
  setActiveTab(tab.path)
}

function onTabClose(path) {
  removeTab(path)
}

function onContextMenu(e, tab) {
  contextMenu.value = { visible: true, x: e.clientX, y: e.clientY, path: tab.path }
}

function hideContextMenu() {
  contextMenu.value.visible = false
}

function onContextAction(action) {
  if (action === 'close') {
    removeTab(contextMenu.value.path)
  } else if (action === 'close-others') {
    closeOtherTabs(contextMenu.value.path)
  } else if (action === 'close-all') {
    closeAllTabs()
  }
  hideContextMenu()
}

function onDropdown(command) {
  const current = activeTab.value
  if (command === 'close-others') {
    closeOtherTabs(current)
  } else if (command === 'close-all') {
    closeAllTabs()
  }
}

// Click outside to hide context menu
function onBodyClick() {
  hideContextMenu()
}

onMounted(() => {
  document.addEventListener('click', onBodyClick)
})
onUnmounted(() => {
  document.removeEventListener('click', onBodyClick)
})
</script>

<style scoped>
.dynamic-tabs {
  display: flex;
  align-items: center;
  height: 40px;
  background: var(--tabs-bg-color);
  border-bottom: 1px solid var(--sidebar-border-color);
  padding: 0 8px;
  gap: 4px;
  flex-shrink: 0;
}

.tabs-scroll {
  flex: 1;
  overflow-x: auto;
  overflow-y: hidden;
  white-space: nowrap;
}

.tabs-scroll::-webkit-scrollbar {
  height: 0;
}

.tabs-list {
  display: flex;
  align-items: center;
  gap: 4px;
  height: 100%;
  padding: 4px 0;
}

.tab-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 10px;
  border-radius: 6px;
  font-size: 12px;
  color: var(--text-color-regular);
  background: var(--tab-bg-color);
  border: 1px solid var(--tab-border-color);
  cursor: pointer;
  white-space: nowrap;
  user-select: none;
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
  flex-shrink: 0;
}

.tab-item:hover {
  color: var(--el-color-primary);
  border-color: var(--el-color-primary-light-7);
}

.tab-item.active {
  background: var(--tab-active-bg);
  color: var(--tab-active-color);
  border-color: var(--tab-active-bg);
  font-weight: 600;
}

.tab-item.active:hover {
  color: var(--tab-active-color);
  border-color: var(--tab-active-bg);
}

.tab-label {
  max-width: 120px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.tab-close {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  transition: all 0.15s;
  flex-shrink: 0;
}

.tab-close:hover {
  background: rgba(0, 0, 0, 0.12);
  color: #F56C6C;
}

.tab-item.active .tab-close:hover {
  background: rgba(255, 255, 255, 0.25);
  color: #fff;
}

/* Actions */
.tabs-actions {
  display: flex;
  align-items: center;
  flex-shrink: 0;
}

.action-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 6px;
  cursor: pointer;
  color: var(--text-color-secondary);
  transition: all 0.2s;
}

.action-btn:hover {
  background: var(--border-color-lighter);
  color: var(--text-color-regular);
}

.tab-context-menu {
  position: fixed;
  z-index: 10000;
  background: var(--card-bg-color);
  border-radius: 8px;
  box-shadow: 0 6px 24px rgba(0, 0, 0, 0.12);
  padding: 4px 0;
  min-width: 120px;
  border: 1px solid var(--border-color-lighter);
}

.context-item {
  padding: 8px 16px;
  font-size: 13px;
  color: var(--text-color-primary);
  cursor: pointer;
  transition: all 0.15s;
}

.context-item:hover {
  background: var(--sidebar-hover-bg);
  color: var(--el-color-primary);
}
</style>
