<template>
  <div class="custom-container">
    <!-- Header with controls -->
    <div class="header-actions">
      <div class="left-controls">
        <span class="control-label">交易日期</span>
        <el-date-picker
          v-model="currentDate"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          class="date-picker input-control"
          :clearable="false"
        />
        <span class="control-label ml-16">天数范围</span>
        <el-input-number 
          v-model="statDays" 
          :min="1" 
          :max="60"
          controls-position="right"
          class="days-select filter-days-select input-control"
        />
        
        <el-button type="primary" @click="refreshData" class="refresh-btn ml-16">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>
        
        <span class="stat-desc ml-16">
          查询周期: {{ statDays }}天, 结束日期: {{ currentDate }}
        </span>
      </div>
    </div>

    <!-- Main Content Area: Sidebar and Main Content -->
    <div class="main-content-row">
      <!-- Left: Department Sidebar -->
      <div class="sidebar-column">
        <HotMoneyStatSidebar 
          :list-data="departmentList" 
          :loading="loadingList"
          @select="handleDepartmentSelect"
        />
      </div>
      
      <!-- Right: Main Content Panel -->
      <div class="content-column">
        <!-- Stats Cards -->
        <HotMoneyStatCards :stats="statsData" />
        
        <!-- Detailed sector breakdown -->
        <HotMoneyStatDetail 
          :details="departmentDetails"
          :loading="loadingDetail"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import { getDepartmentList, getDepartmentStats, getDepartmentDetails } from '@/api/hotMoneyStat.js'

import HotMoneyStatSidebar from '@/components/capital/HotMoneyStatSidebar.vue'
import HotMoneyStatCards from '@/components/capital/HotMoneyStatCards.vue'
import HotMoneyStatDetail from '@/components/capital/HotMoneyStatDetail.vue'
import { getLhbLatestDate, getDefaultDateRange, DEFAULT_QUERY_DAYS } from '@/utils/dateDefaults'

// ----- State -----
const currentDate = ref(getLhbLatestDate())
const statDays = ref(1)

const departmentList = ref([])
const statsData = ref([])
const departmentDetails = ref([])

const loadingList = ref(false)
const loadingDetail = ref(false)
const activeDepartment = ref(null)

// ----- Methods -----
const fetchDepartmentList = async () => {
  loadingList.value = true
  try {
    const res = await getDepartmentList({ date: currentDate.value, days: statDays.value })
    if (res && res.success) {
      departmentList.value = res.data
    }
  } catch (e) {
    console.error('Fetch list error:', e)
  } finally {
    loadingList.value = false
  }
}

const fetchDepartmentData = async (yybCode) => {
  loadingDetail.value = true
  try {
    const [statsRes, detailsRes] = await Promise.all([
      getDepartmentStats({ date: currentDate.value, days: statDays.value, yybCode }),
      getDepartmentDetails({ date: currentDate.value, days: statDays.value, yybCode })
    ])

    if (statsRes && statsRes.success) {
      statsData.value = statsRes.data
    }
    if (detailsRes && detailsRes.success) {
      departmentDetails.value = detailsRes.data
    }
  } catch (e) {
    console.error('Fetch data error:', e)
  } finally {
    loadingDetail.value = false
  }
}

const handleDepartmentSelect = (dept) => {
  activeDepartment.value = dept
  fetchDepartmentData(dept.yybCode)
}

const refreshData = () => {
  fetchDepartmentList()
  // Data fetching for details is triggered by the watcher in Sidebar if the list changes
  // Or handled explicitly here if active doesn't change
  if (activeDepartment.value) {
    fetchDepartmentData(activeDepartment.value.yybCode)
  }
}

// Automatically refresh when controls change
watch([currentDate, statDays], () => {
  refreshData()
})

onMounted(() => {
  fetchDepartmentList()
})
</script>

<style scoped>
.custom-container {
  padding: 16px 20px;
  background-color: var(--page-bg-color, #f0f2f5);
  min-height: calc(100vh - 60px);
  color: var(--text-color-primary, #303133);
}

.header-actions {
  background: var(--card-bg-color, #fff);
  border: 1px solid var(--border-color-base, rgba(56, 189, 248, 0.16));
  padding: 14px 20px;
  border-radius: 8px;
  margin-bottom: 16px;
  box-shadow: var(--dash-box-shadow, 0 1px 4px rgba(0, 21, 41, 0.08));
}

.left-controls {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.control-label {
  font-size: 14px;
  color: var(--text-color-regular, #606266);
  margin-right: 4px;
}

.input-control {
  width: 140px;
}

.ml-16 {
  margin-left: 12px;
}

.stat-desc {
  font-size: 13px;
  color: var(--text-color-secondary, #909399);
}

.main-content-row {
  display: flex;
  gap: 16px;
  height: calc(100vh - 150px);
}

.sidebar-column {
  width: 320px;
  background: var(--card-bg-color, #fff);
  border: 1px solid var(--border-color-base, rgba(56, 189, 248, 0.16));
  border-radius: 8px;
  overflow: hidden;
  box-shadow: var(--dash-box-shadow, 0 1px 4px rgba(0, 21, 41, 0.08));
}

.content-column {
  flex: 1;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
}
</style>
