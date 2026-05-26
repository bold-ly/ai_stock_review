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
import { Refresh } from '@element-plus/icons-vue'
import { getHotMoneyDirectionStats, getHotMoneyDirectionSectors, getHotMoneyDirectionSectorDetail } from '@/api/capital.js'
import DirectionStatsCards from '@/components/capital/DirectionStatsCards.vue'
import DirectionSectorTable from '@/components/capital/DirectionSectorTable.vue'
import DirectionDetailPanel from '@/components/capital/DirectionDetailPanel.vue'
import { ElMessage } from 'element-plus'

const currentDate = ref('2026-04-17')
const statDays = ref(10)

const statsData = ref([])
const sectorData = ref([])
const activeSectorName = ref('加载中...')
const sectorDetail = ref({})

const loadingSectors = ref(false)
const loadingDetail = ref(false)

const setLatest = () => {
  currentDate.value = '2026-05-26'
  refreshData()
}

const fetchStats = async () => {
    try {
        const res = await getHotMoneyDirectionStats({ date: currentDate.value, days: statDays.value })
        if (res && res.data) {
            statsData.value = res.data
        } else {
            // Mock Data
            statsData.value = [
                { title: '统计天数', value: '15 天', desc: '2026-05-04 ~ 2026-05-18' },
                { title: '涉及模块', value: '5 个', desc: '机器人/国产芯片等' },
                { title: '参与游资', value: '35 家', desc: '近15日活跃' },
                { title: '总净额', value: '+245 亿', desc: '游资净买入' }
            ]
        }
    } catch (e) {
        console.error(e)
    }
}

const fetchSectors = async () => {
    loadingSectors.value = true
    try {
        const res = await getHotMoneyDirectionSectors({ date: currentDate.value, days: statDays.value })
        if (res && res.data) {
            sectorData.value = res.data
        } else {
            // Mock Data
            const mocks = []
            for (let i = 0; i < 15; i++) {
                mocks.push({
                    sectorId: i,
                    sectorName: '机器人',
                    buyCount: 53,
                    sellCount: 54,
                    totalCount: 68,
                    netBuyCount: 47,
                    netFlowRatio: '49.5%',
                    netAmount: 263680.11
                })
            }
            sectorData.value = mocks
        }
        if (sectorData.value.length > 0) {
            handleSectorSelect(sectorData.value[0])
        }
    } catch (e) {
        console.error(e)
    } finally {
        loadingSectors.value = false
    }
}

const fetchSectorDetail = async (sectorName) => {
    loadingDetail.value = true
    try {
        const res = await getHotMoneyDirectionSectorDetail({ date: currentDate.value, days: statDays.value, sector: sectorName })
        if (res && res.data) {
            sectorDetail.value = res.data
        } else {
            // Mock Data
            const list = []
            for (let i = 0; i < 20; i++) {
                list.push({
                    id: i,
                    hotMoneyName: i % 2 === 0 ? '沪股通专用' : '深股通专用',
                    buyAmount: i % 2 === 0 ? 34894.58 : 24004.59,
                    sellAmount: i % 2 === 0 ? 35723.04 : 3302.11,
                    netAmount: i % 2 === 0 ? 34261.96 : -13426.11,
                    stockCount: 3
                })
            }
            sectorDetail.value = {
                hotMoneyCount: 21,
                stockCount: 9,
                totalBuy: 272156.95,
                totalSell: 166553.06,
                netAmount: 182177.11,
                buyRatio: '62.0%',
                sellRatio: '38.0%',
                list
            }
        }
    } catch (e) {
        console.error(e)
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
    refreshData()
})

</script>

<style scoped>
.custom-container {
  padding: 20px;
  background-color: #f5f7f9;
  min-height: calc(100vh - 60px);
  display: flex;
  flex-direction: column;
}

.header-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
  background: #fff;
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
  font-size: 14px;
  color: #606266;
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
  min-height: 500px;
}

.left-column {
  flex: 6;
  min-width: 0;
}

.right-column {
  flex: 5;
  min-width: 0;
}
</style>
