<template>
  <div class="detail-container" v-loading="loading">
    <el-collapse v-model="activeNames" class="custom-collapse">
      <el-collapse-item 
        v-for="item in details" 
        :key="item.id" 
        :name="item.id"
      >
        <template #title>
          <div class="collapse-title">
            <span class="sector-name">📁 {{ item.sector }}</span>
            <span class="sector-net" :class="item.netAmount.startsWith('-') ? 'is-negative' : 'is-positive'">
              {{ item.netAmount }}
            </span>
          </div>
        </template>
        
        <div class="table-columns-container">
          <!-- 左侧：买入表格 -->
          <div class="table-column">
            <el-table :data="item.buys" max-height="200" style="width: 100%" size="small" :show-header="true">
              <el-table-column prop="code" label="代码" width="100" align="center">
                <template #default="{ row }">
                  <a href="javascript:void(0)" class="stock-link" @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)" style="cursor: pointer;">{{ row.code }}</a>
                </template>
              </el-table-column>
              <el-table-column prop="name" label="股票名称" align="center">
                <template #default="{ row }">
                  <a href="javascript:void(0)" class="stock-name stock-link" @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)" style="cursor: pointer;">{{ row.name }}</a>
                </template>
              </el-table-column>
              <el-table-column prop="amount" label="买入金额（亿）" align="center">
                <template #default="{ row }">
                  <span class="is-positive">{{ row.amount }}</span>
                </template>
              </el-table-column>
            </el-table>
          </div>

          <!-- 右侧：卖出表格 -->
          <div class="table-column">
            <el-table :data="item.sells" max-height="200" style="width: 100%" size="small" :show-header="true">
              <el-table-column prop="code" label="代码" width="100" align="center">
                <template #default="{ row }">
                  <a href="javascript:void(0)" class="stock-link" @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)" style="cursor: pointer;">{{ row.code }}</a>
                </template>
              </el-table-column>
              <el-table-column prop="name" label="股票名称" align="center">
                <template #default="{ row }">
                  <a href="javascript:void(0)" class="stock-name stock-link" @click.prevent.stop="openStockDiagnosis?.(row.code, row.name)" style="cursor: pointer;">{{ row.name }}</a>
                </template>
              </el-table-column>
              <el-table-column prop="amount" label="卖出金额（亿）" align="center">
                <template #default="{ row }">
                  <span class="is-negative">{{ row.amount }}</span>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </div>
      </el-collapse-item>
    </el-collapse>
    
    <div v-if="details.length === 0 && !loading" class="empty-text">
      暂无资金明细数据
    </div>
  </div>
</template>

<script setup>
import { ref, watch, inject } from 'vue'

const openStockDiagnosis = inject('openStockDiagnosis', null)

const props = defineProps({
  details: {
    type: Array,
    required: true,
    default: () => []
  },
  loading: {
    type: Boolean,
    default: false
  }
})

const activeNames = ref([])

// 默认展开所有项
watch(() => props.details, (newVal) => {
  if (newVal && newVal.length > 0) {
    activeNames.value = newVal.map(item => item.id)
  } else {
    activeNames.value = []
  }
}, { immediate: true })
</script>

<style scoped>
.detail-container {
  background: var(--card-bg-color, #fff);
  border: 1px solid var(--border-color-base, rgba(56, 189, 248, 0.16));
  border-radius: 8px;
  min-height: 400px;
  padding: 12px;
}

.custom-collapse {
  border-top: none;
  border-bottom: none;
}

:deep(.el-collapse-item__header) {
  background-color: var(--surface-muted-bg, #fafafa);
  padding: 0 16px;
  border: 1px solid var(--border-color-base, #ebeef5);
  border-radius: 6px;
  margin-bottom: 8px;
  font-weight: 700;
  display: flex;
  color: var(--text-color-primary, #303133);
}

:deep(.el-collapse-item__wrap) {
  background-color: transparent;
  border-bottom: none;
}

:deep(.el-collapse-item__content) {
  padding-bottom: 8px;
  background-color: transparent;
}

:deep(.el-collapse-item__arrow) {
  order: -1;
  margin: 0 8px 0 0;
}

.collapse-title {
  display: flex;
  justify-content: space-between;
  width: 100%;
  flex: 1;
  align-items: center;
  padding-right: 16px;
}

.sector-name {
  color: #e6a23c;
  font-size: 14px;
  font-weight: 700;
}

.sector-net {
  font-size: 13px;
  font-weight: 700;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.table-columns-container {
  display: flex;
  gap: 16px;
  padding: 8px 12px 14px;
}

.table-column {
  flex: 1;
}

.stock-link {
  text-decoration: none;
  font-weight: 600;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
  color: var(--dash-link, #409eff);
}

.stock-link:hover {
  text-decoration: underline;
}

.is-positive {
  color: var(--color-rise, #f56c6c);
}

.is-negative {
  color: var(--color-fall, #67c23a);
}

.empty-text {
  padding: 40px;
  text-align: center;
  color: var(--text-color-secondary, #909399);
}
</style>
