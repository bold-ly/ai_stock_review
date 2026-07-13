<template>
  <div class="empty-state-wrapper">
    <el-empty :image-size="120" :description="displayMessage">
      <template v-if="showRefresh" #default>
        <el-button type="primary" :icon="Refresh" @click="$emit('refresh')">
          刷新数据
        </el-button>
      </template>
      <template v-if="subMessage" #description>
        <div class="empty-state-desc">
          <p class="empty-state-main">{{ displayMessage }}</p>
          <p class="empty-state-sub">{{ subMessage }}</p>
        </div>
      </template>
    </el-empty>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { Refresh } from '@element-plus/icons-vue'

const props = defineProps({
  type: {
    type: String,
    default: 'no-data',
    validator: (value) => ['non-trading', 'no-data', 'error', 'loading'].includes(value),
  },
  message: { type: String, default: '' },
  subMessage: { type: String, default: '' },
  showRefresh: { type: Boolean, default: false },
})

defineEmits(['refresh'])

const defaultMessages = {
  'non-trading': '当前非交易时段',
  'no-data': '暂无今日数据',
  'error': '数据加载失败',
  'loading': '数据加载中...',
}

const displayMessage = computed(() => props.message || defaultMessages[props.type] || '暂无数据')
</script>

<style scoped>
.empty-state-wrapper {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 280px;
  padding: 40px 20px;
}

.empty-state-desc {
  text-align: center;
}

.empty-state-main {
  margin: 0 0 4px;
  color: var(--text-color-primary);
  font-size: 14px;
}

.empty-state-sub {
  margin: 0;
  color: var(--dash-text-sub, #999);
  font-size: 12px;
}
</style>
