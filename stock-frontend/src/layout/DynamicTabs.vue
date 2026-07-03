<template>
  <div class="dynamic-tabs">
    <div class="tabs-scroll" ref="tabsScrollRef">
      <div class="tabs-list">
        <div
          v-for="(tab, index) in tabs"
          :key="tab.path"
          class="tab-item"
          :class="{
            active: activeTab === tab.path,
            dragging: dragIndex === index,
            'drag-over': dragOverIndex === index && dragIndex !== index,
            pinned: !tab.closable,
          }"
          :draggable="tab.closable"
          @click="onTabClick(tab)"
          @contextmenu.prevent="onContextMenu($event, tab)"
          @dragstart="onDragStart($event, index, tab)"
          @dragover.prevent="onDragOver($event, index, tab)"
          @dragenter.prevent="onDragEnter(index, tab)"
          @dragleave="onDragLeave(index)"
          @drop.prevent="onDrop(index, tab)"
          @dragend="onDragEnd"
        >
          <span v-if="tab.closable" class="tab-drag-hint" aria-hidden="true">⋮⋮</span>
          <span class="tab-label">{{ tab.label }}</span>
          <span
            v-if="tab.closable"
            class="tab-close"
            @click.stop="onTabClose(tab.path)"
          >
            <el-icon :size="14"><Close /></el-icon>
          </span>
        </div>
      </div>
    </div>

    <!-- 右侧操作 -->
    <div class="tabs-actions">
      <el-dropdown trigger="click" @command="onDropdown">
        <span class="action-btn">
          <el-icon :size="16"><ArrowDown /></el-icon>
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
import { ref, onMounted, onUnmounted } from 'vue'
import { Close, ArrowDown } from '@element-plus/icons-vue'
import { useTabs } from '@/composables/useTabs'

const {
  tabs,
  activeTab,
  setActiveTab,
  removeTab,
  closeOtherTabs,
  closeAllTabs,
  reorderTabs,
} = useTabs()

const contextMenu = ref({ visible: false, x: 0, y: 0, path: '' })
const tabsScrollRef = ref(null)
const dragIndex = ref(-1)
const dragOverIndex = ref(-1)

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

function onDragStart(e, index, tab) {
  if (!tab.closable) {
    e.preventDefault()
    return
  }
  dragIndex.value = index
  dragOverIndex.value = -1
  e.dataTransfer.effectAllowed = 'move'
  e.dataTransfer.setData('text/plain', String(index))
}

function onDragOver(e, index, tab) {
  if (dragIndex.value < 0) return
  if (!tab.closable || index === 0) return
  e.dataTransfer.dropEffect = 'move'
  dragOverIndex.value = index
}

function onDragEnter(index, tab) {
  if (dragIndex.value < 0) return
  if (!tab.closable || index === 0) return
  dragOverIndex.value = index
}

function onDragLeave(index) {
  if (dragOverIndex.value === index) {
    dragOverIndex.value = -1
  }
}

function onDrop(index, tab) {
  if (dragIndex.value < 0 || !tab.closable || index === 0) return
  reorderTabs(dragIndex.value, index)
  onDragEnd()
}

function onDragEnd() {
  dragIndex.value = -1
  dragOverIndex.value = -1
}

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
  height: 56px;
  background: var(--tab-bar-bg, var(--tabs-bg-color));
  border-bottom: 3px solid var(--tab-bar-divider, var(--tab-bar-border, var(--sidebar-border-color)));
  box-shadow: var(--tab-bar-shadow, 0 4px 14px rgba(0, 0, 0, 0.12));
  padding: 0 12px;
  gap: 8px;
  flex-shrink: 0;
  position: relative;
  z-index: 20;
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
  gap: 8px;
  height: 100%;
  padding: 6px 0;
}

.tab-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 42px;
  padding: 0 14px;
  border-radius: 8px;
  font-size: var(--tab-font-size, 17px);
  font-weight: 500;
  color: var(--tab-inactive-color, var(--text-color-regular));
  background: var(--tab-bg-color);
  border: 1px solid var(--tab-border-color);
  cursor: pointer;
  white-space: nowrap;
  user-select: none;
  transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);
  flex-shrink: 0;
}

.tab-item:not(.pinned) {
  cursor: grab;
}

.tab-item:not(.pinned):active {
  cursor: grabbing;
}

.tab-item:hover {
  color: var(--tab-hover-color, var(--el-color-primary));
  border-color: var(--tab-hover-border, var(--el-color-primary-light-7));
  background: var(--tab-hover-bg, var(--tab-bg-color));
}

.tab-item.active {
  background: var(--tab-active-bg);
  color: var(--tab-active-color);
  border-color: var(--tab-active-border, var(--tab-active-bg));
  font-weight: 700;
  box-shadow: var(--tab-active-shadow, none);
}

.tab-item.active:hover {
  color: var(--tab-active-color);
  border-color: var(--tab-active-border, var(--tab-active-bg));
}

.tab-item.dragging {
  opacity: 0.45;
  transform: scale(0.98);
}

.tab-item.drag-over {
  border-color: var(--el-color-primary);
  box-shadow: 0 0 0 2px rgba(88, 166, 255, 0.25);
}

.tab-item.pinned {
  cursor: pointer;
  background: transparent;
  border-color: transparent;
  color: var(--tab-pinned-color, var(--tab-inactive-color, var(--text-color-primary)));
  font-weight: 600;
}

.tab-item.pinned.active {
  background: var(--tab-active-bg);
  border-color: var(--tab-active-border, var(--tab-active-bg));
  color: var(--tab-active-color);
}

.tab-drag-hint {
  font-size: 11px;
  line-height: 1;
  letter-spacing: -2px;
  color: var(--tab-drag-hint-color, var(--text-color-secondary));
  opacity: 0.7;
  flex-shrink: 0;
}

.tab-label {
  max-width: 150px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.tab-close {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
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

.tabs-actions {
  display: flex;
  align-items: center;
  flex-shrink: 0;
}

.action-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border-radius: 8px;
  cursor: pointer;
  color: var(--tab-action-color, var(--text-color-secondary));
  transition: all 0.2s;
}

.action-btn:hover {
  background: var(--tab-hover-bg, var(--border-color-lighter));
  color: var(--tab-hover-color, var(--text-color-regular));
}

.tab-context-menu {
  position: fixed;
  z-index: 10000;
  background: var(--card-bg-color);
  border-radius: 8px;
  box-shadow: 0 6px 24px rgba(0, 0, 0, 0.12);
  padding: 4px 0;
  min-width: 140px;
  border: 1px solid var(--border-color-lighter);
}

.context-item {
  padding: 10px 16px;
  font-size: var(--font-size-base);
  color: var(--text-color-primary);
  cursor: pointer;
  transition: all 0.15s;
}

.context-item:hover {
  background: var(--sidebar-hover-bg);
  color: var(--el-color-primary);
}
</style>
