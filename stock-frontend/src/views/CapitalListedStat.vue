<template>
  <div class="custom-container">
    <!-- 顶部操作栏 -->
    <div class="header-actions">
      <div class="right-controls">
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
        
        <el-select v-model="periodMode" class="period-select input-control ml-16" @change="refreshData">
          <el-option label="近5日" value="5" />
          <el-option label="近10日" value="10" />
          <el-option label="近一月" value="30" />
        </el-select>

        <el-button type="danger" @click="refreshData" class="refresh-btn ml-16" :loading="loadingData">
          <el-icon v-if="!loadingData"><Refresh /></el-icon> 刷新数据
        </el-button>
      </div>
    </div>

    <!-- 骨架分栏布局 -->
    <div class="main-split-layout">
      <!-- 左侧：环形图表分析 -->
      <div class="left-panel">
        <ListedStatCharts 
          :data="chartData" 
          :loading="loadingData" 
          :period-text="periodDisplay" 
        />
      </div>

      <!-- 右侧：上榜频次明细表 -->
      <div class="right-panel">
        <ListedStatTable 
          :data="listData" 
          :loading="loadingData" 
          :period-text="periodDisplay" 
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { Refresh } from '@element-plus/icons-vue'
import { getListedStatCharts, getListedStatList } from '@/api/capital.js'
import ListedStatCharts from '@/components/capital/ListedStatCharts.vue'
import ListedStatTable from '@/components/capital/ListedStatTable.vue'

const currentDate = ref('2026-04-17')
const periodMode = ref('5')

const loadingData = ref(false)

const chartData = ref({
  instTotal: '0.00',
  hotTotal: '0.00',
  instData: [],
  hotData: []
})

const listData = ref([])

const periodDisplay = computed(() => {
  const map = { '5': '近5日', '10': '近10日', '30': '近一月' }
  return map[periodMode.value] || `近${periodMode.value}日`
})

// 图表Mock数据发生器
const getMockChartData = () => {
    return {
        instTotal: '67.78',
        hotTotal: '67.78',
        instData: [
            { name: '被动元件', value: 2.0 },
            { name: '锂电池', value: 4.5 },
            { name: '机器人', value: 6.5 },
            { name: '光通信', value: 8.8 },
            { name: '液冷服务器', value: 9.2 },
            { name: '云计算数据中心', value: 9.5 },
            { name: '未知板块', value: 10.5 },
            { name: '玻璃基板封装', value: 20.5 },
            { name: 'PCB板', value: 45.5 },
            { name: '股权转让', value: 1.0 }
        ],
        hotData: [
            { name: '被动元件', value: 2.0 },
            { name: '锂电池', value: 4.5 },
            { name: '机器人', value: 6.5 },
            { name: '光通信', value: 8.8 },
            { name: '液冷服务器', value: 9.2 },
            { name: '云计算数据中心', value: 9.5 },
            { name: '未知板块', value: 10.5 },
            { name: '玻璃基板封装', value: 20.5 },
            { name: 'PCB板', value: 45.5 },
            { name: '股权转让', value: 1.0 }
        ]
    }
}

// 列表Mock数据发生器
const getMockListData = () => {
    const mockArr = []
    for(let i=0; i<35; i++) {
        mockArr.push({
            id: i,
            stockCode: '000012',
            stockName: '南玻A',
            sector: '玻璃基板封装',
            listCount: 1,
            instBuyCount: 0,
            instSellCount: 0,
            hotBuyCount: 2,
            hotSellCount: 0,
            lhbNetAmount: 9083.85,
            instNetAmount: 0,
            hotNetAmount: 2205.35
        })
    }
    return mockArr
}

const fetchData = async () => {
  loadingData.value = true
  try {
    const params = {
      date: currentDate.value,
      days: Number(periodMode.value)
    }

    // 并发请求
    const [chartRes, listRes] = await Promise.all([
      getListedStatCharts(params),
      getListedStatList(params)
    ])

    if (chartRes && chartRes.data) {
        chartData.value = chartRes.data
    } else {
        // Fallback
        chartData.value = getMockChartData()
    }

    if (listRes && listRes.data) {
        listData.value = listRes.data
    } else {
        // Fallback
        listData.value = getMockListData()
    }

  } catch (error) {
    console.error(error)
  } finally {
    loadingData.value = false
  }
}

const refreshData = () => {
  fetchData()
}

onMounted(() => {
  fetchData()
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
  justify-content: flex-end; /* 右对齐 */
  align-items: center;
  margin-bottom: 20px;
  background: #fff;
  padding: 16px 20px;
  border-radius: 12px;
  box-shadow: 0 2px 12px 0 rgba(0,0,0,0.05);
}

.right-controls {
  display: flex;
  align-items: center;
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
  width: 140px;
}

.period-select {
  width: 110px;
}

.refresh-btn {
  background-color: #f56c6c;
  border-color: #f56c6c;
  color: #fff;
}

.main-split-layout {
  display: flex;
  gap: 20px;
  flex: 1;
  min-height: 600px;
}

.left-panel {
  flex: 4;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.right-panel {
  flex: 6;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
</style>
