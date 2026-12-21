<template>
  <div class="sidebar-container">
    <div class="sidebar-header">
      <div class="date-refresh-row">
        <el-date-picker
          v-model="queryDate"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          class="date-picker date-picker-small"
          :clearable="false"
        />
        <el-button @click="handleRefresh" plain class="refresh-btn">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
      </div>
      <div class="search-row">
        <el-input
          v-model="keyword"
          placeholder="搜索游资名称..."
          clearable
          @input="handleSearch"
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
        :class="{ 'is-active': activeName === item.name }"
        @click="handleSelect(item)"
      >
        <div class="item-top">
          <span class="item-name">{{ item.name }}</span>
          <span class="item-net" :class="item.netBuy.startsWith('-') ? 'is-negative' : 'is-positive'">{{ item.netBuy }}</span>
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
import { ref, computed, onMounted, watch } from 'vue'
import { Refresh, Search } from '@element-plus/icons-vue'
import { getHotMoneyList } from '@/api/hotMoney'

const emit = defineEmits(['select', 'trial'])

import { getLhbLatestDate } from '@/utils/dateDefaults'

const queryDate = ref(getLhbLatestDate())
const keyword = ref('')
const listData = ref([])
const activeName = ref('')
const loading = ref(false)

const filteredList = computed(() => {
  if (!keyword.value) return listData.value
  return listData.value.filter(item => item.name.includes(keyword.value))
})

const fetchList = async () => {
  loading.value = true
  try {
    const res = await getHotMoneyList({ date: queryDate.value })
    if (res.success) {
      // 触发试看状态更新给父组件
      emit('trial', !!res.is_trial)
      
      listData.value = res.data || []
      if (listData.value.length > 0 && !activeName.value) {
        handleSelect(listData.value[0])
      }
    }
  } catch (error) {
    console.error('Failed to fetch hot money list', error)
  } finally {
    loading.value = false
  }
}

const handleSelect = (item) => {
  activeName.value = item.name
  emit('select', {
    date: queryDate.value,
    name: item.name,
    yybCode: item.yybCode
  })
}

const handleRefresh = () => {
  fetchList()
  // Trigger re-selection to refresh right side if already selected
  if (activeName.value) {
    const activeItem = listData.value.find(item => item.name === activeName.value)
    emit('select', {
      date: queryDate.value,
      name: activeName.value,
      yybCode: activeItem?.yybCode || ''
    })
  }
}

const handleSearch = () => {
  // Local filter is applied via computed
}

// Watch date change to refresh data
watch(queryDate, () => {
  activeName.value = '' // clear selection on date change
  fetchList()
})

onMounted(() => {
  fetchList()
})
</script>

<style scoped>
.sidebar-container {
  display: flex;
  flex-direction: column;
  position: absolute;
  top: 0;
  bottom: 0;
  left: 0;
  right: 0;
  background-color: var(--card-bg-color, rgba(13, 19, 36, 0.85));
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid var(--border-color-base, rgba(56, 189, 248, 0.16));
  border-radius: 8px;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
}

.sidebar-header {
  padding: 16px;
  border-bottom: 1px solid var(--border-color-light, rgba(56, 189, 248, 0.12));
}

.date-refresh-row {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 12px;
}

.date-picker-small {
  flex: 1;
}

.refresh-btn {
  padding: 8px 12px;
  color: var(--el-color-primary, #00f0ff);
  border-color: var(--border-color-base, rgba(56, 189, 248, 0.2));
  background-color: rgba(0, 240, 255, 0.08);
}

.refresh-btn:hover {
  background-color: rgba(0, 240, 255, 0.18);
  border-color: var(--el-color-primary, #00f0ff);
}

.search-input {
  width: 100%;
}

.list-container {
  flex: 1;
  overflow-y: auto;
  padding: 8px 0;
}

/* Custom Scrollbar for list */
.list-container::-webkit-scrollbar {
  width: 4px;
}
.list-container::-webkit-scrollbar-thumb {
  background: rgba(56, 189, 248, 0.2);
  border-radius: 2px;
}

.list-item {
  padding: 12px 16px;
  cursor: pointer;
  border-bottom: 1px solid var(--border-color-lighter, rgba(255, 255, 255, 0.04));
  transition: all 0.25s;
  position: relative;
  background: transparent;
}

.list-item:hover {
  background-color: rgba(0, 240, 255, 0.05);
}

.list-item.is-active {
  background: linear-gradient(90deg, rgba(0, 240, 255, 0.14) 0%, rgba(13, 19, 36, 0.8) 100%);
  border-left: 3px solid #00f0ff;
}

.item-top {
  display: flex;
  justify-content: space-between;
  margin-bottom: 6px;
  font-size: 13px;
  font-weight: 600;
}

.item-name {
  color: var(--text-color-primary, #f1f5f9);
}

.list-item.is-active .item-name {
  color: #00f0ff;
  text-shadow: 0 0 8px rgba(0, 240, 255, 0.3);
}

.is-positive {
  color: var(--color-rise, #ff3358);
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  font-weight: 700;
}

.is-negative {
  color: var(--color-fall, #00e676);
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  font-weight: 700;
}

.item-bottom {
  font-size: 11px;
  color: var(--text-color-secondary, #94a3b8);
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.empty-text {
  text-align: center;
  color: var(--text-color-secondary, #94a3b8);
  padding: 30px 0;
  font-size: 13px;
}
</style>