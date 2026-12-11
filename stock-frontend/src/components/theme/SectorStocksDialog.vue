<template>
  <el-dialog
    v-model="dialogVisible"
    :title="dialogTitle"
    width="min(96vw, 1280px)"
    top="4vh"
    class="sector-stocks-dialog"
    destroy-on-close
    align-center
  >
    <div class="table-scroll">
      <el-table
        :data="stocks"
        style="width: 100%"
        :max-height="tableMaxHeight"
        :row-style="rowStyle"
        :header-row-style="headerRowStyle"
        border
        v-loading="loading"
        :default-sort="{ prop: 'sortIncrease', order: 'descending' }"
      >
        <el-table-column prop="code" label="股票代码" min-width="120" align="center" header-align="center">
          <template #default="scope">
            <a href="javascript:void(0)" class="stock-link" @click.prevent.stop="openStockDiagnosis?.(scope.row.code, scope.row.name)" style="text-decoration: none; cursor: pointer;">{{ scope.row.code }}</a>
          </template>
        </el-table-column>
        <el-table-column prop="name" label="股票名称" min-width="140" align="center" header-align="center">
          <template #default="scope">
            <a href="javascript:void(0)" class="stock-link" @click.prevent.stop="openStockDiagnosis?.(scope.row.code, scope.row.name)" style="text-decoration: none; color: inherit; cursor: pointer;">{{ scope.row.name }}</a>
          </template>
        </el-table-column>
        <el-table-column prop="desc" label="板块" min-width="180" align="center" header-align="center">
          <template #default="scope">
            <span class="desc-cell">{{ scope.row.desc }}</span>
          </template>
        </el-table-column>
        <el-table-column
          prop="sortPrice"
          label="价格"
          min-width="116"
          align="center"
          header-align="center"
          sortable
          :sort-method="(a, b) => a.sortPrice - b.sortPrice"
        >
          <template #default="scope">{{ scope.row.price }}</template>
        </el-table-column>
        <el-table-column
          prop="sortIncrease"
          label="涨幅"
          min-width="116"
          align="center"
          header-align="center"
          sortable
          :sort-method="(a, b) => a.sortIncrease - b.sortIncrease"
          class-name="text-red"
        >
          <template #default="scope">{{ scope.row.increase }}</template>
        </el-table-column>
        <el-table-column
          prop="sortTurnover"
          label="成交额"
          min-width="116"
          align="center"
          header-align="center"
          sortable
          :sort-method="(a, b) => a.sortTurnover - b.sortTurnover"
        >
          <template #default="scope">{{ scope.row.turnover }}</template>
        </el-table-column>
        <el-table-column
          prop="sortRealTurnoverRate"
          label="实际换手"
          min-width="112"
          align="center"
          header-align="center"
          sortable
          :sort-method="(a, b) => a.sortRealTurnoverRate - b.sortRealTurnoverRate"
        >
          <template #default="scope">{{ scope.row.realTurnoverRate }}</template>
        </el-table-column>
        <el-table-column
          prop="sortRealCirculation"
          label="实际流通"
          min-width="116"
          align="center"
          header-align="center"
          sortable
          :sort-method="(a, b) => a.sortRealCirculation - b.sortRealCirculation"
        >
          <template #default="scope">{{ scope.row.realCirculation }}</template>
        </el-table-column>
      </el-table>
    </div>
    <div v-if="!loading && stocks.length" class="table-footer">
      共 {{ stocks.length }} 只，按涨幅排序；超出可视区域可滚动查看
    </div>
  </el-dialog>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, inject } from 'vue'
import { getSectorAllStocks } from '@/api/themeRotation'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const ROW_HEIGHT = 96
const HEADER_HEIGHT = 88
const STOCK_LIMIT = 30

const dialogVisible = ref(false)
const sectorName = ref('')
const stocks = ref([])
const loading = ref(false)
const viewportHeight = ref(typeof window !== 'undefined' ? window.innerHeight : 800)

const dialogTitle = computed(() => {
  const count = stocks.value.length
  if (!count) return `${sectorName.value} - 涨幅前${STOCK_LIMIT}个股`
  return `${sectorName.value} - 涨幅前${Math.min(count, STOCK_LIMIT)}个股（共 ${count} 只）`
})

const tableMaxHeight = computed(() => {
  const viewportCap = Math.max(480, viewportHeight.value - 200)
  const contentHeight = HEADER_HEIGHT + stocks.value.length * ROW_HEIGHT
  return Math.min(contentHeight, viewportCap)
})

const rowStyle = () => ({
  height: `${ROW_HEIGHT}px`
})

const headerRowStyle = () => ({
  height: `${HEADER_HEIGHT}px`
})

function parseYi(value) {
  if (!value || value === '--') return 0
  return parseFloat(String(value).replace(/[亿,]/g, '')) || 0
}

function parsePct(value) {
  if (!value || value === '--') return 0
  return parseFloat(String(value).replace(/[+%,]/g, '')) || 0
}

function normalizeStock(row) {
  return {
    ...row,
    sortPrice: parseFloat(row.price) || 0,
    sortIncrease: parsePct(row.increase),
    sortTurnover: parseYi(row.turnover),
    sortRealTurnoverRate: parsePct(row.realTurnoverRate),
    sortRealCirculation: parseYi(row.realCirculation)
  }
}

const updateViewport = () => {
  viewportHeight.value = window.innerHeight
}

onMounted(() => {
  window.addEventListener('resize', updateViewport)
})

onUnmounted(() => {
  window.removeEventListener('resize', updateViewport)
})

const open = async (name) => {
  sectorName.value = name
  dialogVisible.value = true
  loading.value = true
  stocks.value = []
  try {
    const res = await getSectorAllStocks({ sectorName: name, limit: STOCK_LIMIT })
    if (res.success && Array.isArray(res.data)) {
      stocks.value = res.data.map(normalizeStock)
    } else {
      stocks.value = []
    }
  } catch (error) {
    console.error(error)
    stocks.value = []
  } finally {
    loading.value = false
  }
}

defineExpose({
  open
})
</script>

<style scoped lang="scss">
.table-scroll {
  width: 100%;
}

.table-footer {
  margin-top: 14px;
  text-align: center;
  font-size: 18px;
  color: #909399;
}

.desc-cell {
  display: inline-block;
  max-width: 100%;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

:deep(.sector-stocks-dialog) {
  .el-dialog__header {
    padding-bottom: 8px;
  }

  .el-dialog__title {
    font-size: 26px;
    font-weight: 600;
  }

  .el-dialog__body {
    padding: 16px 20px 20px;
    overflow: hidden;
  }

  .el-table {
    --el-table-row-height: 96px;
    font-size: 22px;
  }

  .el-table__header-wrapper .el-table__header tr {
    height: 88px !important;
  }

  .el-table__body-wrapper .el-table__body tr {
    height: 96px !important;
  }

  .el-table th.el-table__cell {
    font-size: 24px;
    font-weight: 600;
    text-align: center;
    height: 88px !important;
    padding: 0 !important;
  }

  .el-table td.el-table__cell {
    font-size: 22px;
    text-align: center;
    height: 96px !important;
    padding: 0 !important;
  }

  .el-table .cell {
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 0 14px;
    line-height: 1.5;
    height: 100%;
    min-height: 96px;
    font-size: 22px;
  }

  .el-table thead .cell {
    min-height: 88px;
    font-size: 24px;
  }

  .el-table .sort-caret {
    scale: 1.25;
  }

  .el-table__body-wrapper {
    overflow-y: auto !important;
  }

  .text-red {
    color: #f56c6c;
  }
}
</style>
