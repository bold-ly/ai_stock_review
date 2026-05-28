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
  background: #fff;
  border-right: 1px solid #ebeef5;
}

.sidebar-header {
  padding: 16px;
  border-bottom: 1px solid #ebeef5;
}

.header-title {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 16px;
  font-weight: bold;
}

.count-text {
  font-size: 12px;
  color: #909399;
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
  padding: 16px;
  border-bottom: 1px solid #f0f2f5;
  cursor: pointer;
  transition: background-color 0.3s;
}

.list-item:hover {
  background-color: #f5f7fa;
}

.list-item.is-active {
  background-color: #ecf5ff;
  border-left: 4px solid #409eff;
}

.item-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.item-name {
  font-size: 14px;
  font-weight: bold;
  color: #303133;
}

.item-net {
  font-size: 14px;
  font-weight: bold;
}

.item-bottom {
  font-size: 12px;
  color: #909399;
}

.is-positive {
  color: #f56c6c;
}

.is-negative {
  color: #67c23a;
}

.empty-text {
  padding: 30px 0;
  text-align: center;
  color: #909399;
  font-size: 14px;
}
</style>
