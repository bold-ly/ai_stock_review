<template>
  <div class="hot-tomorrow-page">
    <div class="page-header">
      <h2 class="page-title">明天炒什么</h2>
      <div class="header-actions">
        <el-date-picker
          v-model="filterDate"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          @change="handleDateChange"
          :clearable="true"
          class="date-filter"
        />
        <el-button
          circle
          icon="Refresh"
          size="small"
          @click="fetchData"
          :loading="loading"
          class="refresh-btn"
        />
      </div>
    </div>

    <div class="content-wrapper" v-loading="loading">
      <div v-if="!groupedData || groupedData.length === 0" class="empty-state">
        <el-empty description="暂无预期热点数据" />
      </div>

      <div class="date-group" v-for="(group, gIndex) in groupedData" :key="gIndex">
        <div class="date-header">
          <span class="date-text">{{ group.date }}</span>
        </div>
        
        <div class="news-list">
          <div 
            class="news-item" 
            v-for="(item, iIndex) in group.items" 
            :key="item.id || iIndex"
            @click="handleItemClick(item)"
          >
            <div class="item-rank" :class="{ 'top-3': item.rank <= 3 }">
              {{ item.rank }}
            </div>
            
            <div class="item-title">
              {{ item.title }}
            </div>
            
            <div class="item-heat">
              <div class="heat-value">{{ item.heat }}万</div>
              <div class="heat-icons">
                <el-icon v-for="n in item.fires" :key="n" class="fire-icon"><i-ep-hot-water /></el-icon>
                <svg v-for="n in item.fires" :key="'svg'+n" class="fire-svg" viewBox="0 0 1024 1024" width="14" height="14">
                  <path d="M512 85.333333c-38.4 140.8-213.333333 285.866667-213.333333 512 0 125.866667 98.133333 226.133333 213.333333 226.133333s213.333333-100.266667 213.333333-226.133333c0-226.133333-174.933333-371.2-213.333333-512zM512 733.866667c-47.786667 0-85.333333-38.4-85.333333-85.333333 0-59.733333 85.333333-157.866667 85.333333-157.866667s85.333333 98.133333 85.333333 157.866667c0 46.933333-37.546667 85.333333-85.333333 85.333333z" fill="#f56c6c"></path>
                </svg>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <HotTomorrowDetailModal 
      v-model:visible="detailVisible" 
      :data="currentSelectedItem"
    />
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getHotTomorrowList } from '@/api/hotTomorrow'
import HotTomorrowDetailModal from '@/components/hot/HotTomorrowDetailModal.vue'

const loading = ref(false)
const groupedData = ref([])
const filterDate = ref('')

const detailVisible = ref(false)
const currentSelectedItem = ref(null)

const fetchData = async () => {
  loading.value = true
  try {
    const params = {}
    if (filterDate.value) {
      params.date = filterDate.value
    }
    const res = await getHotTomorrowList(params)
    if (res && res.success) {
      groupedData.value = res.data || []
    } else {
      ElMessage.warning('获取热点数据失败')
    }
  } catch (error) {
    console.error('获取明天炒什么数据出错:', error)
    ElMessage.error('获取数据出错')
  } finally {
    loading.value = false
  }
}

const handleDateChange = () => {
  fetchData()
}

const handleItemClick = (item) => {
  currentSelectedItem.value = item
  detailVisible.value = true
}

onMounted(() => {
  fetchData()
})
</script>

<style scoped>
.hot-tomorrow-page {
  padding: 20px;
  background-color: var(--bg-color-base);
  min-height: calc(100vh - 60px);
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  padding: 0 20%; /* 为了配合原型的居中布局，两边留白 */
}

.page-title {
  font-size: 20px;
  font-weight: bold;
  color: var(--text-primary);
  margin: 0;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 15px;
}

.date-filter {
  width: 150px;
}

.content-wrapper {
  max-width: 800px;
  margin: 0 auto;
  background: var(--bg-color-overlay);
  border-radius: 8px;
  box-shadow: var(--el-box-shadow-light);
  overflow: hidden;
}

.date-group {
  margin-bottom: 10px;
}

.date-header {
  background-color: var(--bg-color-page);
  padding: 10px 0;
  text-align: center;
  border-top: 1px solid var(--border-color-lighter);
  border-bottom: 1px solid var(--border-color-lighter);
}

.date-group:first-child .date-header {
  border-top: none;
}

.date-text {
  font-size: 14px;
  color: var(--text-secondary);
}

.news-list {
  display: flex;
  flex-direction: column;
}

.news-item {
  display: flex;
  align-items: center;
  padding: 16px 40px;
  cursor: pointer;
  border-bottom: 1px dashed var(--border-color-lighter);
  transition: background-color 0.2s;
}

.news-item:last-child {
  border-bottom: none;
}

.news-item:hover {
  background-color: var(--bg-color-hover);
}

.item-rank {
  font-size: 18px;
  font-weight: bold;
  color: var(--text-regular);
  width: 40px;
  text-align: center;
}

.item-rank.top-3 {
  color: #f56c6c; /* 前三名为红色 */
}

.item-title {
  flex: 1;
  font-size: 15px;
  color: var(--text-primary);
  text-align: center;
  padding: 0 20px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.news-item:hover .item-title {
  color: var(--el-color-primary);
  text-decoration: underline;
}

.item-heat {
  width: 60px;
  text-align: right;
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  justify-content: center;
}

.heat-value {
  font-size: 13px;
  color: var(--text-secondary);
  margin-bottom: 4px;
}

.heat-icons {
  display: flex;
  gap: 2px;
}

.fire-svg {
  display: inline-block;
}
</style>
