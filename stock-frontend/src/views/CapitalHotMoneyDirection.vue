<template>
  <div class="custom-container">
    <!-- Header with controls -->
    <div class="header-actions">
      <div class="left-controls">
        <span class="control-label">基准日</span>
        <el-date-picker
          v-model="currentDate"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          class="date-picker input-control"
          :clearable="false"
        />
        <span class="control-label ml-16">统计天数</span>
        <el-input-number 
          v-model="statDays" 
          :min="1" 
          :max="60"
          controls-position="right"
          class="days-input input-control"
        />
      </div>
      <div class="right-controls">
        <el-button type="danger" @click="refreshData" class="refresh-btn">
          <el-icon><Refresh /></el-icon> 刷新数据
        </el-button>
        <el-button plain @click="setLatest">最新</el-button>
      </div>
    </div>

    <!-- Stats Cards -->
    <DirectionStatsCards :stats="statsData" />

    <!-- Main Content Area: Sector Table and Detail Panel -->
    <div class="main-content-row">
      <!-- Left: Sector Table -->
      <div class="left-column">
        <DirectionSectorTable 
          :data="sectorData" 
          :loading="loadingSectors"
          @select-sector="handleSectorSelect"
        />
      </div>
      
      <!-- Right: Detail Panel -->
      <div class="right-column">
        <DirectionDetailPanel 
          :sector-name="activeSectorName" 
          :detail="sectorDetail"
          :loading="loadingDetail"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})
import { Refresh } from '@element-plus/icons-vue'
import { getHotMoneyDirectionStats, getHotMoneyDirectionSectors, getHotMoneyDirectionSectorDetail } from '@/api/capital.js'
import DirectionStatsCards from '@/components/capital/DirectionStatsCards.vue'
import DirectionSectorTable from '@/components/capital/DirectionSectorTable.vue'
import DirectionDetailPanel from '@/components/capital/DirectionDetailPanel.vue'
import { ElMessage } from 'element-plus'

const getTodayDate = () => {
  const now = new Date()
  const year = now.getFullYear()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

const currentDate = ref(getTodayDate())
const statDays = ref(10)

const statsData = ref([])
const sectorData = ref([])
const activeSectorName = ref('加载中...')
const sectorDetail = ref({})

const loadingSectors = ref(false)
const loadingDetail = ref(false)

const setLatest = () => {
  currentDate.value = getTodayDate()
  refreshData()
}

const fetchStats = async () => {
    try {
        const res = await getHotMoneyDirectionStats({ date: currentDate.value, days: statDays.value })
        if (res && Array.isArray(res) && res.length === 4) {
            statsData.value = res
        }
    } catch (e) {
        console.error(e)
    }
}

const fetchSectors = async () => {
    loadingSectors.value = true
    try {
        const res = await getHotMoneyDirectionSectors({ date: currentDate.value, days: statDays.value })
        if (Array.isArray(res) && res.length > 0) {
            sectorData.value = res
        } else {
            sectorData.value = []
        }
        if (sectorData.value.length > 0) {
            handleSectorSelect(sectorData.value[0])
        }
    } catch (e) {
        console.error(e)
        sectorData.value = []
    } finally {
        loadingSectors.value = false
    }
}

const fetchSectorDetail = async (sectorName) => {
    loadingDetail.value = true
    try {
        const res = await getHotMoneyDirectionSectorDetail({ date: currentDate.value, days: statDays.value, sector: sectorName })
        // 后端返回 {summary: {...}, list: [...]}，展平 summary 字段以匹配 DirectionDetailPanel 的 props
        if (res && res.summary) {
            sectorDetail.value = {
                ...res.summary,
                list: res.list || []
            }
        } else {
            sectorDetail.value = {
                hotMoneyCount: 0, stockCount: 0,
                totalBuy: 0, totalSell: 0, netAmount: 0,
                buyRatio: '0.0%', sellRatio: '0.0%',
                list: []
            }
        }
    } catch (e) {
        console.error(e)
        sectorDetail.value = {
            hotMoneyCount: 0, stockCount: 0,
            totalBuy: 0, totalSell: 0, netAmount: 0,
            buyRatio: '0.0%', sellRatio: '0.0%',
            list: []
        }
    } finally {
        loadingDetail.value = false
    }
}

const handleSectorSelect = (row) => {
    activeSectorName.value = row.sectorName
    fetchSectorDetail(row.sectorName)
}

const refreshData = () => {
    fetchStats()
    fetchSectors()
}

onMounted(() => {
  if (props.isPreview) return
    refreshData()
})

</script>

<style scoped>
.custom-container {
  padding: 20px;
  background-color: var(--page-bg-color);
  min-height: 0;
  height: 100%;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
}

.header-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  padding: 16px 20px;
  border-radius: 12px;
  box-shadow: 0 2px 12px 0 rgba(0,0,0,0.05);
}

.left-controls {
  display: flex;
  align-items: center;
}

.right-controls {
  display: flex;
  align-items: center;
  gap: 12px;
}

.control-label {
  font-size: 15px;
  color: var(--text-color-regular);
  margin-right: 12px;
}

.ml-16 {
  margin-left: 16px;
}

.input-control {
  width: 160px;
}

.refresh-btn {
  background-color: #f56c6c;
  border-color: #f56c6c;
  color: #fff;
}

.main-content-row {
  display: flex;
  gap: 20px;
  flex: 1;
  min-height: 0;
}

.left-column {
  flex: 6;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.right-column {
  flex: 5;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
</style>
