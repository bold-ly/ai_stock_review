<template>
  <div class="lhb-meta-bar" :class="`status-${statusType}`">
    <div class="meta-left">
      <span class="status-dot"></span>
      <span class="status-text">{{ displayMessage }}</span>
      <span v-if="displaySource" class="meta-chip">来源: {{ displaySource }}</span>
      <span v-if="dateText" class="meta-chip">统计区间: {{ dateText }}</span>
      <span v-if="updatedAt" class="meta-chip">更新: {{ updatedAt }}</span>
    </div>
    <div v-if="extraNote" class="meta-right">
      <span class="meta-note">{{ extraNote }}</span>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { DATA_STATUS_META } from '@/utils/lhbFormatters'

const props = defineProps({
  status: { type: String, default: 'ready' },
  source: { type: String, default: '' },
  dateText: { type: String, default: '' },
  updatedAt: { type: String, default: '' },
  notice: { type: String, default: '' },
  extraNote: { type: String, default: '' },
})

const statusMeta = computed(() => DATA_STATUS_META[props.status] || DATA_STATUS_META.ready)
const statusType = computed(() => statusMeta.value.type)
const displayMessage = computed(() => props.notice || statusMeta.value.text)
const displaySource = computed(() => {
  if (!props.source) return ''
  // 隐藏内部报表标识或表名（如 RPT_xxx / lhb_xxx），仅展示面向用户的业务来源
  return String(props.source).replace(/\((?:RPT_|lhb_)[^)]*\)/gi, '').trim()
})
</script>

<style scoped lang="scss">
.lhb-meta-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 16px;
  padding: 8px 14px;
  border-radius: 8px;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  font-size: 12px;
  color: var(--dash-text-sub);
}

.meta-left {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px 12px;
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #67c23a;
  flex-shrink: 0;
}

.status-warning .status-dot {
  background: #e6a23c;
}

.status-error .status-dot {
  background: #f56c6c;
}

.status-info .status-dot {
  background: #909399;
}

.status-text {
  color: var(--text-color-primary);
  font-weight: 600;
}

.meta-chip {
  padding: 2px 8px;
  border-radius: 4px;
  background: var(--card-bg-color);
  border: 1px solid var(--border-color-lighter);
  color: var(--dash-text-label);
}

.meta-note {
  color: var(--dash-text-sub);
}
</style>
