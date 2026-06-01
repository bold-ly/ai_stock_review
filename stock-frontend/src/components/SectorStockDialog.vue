<template>
  <el-dialog
    v-model="dialogVisible"
    width="1050px"
    align-center
    destroy-on-close
    :show-close="false"
    class="sector-stock-dialog"
    @close="handleClose"
  >
    <template #header>
      <div class="dialog-header">
        <div class="dialog-title">
          <span class="sector-name">{{ sectorName }}</span>
          <span class="sector-code">板块代码:{{ sectorCode || '--' }}</span>
          <span class="sector-count">共 {{ totalCount }} 只个股，数据按涨跌幅排序</span>
        </div>
        <button class="dialog-close" @click="dialogVisible = false">
          <el-icon><Close /></el-icon>
        </button>
      </div>
    </template>

    <div class="dialog-body">
      <div class="stock-table-wrap">
        <table class="stock-table">
          <thead>
            <tr>
              <th class="col-name">股票名称</th>
              <th class="col-price">最新价</th>
              <th class="col-change">
                涨跌幅
                <el-icon class="sort-icon"><Sort /></el-icon>
              </th>
              <th class="col-13change">
                13日涨幅
                <el-icon class="sort-icon"><Sort /></el-icon>
              </th>
              <th class="col-turnover">
                换手率
                <el-icon class="sort-icon"><Sort /></el-icon>
              </th>
              <th class="col-circulate">
                流通市值
                <el-icon class="sort-icon"><Sort /></el-icon>
              </th>
              <th class="col-total">
                总市值
                <el-icon class="sort-icon"><Sort /></el-icon>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, index) in pagedStockList" :key="row.code" class="stock-row">
              <td class="cell-name">
                <div class="name-line">
                  <span class="stock-name-text">{{ row.name }}</span>
                  <span class="stock-code-text">{{ row.code }}</span>
                  <span v-if="row.isCore" class="core-tag">核心股</span>
                </div>
                <div class="desc-line">{{ row.desc }}</div>
              </td>
              <td class="cell-price">
                <span class="price-prefix">¥</span>{{ formatPrice(row.latestPrice) }}
              </td>
              <td class="cell-change" :class="valueClass(row.changePct)">
                {{ fmtSigned(row.changePct, 2) }}%
                <span v-if="row.rank <= 5" class="fire-icon">🔥</span>
              </td>
              <td class="cell-13change" :class="valueClass(row.change13Day)">
                {{ fmtSigned(row.change13Day, 2) }}%
              </td>
              <td class="cell-turnover">
                {{ formatPercent(row.turnoverRate) }}%
              </td>
              <td class="cell-circulate">
                {{ row.circulatingMarketCap }}亿
              </td>
              <td class="cell-total" :class="valueClass(row.totalMarketCap)">
                {{ fmtSigned(row.totalMarketCap, 2) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="dialog-pagination">
        <span class="total-text">共{{ totalCount }}条</span>
        <el-select v-model="pageSize" class="page-size-select" size="small">
          <el-option label="5条/页" :value="5" />
          <el-option label="10条/页" :value="10" />
          <el-option label="20条/页" :value="20" />
        </el-select>
        <el-pagination
          v-model:current-page="currentPage"
          :page-size="pageSize"
          :total="totalCount"
          layout="prev, pager, next, jumper"
          background
          size="small"
          @current-change="handlePageChange"
        />
        <span class="goto-text">前往</span>
        <el-input v-model.number="jumpPage" class="goto-input" size="small" @keyup.enter="handleJump" />
        <span class="goto-text">页</span>
      </div>
    </div>
  </el-dialog>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { Close, Sort } from '@element-plus/icons-vue'

const props = defineProps({
  visible: { type: Boolean, default: false },
  sectorName: { type: String, default: '' },
  sectorCode: { type: String, default: '' },
})

const emit = defineEmits(['update:visible'])

const dialogVisible = computed({
  get: () => props.visible,
  set: (val) => emit('update:visible', val),
})

const currentPage = ref(1)
const pageSize = ref(5)
const jumpPage = ref('')

// Mock 成分股数据生成器
function generateMockStocks(sector) {
  const stockNames = [
    { name: '利和兴', code: '002241', desc: '公司控股子公司奎芯科技主营高速接口IP的研发与授权，提供Chiplet解决方案和高速互联产品，并配套提供一站式芯片定制服务' },
    { name: '联瑞新材', code: '688300', desc: '国内电子级硅微粉行业龙头，产品广泛应用于覆铜板、环氧塑封料等领域' },
    { name: '甬矽电子', code: '688362', desc: '国内先进封装领域领先企业，专注于中高端封装测试业务' },
    { name: '华天科技', code: '002185', desc: '国内半导体封装测试龙头企业之一，具备完整的封装测试产业链' },
    { name: '长电科技', code: '600584', desc: '全球领先的集成电路封装测试企业，中国大陆排名第一、全球第三' },
    { name: '通富微电', code: '002156', desc: '国内封装测试龙头企业，具备先进封装技术能力' },
    { name: '晶方科技', code: '603005', desc: '全球领先的晶圆级封装企业，专注于传感器领域封装' },
    { name: '深科技', code: '000021', desc: '国内领先的存储芯片封测企业，具备高端封测能力' },
    { name: '大港股份', code: '002077', desc: '旗下艾科半导体是国内领先的集成电路测试企业' },
    { name: '气派科技', code: '688216', desc: '国内集成电路封装测试企业，专注于传统封装及先进封装' },
  ]

  return stockNames
    .map((item, index) => ({
      ...item,
      isCore: index < 3,
      latestPrice: +(15 + Math.random() * 40).toFixed(2),
      changePct: +(Math.random() * 12 - 2).toFixed(2),
      change13Day: +(Math.random() * 25 - 5).toFixed(2),
      turnoverRate: +(Math.random() * 8 + 0.5).toFixed(2),
      circulatingMarketCap: +(Math.random() * 50 + 1).toFixed(2),
      totalMarketCap: +(Math.random() * 2 - 0.5).toFixed(2),
    }))
    .sort((a, b) => b.changePct - a.changePct)
    .map((item, index) => ({ ...item, rank: index + 1 }))
}

const stockList = ref([])

watch(
  () => props.visible,
  (val) => {
    if (val) {
      currentPage.value = 1
      jumpPage.value = ''
      // TODO: 替换为真实 API 请求
      // const res = await getSectorStocks({ sector_name: props.sectorName, trade_date: currentDate.value })
      // stockList.value = res.data || []
      stockList.value = generateMockStocks(props.sectorName)
    }
  },
)

const totalCount = computed(() => stockList.value.length)

const pagedStockList = computed(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return stockList.value.slice(start, start + pageSize.value)
})

function handlePageChange(page) {
  currentPage.value = page
}

function handleJump() {
  const page = Number(jumpPage.value)
  const maxPage = Math.max(1, Math.ceil(totalCount.value / pageSize.value))
  if (page >= 1 && page <= maxPage) {
    currentPage.value = page
  }
  jumpPage.value = ''
}

function handleClose() {
  currentPage.value = 1
  jumpPage.value = ''
}

function formatPrice(value) {
  if (value == null) return '--'
  return Number(value).toFixed(2)
}

function formatPercent(value) {
  if (value == null) return '--'
  return Number(value).toFixed(2)
}

function fmtSigned(value, digits = 2) {
  if (value == null || value === '') return '--'
  const number = Number(value)
  if (!Number.isFinite(number)) return '--'
  const formatted = number.toLocaleString('zh-CN', {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })
  return `${number > 0 ? '+' : ''}${formatted}`
}

function valueClass(value) {
  if (Number(value) > 0) return 'rise'
  if (Number(value) < 0) return 'fall'
  return 'neutral'
}
</script>

<style scoped>
.dialog-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px 0;
}

.dialog-title {
  display: flex;
  align-items: center;
  gap: 12px;
}

.sector-name {
  font-size: 16px;
  font-weight: 700;
  color: #0f172a;
}

.sector-code {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 8px;
  border-radius: 4px;
  background: #f2f5fa;
  color: #409eff;
  font-size: 12px;
  font-weight: 500;
}

.sector-count {
  color: #8792a8;
  font-size: 12px;
}

.dialog-close {
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: 50%;
  background: transparent;
  color: #9aa4b4;
  font-size: 18px;
  cursor: pointer;
  transition: all 0.2s;
}

.dialog-close:hover {
  background: #f2f5fa;
  color: #0f172a;
}

.dialog-body {
  padding: 12px 20px 20px;
}

.stock-table-wrap {
  overflow-x: auto;
}

.stock-table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
}

.stock-table thead {
  background: #f8fafc;
}

.stock-table th {
  height: 44px;
  padding: 0 10px;
  color: #68758f;
  font-size: 13px;
  font-weight: 600;
  text-align: left;
  white-space: nowrap;
}

.stock-table td {
  padding: 12px 10px;
  border-bottom: 1px solid #edf1f6;
  font-size: 13px;
  vertical-align: top;
}

.sort-icon {
  margin-left: 2px;
  font-size: 12px;
  color: #c0c4cc;
  cursor: pointer;
}

.col-name {
  width: 360px;
}

.col-price {
  width: 75px;
}

.col-change {
  width: 85px;
}

.col-13change {
  width: 85px;
}

.col-turnover {
  width: 75px;
}

.col-circulate {
  width: 85px;
}

.col-total {
  width: 80px;
}

.name-line {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.stock-name-text {
  color: #409eff;
  font-weight: 600;
  font-size: 13px;
}

.stock-code-text {
  color: #8792a8;
  font-size: 11px;
}

.core-tag {
  display: inline-flex;
  align-items: center;
  height: 18px;
  padding: 0 6px;
  border: 1px solid #f56c6c;
  border-radius: 3px;
  color: #f56c6c;
  font-size: 11px;
  font-weight: 500;
}

.desc-line {
  margin-top: 6px;
  color: #8792a8;
  font-size: 11px;
  line-height: 1.5;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.price-prefix {
  color: #8792a8;
  font-size: 11px;
  margin-right: 1px;
}

.cell-change {
  display: flex;
  align-items: center;
  gap: 4px;
  white-space: nowrap;
}

.fire-icon {
  font-size: 13px;
  line-height: 1;
}

.rise {
  color: #d91b3c;
}

.fall {
  color: #008760;
}

.neutral {
  color: #8792a8;
}

.dialog-pagination {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 12px;
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid #f0f3f8;
}

.total-text {
  color: #606266;
  font-size: 13px;
}

.page-size-select {
  width: 80px;
}

.goto-text {
  color: #606266;
  font-size: 13px;
}

.goto-input {
  width: 40px;
}

.goto-input :deep(.el-input__inner) {
  text-align: center;
  padding: 0 4px;
}
</style>

<style>
.sector-stock-dialog .el-dialog__header {
  margin-right: 0;
  padding: 0;
  border-bottom: none;
}

.sector-stock-dialog .el-dialog__body {
  padding: 0;
}

.sector-stock-dialog .el-dialog {
  border-radius: 12px;
  overflow: hidden;
}
</style>
