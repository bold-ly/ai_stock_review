<template>
  <Transition name="dash-overlay-fade">
    <div
      v-if="visible"
      class="dash-refresh-overlay"
      role="status"
      aria-live="polite"
      aria-busy="true"
    >
      <div class="dash-refresh-shimmer"></div>
      <div class="dash-refresh-pill">
        <el-icon class="dash-overlay-spinner" :size="14">
          <Refresh />
        </el-icon>
        <span class="dash-overlay-text">{{ text }}</span>
      </div>
    </div>
  </Transition>
</template>

<script setup>
import { Refresh } from '@element-plus/icons-vue'

defineProps({
  visible: {
    type: Boolean,
    default: false,
  },
  text: {
    type: String,
    default: '正在刷新数据...',
  },
})
</script>

<style scoped>
.dash-refresh-overlay {
  position: absolute;
  inset: 0;
  z-index: 15;
  display: flex;
  align-items: flex-start;
  justify-content: center;
  padding-top: 12px;
  border-radius: 6px;
  background: rgba(248, 250, 252, 0.46);
  backdrop-filter: blur(1.5px);
  pointer-events: auto;
  overflow: hidden;
}

html.dark .dash-refresh-overlay {
  background: rgba(7, 10, 19, 0.36);
}

.dash-refresh-shimmer {
  position: absolute;
  top: 0;
  left: -45%;
  width: 45%;
  height: 2px;
  background: linear-gradient(90deg, transparent, var(--dash-link, #3b71ff), transparent);
  animation: dash-shimmer-sweep 1s ease-in-out infinite;
}

html.dark .dash-refresh-shimmer {
  background: linear-gradient(90deg, transparent, #00f0ff, transparent);
  box-shadow: 0 0 8px rgba(0, 240, 255, 0.45);
}

.dash-refresh-pill {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 5px 12px;
  border-radius: 999px;
  font-size: 12px;
  font-weight: 500;
  font-family: var(--font-family-sans);
  color: var(--dash-link, #2563eb);
  background: rgba(255, 255, 255, 0.92);
  border: 1px solid rgba(59, 113, 255, 0.28);
  box-shadow: 0 4px 14px rgba(15, 23, 42, 0.08);
}

html.dark .dash-refresh-pill {
  color: #00f0ff;
  background: rgba(13, 19, 36, 0.9);
  border-color: rgba(0, 240, 255, 0.35);
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.45), 0 0 12px rgba(0, 240, 255, 0.14);
}

.dash-overlay-spinner {
  animation: dash-overlay-spin 0.75s linear infinite;
}

.dash-overlay-fade-enter-active,
.dash-overlay-fade-leave-active {
  transition: opacity 0.18s ease;
}

.dash-overlay-fade-enter-from,
.dash-overlay-fade-leave-to {
  opacity: 0;
}

@keyframes dash-overlay-spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

@keyframes dash-shimmer-sweep {
  0% {
    left: -45%;
  }
  100% {
    left: 100%;
  }
}
</style>
