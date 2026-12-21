<template>
  <div class="sidebar-container">
    <div class="sidebar-header">
      <div class="header-title">
        <span>游资营业部</span>
        <span class="count-text">共{{ filteredList.length }}家</span>
      </div>
      <div class="search-row mt-10">
        <el-input
          v-model="keyword"
          placeholder="搜索游资名称..."
          clearable
          class="search-input"
        >
          <template #suffix>
            <el-icon class="el-input__icon"><Search /></el-icon>
          </template>
        </el-input>
      </div>
    </div>
    
    <div class="list-container" v-loading="loading">
      <div 
        v-for="item in filteredList" 
        :key="item.id"
        class="list-item"
        :class="{ 'is-active': activeId === item.id }"
        @click="handleSelect(item)"
      >
        <div class="item-top">
          <span class="item-name">{{ item.name }}</span>
          <span class="item-net" :class="item.netAmount.startsWith('-') ? 'is-negative' : 'is-positive'">
            {{ item.netAmount }}
          </span>
        </div>
        <div class="item-bottom">
          <span class="item-detail">买入 {{ item.buyAmount }} 卖出 {{ item.sellAmount }}</span>
        </div>
      </div>
      <div v-if="filteredList.length === 0 && !loading" class="empty-text">暂无游资数据</div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { Search } from '@element-plus/icons-vue'

const props = defineProps({
  listData: {
    type: Array,
    required: true,
    default: () => []
  },
  loading: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['select'])

const keyword = ref('')
const activeId = ref(null)

const filteredList = computed(() => {
  if (!keyword.value) return props.listData
  return props.listData.filter(item => item.name.includes(keyword.value))
})

// 数据加载完成并且有数据时，默认选中第一项
watch(() => props.listData, (newVal) => {
  if (newVal && newVal.length > 0 && !activeId.value) {
    handleSelect(newVal[0])
  } else if (newVal.length === 0) {
    activeId.value = null
  }
}, { immediate: true })

const handleSelect = (item) => {
  activeId.value = item.id
  emit('select', item)
}
</script>

<style scoped>
.sidebar-container {
  height: 100%;
  display: flex;
  flex-direction: column;
  background: transparent;
  border-right: 1px solid var(--border-color-base, #ebeef5);
}

.sidebar-header {
  padding: 14px 16px;
  border-bottom: 1px solid var(--border-color-base, #ebeef5);
}

.header-title {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 15px;
  font-weight: 700;
  color: var(--text-color-primary, #303133);
}

.count-text {
  font-size: 12px;
  color: var(--text-color-secondary, #909399);
  font-weight: normal;
}

.mt-10 {
  margin-top: 10px;
}

.list-container {
  flex: 1;
  overflow-y: auto;
}

.list-item {
  padding: 12px 16px;
  border-bottom: 1px solid var(--border-color-lighter, #f0f2f5);
  cursor: pointer;
  transition: all 0.25s ease;
  background: transparent;
  position: relative;
}

.list-item:hover {
  background-color: var(--tab-hover-bg, rgba(0, 240, 255, 0.05));
}

.list-item.is-active {
  background: var(--el-color-primary-light-9, #ecf5ff);
  border-left: 3px solid var(--el-color-primary, #409eff);
}

html.dark .list-item.is-active {
  background: linear-gradient(90deg, rgba(0, 240, 255, 0.16) 0%, rgba(13, 19, 36, 0.85) 100%);
  border-left: 3px solid #00f0ff;
}

.item-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 6px;
}

.item-name {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-color-primary, #303133);
  transition: color 0.2s;
}

.list-item.is-active .item-name {
  color: var(--el-color-primary, #409eff);
}

html.dark .list-item.is-active .item-name {
  color: #00f0ff;
  text-shadow: 0 0 8px rgba(0, 240, 255, 0.35);
}

.item-net {
  font-size: 13px;
  font-weight: 700;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.item-bottom {
  font-size: 11px;
  color: var(--text-color-secondary, #909399);
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.is-positive {
  color: var(--color-rise, #f56c6c);
}

.is-negative {
  color: var(--color-fall, #67c23a);
}

.empty-text {
  padding: 30px 0;
  text-align: center;
  color: var(--text-color-secondary, #909399);
  font-size: 13px;
}
</style>
