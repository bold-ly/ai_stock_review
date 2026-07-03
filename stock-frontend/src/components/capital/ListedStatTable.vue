<template>
  <div class="table-container-panel" v-loading="loading">
    <div class="panel-header">
      <div class="panel-title">{{ periodText }}统计</div>
    </div>
    
    <div class="table-content">
      <el-table 
        :data="paginatedData" 
        style="width: 100%" 
        height="100%"
      >
        <el-table-column prop="stockCode" label="股票代码" width="100">
          <template #default="scope">
            <span class="text-blue cursor-pointer">{{ scope.row.stockCode }}</span>
          </template>
        </el-table-column>
        
        <el-table-column prop="stockName" label="股票名称" width="100" />
        
        <el-table-column prop="sector" label="板块" min-width="120" />
        
        <el-table-column prop="listCount" label="上榜次数" width="90" align="center" />
        
        <el-table-column label="机构买/卖次数" width="120" align="center">
          <template #default="scope">
            <span class="text-red">{{ scope.row.instBuyCount }}</span>
            <span class="text-gray">/</span>
            <span class="text-green">{{ scope.row.instSellCount }}</span>
          </template>
        </el-table-column>

        <el-table-column label="游资买/卖次数" width="120" align="center">
          <template #default="scope">
            <span class="text-red">{{ scope.row.hotBuyCount }}</span>
            <span class="text-gray">/</span>
            <span class="text-green">{{ scope.row.hotSellCount }}</span>
          </template>
        </el-table-column>

        <el-table-column prop="lhbNetAmount" label="龙虎榜净买额" width="130" align="right">
          <template #default="scope">
            <span :class="scope.row.lhbNetAmount > 0 ? 'text-red' : (scope.row.lhbNetAmount < 0 ? 'text-green' : '')">
              {{ scope.row.lhbNetAmount }}万
            </span>
          </template>
        </el-table-column>

        <el-table-column prop="instNetAmount" label="机构净买入" width="110" align="right">
          <template #default="scope">
            <span :class="scope.row.instNetAmount > 0 ? 'text-red' : (scope.row.instNetAmount < 0 ? 'text-green' : '')">
              {{ scope.row.instNetAmount === 0 ? '0' : scope.row.instNetAmount + '万' }}
            </span>
          </template>
        </el-table-column>

        <el-table-column prop="hotNetAmount" label="游资净买入" width="110" align="right">
          <template #default="scope">
            <span :class="scope.row.hotNetAmount > 0 ? 'text-red' : (scope.row.hotNetAmount < 0 ? 'text-green' : '')">
              {{ scope.row.hotNetAmount === 0 ? '0' : scope.row.hotNetAmount + '万' }}
            </span>
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 分页 -->
    <div class="pagination-wrapper">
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
</template>

<script setup>
import { ref, computed, watch } from 'vue'

const props = defineProps({
  data: {
    type: Array,
    default: () => []
  },
  loading: {
    type: Boolean,
    default: false
  },
  periodText: {
    type: String,
    default: '近5日'
  }
})

const currentPage = ref(1)
const pageSize = ref(15)

// 当外部数据源重置时，如果是新数据，页码回到1
watch(() => props.data, () => {
    currentPage.value = 1
})

const total = computed(() => props.data.length || 0)

const paginatedData = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  const end = start + pageSize.value
  return props.data.slice(start, end)
})

const handleSizeChange = (val) => {
  pageSize.value = val
  currentPage.value = 1
}

const handleCurrentChange = (val) => {
  currentPage.value = val
}

</script>

<style scoped>
.table-container-panel {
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
  font-size: 17px;
  font-weight: bold;
  color: var(--text-color-regular);
}

.table-content {
  flex: 1;
  padding: 12px 20px 0;
  min-height: 400px;
  overflow: hidden;
}

.pagination-wrapper {
  padding: 12px 20px 20px;
  display: flex;
  justify-content: flex-end;
}

.text-blue {
  color: #409EFF;
}

.text-red {
  color: #f56c6c;
}

.text-green {
  color: #67c23a;
}

.text-gray {
  color: #c0c4cc;
  margin: 0 2px;
}

.cursor-pointer {
  cursor: pointer;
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
