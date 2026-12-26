<template>
  <div class="panel-card limit-echelon">
    <div class="panel-header">
      <el-icon class="panel-icon"><List /></el-icon>
      {{ themeName }} · 涨停梯队明细
      <div class="filter-group">
        <span class="filter-label">筛选:</span>
        <el-radio-group v-model="filterType" size="small">
          <el-radio-button label="全部" />
          <el-radio-button label="龙头" />
          <el-radio-button label="前排" />
          <el-radio-button label="中军" />
        </el-radio-group>
      </div>
    </div>
    
    <el-table :data="filteredData" height="100%" stripe style="width: 100%" class="echelon-table" size="small" highlight-current-row @row-click="handleRowClick" @row-dblclick="handleRowDblclick">
      <el-table-column prop="code" label="代码" width="70">
        <template #default="{ row }">
          <span class="text-blue">{{ row.code }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="name" label="股票" width="80">
        <template #default="{ row }">
          <span class="text-blue font-bold stock-link">{{ row.name }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="height" label="连板" width="55" align="center" />
      <el-table-column prop="time" label="封板时间" width="80" align="center" />
      <el-table-column prop="breakCount" label="开板" width="50" align="center" />
      <el-table-column label="角色" min-width="90">
        <template #default="{ row }">
          <div class="role-tags">
            <span v-for="tag in row.role.split(',')" :key="tag" :class="getRoleClass(tag)">
              {{ tag }}
            </span>
          </div>
        </template>
      </el-table-column>
      <el-table-column prop="seal" label="封单(亿)" width="70" align="center" />
      <el-table-column prop="turnover" label="换手" width="60" align="right" />
      <el-table-column prop="bigOrder" label="特大单(万)" width="90" align="right">
        <template #default="{ row }">
          <span :class="row.bigOrder.startsWith('+') ? 'text-red' : 'text-green'">{{ row.bigOrder }}</span>
        </template>
      </el-table-column>
      <el-table-column prop="auc" label="竞价" width="60" align="right" />
    </el-table>
  </div>
</template>

<script setup>
import { ref, computed, inject } from 'vue'
import { List } from '@element-plus/icons-vue'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const props = defineProps({
  data: { type: Array, default: () => [] },
  themeName: { type: String, default: '航天' },
})

const emit = defineEmits(['stockSelect'])

const filterType = ref('全部')

function handleRowClick(row) {
  if (row) emit('stockSelect', row)
}

function handleRowDblclick(row) {
  if (row && row.code) {
    openStockDiagnosis?.(row.code, row.name)
  }
}

const filteredData = computed(() => {
  if (filterType.value === '全部') return props.data
  return props.data.filter(item => item.role.includes(filterType.value))
})

function getRoleClass(role) {
  if (role === '龙头') return 'tag-leader'
  if (role === '前排') return 'tag-front'
  if (role === '核心') return 'tag-core'
  if (role === '补涨') return 'tag-sub'
  return 'tag-default'
}
</script>

<style scoped lang="scss">
.limit-echelon {
  .panel-header {
    justify-content: space-between;
    
    .filter-group {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 13px;
      font-weight: normal;
    }
  }

  .echelon-table {
    flex: 1;

    :deep(.el-table__cell) {
      padding: 6px 0;
    }
  }

  .text-blue { color: #409EFF; cursor: pointer; }
  .font-bold { font-weight: bold; }
  .text-red { color: #F56C6C; }
  .text-green { color: #67C23A; }

  .role-tags {
    display: flex;
    gap: 4px;
    flex-wrap: wrap;

    span {
      font-size: 12px;
      padding: 1px 4px;
      border-radius: 2px;
      border: 1px solid transparent;
    }

    .tag-leader { background: #fef0f0; border-color: #fde2e2; color: #F56C6C; }
    .tag-front { background: #fdf6ec; border-color: #faecd8; color: #E6A23C; }
    .tag-core { background: #e1f3d8; border-color: #e1f3d8; color: #00bcd4; }
    .tag-sub { background: #ecf5ff; border-color: #d9ecff; color: #409EFF; }
    .tag-default { background: #f4f4f5; border-color: #e9e9eb; color: #909399; }
  }
}
</style>
