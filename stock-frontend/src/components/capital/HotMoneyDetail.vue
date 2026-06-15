<template>
  <div class="detail-container">
    <!-- Header Cards -->
    <div class="summary-cards">
      <div class="summary-card">
        <div class="card-title">买入</div>
        <div class="card-value is-positive">{{ summary.buy }}</div>
      </div>
      <div class="summary-card">
        <div class="card-title">卖出</div>
        <div class="card-value is-negative">{{ summary.sell }}</div>
      </div>
      <div class="summary-card">
        <div class="card-title">净买入</div>
        <div class="card-value is-positive">{{ summary.net }}</div>
      </div>
    </div>

    <!-- Table Section -->
    <div class="table-section">
      <div class="table-header">
        <div>
          <span class="table-title">{{ currentName }}</span>
          <span class="table-subtitle">点击左侧列表切换查看明细</span>
        </div>
        <div style="display: flex; gap: 4px;" v-if="currentYybCode">
          <el-button @click="handleRefresh" plain size="small">
            <el-icon><Refresh /></el-icon> 刷新
          </el-button>
          <el-button @click="forceSync" type="primary" plain size="small">
            <el-icon><Download /></el-icon> 强制同步
          </el-button>
        </div>
      </div>

      <el-table :data="tableData" v-loading="loading" style="width: 100%; flex: 1; height: 100%;" height="100%" class="custom-table" header-row-class-name="custom-header">
        <el-table-column prop="type" label="买卖" width="80" align="center">
          <template #default="scope">
            <span :class="scope.row.type === '买入' ? 'is-positive' : 'is-negative'">{{ scope.row.type }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="stockCode" label="股票代码" width="100" align="center">
           <template #default="scope">
              <span class="is-positive">{{ scope.row.stockCode }}</span>
           </template>
        </el-table-column>
        <el-table-column prop="stockName" label="股票名称" width="120" align="center"/>
        <el-table-column prop="limitInfo" label="涨停信息" min-width="280">
           <template #default="scope">
            <span class="limit-info-text">{{ scope.row.limitInfo }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="department" label="营业部" min-width="150" align="center"/>
        <el-table-column prop="price" label="最新价" width="100" align="center"/>
        <el-table-column prop="change" label="涨幅" width="100" align="center"/>
        <el-table-column prop="amount" label="金额（千万）" width="120" align="center">
          <template #default="scope">
            <span class="is-positive">{{ scope.row.amount }}</span>
          </template>
        </el-table-column>
      </el-table>

      <!-- Pagination -->
      <div class="pagination-wrapper">
         <el-pagination
           v-model:current-page="currentPage"
           v-model:page-size="pageSize"
           :page-sizes="[10, 20, 50]"
           layout="sizes, prev, pager, next"
           :total="total"
           @size-change="handleSizeChange"
           @current-change="handleCurrentChange"
         />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'
import { ArrowDown, Refresh, Download } from '@element-plus/icons-vue'
import { getHotMoneyDetail } from '@/api/hotMoney'
import { ElMessage } from 'element-plus'

const props = defineProps({
  currentName: {
    type: String,
    default: ''
  },
  currentDate: {
    type: String,
    default: ''
  },
  currentYybCode: {
    type: String,
    default: ''
  }
})

const loading = ref(false)
const summary = ref({ buy: '0.00千万', sell: '0.00千万', net: '0.00千万' })
const tableData = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(10)

const fetchDetail = async (isForce = false) => {
  if (!props.currentYybCode) return
  
  loading.value = true
  try {
    const res = await getHotMoneyDetail({
      date: props.currentDate,
      yyb_code: props.currentYybCode,
      page: currentPage.value,
      page_size: pageSize.value,
      refresh: isForce
    })
    if (res.success && res.data) {
      summary.value = res.data.summary || { buy: '0.00千万', sell: '0.00千万', net: '0.00千万' }
      tableData.value = res.data.list || []
      total.value = res.data.total || 0
    }
  } catch (error) {
    console.error('Failed to fetch hot money detail', error)
  } finally {
    loading.value = false
  }
}

const handleRefresh = async () => {
  await fetchDetail(false)
  ElMessage.success('已从本地数据库刷新明细')
}

const forceSync = async () => {
  await fetchDetail(true)
  ElMessage.success('已强制从源头同步明细数据')
}

watch([() => props.currentYybCode, () => props.currentDate], () => {
  currentPage.value = 1
  fetchDetail()
}, { immediate: true })

const handleSizeChange = () => {
  currentPage.value = 1
  fetchDetail()
}

const handleCurrentChange = () => {
  fetchDetail()
}
</script>

<style scoped>
.detail-container {
  display: flex;
  flex-direction: column;
  height: 100%;
  gap: 16px;
}

.summary-cards {
  display: flex;
  gap: 16px;
}

.summary-card {
  flex: 1;
  background-color: #fff;
  border-radius: 4px;
  padding: 24px 0;
  text-align: center;
  box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.05); /* Optional slight shadow like standard cards */
}

.card-title {
  color: #606266;
  font-size: 16px;
  margin-bottom: 16px;
}

.card-value {
  font-size: 24px;
  font-weight: bold;
}

.is-positive {
  color: #f56c6c;
}

.is-negative {
  color: #67c23a;
}

.table-section {
  flex: 1;
  background-color: #fff;
  border-radius: 4px;
  padding: 16px;
  display: flex;
  flex-direction: column;
  min-height: 0;
}

.table-header {
  margin-bottom: 16px;
  display: flex;
  align-items: baseline;
  gap: 12px;
}

.table-title {
  font-size: 16px;
  font-weight: bold;
  color: #303133;
}

.table-subtitle {
  font-size: 12px;
  color: #909399;
}

.limit-info-text {
  color: #e6a23c; /* Yellow-brown based on screenshot */
  font-size: 13px;
}

.pagination-wrapper {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
}

.custom-pager-suffix {
  margin-left: 12px;
  font-size: 13px;
  color: #606266;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 4px;
}

/* Base table adjustments for exact screenshot match */
:deep(.custom-header th) {
  background-color: #fafafa !important;
  color: #606266;
  font-weight: normal;
}
</style>