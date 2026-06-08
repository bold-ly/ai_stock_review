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
            <!-- Details for '炸板率偏高且空间板高度回落' rule -->
            <div class="detail-section">
              <div class="detail-header">
                <el-tag type="warning" effect="light" class="mr-2 font-bold">炸板率偏高且空间板高度回落</el-tag>
                <span class="text-muted text-sm">炸板率>40%且最高连板低于前一日</span>
              </div>
              <div class="detail-content border-table">
                <div class="row">
                  <div class="cell header-cell w-20">炸板率</div>
                  <div class="cell content-cell w-30">{{ props.row.details.boomRate.current }}</div>
                  <div class="cell header-cell w-20">空间板</div>
                  <div class="cell content-cell w-30">{{ props.row.details.boomRate.spaceBoard }}</div>
                </div>
                <div class="row">
                  <div class="cell header-cell w-20">当日涨停家数</div>
                  <div class="cell content-cell w-30">{{ props.row.details.boomRate.limitUpCount }}</div>
                  <div class="cell header-cell w-20">炸板池家数</div>
                  <div class="cell content-cell w-30">{{ props.row.details.boomRate.boomPoolCount }}</div>
                </div>
              </div>
            </div>

            <!-- Details for '老主线连续两日换手且新线启动' rule -->
            <div class="detail-section mt-4">
              <div class="detail-header">
                <el-tag type="primary" effect="plain" class="mr-2 font-bold" style="color: #409eff; border-color: #d9ecff;">老主线连续两日换手且新线启动</el-tag>
                <span class="text-muted text-sm">某题材T-2>=5家且T-1、T连续较前一日换手>30%，且当日另有题材由<=1增至>=5</span>
              </div>
              <div class="detail-content border-table">
                <div class="row">
                  <div class="cell header-cell w-20">衰退主线 (涨停原因)</div>
                  <div class="cell content-cell w-80 font-bold">{{ props.row.details.mainLine.declining }}</div>
                </div>
                <div class="row">
                  <div class="cell header-cell w-20">当日新晋 (涨停原因)</div>
                  <div class="cell content-cell w-80 font-bold">{{ props.row.details.mainLine.new }}</div>
                </div>
              </div>
            </div>

            <!-- Details for '题材龙头高度断层' rule -->
            <div class="detail-section mt-4">
              <div class="detail-header">
                <el-tag type="danger" effect="plain" class="mr-2 font-bold" style="color: #f56c6c; border-color: #fde2e2;">题材龙头高度断层</el-tag>
                <span class="text-muted text-sm">昨日该涨停原因内最高连板为龙头；今日该原因内最高连板低于昨日龙头高度，视为高度断层 (偏弱正偏参考，非投资建议)</span>
              </div>
              <div class="detail-content border-table bg-gray">
                <div class="row">
                  <div class="cell header-cell w-20">断层明细 (涨停原因 / 昨龙头 -> 今板块最高板)</div>
                  <div class="cell content-cell w-80">
                    <div v-for="(fault, index) in props.row.details.leaderFault" :key="index" class="font-bold mb-1">
                      {{ fault }}
                    </div>
                  </div>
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
              size="small" 
              class="mb-1 d-block w-full text-center"
              style="white-space: normal; height: auto;"
            >
              {{ rule }}
            </el-tag>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="summary" label="题材/数据概要 (涨停原因维度)" show-overflow-tooltip>
        <template #default="scope">
          <div class="summary-text">{{ scope.row.summary }}</div>
        </template>
      </el-table-column>
    </el-table>
    
    <!-- Pagination placeholder -->
    <div class="pagination-container mt-4 text-right">
      <el-pagination
        layout="total, sizes, prev, pager, next, jumper"
        :total="1234"
        :page-sizes="[10, 20, 50, 100]"
        :page-size="10"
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
.text-sm { font-size: 13px; }
.mb-1 { margin-bottom: 4px; }
.mr-2 { margin-right: 8px; }
.mt-4 { margin-top: 16px; }
.p-4 { padding: 16px; }
.w-20 { width: 20%; }
.w-30 { width: 30%; }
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
  
  .row {
    display: flex;
    border-bottom: 1px solid #ebeef5;
  }
  
  .cell {
    padding: 12px 16px;
    border-right: 1px solid #ebeef5;
    display: flex;
    align-items: center;
  }
  
  .header-cell {
    background-color: #f5f7fa;
    color: #606266;
    justify-content: center;
  }
  
  .content-cell {
    color: #303133;
  }
}

.bg-gray {
  .header-cell {
    background-color: #fafafa;
  }
}

.custom-table {
  :deep(.el-table__expanded-cell) {
    padding: 20px;
    background-color: #f5f7fa;
  }
}
</style>
