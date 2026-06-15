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
        <div style="display: flex; gap: 4px;">
          <el-button @click="handleRefresh" plain class="refresh-btn">
            <el-icon><Refresh /></el-icon> 刷新
          </el-button>
          <el-button @click="forceSync" type="primary" plain class="refresh-btn">
            <el-icon><Download /></el-icon> 强制同步
          </el-button>
        </div>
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
import { Refresh, Search, Download } from '@element-plus/icons-vue'
import { getHotMoneyList } from '@/api/hotMoney'
import { ElMessage } from 'element-plus'

const emit = defineEmits(['select'])

const getYesterday = () => {
  const date = new Date()
  date.setDate(date.getDate() - 1) // 把日期减去 1 天
  return date.toISOString().split('T')[0]
}

const queryDate = ref(getYesterday())
const keyword = ref('')
const listData = ref([])
const activeName = ref('')
const loading = ref(false)

const filteredList = computed(() => {
  if (!keyword.value) return listData.value
  return listData.value.filter(item => item.name.includes(keyword.value))
})

const fetchList = async (isForce = false) => {
  loading.value = true
  try {
    const res = await getHotMoneyList({ date: queryDate.value, refresh: isForce })
    if (res.success) {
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

const handleRefresh = async () => {
  await fetchList(false)
  ElMessage.success('已从本地数据库刷新游资列表')
  triggerSelect()
}

const forceSync = async () => {
  await fetchList(true)
  ElMessage.success('已强制从源头同步游资列表数据')
  triggerSelect()
}

const triggerSelect = () => {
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
  background-color: #fff;
  border-radius: 4px;
}

.sidebar-header {
  padding: 16px;
  border-bottom: 1px solid #ebeef5;
}

.date-refresh-row {
  display: flex;
  justify-content: space-between;
  margin-bottom: 12px;
}

.date-picker-small {
  width: 140px;
}

.refresh-btn {
  padding: 8px 12px;
  color: #409eff;
  border-color: #c6e2ff;
  background-color: #ecf5ff;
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
  width: 6px;
}
.list-container::-webkit-scrollbar-thumb {
  background: #dcdfe6;
  border-radius: 3px;
}

.list-item {
  padding: 12px 16px;
  cursor: pointer;
  border-bottom: 1px solid #f2f4f8;
  transition: all 0.3s;
  position: relative;
}

.list-item:hover, .list-item.is-active {
  background-color: #f5f7fe;
}

.list-item.is-active::before {
  content: '';
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 4px;
  background-color: #cfd3dc; /* Like the screenshot active indicator on the left side or perhaps standard matching */
}

/* Specific left border indicator from screenshot */
.list-item.is-active {
  border-left: 3px solid #c0c4cc; /* Grayish left bar */
}

.item-top {
  display: flex;
  justify-content: space-between;
  margin-bottom: 6px;
  font-size: 14px;
  font-weight: bold;
}

.item-name {
  color: #303133;
}

.is-positive {
  color: #f56c6c;
}

.is-negative {
  color: #67c23a;
}

.item-bottom {
  font-size: 12px;
  color: #909399;
}

.empty-text {
  text-align: center;
  color: #909399;
  padding: 30px 0;
  font-size: 14px;
}
</style>