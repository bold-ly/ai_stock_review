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
                  <a :href="`http://stockpage.10jqka.com.cn/${row.code}/`" target="_blank" class="stock-link" @click.stop>{{ row.code }}</a>
                </template>
              </el-table-column>
              <el-table-column prop="name" label="股票名称" align="center">
                <template #default="{ row }">
                  <a :href="`http://stockpage.10jqka.com.cn/${row.code}/`" target="_blank" class="stock-name stock-link" @click.stop>{{ row.name }}</a>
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
                  <a :href="`http://stockpage.10jqka.com.cn/${row.code}/`" target="_blank" class="stock-link" @click.stop>{{ row.code }}</a>
                </template>
              </el-table-column>
              <el-table-column prop="name" label="股票名称" align="center">
                <template #default="{ row }">
                  <a :href="`http://stockpage.10jqka.com.cn/${row.code}/`" target="_blank" class="stock-name stock-link" @click.stop>{{ row.name }}</a>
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
import { ref, watch } from 'vue'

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
  background: #fff;
  border-radius: 8px;
  min-height: 400px;
}

.custom-collapse {
  border-top: none;
}

:deep(.el-collapse-item__header) {
  background-color: #fafafa;
  padding: 0 16px;
  border-bottom: 1px solid #ebeef5;
  border-radius: 4px;
  margin-bottom: 8px;
  font-weight: bold;
  display: flex;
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
}

.sector-net {
  font-size: 14px;
}

.table-columns-container {
  display: flex;
  gap: 20px;
  padding: 10px 16px 20px;
}

.table-column {
  flex: 1;
}

.stock-name {
  color: #409eff;
  cursor: pointer;
}

.is-positive {
  color: #f56c6c;
}

.is-negative {
  color: #67c23a;
}

.empty-text {
  padding: 40px;
  text-align: center;
  color: #909399;
}
</style>
