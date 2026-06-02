<template>
  <div class="theme-concept-page">
    <!-- 顶部控制栏 -->
    <div class="control-bar">
      <div class="control-left">
        <div class="control-pill date-pill">
          <span class="muted">数据日期</span>
          <el-date-picker
            v-model="query.date"
            type="date"
            value-format="YYYY-MM-DD"
            format="YYYY-MM-DD"
            :clearable="false"
            :editable="false"
            class="base-date-picker"
            placeholder="选择日期"
          />
        </div>

        <div class="control-pill window-pill">
          <span class="muted">板块多日涨幅</span>
          <el-segmented v-model="query.window" :options="windowOptions" class="window-switch" />
        </div>

        <el-button type="primary" round :loading="loading" class="action-btn" @click="handleRefresh">
          <el-icon><Refresh /></el-icon> 刷新
        </el-button>

        <el-button round class="action-btn soft-btn" @click="goLatest">
          返回实时数据
        </el-button>
      </div>

      <div class="control-right">
        <span class="info-text">
          追踪市场热门概念板块 · 数据日期:{{ query.date || '--' }} 最后更新:{{ lastUpdateTime }}
        </span>
      </div>
    </div>

    <!-- 统计卡片区 -->
    <section class="stats-grid">
      <article class="stats-card blue">
        <div class="stats-icon-wrap">
          <el-icon :size="28"><Document /></el-icon>
        </div>
        <div class="stats-content">
          <div class="stats-label">概念总数</div>
          <div class="stats-value">{{ summary.totalCount }}<span class="stats-unit">个</span></div>
        </div>
      </article>

      <article class="stats-card red">
        <div class="stats-icon-wrap">
          <el-icon :size="28"><Top /></el-icon>
        </div>
        <div class="stats-content">
          <div class="stats-label">上涨概念</div>
          <div class="stats-value rise">{{ summary.upCount }}<span class="stats-unit">个</span></div>
        </div>
      </article>

      <article class="stats-card green">
        <div class="stats-icon-wrap">
          <el-icon :size="28"><Bottom /></el-icon>
        </div>
        <div class="stats-content">
          <div class="stats-label">下跌概念</div>
          <div class="stats-value fall">{{ summary.downCount }}<span class="stats-unit">个</span></div>
        </div>
      </article>

      <article class="stats-card orange">
        <div class="stats-icon-wrap">
          <el-icon :size="28"><TrendCharts /></el-icon>
        </div>
        <div class="stats-content">
          <div class="stats-label">平均涨幅</div>
          <div class="stats-value" :class="valueClass(summary.avgChange)">
            {{ fmtSigned(summary.avgChange, 2) }}<span class="stats-unit">%</span>
          </div>
        </div>
      </article>
    </section>

    <!-- 搜索区 -->
    <section class="search-section">
      <div class="search-box">
        <el-input
          v-model="searchKeyword"
          placeholder="输入板块名称或代码..."
          clearable
          class="search-input"
          @keyup.enter="handleSearch"
        />
        <el-button type="primary" class="search-btn" @click="handleSearch">搜索</el-button>
      </div>
      <span class="search-hint">点击板块名称查看详情</span>
    </section>

    <!-- 数据表格 -->
    <section class="table-panel">
      <div class="table-wrap">
        <table class="concept-table">
          <thead>
            <tr>
              <th class="col-rank">排序</th>
              <th class="col-name">板块名称</th>
              <th class="col-change">
                涨跌幅
                <el-icon class="sort-icon"><Sort /></el-icon>
              </th>
              <th class="col-5change">
                5日涨幅
                <el-icon class="sort-icon"><Sort /></el-icon>
              </th>
              <th class="col-updown">涨跌家数</th>
              <th class="col-limit">涨停家数</th>
              <th class="col-leader">领涨股</th>
              <th class="col-laggard">领跌股</th>
              <th class="col-fund">
                资金流向
                <el-icon class="sort-icon"><Sort /></el-icon>
              </th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, index) in pagedList" :key="row.code" class="data-row">
              <td class="cell-rank">{{ rankStart + index + 1 }}</td>
              <td class="cell-name">
                <span class="sector-link" @click="openSectorDialog(row)">{{ row.name }}</span>
              </td>
              <td class="cell-change" :class="valueClass(row.changePct)">
                <el-icon class="arrow-icon">
                  <Top v-if="row.changePct > 0" />
                  <Bottom v-else-if="row.changePct < 0" />
                  <Minus v-else />
                </el-icon>
                {{ fmtSigned(row.changePct, 2) }}%
              </td>
              <td class="cell-5change" :class="valueClass(row.fiveDayChange)">
                <el-icon class="arrow-icon">
                  <Top v-if="row.fiveDayChange > 0" />
                  <Bottom v-else-if="row.fiveDayChange < 0" />
                  <Minus v-else />
                </el-icon>
                {{ fmtSigned(row.fiveDayChange, 2) }}%
              </td>
              <td class="cell-updown">
                <span class="updown-num">{{ row.upCount }}</span>
                <span class="updown-sep">/</span>
                <span class="updown-num">{{ row.downCount }}</span>
                <span class="updown-sep">/</span>
                <span class="updown-num">{{ row.flatCount }}</span>
              </td>
              <td class="cell-limit rise">{{ row.limitUpCount }}</td>
              <td class="cell-leader">
                <div class="stock-tags">
                  <span
                    v-for="stock in row.leaderStocks"
                    :key="stock.name"
                    class="stock-tag rise-tag"
                  >
                    {{ stock.name }}{{ fmtSigned(stock.changePct, 2) }}%
                  </span>
                </div>
              </td>
              <td class="cell-laggard">
                <div class="stock-tags">
                  <span
                    v-for="stock in row.laggardStocks"
                    :key="stock.name"
                    class="stock-tag fall-tag"
                  >
                    {{ stock.name }}{{ fmtSigned(stock.changePct, 2) }}%
                  </span>
                </div>
              </td>
              <td class="cell-fund" :class="valueClass(row.fundFlow)">
                {{ fmtFundFlow(row.fundFlow) }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="table-pagination">
        <span class="total-text">共{{ filteredList.length }}条</span>
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :page-sizes="[10, 20, 50]"
          :total="filteredList.length"
          layout="sizes, prev, pager, next, jumper"
          background
        />
      </div>
    </section>

    <!-- 成分股弹窗 -->
    <SectorStockDialog
      v-model:visible="dialogVisible"
      :sector-name="selectedSector.name"
      :sector-code="selectedSector.code"
    />
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import {
  Refresh, Top, Bottom, Minus, TrendCharts,
  Document, Sort,
} from '@element-plus/icons-vue'
import SectorStockDialog from '@/components/SectorStockDialog.vue'
import { getSectorsRealtime, getSectorDates } from '@/api/hotSectors'

const PAGE_SIZE = 10

const query = ref({
  date: '',
  window: '今日',
})

const loading = ref(false)
const searchKeyword = ref('')
const currentPage = ref(1)
const pageSize = ref(PAGE_SIZE)
const lastUpdateTime = ref('--')

const windowOptions = ['今日', '5日', '10日']

const dialogVisible = ref(false)
const selectedSector = ref({ name: '', code: '' })

// 自动重试：首次加载时领涨/领跌数据可能为空（后台富化尚未完成），30s 后静默刷新
const retryCount = ref(0)
const MAX_RETRIES = 2
const RETRY_DELAY = 30_000  // 30 秒
let retryTimer = null

// ===================== Mock 数据 =====================
const conceptNames = [
  '宝丽迪', '光刻胶', '半导体', 'Chiplet概念', '存储芯片',
  '先进封装', 'AI芯片', '华为概念', '机器人', 'CPO概念',
  '液冷服务器', '算力租赁', '数据要素', '信创', '国产软件',
  '文化传媒', '短剧游戏', 'ChatGPT概念', 'AIGC概念', '多模态AI',
  '固态电池', '锂电池', '钠离子电池', '光伏', '储能',
  '汽车零部件', '智能驾驶', '飞行汽车', '低空经济', '商业航天',
  '合成生物', '创新药', 'CXO概念', '医疗器械', '医美概念',
  '黄金概念', '有色金属', '稀土永磁', '煤炭', '电力',
]

const stockPool = [
  '联瑞新材', '甬矽电子', '华天科技', '长电科技',
  '通富微电', '晶方科技', '深科技', '大港股份',
  '利和兴', '气派科技', '江化微', '容大感光',
  '南大光电', '晶瑞电材', '飞凯材料', '强力新材',
]

function generateMockData() {
  return conceptNames.map((name, idx) => {
    const changePct = +(Math.random() * 10 - 3).toFixed(2)
    const fiveDayChange = +(Math.random() * 30 - 5).toFixed(2)
    const upCount = Math.floor(Math.random() * 15) + 1
    const downCount = Math.floor(Math.random() * 10)
    const flatCount = Math.floor(Math.random() * 3)
    const fundFlow = +(Math.random() * 50 - 25).toFixed(2)

    const shuffled = [...stockPool].sort(() => Math.random() - 0.5)
    const leaders = shuffled.slice(0, 4).map(s => ({
      name: s,
      changePct: +(Math.random() * 12 + 2).toFixed(2),
    }))
    const laggards = shuffled.slice(4, 8).map(s => ({
      name: s,
      changePct: +(Math.random() * 6 - 4).toFixed(2),
    }))

    return {
      rank: idx + 1,
      name,
      code: `8849${String(1000 + idx).slice(1)}`,
      changePct,
      fiveDayChange,
      upCount,
      downCount,
      flatCount,
      limitUpCount: Math.floor(Math.random() * 5),
      leaderStocks: leaders,
      laggardStocks: laggards,
      fundFlow,
    }
  })
}

const rawList = ref([])

// ===================== 数据规范化 =====================
/**
 * 将 API 返回的概念板块数据映射为前端表格需要的格式
 * @param {Array} items - API 返回的 items 数组
 * @returns {Array} 前端格式的板块列表
 */
function normalizeBoardList(items) {
  if (!items || !Array.isArray(items)) return []

  // 根据当前窗口选择排序字段和显示字段
  const windowConfig = {
    '今日': { sortField: 'changePct', changeField: 'changePct', flowField: 'netMoneyFlow' },
    '5日': { sortField: 'fiveDayChange', changeField: 'fiveDayChange', flowField: 'fiveDayFlow' },
    '10日': { sortField: 'tenDayChange', changeField: 'tenDayChange', flowField: 'tenDayFlow' },
  }
  const cfg = windowConfig[query.value.window] || windowConfig['今日']

  // 按当前窗口涨跌幅降序排列
  const sorted = [...items].sort((a, b) => (b[cfg.sortField] || 0) - (a[cfg.sortField] || 0))

  return sorted.map((item, idx) => {
    const upCount = item.upCount || 0
    const downCount = item.downCount || 0
    const flatCount = Math.max(0, (item.stockCount || 0) - upCount - downCount)

    // 领涨股：优先用 leaderStocks 数组（JSON），回退到单字段
    let leaderStocks = item.leaderStocks || []
    if (!leaderStocks.length && item.leaderStock) {
      leaderStocks = [{ name: item.leaderStock, changePct: item.leaderChange || 0 }]
    }

    // 领跌股：优先用 laggardStocks 数组（JSON），回退到单字段
    let laggardStocks = item.laggardStocks || []
    if (!laggardStocks.length && item.laggardStock) {
      laggardStocks = [{ name: item.laggardStock, changePct: item.laggardChange || 0 }]
    }

    return {
      rank: idx + 1,
      name: item.sectorName || '',
      code: item.sectorCode || '',
      changePct: item[cfg.changeField] || 0,          // 涨跌幅列 → 当前窗口值
      fiveDayChange: item.fiveDayChange || 0,          // 5日涨幅列 → 始终显示5日
      upCount,
      downCount,
      flatCount,
      limitUpCount: item.limitUpCount || 0,
      leaderStocks,
      laggardStocks,
      fundFlow: item[cfg.flowField] || 0,             // 资金流列 → 当前窗口值
    }
  })
}

// ===================== 计算属性 =====================
const filteredList = computed(() => {
  let list = rawList.value
  const kw = searchKeyword.value.trim()
  if (kw) {
    list = list.filter(item =>
      item.name.includes(kw) || item.code.includes(kw),
    )
  }
  return list
})

const rankStart = computed(() => (currentPage.value - 1) * pageSize.value)

const pagedList = computed(() => {
  const start = rankStart.value
  return filteredList.value.slice(start, start + pageSize.value)
})

const summary = computed(() => {
  const list = rawList.value
  const totalCount = list.length
  const upCount = list.filter(item => item.changePct > 0).length
  const downCount = list.filter(item => item.changePct < 0).length
  const avgChange = totalCount > 0
    ? list.reduce((sum, item) => sum + item.changePct, 0) / totalCount
    : 0
  return {
    totalCount,
    upCount,
    downCount,
    avgChange: +avgChange.toFixed(2),
  }
})

// ===================== 方法 =====================
/**
 * 检查领涨/领跌数据是否大部分为空（用于判断后台富化是否完成）
 * @returns {boolean} true 表示大量数据缺失
 */
function isEnrichmentMissing(list) {
  if (!list || list.length === 0) return false
  const emptyCount = list.filter(item =>
    (!item.leaderStocks || item.leaderStocks.length === 0)
  ).length
  // 超过 50% 的板块缺少领涨股数据 → 认为富化尚未完成
  return emptyCount > list.length * 0.5
}

function scheduleRetry() {
  if (retryCount.value >= MAX_RETRIES) return
  clearTimeout(retryTimer)
  retryTimer = setTimeout(() => {
    retryCount.value++
    fetchData(true)  // silent = true，不显示 loading 和 toast
  }, RETRY_DELAY)
}

/**
 * 核心数据加载方法
 * @param {boolean} silent - true 时静默刷新（不显示 loading 和 toast）
 */
function fetchData(silent = false) {
  if (!silent) loading.value = true

  const today = new Date().toISOString().split('T')[0]
  const useDb = query.value.date && query.value.date !== today

  getSectorsRealtime({
    window: query.value.window,
    trade_date: useDb ? query.value.date : undefined,
    page_size: 500,
    from_db: useDb,
  })
    .then(res => {
      if (res && res.success && res.data) {
        const items = res.data.items || []
        rawList.value = normalizeBoardList(items)
        lastUpdateTime.value = new Date().toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' })

        // 非历史日期 + 富化数据缺失 → 自动重试
        if (!useDb && isEnrichmentMissing(rawList.value)) {
          scheduleRetry()
        } else {
          // 数据完整或历史查询，清除重试
          clearTimeout(retryTimer)
          retryCount.value = 0
        }

        if (!silent) {
          if (useDb) {
            if (items.length > 0) {
              ElMessage.success(`已加载 ${query.value.date} 历史数据，共 ${items.length} 个板块`)
            } else {
              ElMessage.warning(`${query.value.date} 暂无历史数据，系统将在每日首次加载时自动保存`)
            }
          } else {
            ElMessage.success(`数据已刷新，共 ${items.length} 个概念板块 (${query.value.window})`)
          }
        }
      } else {
        if (!silent) ElMessage.warning(res?.message || '暂无数据')
        rawList.value = []
      }
    })
    .catch(err => {
      console.error('获取概念板块数据失败:', err)
      if (!silent) ElMessage.error('获取数据失败，请检查后端服务')
      rawList.value = []
    })
    .finally(() => {
      if (!silent) loading.value = false
    })
}

function handleRefresh() {
  // 手动刷新：重置重试计数
  clearTimeout(retryTimer)
  retryCount.value = 0
  fetchData(false)
}

function goLatest() {
  query.value.date = new Date().toISOString().split('T')[0]
  handleRefresh()
}

function handleSearch() {
  currentPage.value = 1
}

function openSectorDialog(row) {
  selectedSector.value = { name: row.name, code: row.code }
  dialogVisible.value = true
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

function fmtFundFlow(value) {
  if (value == null || value === '') return '--'
  const num = Number(value)
  if (!Number.isFinite(num)) return '--'
  const abs = Math.abs(num)
  let text
  if (abs >= 10000) {
    text = `${(num / 10000).toFixed(2)}亿`
  } else {
    text = `${num.toFixed(2)}亿`
  }
  return text
}

function valueClass(value) {
  if (Number(value) > 0) return 'rise'
  if (Number(value) < 0) return 'fall'
  return 'neutral'
}

// ===================== 生命周期 =====================
onMounted(() => {
  query.value.date = new Date().toISOString().split('T')[0]
  handleRefresh()
})

onUnmounted(() => {
  clearTimeout(retryTimer)
})
</script>

<style scoped>
.theme-concept-page {
  min-height: 100%;
  padding: 18px;
  background: #f2f5fa;
  color: #0f172a;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
}

/* ===== 控制栏 ===== */
.control-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 18px;
  flex-wrap: wrap;
  gap: 12px;
}

.control-left {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.control-pill {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 40px;
  padding: 0 16px;
  border-radius: 20px;
  background: #ffffff;
  box-shadow: 0 8px 20px rgba(42, 56, 89, 0.06);
}

.muted {
  color: #8090b3;
  font-size: 13px;
  white-space: nowrap;
}

.base-date-picker {
  width: 130px;
}

.base-date-picker :deep(.el-input__wrapper) {
  padding: 0;
  background: transparent;
  box-shadow: none;
}

.base-date-picker :deep(.el-input__inner) {
  color: #0f172a;
  font-weight: 700;
}

.window-switch {
  height: 32px;
  padding: 4px 6px;
  border-radius: 16px;
  background: #f1f4fa;
}

.window-switch :deep(.el-segmented__item) {
  min-width: 48px;
  height: 24px;
  border-radius: 12px;
  font-size: 12px;
}

.window-switch :deep(.el-segmented__item-selected) {
  background: #409eff;
}

.window-switch :deep(.el-segmented__item-selected .el-segmented__item-label) {
  color: #ffffff;
  font-weight: 600;
}

.action-btn {
  height: 40px;
  border-radius: 20px;
  font-weight: 600;
}

.soft-btn {
  background: #ffffff;
  border-color: #e4e7ed;
  color: #0f172a;
}

.control-right {
  color: #8792a8;
  font-size: 12px;
}

.info-text {
  white-space: nowrap;
}

/* ===== 统计卡片 ===== */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 18px;
  margin-bottom: 18px;
}

.stats-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 20px 24px;
  border-radius: 12px;
  background: #ffffff;
  box-shadow: 0 1px 0 rgba(15, 23, 42, 0.02);
  transition: transform 0.2s;
}

.stats-icon-wrap {
  width: 56px;
  height: 56px;
  border-radius: 12px;
  display: grid;
  place-items: center;
  flex-shrink: 0;
}

.stats-card.blue .stats-icon-wrap {
  color: #409eff;
  background: #ecf5ff;
}

.stats-card.red .stats-icon-wrap {
  color: #f56c6c;
  background: #fef0f0;
}

.stats-card.green .stats-icon-wrap {
  color: #67c23a;
  background: #f0f9eb;
}

.stats-card.orange .stats-icon-wrap {
  color: #e6a23c;
  background: #fdf6ec;
}

.stats-content {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.stats-label {
  color: #8792a8;
  font-size: 13px;
}

.stats-value {
  font-size: 28px;
  font-weight: 800;
  line-height: 1;
  color: #0f172a;
}

.stats-unit {
  font-size: 14px;
  font-weight: 600;
  margin-left: 2px;
}

/* ===== 搜索区 ===== */
.search-section {
  display: flex;
  align-items: center;
  gap: 16px;
  margin-bottom: 14px;
}

.search-box {
  display: flex;
  align-items: center;
  gap: 10px;
}

.search-input {
  width: 280px;
}

.search-input :deep(.el-input__wrapper) {
  border-radius: 8px;
}

.search-btn {
  border-radius: 8px;
  font-weight: 600;
}

.search-hint {
  color: #8792a8;
  font-size: 12px;
}

/* ===== 表格面板 ===== */
.table-panel {
  border-radius: 12px;
  background: #ffffff;
  padding: 16px 20px 20px;
  box-shadow: 0 1px 0 rgba(15, 23, 42, 0.02);
}

.table-wrap {
  overflow-x: auto;
}

.concept-table {
  width: 100%;
  min-width: 1520px;
  border-collapse: collapse;
  table-layout: fixed;
}

.concept-table thead {
  background: #f8fafc;
}

.concept-table th {
  height: 48px;
  padding: 0 10px;
  color: #68758f;
  font-size: 13px;
  font-weight: 600;
  text-align: left;
  white-space: nowrap;
}

.concept-table td {
  height: 52px;
  padding: 8px 10px;
  border-bottom: 1px solid #edf1f6;
  font-size: 13px;
  vertical-align: middle;
}

.data-row:hover {
  background: #fbfcff;
}

.sort-icon {
  margin-left: 2px;
  font-size: 12px;
  color: #c0c4cc;
  cursor: pointer;
}

.col-rank {
  width: 60px;
}

.col-name {
  width: 120px;
}

.col-change {
  width: 100px;
}

.col-5change {
  width: 100px;
}

.col-updown {
  width: 100px;
}

.col-limit {
  width: 80px;
}

.col-leader {
  width: 380px;
}

.col-laggard {
  width: 380px;
}

.col-fund {
  width: 100px;
}

.cell-rank {
  color: #0f172a;
  font-weight: 600;
}

.sector-link {
  color: #409eff;
  font-weight: 600;
  cursor: pointer;
  transition: opacity 0.2s;
}

.sector-link:hover {
  opacity: 0.8;
  text-decoration: underline;
}

.arrow-icon {
  margin-right: 2px;
  font-size: 12px;
}

.cell-updown {
  display: flex;
  align-items: center;
  gap: 2px;
  font-size: 12px;
}

.updown-num {
  color: #0f172a;
}

.updown-sep {
  color: #c0c4cc;
}

.stock-tags {
  display: flex;
  flex-wrap: nowrap;
  gap: 4px;
  overflow: hidden;
}

.stock-tag {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 6px;
  border-radius: 4px;
  font-size: 11px;
  font-weight: 500;
  white-space: nowrap;
}

.rise-tag {
  background: #fef0f0;
  color: #d91b3c;
  border: 1px solid #fde2e2;
}

.fall-tag {
  background: #f0f9eb;
  color: #008760;
  border: 1px solid #e1f3d8;
}

/* ===== 分页 ===== */
.table-pagination {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 16px;
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid #f0f3f8;
}

.total-text {
  color: #606266;
  font-size: 13px;
}

/* ===== 颜色 ===== */
.rise {
  color: #d91b3c;
}

.fall {
  color: #008760;
}

.neutral {
  color: #8792a8;
}

/* ===== 响应式 ===== */
@media (max-width: 1280px) {
  .stats-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 768px) {
  .control-bar {
    flex-direction: column;
    align-items: flex-start;
  }

  .stats-grid {
    grid-template-columns: 1fr;
  }

  .search-section {
    flex-direction: column;
    align-items: flex-start;
  }

  .concept-table {
    min-width: 900px;
  }
}
</style>
