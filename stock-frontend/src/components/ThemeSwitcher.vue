<template>
  <div class="theme-switcher" :class="{ compact }">
    <template v-if="compact">
      <el-tooltip content="切换界面风格" placement="right">
        <el-popover placement="right-end" :width="180" trigger="click">
          <template #reference>
            <button class="theme-trigger" aria-label="切换界面风格">
              <el-icon :size="18"><Brush /></el-icon>
            </button>
          </template>
          <div class="theme-options">
            <button
              v-for="theme in themes"
              :key="theme.id"
              class="theme-option"
              :class="{ active: currentTheme === theme.id }"
              @click="setTheme(theme.id)"
            >
              <el-icon :size="15"><component :is="getIcon(theme.icon)" /></el-icon>
              <span>{{ theme.label }}</span>
            </button>
          </div>
        </el-popover>
      </el-tooltip>
    </template>

    <template v-else>
      <div class="theme-header">
        <el-icon :size="14"><Brush /></el-icon>
        <span>界面风格</span>
      </div>
      <div class="theme-options">
        <button
          v-for="theme in themes"
          :key="theme.id"
          class="theme-option"
          :class="{ active: currentTheme === theme.id }"
          @click="setTheme(theme.id)"
        >
          <el-icon :size="15"><component :is="getIcon(theme.icon)" /></el-icon>
          <span class="option-label">{{ theme.label }}</span>
        </button>
      </div>
      <div class="theme-footer">
        <span class="footer-version">v2.0</span>
      </div>
    </template>
  </div>
</template>

<script setup>
import { Sunny, Monitor, Brush } from '@element-plus/icons-vue'
import { useTheme } from '@/composables/useTheme'

defineProps({
  compact: { type: Boolean, default: false },
})

const { themes, currentTheme, setTheme } = useTheme()

const iconMap = { Sunny, Monitor }

function getIcon(name) {
  return iconMap[name]
}
</script>

<style scoped>
.theme-switcher {
  width: 100%;
}

.theme-header {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  color: var(--text-color-secondary);
  margin-bottom: 8px;
}

.theme-options {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.theme-option {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 6px 10px;
  border: 1px solid var(--border-color-lighter);
  border-radius: 6px;
  background: var(--surface-bg-color);
  color: var(--text-color-regular);
  font-size: 12px;
  cursor: pointer;
  transition: all 0.2s;
}

.theme-option:hover {
  border-color: var(--el-color-primary);
  color: var(--el-color-primary);
  background: var(--sidebar-hover-bg);
}

.theme-option.active {
  border-color: var(--el-color-primary);
  background: var(--sidebar-active-bg);
  color: var(--sidebar-active-color);
  font-weight: 600;
}

.theme-trigger {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  margin: 0 auto;
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  background: var(--surface-bg-color);
  color: var(--text-color-secondary);
  cursor: pointer;
  transition: all 0.2s;
}

.theme-trigger:hover {
  border-color: var(--el-color-primary);
  color: var(--el-color-primary);
}

.theme-footer {
  margin-top: 10px;
  padding-top: 8px;
  border-top: 1px solid var(--sidebar-divider-color);
}

.footer-version {
  font-size: 11px;
  color: var(--text-color-placeholder);
}
</style>
