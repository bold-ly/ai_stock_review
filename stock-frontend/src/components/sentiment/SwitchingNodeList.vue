<template>
  <div class="switching-node-list">
    <el-table
      :data="data"
      style="width: 100%"
      class="custom-table"
      row-key="date"
      :expand-row-keys="expandedRowKeys"
      @expand-change="handleExpandChange"
    >
      <el-table-column type="expand">
        <template #default="props">
          <div v-if="props.row.details" class="expanded-details-wrapper">
            <!-- 炸板率 / 空间板 -->
            <div v-if="props.row.details.boomRate" class="detail-section">
              <div class="detail-header">
                <el-tag type="warning" effect="light" class="mr-2 font-bold">炸板率偏高 / 空间板回落</el-tag>
              </div>
              <div class="detail-content border-table">
                <div class="row">
                  <div class="cell header-cell w-25">炸板率</div>
                  <div class="cell content-cell w-25">{{ props.row.details.boomRate.current }}</div>
                  <div class="cell header-cell w-25">空间板</div>
                  <div class="cell content-cell w-25">{{ props.row.details.boomRate.spaceBoard || '--' }}</div>
                </div>
                <div class="row" v-if="props.row.details.boomRate.limitUpCount">
                  <div class="cell header-cell w-25">当日涨停家数</div>
                  <div class="cell content-cell w-75">{{ props.row.details.boomRate.limitUpCount }}</div>
                </div>
              </div>
            </div>

            <!-- 龙头断层 -->
            <div v-if="props.row.details.leaderFaults && props.row.details.leaderFaults.length" class="detail-section mt-4">
              <div class="detail-header">
                <el-tag type="danger" effect="plain" class="mr-2 font-bold" style="color: #f56c6c; border-color: #fde2e2;">题材龙头高度断层</el-tag>
                <span class="text-muted text-sm">昨龙头板块今最高连板 < 2</span>
              </div>
              <div class="detail-content border-table">
                <div class="row">
                  <div class="cell header-cell w-25">板块</div>
                  <div class="cell header-cell w-25">昨最高板</div>
                  <div class="cell header-cell w-25">今最高板</div>
                  <div class="cell header-cell w-25">状态</div>
                </div>
                <div class="row" v-for="(fault, idx) in props.row.details.leaderFaults" :key="idx">
                  <div class="cell content-cell w-25 font-bold">{{ fault.sector }}</div>
                  <div class="cell content-cell w-25">{{ fault.prevMaxBoard }}板</div>
                  <div class="cell content-cell w-25">{{ fault.nowMaxBoard }}板</div>
                  <div class="cell content-cell w-25 text-red">断层</div>
                </div>
              </div>
            </div>
          </div>
          <div v-else class="text-center text-muted p-4">
            暂无详细数据
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="date" label="日期" width="150" align="center" />
      <el-table-column label="命中规则" width="250" align="center">
        <template #default="scope">
          <div class="rules-container">
            <el-tag 
              v-for="(rule, index) in scope.row.rules" 
              :key="index" 
              class="rule-tag mb-1 d-block w-full text-center"
            >
              {{ rule }}
            </el-tag>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="summary" label="题材/数据概要 (涨停原因维度)">
        <template #default="scope">
          <div class="summary-text">{{ scope.row.summary }}</div>
        </template>
      </el-table-column>
    </el-table>
    
    <!-- Pagination -->
    <div class="pagination-container mt-4 text-right">
      <el-pagination
        layout="total, sizes, prev, pager, next, jumper"
        :total="data.length"
        :page-sizes="[10, 20, 50, 100]"
        :page-size="20"
      />
    </div>
  </div>
</template>

<script setup>
import { ref, watch } from 'vue'

const props = defineProps({
  data: {
    type: Array,
    default: () => []
  }
})

const expandedRowKeys = ref([])

// By default expand the first row if data is available
watch(() => props.data, (newVal) => {
  if (newVal && newVal.length > 0) {
    expandedRowKeys.value = [newVal[0].date]
  }
}, { immediate: true })

const handleExpandChange = (row, expandedRows) => {
  expandedRowKeys.value = expandedRows.map(r => r.date)
}
</script>

<style scoped lang="scss">
.switching-node-list {
  background: #fff;
  border-radius: 8px;
  padding: 20px;
}

.rules-container {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.w-full { width: 100%; }
.d-block { display: block; }
.text-center { text-align: center; }
.text-right { text-align: right; }
.font-bold { font-weight: bold; }
.text-muted { color: #909399; }
.text-red { color: #f56c6c; }
.text-sm { font-size: 15px; }
.mb-1 { margin-bottom: 4px; }
.mr-2 { margin-right: 8px; }
.mt-4 { margin-top: 16px; }
.p-4 { padding: 16px; }
.w-20 { width: 20%; }
.w-25 { width: 25%; }
.w-30 { width: 30%; }
.w-75 { width: 75%; }
.w-80 { width: 80%; }

.expanded-details-wrapper {
  padding: 16px 24px;
  background-color: #fafafa;
  border-radius: 4px;
}

.detail-section {
  background-color: #fff;
  padding: 16px;
  border-radius: 4px;
  border: 1px solid #ebeef5;
}

.detail-header {
  margin-bottom: 12px;
  display: flex;
  align-items: center;
}

.border-table {
  border: 1px solid #ebeef5;
  border-bottom: none;
  border-right: none;
  font-size: 16px;

  .row {
    display: flex;
    border-bottom: 1px solid #ebeef5;
  }

  .cell {
    padding: 14px 16px;
    border-right: 1px solid #ebeef5;
    display: flex;
    align-items: center;
  }

  .header-cell {
    background-color: #f5f7fa;
    color: #606266;
    justify-content: center;
    font-size: 15px;
    font-weight: 600;
  }

  .content-cell {
    color: #303133;
    font-size: 16px;
  }
}

.bg-gray {
  .header-cell {
    background-color: #fafafa;
  }
}

.summary-text {
  font-size: 16px;
  line-height: 1.7;
  color: #303133;
}

.rule-tag {
  white-space: normal;
  height: auto;
  font-size: 15px;
  padding: 6px 12px;
}

.detail-header :deep(.el-tag) {
  font-size: 15px;
  padding: 6px 12px;
}

.custom-table {
  font-size: 16px;

  :deep(.el-table__header th) {
    font-size: 17px;
    font-weight: 600;
    color: #303133;
  }

  :deep(.el-table__body td) {
    font-size: 16px;
    padding: 14px 0;
  }

  :deep(.el-table__expanded-cell) {
    padding: 20px;
    background-color: #f5f7fa;
    font-size: 16px;
  }
}

.pagination-container {
  :deep(.el-pagination) {
    font-size: 15px;
  }

  :deep(.el-pagination__total),
  :deep(.el-pagination__sizes),
  :deep(.el-pager li),
  :deep(.el-pagination__jump) {
    font-size: 15px;
  }
}
</style>
