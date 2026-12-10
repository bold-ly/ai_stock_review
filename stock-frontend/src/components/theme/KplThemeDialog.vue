<template>
  <el-dialog
    v-model="dialogVisible"
    width="66%"
    :title="detailData?.source === '东方财富' ? detailData.title : '东方财富概念板'"
    :show-close="true"
    destroy-on-close
    class="kpl-theme-dialog"
  >
    <div v-loading="loading" class="dialog-content">
      <template v-if="detailData?.source === '东方财富'">
        <!-- 相关股票 -->
        <div class="section">
          <div class="section-header-row">
            <h3 class="section-title">东方财富概念板成分股</h3>
            <span class="click-hint">提示：点击蓝色股票名称可查看个股完整指标与 K 线详情</span>
          </div>
          <p v-if="detailData.partial && detailData.stockGroups?.length">部分成分股暂未取得。</p>
          <div v-if="!detailData.stockGroups?.length" class="empty-data">暂未取得成分股</div>
          
          <div v-for="(group, gIndex) in detailData.stockGroups" :key="gIndex" class="stock-group">
            <div class="group-header">
              <span class="group-name">{{ group.groupName }}</span>
              <span class="group-count">({{ group.count }}只股票)</span>
            </div>
            
            <table class="stock-table">
              <thead>
                <tr>
                  <th class="col-code">股票代码</th>
                  <th class="col-name">股票名称</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="stock in getPagedStocks(group, gIndex)" :key="stock.stockCode">
                  <td class="cell-code"><span class="stock-link" title="点击查看个股完整指标与K线" @click="openStockDiag(stock)">{{ stock.stockCode }}</span></td>
                  <td class="cell-name"><span class="stock-link" title="点击查看个股完整指标与K线" @click="openStockDiag(stock)">{{ stock.stockName }}</span></td>
                </tr>
              </tbody>
            </table>
            <!-- 组内真实分页 -->
            <div class="group-pagination" v-if="group.count > 0">
              <span class="total-text">共 {{ group.count }} 只股票</span>
              <el-pagination
                v-model:current-page="groupPageMap[gIndex]"
                v-model:page-size="groupPageSizeMap[gIndex]"
                layout="prev, pager, next, sizes"
                :total="group.stocks ? group.stocks.length : group.count"
                :page-sizes="[10, 20, 50]"
                small
              />
            </div>
          </div>
        </div>
      </template>
      <div v-else-if="!loading" class="empty-data">
        暂无详情，请从补全列表选择概念板
      </div>
    </div>

    <!-- 个股诊断抽屉 -->
    <StockDiagnosisDrawer
      v-model="diagVisible"
      :stockCode="diagStock.code"
      :stockName="diagStock.name"
    />
  </el-dialog>
</template>

<script setup>
import { ref, reactive, computed, watch } from 'vue'
import StockDiagnosisDrawer from '@/components/StockDiagnosisDrawer.vue'
import { getKplThemeDetail } from '@/api/themeSearch'

const props = defineProps({
  visible: {
    type: Boolean,
    default: false
  },
  keyword: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['update:visible'])

const dialogVisible = computed({
  get: () => props.visible,
  set: (val) => emit('update:visible', val)
})

const loading = ref(false)
const detailData = ref(null)
const groupPageMap = reactive({})
const groupPageSizeMap = reactive({})

// 个股诊断抽屉
const diagVisible = ref(false)
const diagStock = ref({ code: '', name: '' })
const openStockDiag = (stock) => {
  if (!stock?.stockCode) return
  diagStock.value = { code: stock.stockCode, name: stock.stockName || '' }
  diagVisible.value = true
}

const getPagedStocks = (group, gIndex) => {
  const page = groupPageMap[gIndex] || 1
  const size = groupPageSizeMap[gIndex] || 20
  const start = (page - 1) * size
  return group.stocks.slice(start, start + size)
}

let requestId = 0
const fetchData = async () => {
  if (!props.keyword) return
  
  const id = ++requestId
  detailData.value = null
  loading.value = true
  try {
    const res = await getKplThemeDetail(props.keyword)
    if (id !== requestId) return
    if (res && res.success) {
      detailData.value = res.data
      const groups = res.data?.stockGroups || []
      groups.forEach((_, idx) => {
        groupPageMap[idx] = 1
        groupPageSizeMap[idx] = 20
      })
    } else {
      detailData.value = null
    }
  } catch (error) {
    if (id !== requestId) return
    console.error('获取概念板详情失败:', error)
    detailData.value = null
  } finally {
    if (id === requestId) loading.value = false
  }
}

watch([() => props.visible, () => props.keyword], ([visible]) => {
  if (visible) {
    fetchData()
  } else {
    requestId++
    detailData.value = null
    loading.value = false
  }
})
</script>

<style scoped>
.kpl-theme-dialog :deep(.el-dialog) {
  background: var(--card-bg-color);
  border: 1px solid var(--dash-grid-border);
}

.kpl-theme-dialog :deep(.el-dialog__body) {
  padding: 30px 40px;
  max-height: 80vh;
  overflow-y: auto;
  background: var(--card-bg-color);
}

.dialog-content {
  color: var(--text-color-primary);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
  line-height: 1.6;
}

/* 头部信息 */
/* 区块样式 */
.section {
  margin-bottom: 30px;
}

.section-title {
  font-size: 16px;
  font-weight: bold;
  color: var(--text-color-primary);
  margin-bottom: 16px;
}

.section-header-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 16px;
}

.section-header-row .section-title {
  margin-bottom: 0;
}

.click-hint {
  font-size: 12px;
  color: #e6a23c;
  font-weight: 600;
}

/* 新闻列表 */
/* 介绍内容 */
/* 股票组 */
.stock-group {
  margin-bottom: 24px;
}

.group-header {
  background-color: var(--dash-box-bg);
  padding: 10px 16px;
  border-left: 4px solid #67c23a;
  border-top: 1px solid var(--dash-grid-border);
  border-right: 1px solid var(--dash-grid-border);
  display: flex;
  align-items: center;
}

.group-name {
  font-weight: bold;
  color: var(--text-color-primary);
  margin-right: 8px;
}

.group-count {
  color: #67c23a;
  font-size: 14px;
}

/* 表格 */
.stock-table {
  width: 100%;
  border-collapse: collapse;
  border: 1px solid var(--dash-grid-border);
}

.stock-table th {
  background-color: var(--dash-box-bg);
  color: var(--text-color-primary);
  font-weight: 600;
  text-align: left;
  padding: 10px 12px;
  font-size: 13px;
  border-bottom: 1px solid var(--dash-grid-border);
}

.stock-table td {
  padding: 10px 12px;
  font-size: 13px;
  border-bottom: 1px solid var(--dash-grid-border);
  color: var(--text-color-primary);
}

.stock-table tr:hover {
  background-color: var(--dash-box-hover);
}

.col-code { width: 80px; }
.col-name { width: 100px; }

.stock-link {
  color: var(--dash-link);
  cursor: pointer;
  font-weight: 600;
}

.stock-link:hover {
  text-decoration: underline;
}

/* 分页 */
.group-pagination {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  padding: 12px 0;
  gap: 10px;
}

.total-text {
  font-size: 13px;
  color: var(--dash-text-label);
}

.empty-data {
  text-align: center;
  padding: 40px 0;
  color: var(--dash-text-label);
}
</style>
