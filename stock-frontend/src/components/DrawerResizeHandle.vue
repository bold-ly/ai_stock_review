<template>
  <div
    class="drawer-resize-handle"
    :class="[`side-${side}`, { 'is-dragging': active }]"
    role="separator"
    aria-orientation="vertical"
    :aria-label="label"
    :aria-valuemin="min"
    :aria-valuemax="max"
    :aria-valuenow="value"
    tabindex="0"
    title="拖拽调整宽度（双击恢复默认）"
    @pointerdown="emit('resize-start', $event)"
    @dblclick.prevent="emit('reset')"
    @keydown="emit('keydown', $event)"
  >
    <span class="drawer-resize-line" aria-hidden="true" />
    <span class="drawer-resize-grip" aria-hidden="true" />
  </div>
</template>

<script setup>
defineProps({
  side: { type: String, default: 'right' },
  active: { type: Boolean, default: false },
  value: { type: Number, default: 560 },
  min: { type: Number, default: 420 },
  max: { type: Number, default: 1100 },
  label: { type: String, default: '拖拽调整侧栏宽度' },
})

const emit = defineEmits(['resize-start', 'reset', 'keydown'])
</script>

<style scoped>
.drawer-resize-handle {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 12px;
  z-index: 30;
  cursor: col-resize;
  touch-action: none;
  display: flex;
  align-items: center;
  justify-content: center;
  outline: none;
  user-select: none;
}

.drawer-resize-handle.side-right {
  left: 0;
}

.drawer-resize-handle.side-left {
  right: 0;
}

.drawer-resize-line {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 2px;
  background: transparent;
  transition: background-color 0.16s ease;
}

.drawer-resize-handle.side-right .drawer-resize-line {
  left: 0;
}

.drawer-resize-handle.side-left .drawer-resize-line {
  right: 0;
}

.drawer-resize-grip {
  position: relative;
  width: 4px;
  height: 40px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--text-color-secondary, #64748b) 36%, transparent);
  opacity: 0.72;
  transition: background-color 0.16s ease, opacity 0.16s ease, transform 0.16s ease;
}

.drawer-resize-handle:hover .drawer-resize-line,
.drawer-resize-handle:focus-visible .drawer-resize-line,
.drawer-resize-handle.is-dragging .drawer-resize-line {
  background: var(--el-color-primary, #2563eb);
}

.drawer-resize-handle:hover .drawer-resize-grip,
.drawer-resize-handle:focus-visible .drawer-resize-grip,
.drawer-resize-handle.is-dragging .drawer-resize-grip {
  opacity: 1;
  background: var(--el-color-primary, #2563eb);
  transform: scaleX(1.15);
}
</style>

<style>
.el-drawer.is-resizing-drawer {
  transition: none !important;
}
</style>
