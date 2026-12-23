<template>
  <div class="dynamic-tabs">
    <div class="tabs-scroll" ref="tabsScrollRef" @wheel.prevent="onTabsWheel">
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
          @auxclick.middle.prevent="tab.closable && onTabClose(tab.path)"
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

function onTabsWheel(e) {
  const el = tabsScrollRef.value
  if (!el) return
  const delta = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY
  if (delta) el.scrollLeft += delta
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
  height: 38px;
  background: var(--tab-bar-bg, var(--tabs-bg-color));
  border-bottom: 1px solid var(--tab-bar-divider, var(--tab-bar-border, var(--sidebar-border-color)));
  box-shadow: var(--tab-bar-shadow, none);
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
  scrollbar-width: none;
}

.tabs-scroll::-webkit-scrollbar {
  height: 0;
}

.tabs-list {
  display: flex;
  align-items: center;
  gap: 4px;
  height: 100%;
  padding: 4px 0 0;
}

.tab-item {
  position: relative;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 32px;
  padding: 0 11px;
  border-radius: 6px 6px 0 0;
  font-size: var(--tab-font-size, 13px);
  font-weight: 500;
  color: var(--tab-inactive-color, var(--text-color-regular));
  background: var(--tab-bg-color);
  border: 1px solid var(--tab-border-color);
  border-bottom: none;
  cursor: pointer;
  white-space: nowrap;
  user-select: none;
  transition: color 0.16s ease, background-color 0.16s ease, border-color 0.16s ease;
  flex-shrink: 0;
}

.tab-item:not(.pinned):active {
  cursor: grabbing;
}

.tab-item:hover {
  color: var(--tab-hover-color, var(--el-color-primary));
  background: var(--tab-hover-bg, var(--surface-hover-bg));
}

.tab-item.active {
  background: var(--tab-active-bg);
  color: var(--tab-active-color);
  border-color: var(--tab-active-border, var(--border-color-light));
  font-weight: 600;
}

.tab-item.active::after {
  content: '';
  position: absolute;
  left: 8px;
  right: 8px;
  bottom: 0;
  height: 2px;
  border-radius: 2px 2px 0 0;
  background: var(--tab-active-indicator, var(--el-color-primary));
}

.tab-item.active:hover {
  color: var(--tab-active-color);
}

.tab-item.dragging {
  opacity: 0.45;
  transform: scale(0.98);
}

.tab-item.drag-over {
  border-color: var(--el-color-primary);
}

.tab-item.pinned {
  cursor: pointer;
  color: var(--tab-pinned-color, var(--tab-inactive-color, var(--text-color-primary)));
  font-weight: 600;
}

.tab-item.pinned.active {
  background: var(--tab-active-bg);
  border-color: var(--tab-active-border, var(--border-color-light));
  color: var(--tab-active-color);
}

.tab-drag-hint {
  font-size: 10px;
  line-height: 1;
  letter-spacing: -2px;
  color: var(--tab-drag-hint-color, var(--text-color-secondary));
  opacity: 0.55;
  flex-shrink: 0;
}

.tab-label {
  max-width: 140px;
  overflow: hidden;
  text-overflow: ellipsis;
}

.tab-close {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 16px;
  height: 16px;
  border-radius: 4px;
  transition: background-color 0.15s, color 0.15s;
  flex-shrink: 0;
  opacity: 0.72;
}

.tab-close:hover {
  opacity: 1;
  background: rgba(225, 29, 72, 0.14);
  color: var(--color-rise);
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
  width: 26px;
  height: 26px;
  border-radius: 6px;
  cursor: pointer;
  color: var(--tab-action-color, var(--text-color-secondary));
  transition: background-color 0.16s, color 0.16s;
}

.action-btn:hover {
  background: var(--tab-hover-bg, var(--surface-hover-bg));
  color: var(--tab-hover-color, var(--text-color-primary));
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
