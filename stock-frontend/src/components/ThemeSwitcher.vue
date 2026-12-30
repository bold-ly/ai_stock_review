<template>
  <div class="theme-switcher" :class="[variant, { compact: variant === 'compact' }]">
    <!-- 顶栏：☀ / 🌙 切换 -->
    <div v-if="variant === 'header'" class="header-theme-toggle" role="group" aria-label="切换界面风格">
      <button
        type="button"
        class="header-theme-btn"
        :class="{ active: currentTheme === 'minimal' }"
        aria-label="简约风"
        title="简约风"
        @click="setTheme('minimal')"
      >
        <span class="theme-emoji" aria-hidden="true">☀</span>
      </button>
      <button
        type="button"
        class="header-theme-btn"
        :class="{ active: currentTheme === 'tech' }"
        aria-label="科技风"
        title="科技风"
        @click="setTheme('tech')"
      >
        <span class="theme-emoji" aria-hidden="true">🌙</span>
      </button>
    </div>

    <template v-else-if="variant === 'compact'">
      <el-tooltip content="切换界面风格" placement="right">
        <el-popover placement="right-end" :width="200" trigger="click">
          <template #reference>
            <button class="theme-trigger" aria-label="切换界面风格">
              <el-icon :size="20"><Brush /></el-icon>
            </button>
          </template>
          <div class="theme-options theme-options-popover">
            <button
              v-for="theme in themes"
              :key="theme.id"
              class="theme-option"
              :class="{ active: currentTheme === theme.id }"
              @click="setTheme(theme.id)"
            >
              <el-icon :size="18"><component :is="getIcon(theme.icon)" /></el-icon>
              <span>{{ theme.label }}</span>
            </button>
          </div>
        </el-popover>
      </el-tooltip>
    </template>

    <template v-else>
      <div class="theme-header">
        <el-icon :size="17"><Brush /></el-icon>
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
          <el-icon :size="18"><component :is="getIcon(theme.icon)" /></el-icon>
          <span class="option-label">{{ theme.label }}</span>
        </button>
      </div>
      <div class="theme-footer">
        <span class="footer-version">{{ LATEST_CHANGELOG_VERSION }}</span>
      </div>
    </template>
  </div>
</template>

<script setup>
import { Sunny, Monitor, Brush } from '@element-plus/icons-vue'
import { useTheme } from '@/composables/useTheme'
import { LATEST_CHANGELOG_VERSION } from '@/data/changelog'

defineProps({
  /** sidebar | compact | header */
  variant: { type: String, default: 'sidebar' },
  /** @deprecated 使用 variant="compact" */
  compact: { type: Boolean, default: false },
})

const { themes, currentTheme, setTheme } = useTheme()

const iconMap = { Sunny, Monitor }

function getIcon(name) {
  return iconMap[name]
}
</script>

<style scoped>
.theme-switcher.header {
  width: auto;
}

.header-theme-toggle {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 3px;
  border-radius: 10px;
  background: var(--header-theme-track-bg, var(--dash-box-bg, rgba(0, 0, 0, 0.04)));
  border: 1px solid var(--header-theme-track-border, var(--border-color-lighter));
}

.header-theme-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 32px;
  padding: 0;
  border: none;
  border-radius: 8px;
  background: transparent;
  cursor: pointer;
  transition: background 0.2s, box-shadow 0.2s, transform 0.15s;
}

.header-theme-btn .theme-emoji {
  font-size: 18px;
  line-height: 1;
  opacity: 0.55;
  transition: opacity 0.2s, transform 0.2s;
}

.header-theme-btn:hover .theme-emoji {
  opacity: 0.85;
}

.header-theme-btn.active {
  background: var(--header-theme-active-bg, var(--card-bg-color));
  box-shadow: 0 1px 4px rgba(0, 0, 0, 0.12);
}

.header-theme-btn.active .theme-emoji {
  opacity: 1;
  transform: scale(1.08);
}

.theme-switcher {
  width: 100%;
}

.theme-header {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 16px;
  font-weight: 600;
  color: var(--sidebar-text-bright, var(--sidebar-text-color));
  margin-bottom: 10px;
  letter-spacing: 0.3px;
}

.theme-header .el-icon {
  color: var(--sidebar-active-color, var(--el-color-primary));
}

.theme-options {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.theme-option {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  padding: 10px 12px;
  border: 1px solid var(--sidebar-theme-option-border, var(--border-color-lighter));
  border-radius: 8px;
  background: var(--sidebar-theme-option-bg, var(--surface-bg-color));
  color: var(--sidebar-theme-option-color, var(--sidebar-text-color));
  font-size: 17px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s;
  line-height: 1.3;
}

.theme-option .el-icon {
  color: inherit;
  flex-shrink: 0;
}

.theme-option .option-label,
.theme-option span {
  font-size: 17px;
  color: inherit;
}

.theme-option:hover {
  border-color: var(--el-color-primary);
  color: var(--sidebar-active-color, var(--el-color-primary));
  background: var(--sidebar-hover-bg);
}

.theme-option.active {
  border-color: var(--el-color-primary);
  background: var(--sidebar-active-bg);
  color: var(--sidebar-active-color, var(--el-color-primary));
  font-weight: 700;
  box-shadow: 0 0 0 1px rgba(88, 166, 255, 0.25);
}

.theme-option.active .el-icon {
  color: var(--sidebar-active-color, var(--el-color-primary));
}

.theme-trigger {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  margin: 0 auto;
  border: 1px solid var(--sidebar-theme-option-border, var(--border-color-lighter));
  border-radius: 8px;
  background: var(--sidebar-theme-option-bg, var(--surface-bg-color));
  color: var(--sidebar-theme-option-color, var(--sidebar-text-color));
  cursor: pointer;
  transition: all 0.2s;
}

.theme-trigger:hover {
  border-color: var(--el-color-primary);
  color: var(--el-color-primary);
}

.theme-footer {
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px solid var(--sidebar-divider-color);
}

.footer-version {
  font-size: 13px;
  color: var(--text-color-secondary);
}

.theme-options-popover .theme-option {
  font-size: 16px;
}

.theme-options-popover .theme-option span {
  font-size: 16px;
}
</style>
