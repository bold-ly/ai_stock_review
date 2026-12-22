<template>
  <el-tooltip
    :content="text"
    placement="top"
    :show-after="120"
    :trigger="['hover', 'focus']"
    popper-class="dash-chart-tip-popper"
  >
    <button
      type="button"
      class="chart-title-tip-btn"
      :aria-label="label ? `${label}指标说明` : '指标说明'"
      @click.stop
    >
      <el-icon :size="14"><QuestionFilled /></el-icon>
    </button>
  </el-tooltip>
</template>

<script setup>
import { QuestionFilled } from '@element-plus/icons-vue'

defineProps({
  text: {
    type: String,
    required: true,
  },
  label: {
    type: String,
    default: '',
  },
})
</script>

<style scoped>
.chart-title-tip-btn {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 18px;
  height: 18px;
  padding: 0;
  margin-left: 2px;
  border: none;
  border-radius: 50%;
  background: transparent;
  color: var(--dash-text-sub, #64748b);
  cursor: help;
  opacity: 0.72;
  flex-shrink: 0;
  transition: color 0.16s ease, opacity 0.16s ease;
}

.chart-title-tip-btn:hover,
.chart-title-tip-btn:focus-visible {
  color: var(--dash-link, #3b71ff);
  opacity: 1;
  outline: none;
}
</style>

<style>
.dash-chart-tip-popper.el-popper {
  max-width: 280px;
  padding: 8px 11px;
  font-family: var(--font-family-sans);
  font-size: 12px;
  line-height: 1.55;
  border-radius: 8px;
  word-break: break-word;
}

html.dark[data-theme='tech'] .dash-chart-tip-popper.el-popper {
  background: rgba(13, 19, 36, 0.96) !important;
  color: #e2e8f0 !important;
  border: 1px solid rgba(56, 189, 248, 0.3) !important;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45);
}

html.dark[data-theme='tech'] .dash-chart-tip-popper.el-popper .el-popper__arrow::before {
  background: rgba(13, 19, 36, 0.96) !important;
  border-color: rgba(56, 189, 248, 0.3) !important;
}

[data-theme='minimal'] .dash-chart-tip-popper.el-popper {
  background: #1f2937 !important;
  color: #f9fafb !important;
  border: 1px solid rgba(15, 23, 42, 0.12) !important;
  box-shadow: 0 6px 18px rgba(15, 23, 42, 0.18);
}

[data-theme='minimal'] .dash-chart-tip-popper.el-popper .el-popper__arrow::before {
  background: #1f2937 !important;
  border-color: rgba(15, 23, 42, 0.12) !important;
}
</style>
