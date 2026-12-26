<template>
  <div class="dash-refresh-control">
    <span
      v-if="statusText"
      class="dash-refresh-status tabular-nums"
      :class="`is-${displayState}`"
      :title="statusTitle"
    >
      <span v-if="displayState === 'refreshing'" class="status-dot"></span>
      {{ statusText }}
    </span>

    <button
      type="button"
      class="dash-refresh-btn"
      :class="{
        'is-spinning': loading,
        'is-done': !loading && status === 'done',
        'is-error': !loading && status === 'error',
      }"
      :aria-busy="loading"
      :aria-label="title"
      :title="title"
      @click="handleClick"
    >
      <el-icon class="dash-refresh-icon" :size="14">
        <Refresh />
      </el-icon>
    </button>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { Refresh } from '@element-plus/icons-vue'

const props = defineProps({
  loading: {
    type: Boolean,
    default: false,
  },
  status: {
    type: String,
    default: 'idle', // 'idle' | 'refreshing' | 'done' | 'error'
  },
  updatedAt: {
    type: String,
    default: '',
  },
  title: {
    type: String,
    default: '刷新数据',
  },
})

const emit = defineEmits(['refresh'])

const displayState = computed(() => {
  if (props.loading || props.status === 'refreshing') return 'refreshing'
  if (props.status === 'done') return 'done'
  if (props.status === 'error') return 'error'
  return 'idle'
})

const statusText = computed(() => {
  if (displayState.value === 'refreshing') return '刷新中...'
  if (displayState.value === 'done') {
    return props.updatedAt ? `已更新 ${props.updatedAt}` : '已更新'
  }
  if (displayState.value === 'error') {
    return '刷新失败'
  }
  if (!props.updatedAt) return ''
  return props.updatedAt.startsWith('归档') || props.updatedAt.startsWith('更新')
    ? props.updatedAt
    : `更新 ${props.updatedAt}`
})

const statusTitle = computed(() => {
  if (displayState.value === 'error') return '本次刷新失败，仍保留上次有效数据'
  if (props.updatedAt) return `最近更新：${props.updatedAt}`
  return props.title
})

function handleClick() {
  if (props.loading) return
  emit('refresh')
}
</script>

<style scoped>
.dash-refresh-control {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}

.dash-refresh-status {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 7px;
  border-radius: 999px;
  font-size: 12px;
  line-height: 1.4;
  font-weight: 500;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  transition: all 0.25s ease;
  border: 1px solid transparent;
}

.dash-refresh-status.is-idle {
  color: var(--dash-text-sub, #64748b);
  background: var(--dash-tab-bg, rgba(148, 163, 184, 0.1));
  border-color: var(--dash-metric-border, rgba(148, 163, 184, 0.18));
}

.dash-refresh-status.is-refreshing {
  color: var(--dash-link, #2563eb);
  background: var(--el-color-primary-light-9);
  border-color: var(--el-color-primary-light-7);
}

html.dark .dash-refresh-status.is-refreshing {
  color: var(--dash-link, #22d3ee);
  background: rgba(34, 211, 238, 0.12);
  border-color: rgba(34, 211, 238, 0.3);
}

.dash-refresh-status.is-done {
  color: #059669;
  background: rgba(16, 185, 129, 0.12);
  border-color: rgba(16, 185, 129, 0.32);
}

html.dark .dash-refresh-status.is-done {
  color: #34d399;
  background: rgba(16, 185, 129, 0.16);
  border-color: rgba(52, 211, 153, 0.35);
}

.dash-refresh-status.is-error {
  color: #d97706;
  background: rgba(245, 158, 11, 0.12);
  border-color: rgba(245, 158, 11, 0.32);
}

html.dark .dash-refresh-status.is-error {
  color: #fbbf24;
  background: rgba(245, 158, 11, 0.15);
  border-color: rgba(251, 191, 36, 0.35);
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
  animation: dash-status-pulse 0.9s ease-in-out infinite;
}

.dash-refresh-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 26px;
  height: 26px;
  padding: 0;
  border-radius: 50%;
  border: 1px solid var(--dash-metric-border, #dcdfe6);
  background: var(--dash-tab-bg, #f5f7fa);
  color: var(--dash-text-sub, #606266);
  cursor: pointer;
  outline: none;
  transition: all 0.22s ease;
}

.dash-refresh-btn:hover {
  color: var(--dash-link, #2563eb);
  border-color: var(--dash-link, #2563eb);
  background: var(--el-color-primary-light-9);
}

html.dark .dash-refresh-btn:hover {
  background: rgba(34, 211, 238, 0.1);
}

.dash-refresh-btn.is-spinning {
  cursor: progress;
  color: var(--dash-link, #2563eb);
  border-color: var(--dash-link, #2563eb);
  background: var(--el-color-primary-light-9);
  box-shadow: 0 0 0 2px rgba(37, 99, 235, 0.14);
}

html.dark .dash-refresh-btn.is-spinning {
  color: var(--dash-link, #22d3ee);
  border-color: var(--dash-link, #22d3ee);
  background: rgba(34, 211, 238, 0.14);
  box-shadow: 0 0 0 2px rgba(34, 211, 238, 0.16);
}

.dash-refresh-btn.is-done {
  color: #059669;
  border-color: rgba(16, 185, 129, 0.55);
  background: rgba(16, 185, 129, 0.1);
}

html.dark .dash-refresh-btn.is-done {
  color: #34d399;
  border-color: rgba(52, 211, 153, 0.55);
}

.dash-refresh-btn.is-error {
  color: #d97706;
  border-color: rgba(245, 158, 11, 0.55);
}

.dash-refresh-btn.is-spinning .dash-refresh-icon {
  animation: dash-refresh-spin 0.75s linear infinite;
}

@keyframes dash-refresh-spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

@keyframes dash-status-pulse {
  0%, 100% {
    opacity: 0.45;
    transform: scale(0.85);
  }
  50% {
    opacity: 1;
    transform: scale(1.15);
  }
}

@media (max-width: 768px) {
  .dash-refresh-status.is-idle {
    display: none;
  }
}
</style>
