<template>
  <div class="detail-panel">
    <div class="panel-header">
      <span class="panel-title">{{ sectorName }} · 板块详情</span>
    </div>

    <div class="panel-body">
      <div class="summary-cards">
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

        <div class="summary-row summary-row-divider">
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

      <div class="search-bar">
        <el-input
          v-model="searchQuery"
          placeholder="搜索游资名称..."
          prefix-icon="Search"
          clearable
          class="search-input"
          @input="handleSearch"
        />
        <button class="search-btn" @click="handleSearch">搜索</button>
      </div>

      <div class="list-container">
        <el-table
          :data="filteredList"
          style="width: 100%"
          :height="tableHeight"
          v-loading="loading"
        >
          <el-table-column prop="hotMoneyName" label="游资名称" min-width="150">
            <template #default="scope">
              <span class="hot-money-name">{{ scope.row.hotMoneyName }}</span>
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

        <div class="pagination-wrapper">
          <span class="total-text">共{{ totalFiltered }}条</span>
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
const tableHeight = 280

watch(
  () => props.detail,
  () => {
    currentPage.value = 1
    searchQuery.value = ''
  },
  { deep: true }
)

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

<style scoped lang="scss">
.detail-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 100%;
  background: transparent;
}

.panel-header {
  display: flex;
  align-items: center;
  flex-shrink: 0;
  min-height: 56px;
  padding: 14px 20px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.panel-title {
  font-size: var(--dash-card-title);
  font-weight: 600;
  color: var(--text-color-primary);
}

.panel-body {
  padding: 16px 20px 20px;
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.summary-cards {
  background-color: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  border-radius: 8px;
  padding: 16px 18px;
  margin-bottom: 16px;
  flex-shrink: 0;
}

.summary-row {
  display: flex;
  justify-content: space-around;
  align-items: center;
  text-align: center;
  gap: 8px;
}

.summary-row-divider {
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--dash-grid-border);
}

.summary-item {
  flex: 1;
  min-width: 0;
}

.summary-label {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-sub);
  margin-bottom: 6px;
}

.summary-value {
  font-size: var(--dash-content);
  font-weight: 700;
  color: var(--dash-number);
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.text-red {
  color: #f56c6c;
}

.text-green {
  color: #67c23a;
}

.search-bar {
  display: flex;
  margin-bottom: 12px;
  gap: 10px;
  flex-shrink: 0;
}

.search-input {
  flex: 1;
  max-width: 300px;
}

.search-input :deep(.el-input__wrapper) {
  background-color: var(--dash-box-bg);
  box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
}

.search-btn {
  height: 32px;
  padding: 0 14px;
  border-radius: 8px;
  border: 1px solid var(--dash-link);
  background: transparent;
  color: var(--dash-link);
  font-size: var(--dash-content-sm);
  font-weight: 600;
  cursor: pointer;
}

.search-btn:hover {
  background: var(--dash-box-hover);
}

.hot-money-name {
  color: var(--dash-link);
  font-weight: 600;
  font-size: var(--dash-content-sm);
}

.list-container {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.pagination-wrapper {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--dash-grid-border);
  display: flex;
  justify-content: flex-end;
  align-items: center;
  flex-shrink: 0;
}

.total-text {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  margin-right: 14px;
}

:deep(.el-table th.el-table__cell) {
  background-color: var(--dash-box-bg);
  color: var(--dash-text-label);
  font-weight: 700;
  font-size: var(--dash-content-sm);
}

:deep(.el-table td.el-table__cell) {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
}

:deep(.el-table--enable-row-hover .el-table__body tr:hover > td.el-table__cell) {
  background-color: var(--dash-box-hover);
}

:deep(.el-pagination.is-background .el-pager li.is-active) {
  background: var(--dash-link);
}
</style>
