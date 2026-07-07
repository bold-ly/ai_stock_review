<template>
  <el-dialog
    v-model="dialogVisible"
    :title="`${sectorName} - 涨幅前30个股`"
    width="1180px"
    class="sector-stocks-dialog"
    destroy-on-close
  >
    <div class="table-scroll">
      <el-table :data="stocks" style="width: 100%" max-height="500" border v-loading="loading">
        <el-table-column prop="code" label="股票代码" width="100" fixed="left" class-name="text-blue" />
        <el-table-column prop="name" label="股票名称" min-width="108" fixed="left" class-name="text-blue" />
        <el-table-column prop="desc" label="板块" min-width="132" show-overflow-tooltip>
          <template #default="scope">
            <el-tooltip
              class="box-item"
              effect="dark"
              :content="scope.row.desc"
              placement="top"
            >
              <div class="desc-cell">{{ scope.row.desc }}</div>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column prop="price" label="价格" width="88" align="center" />
        <el-table-column prop="increase" label="涨幅" width="92" align="center" class-name="text-red" />
        <el-table-column prop="turnover" label="成交额" width="108" align="center" />
        <el-table-column prop="realTurnoverRate" label="实际换手" width="96" align="center" />
        <el-table-column prop="realCirculation" label="实际流通" width="108" align="center" />
      </el-table>
    </div>
    <div class="pagination-container">
      <el-pagination
        layout="prev, pager, next"
        :total="stocks.length"
        class="pagination"
      />
    </div>
  </el-dialog>
</template>

<script setup>
import { ref } from 'vue'
import { getSectorAllStocks } from '@/api/themeRotation'

const dialogVisible = ref(false)
const sectorName = ref('')
const stocks = ref([])
const loading = ref(false)

const open = async (name) => {
  sectorName.value = name
  dialogVisible.value = true
  loading.value = true
  try {
    const res = await getSectorAllStocks({ sectorName: name, limit: 30 })
    if (res.success && Array.isArray(res.data)) {
      stocks.value = res.data
    } else {
      stocks.value = []
    }
  } catch (error) {
    console.error(error)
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
  overflow-x: auto;
}

.desc-cell {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.text-blue {
  color: #1890ff;
  cursor: pointer;
}
.text-red {
  color: #f56c6c;
}
.pagination-container {
  display: flex;
  justify-content: flex-end;
  margin-top: 15px;
}
</style>
