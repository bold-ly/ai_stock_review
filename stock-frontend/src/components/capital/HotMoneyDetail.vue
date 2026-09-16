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
        <span class="table-title">{{ currentName }}</span>
        <span class="table-subtitle">点击左侧列表切换查看明细</span>
      </div>

      <el-table :data="tableData" v-loading="loading" style="width: 100%; flex: 1; height: 100%;" height="100%" class="custom-table" header-row-class-name="custom-header">
        <el-table-column prop="type" label="买卖" width="80" align="center">
          <template #default="scope">
            <span :class="scope.row.type === '买入' ? 'is-positive' : 'is-negative'">{{ scope.row.type }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="stockCode" label="股票代码" width="100" align="center">
           <template #default="scope">
              <a :href="getEastMoneyUrl(scope.row.stockCode)" target="_blank" class="is-positive stock-link" @click.stop>{{ scope.row.stockCode }}</a>
           </template>
        </el-table-column>
        <el-table-column prop="stockName" label="股票名称" width="120" align="center">
           <template #default="scope">
              <a :href="getEastMoneyUrl(scope.row.stockCode)" target="_blank" class="stock-link" @click.stop>{{ scope.row.stockName }}</a>
           </template>
        </el-table-column>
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
import { ArrowDown } from '@element-plus/icons-vue'
import { getHotMoneyDetail } from '@/api/hotMoney'
import { getEastMoneyUrl } from '@/utils/stockUtils'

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

const fetchDetail = async () => {
  if (!props.currentYybCode) return
  
  loading.value = true
  try {
    const res = await getHotMoneyDetail({
      date: props.currentDate,
      yyb_code: props.currentYybCode,
      page: currentPage.value,
      page_size: pageSize.value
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

watch([() => props.currentYybCode, () => props.currentDate], () => {
  currentPage.value = 1
  fetchDetail()
}, { immediate: true })

let lastPageSize = pageSize.value

const handleSizeChange = (val) => {
  if (val === lastPageSize) return
  lastPageSize = val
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
  background-color: var(--card-bg-color, rgba(13, 19, 36, 0.85));
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid var(--border-color-base, rgba(56, 189, 248, 0.16));
  border-radius: 8px;
  padding: 20px 0;
  text-align: center;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
  transition: all 0.25s;
}

.summary-card:hover {
  border-color: rgba(0, 240, 255, 0.4);
  box-shadow: 0 6px 24px rgba(0, 240, 255, 0.1);
}

.card-title {
  color: var(--text-color-secondary, #94a3b8);
  font-size: 13px;
  font-weight: 500;
  margin-bottom: 10px;
}

.card-value {
  font-size: 22px;
  font-weight: 700;
  font-family: var(--font-family-mono, monospace);
}

.is-positive {
  color: var(--color-rise, #ff3358);
  text-shadow: 0 0 10px rgba(255, 51, 88, 0.25);
}

.is-negative {
  color: var(--color-fall, #00e676);
  text-shadow: 0 0 10px rgba(0, 230, 118, 0.25);
}

.table-section {
  flex: 1;
  background-color: var(--card-bg-color, rgba(13, 19, 36, 0.85));
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border: 1px solid var(--border-color-base, rgba(56, 189, 248, 0.16));
  border-radius: 8px;
  padding: 16px;
  display: flex;
  flex-direction: column;
  min-height: 0;
  box-shadow: 0 4px 20px rgba(0, 0, 0, 0.35);
}

.table-header {
  margin-bottom: 14px;
  display: flex;
  align-items: baseline;
  gap: 12px;
}

.table-title {
  font-size: 16px;
  font-weight: 700;
  color: var(--text-color-primary, #f1f5f9);
}

.table-subtitle {
  font-size: 12px;
  color: var(--text-color-secondary, #94a3b8);
}

.limit-info-text {
  color: #ffb800;
  font-size: 12px;
}

.stock-link {
  text-decoration: none;
  font-weight: 600;
  font-family: var(--font-family-mono, monospace);
  color: #00f0ff;
}

.stock-link:hover {
  text-decoration: underline;
  text-shadow: 0 0 8px rgba(0, 240, 255, 0.4);
}

.pagination-wrapper {
  margin-top: 14px;
  display: flex;
  justify-content: flex-end;
}

:deep(.custom-table) {
  background: transparent !important;
  --el-table-bg-color: transparent;
  --el-table-tr-bg-color: transparent;
  --el-table-header-bg-color: rgba(10, 15, 30, 0.7);
  --el-table-row-hover-bg-color: rgba(0, 240, 255, 0.06);
  --el-table-border-color: rgba(56, 189, 248, 0.1);
}

:deep(.custom-header th) {
  background-color: rgba(10, 15, 30, 0.8) !important;
  color: var(--text-color-secondary, #94a3b8) !important;
  font-weight: 600;
  font-size: 12px;
  border-bottom: 1px solid rgba(56, 189, 248, 0.15) !important;
}
</style>