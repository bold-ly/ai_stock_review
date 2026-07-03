<template>
  <div class="detail-panel">
    <div class="panel-header">
      <div class="panel-title">{{ sectorName }} · 板块详情</div>
    </div>
    
    <div class="panel-body">
      <!-- 汇总卡片 -->
      <div class="summary-cards">
        <!-- 参与游资与股票信息 -->
        <div class="summary-row">
          <div class="summary-item">
            <div class="summary-label">参与游资</div>
            <div class="summary-value">{{ detail.hotMoneyCount || 0 }}家</div>
          </div>
          <div class="summary-item">
            <div class="summary-label">涉及股票</div>
            <div class="summary-value">{{ detail.stockCount || 0 }}只</div>
          </div>
          <div class="summary-item">
            <div class="summary-label">总买入</div>
            <div class="summary-value text-red">{{ formatMoney(detail.totalBuy) }}万</div>
          </div>
          <div class="summary-item">
            <div class="summary-label">总卖出</div>
            <div class="summary-value text-green">{{ formatMoney(detail.totalSell) }}万</div>
          </div>
        </div>
        
        <!-- 净额与占比 -->
        <div class="summary-row mt-16">
          <div class="summary-item">
            <div class="summary-label">净额</div>
            <div class="summary-value" :class="detail.netAmount > 0 ? 'text-red' : 'text-green'">
              {{ detail.netAmount > 0 ? '+' : '' }}{{ formatMoney(detail.netAmount) }}万
            </div>
          </div>
          <div class="summary-item">
            <div class="summary-label">买入占比</div>
            <div class="summary-value text-red">{{ detail.buyRatio || '0.0%' }}</div>
          </div>
          <div class="summary-item">
            <div class="summary-label">卖出占比</div>
            <div class="summary-value text-green">{{ detail.sellRatio || '0.0%' }}</div>
          </div>
        </div>
      </div>

      <!-- 搜索区 -->
      <div class="search-bar">
        <el-input
          v-model="searchQuery"
          placeholder="搜索游资名称..."
          prefix-icon="Search"
          clearable
          @input="handleSearch"
          class="search-input"
        />
        <el-button type="primary" plain @click="handleSearch">搜索</el-button>
      </div>

      <!-- 表格区 -->
      <div class="list-container">
        <el-table :data="filteredList" style="width: 100%; flex: 1; height: 100%;" height="100%" v-loading="loading">
          <el-table-column prop="hotMoneyName" label="游资名称" min-width="150">
            <template #default="scope">
              <el-link type="primary" :underline="false">{{ scope.row.hotMoneyName }}</el-link>
            </template>
          </el-table-column>
          <el-table-column prop="buyAmount" label="买入金额(万)" width="120">
            <template #default="scope">
              <span class="text-red">{{ scope.row.buyAmount }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="sellAmount" label="卖出金额(万)" width="120">
            <template #default="scope">
              <span class="text-green">{{ scope.row.sellAmount }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="netAmount" label="净额(万)" width="120">
            <template #default="scope">
              <span class="text-red" v-if="scope.row.netAmount > 0">+{{ scope.row.netAmount }}</span>
              <span class="text-green" v-else-if="scope.row.netAmount < 0">{{ scope.row.netAmount }}</span>
              <span v-else>0</span>
            </template>
          </el-table-column>
          <el-table-column prop="stockCount" label="操作股票数" width="100">
            <template #default="scope">
              {{ scope.row.stockCount }}只
            </template>
          </el-table-column>
        </el-table>
        <!-- 分页 -->
         <div class="pagination-wrapper">
          <el-pagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :page-sizes="[10, 20, 50]"
            layout="sizes, prev, pager, next"
            :total="totalFiltered"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, watch } from 'vue'

const props = defineProps({
  sectorName: {
    type: String,
    default: '未选择'
  },
  detail: {
    type: Object,
    default: () => ({
      hotMoneyCount: 0,
      stockCount: 0,
      totalBuy: 0,
      totalSell: 0,
      netAmount: 0,
      buyRatio: '0.0%',
      sellRatio: '0.0%',
      list: []
    })
  },
  loading: {
    type: Boolean,
    default: false
  }
})

const searchQuery = ref('')
const currentPage = ref(1)
const pageSize = ref(10)

watch(() => props.detail, () => {
    currentPage.value = 1
    searchQuery.value = ''
}, { deep: true })

const handleSearch = () => {
  currentPage.value = 1
}

const searchedList = computed(() => {
  const list = props.detail.list || []
  if (!searchQuery.value) return list
  return list.filter(item => item.hotMoneyName.includes(searchQuery.value))
})

const totalFiltered = computed(() => searchedList.value.length)

const filteredList = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  const end = start + pageSize.value
  return searchedList.value.slice(start, end)
})

const formatMoney = (val) => {
  if (!val) return '0'
  return Number(val).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}
</script>

<style scoped>
.detail-panel {
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 12px;
  box-shadow: 0 2px 12px 0 rgba(0,0,0,0.05);
  display: flex;
  flex-direction: column;
  height: 100%;
}

.panel-header {
  padding: 16px 20px;
  border-bottom: 1px solid var(--border-color-lighter);
}

.panel-title {
  font-size: 18px;
  font-weight: bold;
  color: var(--text-color-primary);
}

.panel-body {
  padding: 20px;
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.summary-cards {
  background-color: var(--dash-box-bg);
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  padding: 20px;
  margin-bottom: 20px;
}

.summary-row {
  display: flex;
  justify-content: space-around;
  align-items: center;
  text-align: center;
}

.mt-16 {
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px dashed var(--border-color-lighter);
}

.summary-item {
  flex: 1;
}

.summary-label {
  font-size: 15px;
  color: var(--text-color-secondary);
  margin-bottom: 8px;
}

.summary-value {
  font-size: 24px;
  font-weight: bold;
  color: var(--dash-number);
}

.text-red {
  color: #f56c6c;
}

.text-green {
  color: #67c23a;
}

.search-bar {
  display: flex;
  margin-bottom: 16px;
  gap: 12px;
}

.search-input {
  flex: 1;
  max-width: 300px;
}

.list-container {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.pagination-wrapper {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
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
