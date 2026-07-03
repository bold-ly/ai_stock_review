<template>
  <div class="leader-limit-up-page custom-container">
    <!-- 顶部操作栏 -->
    <div class="header-actions">
      <div class="action-left">
        <span class="label text-muted">选择日期</span>
        <el-date-picker
          v-model="currentDate"
          type="date"
          placeholder="选择日期"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          class="date-picker-single"
          @change="fetchData"
        />
        
        <span class="label text-muted" style="margin-left: 16px;">股票类型</span>
        <el-select v-model="stockType" placeholder="股票类型" style="width: 120px;" @change="fetchData">
          <el-option label="全部股票" value="all" />
          <el-option label="300/688/301" value="300" />
        </el-select>

        <el-button type="primary" @click="fetchData" class="refresh-btn" :loading="loading" style="margin-left: 16px;">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>

        <div class="auto-refresh-wrapper" style="margin-left: 8px;">
          <span class="label" :class="autoRefresh ? 'text-primary' : ''">自动刷新</span>
          <el-switch v-model="autoRefresh" @change="handleAutoRefresh" />
        </div>

        <span class="hint-text">
          显示从选择日期开始的5个交易日涨停龙头数据 点击股票代码跳转K线
        </span>
      </div>
    </div>

    <!-- 数据面板 -->
    <div class="data-panel">
      <!-- 面板工具栏 -->
      <div class="panel-toolbar">
        <el-checkbox v-model="highlightSameSector" @change="handleHighlightModeChange">
          单击高亮同板块
        </el-checkbox>
      </div>

      <!-- 横向滚动展示区 -->
      <div class="scroll-container" v-loading="loading">
        <div class="columns-wrapper">
          <div 
            class="day-column" 
            v-for="(col, index) in sortedTableData" 
            :key="col.date"
          >
            <!-- 列头 -->
            <div class="column-header">
              <div class="date-info">
                <el-icon class="calendar-icon"><Calendar /></el-icon>
                <span class="date-text">{{ col.date }} ({{ col.dayOfWeek }})</span>
                <span v-if="col.isLatest" class="latest-tag">最新</span>
              </div>
              <div class="total-text">共{{ col.total }}只</div>
            </div>

            <!-- 卡片列表 -->
            <div class="cards-list">
              <LimitUpCard 
                v-for="stock in col.stocks" 
                :key="stock.code + index" 
                :stock="stock" 
                :status="getCardStatus(stock)"
                @click="handleCardClick"
              />
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onBeforeUnmount } from 'vue'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})
import { Refresh, Calendar } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import LimitUpCard from '@/components/LeaderLimitUp/LimitUpCard.vue'
import { getLeaderLimitUpData } from '@/api/leaderLimitUp'

const getToday = () => {
  const d = new Date()
  const year = d.getFullYear()
  const month = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

const currentDate = ref(getToday())
const stockType = ref('all')
const autoRefresh = ref(false)
const loading = ref(false)
const highlightSameSector = ref(false)

const tableData = ref([])
let refreshTimer = null

// 高亮交互状态
const selectedStockCode = ref('')
const selectedSectors = ref([])

const handleAutoRefresh = (val) => {
  if (val) {
    refreshTimer = setInterval(() => {
      fetchData(true)
    }, 600000) // 10分钟刷新一次
    ElMessage.success('已开启自动刷新(10分钟)')
  } else {
    if (refreshTimer) clearInterval(refreshTimer)
    ElMessage.info('已关闭自动刷新')
  }
}

const fetchData = async (silent = false) => {
  if (!silent) loading.value = true
  try {
    const res = await getLeaderLimitUpData({ 
      date: currentDate.value, 
      type: stockType.value,
      days: 5,
      force_refresh: !silent
    })
    if (res.code === 200 || res.success) {
      tableData.value = res.data || []
    }
  } catch (error) {
    ElMessage.error('获取数据失败')
    console.error(error)
  } finally {
    if (!silent) loading.value = false
  }
}

const handleCardClick = (stock) => {
  if (selectedStockCode.value === stock.code) {
    selectedStockCode.value = ''
    selectedSectors.value = []
  } else {
    selectedStockCode.value = stock.code
    selectedSectors.value = stock.sectors || []
  }
}

// 排序：点击某只股票后，同板块的股票在各列中排到最前面
const sortedTableData = computed(() => {
  if (!selectedStockCode.value || !selectedSectors.value.length) {
    return tableData.value
  }
  return tableData.value.map(col => {
    const matched = []
    const unmatched = []
    for (const stock of col.stocks) {
      const hasCommon = stock.sectors && stock.sectors.some(s => selectedSectors.value.includes(s))
      if (hasCommon || stock.code === selectedStockCode.value) {
        matched.push(stock)
      } else {
        unmatched.push(stock)
      }
    }
    return { ...col, stocks: [...matched, ...unmatched] }
  })
})

const handleHighlightModeChange = () => {
  // 切换模式时可以清空选中状态，或者保留当前状态重新计算高亮
}

const getCardStatus = (stock) => {
  if (!selectedStockCode.value) {
    return 'normal'
  }
  
  if (highlightSameSector.value) {
    // 检查是否有交集的板块
    const hasCommonSector = stock.sectors && stock.sectors.some(s => selectedSectors.value.includes(s))
    return hasCommonSector ? 'highlighted' : 'dimmed'
  } else {
    // 默认按照相同股票高亮
    return stock.code === selectedStockCode.value ? 'highlighted' : 'dimmed'
  }
}

onMounted(() => {
  if (props.isPreview) return
  fetchData()
})

onBeforeUnmount(() => {
  if (refreshTimer) clearInterval(refreshTimer)
})
</script>

<style scoped>
.leader-limit-up-page {
  display: flex;
  flex-direction: column;
  gap: 16px;
  background-color: var(--page-bg-color);
  min-height: 100vh;
  padding-bottom: 20px;
}

.header-actions {
  background-color: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  padding: 14px 20px;
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
}

.action-left {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.date-picker-single {
  width: 150px;
}

.auto-refresh-wrapper {
  display: flex;
  align-items: center;
  gap: 8px;
  background: var(--dash-tab-bg);
  border: 1px solid var(--border-color-lighter);
  padding: 6px 14px;
  border-radius: 20px;
}

.hint-text {
  font-size: 14px;
  color: var(--text-color-secondary);
}

.text-muted {
  color: var(--text-color-secondary);
}

.data-panel {
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05);
  display: flex;
  flex-direction: column;
}

.panel-toolbar {
  padding: 14px 20px;
  border-bottom: 1px solid var(--border-color-lighter);
  color: var(--text-color-regular);
}

.scroll-container {
  overflow-x: auto;
  padding: 16px 20px;
}

.columns-wrapper {
  display: flex;
  gap: 20px;
  width: 100%;
}

.day-column {
  flex: 1;
  min-width: 200px;
  display: flex;
  flex-direction: column;
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  background: var(--dash-box-bg);
}

.column-header {
  padding: 16px 14px;
  text-align: center;
  border-bottom: 2px solid var(--border-color-lighter);
  background: var(--capital-surface-bg);
  border-radius: 8px 8px 0 0;
}

.date-info {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  margin-bottom: 6px;
}

.calendar-icon {
  color: #409eff;
  font-size: 18px;
}

.date-text {
  font-size: 16px;
  font-weight: 700;
  color: #409eff;
}

.latest-tag {
  background-color: #f56c6c;
  color: #fff;
  font-size: 11px;
  font-weight: 600;
  padding: 2px 6px;
  border-radius: 4px;
}

.total-text {
  font-size: 13px;
  color: var(--text-color-secondary);
}

.cards-list {
  padding: 14px;
}
</style>
