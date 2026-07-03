<template>
  <div class="custom-container">
    <!-- Header with Date and Refresh -->
    <div class="header-actions">
      <el-date-picker
        v-model="currentDate"
        type="date"
        placeholder="选择日期"
        format="YYYY-MM-DD"
        value-format="YYYY-MM-DD"
        class="date-picker"
        @change="refreshData"
      />
      <el-button @click="refreshData" class="refresh-btn">
        <el-icon><Refresh /></el-icon> 刷新
      </el-button>
      <el-button @click="forceSync" type="primary" plain class="sync-btn">
        <el-icon><Download /></el-icon> 强制同步
      </el-button>
    </div>

    <!-- Stats Cards Row -->
    <div class="stats-row">
      <div v-for="(stat, index) in statsCards" :key="index" :class="['stat-card', `stat-card-${index}`]">
        <div class="stat-icon-wrapper">
           <i class="el-icon" v-html="stat.svgIcon"></i>
        </div>
        <div class="stat-content">
          <div class="stat-title">{{ stat.title }}</div>
          <div class="stat-value" :class="{ 'is-negative': stat.value.startsWith('-') }">{{ stat.value }}</div>
        </div>
      </div>
    </div>

    <!-- Data Table -->
    <div class="table-container">
      <el-table :data="tableData" style="width: 100%" v-loading="loading" empty-text="暂无数据">
        <el-table-column prop="id" label="序号" width="60" />
        <el-table-column label="股票信息" width="200">
          <template #default="scope">
            <div class="stock-info">
              <span class="stock-name">{{ scope.row.stockName }}</span>
              <span class="stock-code">{{ scope.row.stockCode }}</span>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="买入席位" min-width="300">
          <template #default="scope">
            <div class="seat-tags">
              <el-tag 
                v-for="(seat, index) in parseSeats(scope.row.buy_seats)" 
                :key="'buy-'+index" 
                size="small" 
                class="seat-tag"
                type="info"
                effect="plain"
              >
                {{ seat }}
              </el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="卖出席位" min-width="300">
          <template #default="scope">
            <div class="seat-tags">
              <el-tag 
                v-for="(seat, index) in parseSeats(scope.row.sell_seats)" 
                :key="'sell-'+index" 
                size="small" 
                class="seat-tag"
                type="info"
                effect="plain"
              >
                {{ seat }}
              </el-tag>
            </div>
          </template>
        </el-table-column>
        <el-table-column label="总净买入金额(亿)" width="140" align="center">
          <template #default="scope">
            <span class="price" :class="getPriceColorClass(scope.row.buyAmount)">
              {{ formatAmountToYi(scope.row.buyAmount) }}
            </span>
          </template>
        </el-table-column>
        <el-table-column label="最大买入金额(亿)" width="140" align="center">
          <template #default="scope">
            <span>{{ formatAmountToYiRaw(scope.row.max_buy_amount) }}</span>
          </template>
        </el-table-column>
      </el-table>
      
      <!-- Pagination -->
      <div class="pagination-wrapper">
         <span class="total-text">共{{ total }}条</span>
         <el-pagination
           v-model:current-page="currentPage"
           v-model:page-size="pageSize"
           :page-sizes="[10, 20, 50, 100]"
           layout="sizes, prev, pager, next, jumper"
           :total="total"
           @size-change="handleSizeChange"
           @current-change="handleCurrentChange"
         />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'

const props = defineProps({
  isPreview: {
    type: Boolean,
    default: false
  }
})
import { Refresh, Download } from '@element-plus/icons-vue'
import { getDragonTigerStats, getDragonTigerList } from '@/api/dragonTiger'

const getYesterday = () => {
  const date = new Date()
  date.setDate(date.getDate() - 1) // 把日期减去 1 天
  return date.toISOString().split('T')[0]
}

const currentDate = ref(getYesterday())
const loading = ref(false)

const statsCards = ref([
  { title: '总记录数', value: '0', svgIcon: '<svg viewBox="0 0 24 24" width="32" height="32" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 7l8-4 8 4-8 4-8-4z"/><path d="M4 12l8 4 8-4"/><path d="M4 17l8 4 8-4"/></svg>' },
  { title: '总净买入金额', value: '0.00亿元', svgIcon: '<svg viewBox="0 0 24 24" width="32" height="32" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 4h16v16H4z"/><path d="M4 9h16"/><path d="M9 4v16"/></svg>' },
  { title: '平均净买入金额', value: '0.00亿元', svgIcon: '<svg viewBox="0 0 24 24" width="32" height="32" fill="none" stroke="currentColor" stroke-width="2"><polyline points="15 18 9 12 15 6"/></svg>' },
  { title: '最大净买入金额', value: '0.00亿元', svgIcon: '<svg viewBox="0 0 24 24" width="32" height="32" fill="none" stroke="currentColor" stroke-width="2"><polyline points="20 6 9 17 4 12"/></svg>' },
  { title: '总净买入金额', value: '0.00亿元', svgIcon: '<svg viewBox="0 0 24 24" width="32" height="32" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>' },
])

const tableData = ref([])
const total = ref(0)
const currentPage = ref(4)
const pageSize = ref(10)

const resetStats = () => {
  statsCards.value[0].value = '0'
  statsCards.value[1].value = '0.00亿元'
  statsCards.value[2].value = '0.00亿元'
  statsCards.value[3].value = '0.00亿元'
  statsCards.value[4].value = '0.00亿元'
}

const resetList = () => {
  tableData.value = []
  total.value = 0
  currentPage.value = 1
}

const fetchStats = async () => {
    try {
        const res = await getDragonTigerStats(currentDate.value)
    const data = res?.data

    if (res.code === 200 && data) {
      statsCards.value[0].value = String(data.totalRecords ?? 0)
      statsCards.value[1].value = data.totalNetBuy ?? '0.00亿元'
      statsCards.value[2].value = data.avgNetBuy ?? '0.00亿元'
      statsCards.value[3].value = data.maxNetBuy ?? '0.00亿元'
      statsCards.value[4].value = data.minNetBuy ?? '0.00亿元'
    } else {
      resetStats()
        }
    } catch (e) {
    resetStats()
        console.error(e)
    }
}

const fetchList = async (isForceRefresh = false) => {
    loading.value = true
    try {
        const res = await getDragonTigerList({
            date: currentDate.value,
            page: currentPage.value,
            pageSize: pageSize.value,
            force_refresh: isForceRefresh
        })
        const data = res?.data

        if (res.code === 200 && data) {
          tableData.value = data.items ?? []
          total.value = data.total ?? 0
        } else {
          resetList()
        }
    } catch(e) {
        resetList()
        console.error(e)
    } finally {
        loading.value = false
    }
}

const refreshData = () => {
    fetchStats()
    fetchList(false) // 默认从数据库读取，数据库为空时后端会自动抓取
}

const forceSync = () => {
    fetchStats()
    fetchList(true) // 强制调用 AKShare 拉取最新数据
}

const handleSizeChange = (val) => {
  pageSize.value = val
  fetchList()
}

const handleCurrentChange = (val) => {
  currentPage.value = val
  fetchList()
}

const getPriceColorClass = (change) => {
  if (typeof change === 'number') {
    return change < 0 ? 'text-green' : 'text-red'
  }
  if (typeof change !== 'string' || !change) return ''
  return change.startsWith('-') ? 'text-green' : 'text-red'
}

const parseSeats = (seatsJson) => {
  if (!seatsJson || seatsJson === '[]') return []
  try {
    return JSON.parse(seatsJson)
  } catch(e) {
    return []
  }
}

const formatAmountToYi = (amountStr) => {
  if (!amountStr) return '0.00'
  // The backend currently passes something like "-561.27 万" or pure number strings?
  // Let's assume buyAmount is string or number, we'll strip units and calculate.
  let amount = parseFloat(String(amountStr).replace(/[^0-9.-]/g, ''))
  if (isNaN(amount)) return '0.00'
  // If the backend already gave it as standard amount (not parsed string), or it's '2.4亿'
  if (String(amountStr).includes('亿')) {
    return amount > 0 ? `+${amount.toFixed(2)}` : amount.toFixed(2)
  } else if (String(amountStr).includes('万')) {
    amount = amount / 10000
    return amount > 0 ? `+${amount.toFixed(2)}` : amount.toFixed(2)
  } else {
    // raw value maybe? Let's just output raw if we don't know
    return amount > 0 ? `+${amount.toFixed(2)}` : amount.toFixed(2)
  }
}

const formatAmountToYiRaw = (amount) => {
  if (!amount) return '0.00'
  const val = parseFloat(amount)
  if (isNaN(val)) return '0.00'
  // max_buy_amount is float from backend, likely raw RMB.
  const yi = val / 100000000
  return yi.toFixed(2)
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
  min-height: calc(100vh - 60px);
}

.header-actions {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 20px;
  gap: 12px;
}

.date-picker {
  width: 140px;
}

.refresh-btn {
  color: #409EFF;
  border-color: #c6e2ff;
  background-color: #ecf5ff;
}

.sync-btn {
  margin-left: 10px;
}

.stats-row {
  margin-bottom: 20px;
  display: flex;
  gap: 20px;
}

.stat-card {
  flex: 1;
  display: flex;
  align-items: center;
  padding: 24px 20px;
  background: var(--card-bg-color);
  border: 1px solid var(--border-color-lighter);
  border-radius: 12px;
  position: relative;
  overflow: hidden;
  box-shadow: 0 2px 12px 0 rgba(0,0,0,0.05);
  min-width: 0;
}

/* Card Icons Background and color variations based on screenshot */
.stat-card::before {
    content: '';
    position: absolute;
    bottom: -15px;
    right: -10px;
    width: 80px;
    height: 80px;
    border-radius: 50%;
    opacity: 0.15;
    z-index: 0;
}

.stat-card-0 .stat-icon-wrapper { color: #409EFF; }
.stat-card-0::before { background: #409EFF; }

.stat-card-1 .stat-icon-wrapper { color: #00bcd4; }
.stat-card-1::before { background: #00bcd4; }

.stat-card-2 .stat-icon-wrapper { color: #ff9800; }
.stat-card-2::before { background: #ff9800; }

.stat-card-3 .stat-icon-wrapper { color: #4caf50; }
.stat-card-3::before { background: #4caf50; }

.stat-card-4 .stat-icon-wrapper { color: #f44336; }
.stat-card-4::before { background: #f44336; }


.stat-icon-wrapper {
  margin-right: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1;
}

.stat-content {
  z-index: 1;
  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;
  width: 100%;
}

.stat-title {
  font-size: 15px;
  color: var(--text-color-secondary);
  margin-bottom: 8px;
}

.stat-value {
  font-size: 32px;
  font-weight: 600;
  color: var(--dash-number);
}
.stat-value.is-negative {
    color: #f56c6c;
}

/* Table styles */
.table-container {
  background: var(--card-bg-color);
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  padding: 20px;
  box-shadow: 0 2px 12px 0 rgba(0,0,0,0.05);
}

.stock-info {
  display: flex;
  align-items: center;
  gap: 8px;
}
.stock-name {
  color: #409EFF;
  font-weight: 500;
}
.stock-code {
  color: #909399;
  font-size: 14px;
}

.logic-analysis {
  display: flex;
  align-items: center;
  gap: 12px;
}
.logic-tag {
  background: transparent;
  color: #409EFF;
  border-color: #409EFF;
  border-radius: 12px;
  padding: 0 10px;
  flex-shrink: 0;
}
.logic-desc {
  color: var(--text-color-regular);
  font-size: 15px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.price-performance {
  display: flex;
  gap: 12px;
  align-items: center;
}
.text-red {
  color: #f56c6c;
}
.text-green {
  color: #67c23a;
}

.seat-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.seat-tag {
  background-color: var(--dash-box-bg);
  border-color: var(--border-color-lighter);
  color: var(--text-color-secondary);
  border-radius: 4px;
  padding: 0 8px;
  height: 24px;
  line-height: 22px;
}

.board-count {
    padding: 2px 8px;
    border-radius: 4px;
    font-size: 14px;
    font-weight: bold;
    display: inline-block;
}
.purple-bg {
    background-color: #9c27b0;
    color: white;
}
.gray-bg {
    background-color: var(--dash-box-bg);
    color: var(--text-color-secondary);
}
.open-board-count {
    color: #f56c6c;
    font-weight: bold;
}

/* Pagination */
.pagination-wrapper {
    display: flex;
    justify-content: flex-end;
    align-items: center;
    margin-top: 20px;
}
.total-text {
    color: var(--text-color-regular);
    font-size: 15px;
    margin-right: 16px;
}

:deep(.el-table th.el-table__cell) {
    background-color: var(--dash-box-bg);
    color: var(--text-color-regular);
    font-weight: 500;
}
:deep(.el-table--enable-row-hover .el-table__body tr:hover > td.el-table__cell) {
    background-color: var(--dash-box-hover);
}
</style>
