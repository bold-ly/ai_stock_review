<template>
  <div class="seal-fund-page">
    <section class="top-board">
      <div class="stats-strip">
        <article
          v-for="card in summaryCards"
          :key="card.label"
          class="stat-card"
          :class="card.theme"
        >
          <div class="stat-content">
            <span>{{ card.label }}</span>
            <strong>{{ card.value }}</strong>
          </div>
          <el-icon class="stat-icon">
            <component :is="card.icon" />
          </el-icon>
        </article>
      </div>

      <aside class="date-card">
        <div class="date-title">选择日期</div>
        <el-date-picker
          v-model="selectedDate"
          type="date"
          value-format="YYYY-MM-DD"
          size="small"
          class="date-picker"
        />
        <el-button type="primary" :icon="Refresh" @click="refreshMockData">刷新</el-button>
      </aside>
    </section>

    <section class="panel hot-panel">
      <div class="panel-head">
        <h2>热点题材 · 封板资金</h2>
        <span>点击板块展开个股明细</span>
      </div>

      <div class="theme-list">
        <article
          v-for="sector in hotSectors"
          :key="sector.id"
          class="sector-block"
          :class="{ expanded: expandedSector === sector.id }"
        >
          <div class="sector-summary" @click="toggleSector(sector.id)">
            <div class="sector-info">
              <div class="sector-name-line">
                <strong>{{ sector.name }}</strong>
                <span>{{ sector.limitCount }}支涨停</span>
              </div>
              <p>{{ sector.reason }}</p>
            </div>

            <div class="sector-metrics">
              <div>
                <span>封单</span>
                <strong>{{ sector.sealAmount }}亿</strong>
              </div>
              <div>
                <span>主力净额</span>
                <strong>{{ sector.mainNet }}亿</strong>
              </div>
              <div>
                <span>成交量</span>
                <strong>{{ sector.volume }}亿</strong>
              </div>
            </div>

            <span class="fold-arrow" :class="{ open: expandedSector === sector.id }"></span>
          </div>

          <div v-if="expandedSector === sector.id" class="stock-detail">
            <table>
              <thead>
                <tr>
                  <th>股票</th>
                  <th>最新价</th>
                  <th>封单额</th>
                  <th>首封时间</th>
                  <th>人气</th>
                  <th>主力净额</th>
                  <th>涨停统计</th>
                  <th>涨停原因</th>
                  <th>涨停解读</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="stock in sector.stocks" :key="`${sector.id}-${stock.code}`">
                  <td class="stock-name">
                    <strong>{{ stock.name }}</strong>
                    <span>{{ stock.code }}</span>
                  </td>
                  <td>{{ stock.price }}</td>
                  <td class="rise">{{ stock.seal }}</td>
                  <td><span class="time-badge">{{ stock.firstSealTime }}</span></td>
                  <td>{{ stock.popularity }}</td>
                  <td class="rise">{{ stock.mainNet }}</td>
                  <td><span class="limit-badge">{{ stock.limitStat }}</span></td>
                  <td>{{ stock.reason }}</td>
                  <td>{{ stock.comment }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </article>
      </div>
    </section>

    <section class="panel rotation-panel">
      <div class="rotation-head">
        <h2>10日题材资金轮动</h2>
        <p>单击板块名称可高亮显示该板块在所有日期的位置，双击板块名称可查看个股详情。金额单位为亿元，负数绿色表示流出，正数红色表示流入</p>
      </div>

      <div class="rotation-list">
        <div v-for="day in rotationDays" :key="day.date" class="day-row">
          <div class="day-meta">
            <el-icon><Calendar /></el-icon>
            <strong>{{ day.date }}</strong>
            <span>{{ day.weekday }}</span>
            <em v-if="day.latest">最新</em>
          </div>

          <div class="rotation-tags">
            <button
              v-for="tag in day.tags"
              :key="`${day.date}-${tag.name}`"
              class="rotation-tag"
              :class="[
                tag.net >= 0 ? 'inflow' : 'outflow',
                { active: selectedTheme === tag.name }
              ]"
              @click="selectTheme(tag.name)"
            >
              <span class="tag-name">{{ tag.name }}</span>
              <span class="tag-money">
                {{ tag.net >= 0 ? '封' : '流出' }}{{ Math.abs(tag.net).toFixed(2) }}
                {{ tag.net >= 0 ? '+' : '-' }}{{ Math.abs(tag.mainNet).toFixed(1) }}
                {{ tag.count }}只
              </span>
            </button>
          </div>

          <div class="day-total">共{{ day.total }}个</div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import {
  Calendar,
  Grid,
  Histogram,
  House,
  Refresh,
  TrendCharts,
} from '@element-plus/icons-vue'
import { getCapitalSealFund } from '@/api/capital'

const selectedDate = ref('2026-04-22')
const expandedSector = ref('pc')
const selectedTheme = ref('')
const sealSummary = ref({
  sectorCount: '16',
  limitCount: '53',
  sealAmountTotal: '63.16亿',
  mainNetTotal: '71.99亿',
})

const summaryCards = computed(() => [
  { label: '板块数', value: sealSummary.value.sectorCount, theme: 'purple', icon: Grid },
  { label: '涨停限数', value: sealSummary.value.limitCount, theme: 'coral', icon: TrendCharts },
  { label: '封板资金总额', value: sealSummary.value.sealAmountTotal, theme: 'pink', icon: Histogram },
  { label: '主力净额总计', value: sealSummary.value.mainNetTotal, theme: 'blue', icon: House },
])

const hotSectors = ref([
  {
    id: 'pc',
    name: 'PC板',
    limitCount: 3,
    reason: '行业龙头业绩大增；上游密集涨价',
    sealAmount: '2.32',
    mainNet: '24.08',
    volume: '9.98',
    stocks: [
      {
        name: '株冶集团',
        code: '600961',
        price: '26.73',
        seal: '5.35亿',
        firstSealTime: '09:39:06',
        popularity: 37,
        mainNet: '5992.33万',
        limitStat: '4天4板',
        reason: '一季报增长+黄金+铅金属+央企',
        comment: '五矿集团旗下，公司是国内最大铅生产商，25年净利润同比增长43.06%',
      },
      {
        name: '胜宏科技',
        code: '300476',
        price: '68.24',
        seal: '3.18亿',
        firstSealTime: '09:42:18',
        popularity: 62,
        mainNet: '4120.55万',
        limitStat: '2天2板',
        reason: 'PCB+AI服务器+业绩预增',
        comment: 'AI服务器订单保持高景气，高阶HDI和高速板业务放量',
      },
      {
        name: '世运电路',
        code: '603920',
        price: '34.16',
        seal: '1.86亿',
        firstSealTime: '10:08:31',
        popularity: 44,
        mainNet: '2368.40万',
        limitStat: '首板',
        reason: 'PCB+汽车电子+出口链',
        comment: '汽车电子与高端PCB订单改善，资金连续两日回流',
      },
    ],
  },
  {
    id: 'battery',
    name: '固态电池',
    limitCount: 4,
    reason: '产业链量产预期升温；电解质材料涨价',
    sealAmount: '3.64',
    mainNet: '18.72',
    volume: '14.36',
    stocks: [],
  },
  {
    id: 'robot',
    name: '机器人',
    limitCount: 5,
    reason: '人形机器人大会临近；核心零部件订单改善',
    sealAmount: '4.18',
    mainNet: '21.90',
    volume: '18.52',
    stocks: [],
  },
])

const rotationDays = ref([
  {
    date: '04/20',
    weekday: '周一',
    latest: true,
    total: 20,
    tags: [
      { name: '航天', net: 13.4, mainNet: 24.8, count: 9 },
      { name: 'PC板', net: 9.8, mainNet: 18.2, count: 6 },
      { name: '机器人', net: 8.6, mainNet: 11.7, count: 8 },
      { name: '固态电池', net: 7.9, mainNet: 9.4, count: 5 },
      { name: 'AI应用', net: 6.7, mainNet: 8.9, count: 7 },
      { name: '低空经济', net: -3.4, mainNet: -4.1, count: 4 },
      { name: '数据中心', net: 5.2, mainNet: 6.6, count: 6 },
      { name: '有色金属', net: -2.8, mainNet: -3.9, count: 3 },
    ],
  },
  {
    date: '04/17',
    weekday: '周五',
    latest: false,
    total: 20,
    tags: [
      { name: '航天', net: 8.7, mainNet: 13.6, count: 6 },
      { name: '固态电池', net: 12.1, mainNet: 19.4, count: 8 },
      { name: 'CPO', net: 7.5, mainNet: 10.8, count: 5 },
      { name: '机器人', net: 5.9, mainNet: 7.1, count: 4 },
      { name: '医药电商', net: -4.6, mainNet: -5.2, count: 3 },
      { name: '数据中心', net: 9.2, mainNet: 12.3, count: 6 },
      { name: '半导体', net: 4.8, mainNet: 6.1, count: 5 },
      { name: '消费电子', net: -2.6, mainNet: -3.2, count: 3 },
    ],
  },
  {
    date: '04/16',
    weekday: '周四',
    latest: false,
    total: 20,
    tags: [
      { name: '航天', net: 6.3, mainNet: 8.8, count: 5 },
      { name: 'AI应用', net: 11.4, mainNet: 17.5, count: 7 },
      { name: '半导体', net: 9.7, mainNet: 14.2, count: 6 },
      { name: 'CPO', net: 8.2, mainNet: 12.6, count: 5 },
      { name: '机器人', net: -3.1, mainNet: -4.8, count: 3 },
      { name: '低空经济', net: 5.6, mainNet: 7.2, count: 4 },
      { name: '数据中心', net: 7.1, mainNet: 9.9, count: 5 },
      { name: '稀土永磁', net: -1.9, mainNet: -2.7, count: 2 },
    ],
  },
  {
    date: '04/15',
    weekday: '周三',
    latest: false,
    total: 20,
    tags: [
      { name: '航天', net: 5.1, mainNet: 6.4, count: 4 },
      { name: '低空经济', net: 10.9, mainNet: 15.1, count: 8 },
      { name: '机器人', net: 8.3, mainNet: 11.6, count: 6 },
      { name: '有色金属', net: 7.4, mainNet: 9.1, count: 5 },
      { name: '数据中心', net: -2.5, mainNet: -3.8, count: 3 },
      { name: '固态电池', net: 6.6, mainNet: 8.4, count: 4 },
      { name: 'CPO', net: 4.9, mainNet: 6.5, count: 4 },
      { name: '医药电商', net: -3.3, mainNet: -4.2, count: 2 },
    ],
  },
  {
    date: '04/14',
    weekday: '周二',
    latest: false,
    total: 20,
    tags: [
      { name: '航天', net: 4.2, mainNet: 5.8, count: 4 },
      { name: '数据中心', net: 12.6, mainNet: 18.9, count: 8 },
      { name: 'AI应用', net: 9.4, mainNet: 11.8, count: 7 },
      { name: '半导体', net: 7.2, mainNet: 9.5, count: 5 },
      { name: '机器人', net: 6.1, mainNet: 7.9, count: 5 },
      { name: '消费电子', net: -2.2, mainNet: -3.1, count: 3 },
      { name: '固态电池', net: 5.7, mainNet: 6.8, count: 4 },
      { name: '有色金属', net: -1.6, mainNet: -2.4, count: 2 },
    ],
  },
  {
    date: '04/13',
    weekday: '周一',
    latest: false,
    total: 20,
    tags: [
      { name: '航天', net: 3.8, mainNet: 4.6, count: 3 },
      { name: 'CPO', net: 11.7, mainNet: 16.2, count: 7 },
      { name: 'PC板', net: 8.9, mainNet: 10.4, count: 5 },
      { name: '低空经济', net: 6.8, mainNet: 9.2, count: 5 },
      { name: '机器人', net: 4.5, mainNet: 5.9, count: 4 },
      { name: 'AI应用', net: 7.1, mainNet: 8.7, count: 5 },
      { name: '半导体', net: -2.8, mainNet: -3.5, count: 3 },
      { name: '医药电商', net: -1.9, mainNet: -2.6, count: 2 },
    ],
  },
  {
    date: '04/10',
    weekday: '周五',
    latest: false,
    total: 20,
    tags: [
      { name: '航天', net: 2.9, mainNet: 3.7, count: 3 },
      { name: '半导体', net: 10.8, mainNet: 14.5, count: 8 },
      { name: '数据中心', net: 7.9, mainNet: 10.1, count: 5 },
      { name: '固态电池', net: 6.2, mainNet: 8.2, count: 4 },
      { name: 'CPO', net: 5.4, mainNet: 7.6, count: 4 },
      { name: '机器人', net: -3.6, mainNet: -4.9, count: 3 },
      { name: '有色金属', net: 4.7, mainNet: 5.4, count: 3 },
      { name: '消费电子', net: -2.1, mainNet: -2.9, count: 2 },
    ],
  },
  {
    date: '04/09',
    weekday: '周四',
    latest: false,
    total: 20,
    tags: [
      { name: '航天', net: 3.4, mainNet: 4.2, count: 3 },
      { name: 'AI应用', net: 9.6, mainNet: 12.8, count: 7 },
      { name: '机器人', net: 7.7, mainNet: 9.9, count: 6 },
      { name: '数据中心', net: 6.8, mainNet: 8.6, count: 5 },
      { name: '固态电池', net: -2.7, mainNet: -3.4, count: 3 },
      { name: 'CPO', net: 5.1, mainNet: 6.8, count: 4 },
      { name: '低空经济', net: 4.4, mainNet: 5.3, count: 4 },
      { name: '医药电商', net: -1.8, mainNet: -2.5, count: 2 },
    ],
  },
  {
    date: '04/08',
    weekday: '周三',
    latest: false,
    total: 20,
    tags: [
      { name: '航天', net: 2.7, mainNet: 3.6, count: 3 },
      { name: 'PC板', net: 8.1, mainNet: 10.7, count: 5 },
      { name: '半导体', net: 6.9, mainNet: 8.4, count: 5 },
      { name: '有色金属', net: 5.8, mainNet: 7.2, count: 4 },
      { name: '机器人', net: 4.9, mainNet: 6.1, count: 4 },
      { name: '数据中心', net: -3.2, mainNet: -4.0, count: 3 },
      { name: '消费电子', net: 3.6, mainNet: 4.7, count: 3 },
      { name: '固态电池', net: -1.5, mainNet: -2.2, count: 2 },
    ],
  },
  {
    date: '04/07',
    weekday: '周二',
    latest: false,
    total: 20,
    tags: [
      { name: '航天', net: 2.2, mainNet: 3.1, count: 2 },
      { name: '低空经济', net: 8.8, mainNet: 11.9, count: 6 },
      { name: 'CPO', net: 7.4, mainNet: 9.6, count: 5 },
      { name: 'AI应用', net: 6.2, mainNet: 7.8, count: 5 },
      { name: '半导体', net: 5.3, mainNet: 6.9, count: 4 },
      { name: '机器人', net: -2.4, mainNet: -3.2, count: 3 },
      { name: '有色金属', net: 4.1, mainNet: 5.0, count: 3 },
      { name: '医药电商', net: -1.4, mainNet: -2.0, count: 2 },
    ],
  },
])

function toggleSector(id) {
  expandedSector.value = expandedSector.value === id ? '' : id
}

function selectTheme(name) {
  selectedTheme.value = selectedTheme.value === name ? '' : name
}

function readPayloadField(source, camelKey, snakeKey = '') {
  return source?.[camelKey] ?? (snakeKey ? source?.[snakeKey] : undefined)
}

function toText(value) {
  if (value === undefined || value === null || value === '') return undefined
  return String(value)
}

function toAmountText(value) {
  if (value === undefined || value === null || value === '') return undefined
  return typeof value === 'number' ? `${value.toFixed(2)}亿` : String(value)
}

function normalizeSealSummary(source) {
  const summarySource = source.summary || source
  const summary = {
    sectorCount: toText(readPayloadField(summarySource, 'sectorCount', 'sector_count')),
    limitCount: toText(readPayloadField(summarySource, 'limitCount', 'limit_count')),
    sealAmountTotal: toAmountText(readPayloadField(summarySource, 'sealAmountTotal', 'seal_amount_total')),
    mainNetTotal: toAmountText(readPayloadField(summarySource, 'mainNetTotal', 'main_net_total')),
  }
  Object.keys(summary).forEach(key => summary[key] === undefined && delete summary[key])
  return Object.keys(summary).length ? summary : null
}

function normalizeSealFundPayload(payload) {
  if (!payload || typeof payload !== 'object') return null

  const source = payload.data && typeof payload.data === 'object' ? payload.data : payload
  const nextData = {}
  const nextDate = readPayloadField(source, 'selectedDate', 'selected_date') || source.trade_date || source.date
  const summary = normalizeSealSummary(source)
  const sectors = readPayloadField(source, 'hotSectors', 'hot_sectors') || source.sectors
  const rotation = readPayloadField(source, 'rotationDays', 'rotation_days') || source.rotation

  if (nextDate) nextData.selectedDate = nextDate
  if (summary) nextData.summary = summary
  if (Array.isArray(sectors) && sectors.length) nextData.hotSectors = sectors
  if (Array.isArray(rotation) && rotation.length) nextData.rotationDays = rotation

  return Object.keys(nextData).length ? nextData : null
}

function applySealFundData(data) {
  if (data.selectedDate) selectedDate.value = data.selectedDate
  if (data.summary) Object.assign(sealSummary.value, data.summary)
  if (data.hotSectors) {
    hotSectors.value = data.hotSectors
    if (!hotSectors.value.some(item => item.id === expandedSector.value)) {
      expandedSector.value = hotSectors.value[0]?.id || ''
    }
  }
  if (data.rotationDays) rotationDays.value = data.rotationDays
}

async function loadSealFundData(extraParams = {}) {
  try {
    const payload = await getCapitalSealFund({
      trade_date: selectedDate.value,
      ...extraParams,
    })
    const normalized = normalizeSealFundPayload(payload)
    if (!normalized) return false

    applySealFundData(normalized)
    return true
  } catch (error) {
    console.debug('[seal fund fallback]', error?.message || error)
    return false
  }
}

async function refreshMockData() {
  const loaded = await loadSealFundData({ refresh: true })
  ElMessage.success(loaded ? '接口数据已刷新' : '模拟数据已刷新')
}

onMounted(() => {
  loadSealFundData()
})
</script>

<style scoped>
.seal-fund-page {
  min-height: 100%;
  padding: 16px 8px 28px;
  background: #f3f6fb;
  color: #102033;
}

.top-board {
  display: grid;
  grid-template-columns: 1fr 190px;
  gap: 18px;
  margin-bottom: 18px;
}

.stats-strip,
.date-card,
.panel {
  border-radius: 8px;
  background: #ffffff;
}

.stats-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 38px;
  padding: 22px 44px;
}

.stat-card {
  position: relative;
  min-height: 172px;
  overflow: hidden;
  border-radius: 8px;
  padding: 72px 28px 24px;
  color: #ffffff;
  box-shadow: 0 10px 22px rgba(68, 79, 120, 0.14);
}

.stat-card::before,
.stat-card::after {
  content: "";
  position: absolute;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.12);
}

.stat-card::before {
  width: 220px;
  height: 220px;
  right: -64px;
  top: -80px;
}

.stat-card::after {
  width: 160px;
  height: 160px;
  right: 38px;
  bottom: -88px;
}

.stat-card.purple {
  background: linear-gradient(135deg, #806af5, #c59ff8);
}

.stat-card.coral {
  background: linear-gradient(135deg, #fb837e, #ffc286);
}

.stat-card.pink {
  background: linear-gradient(135deg, #ef6cc0, #ff86a2);
}

.stat-card.blue {
  background: linear-gradient(135deg, #6396e6, #9ec3fb);
}

.stat-content {
  position: relative;
  z-index: 2;
}

.stat-content span {
  display: block;
  margin-bottom: 14px;
  font-size: 14px;
  font-weight: 800;
}

.stat-content strong {
  font-size: 36px;
  line-height: 1;
  letter-spacing: 0;
}

.stat-icon {
  position: absolute;
  z-index: 1;
  right: 36px;
  top: 32px;
  font-size: 90px;
  color: rgba(255, 255, 255, 0.55);
}

.date-card {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 22px;
  min-width: 0;
  padding: 24px 18px;
}

.date-title {
  font-weight: 800;
}

.date-picker {
  width: 142px !important;
  max-width: 142px !important;
}

.date-card :deep(.el-date-editor.el-input),
.date-card :deep(.el-date-editor.el-input__wrapper) {
  width: 142px !important;
  max-width: 142px !important;
}

.date-card :deep(.el-input__wrapper) {
  width: 142px !important;
  box-sizing: border-box;
  padding-left: 8px;
  padding-right: 8px;
}

.date-card :deep(.el-input__prefix) {
  margin-right: 4px;
}

.date-card :deep(.el-input__inner) {
  font-size: 12px;
}

.hot-panel {
  margin-bottom: 18px;
}

.panel-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 62px;
  padding: 0 30px 0 18px;
  border-bottom: 1px solid #e9eef5;
}

.panel-head h2,
.rotation-head h2 {
  margin: 0;
  color: #0f172a;
  font-size: 15px;
  font-weight: 900;
}

.panel-head span,
.rotation-head p {
  color: #6f82a8;
  font-size: 12px;
}

.sector-block {
  border-bottom: 1px solid #ebf0f6;
}

.sector-summary {
  display: grid;
  grid-template-columns: minmax(360px, 1fr) auto 34px;
  gap: 24px;
  align-items: center;
  min-height: 78px;
  padding: 14px 26px 14px 40px;
  cursor: pointer;
}

.sector-name-line {
  display: flex;
  align-items: center;
  gap: 18px;
}

.sector-name-line strong {
  font-size: 18px;
}

.sector-name-line span {
  height: 22px;
  padding: 0 18px;
  border-radius: 12px;
  background: #eef4ff;
  color: #58749b;
  font-size: 12px;
  line-height: 22px;
}

.sector-info p {
  margin: 10px 0 0;
  color: #6c82aa;
  font-size: 12px;
}

.sector-metrics {
  display: grid;
  grid-template-columns: repeat(3, 138px);
  gap: 12px;
}

.sector-metrics div {
  height: 50px;
  border-radius: 12px;
  background: #f6f9fd;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
}

.sector-metrics span {
  color: #7f93b7;
  font-size: 12px;
}

.sector-metrics strong {
  color: #164272;
  font-size: 14px;
}

.fold-arrow {
  width: 0;
  height: 0;
  border-left: 11px solid transparent;
  border-right: 11px solid transparent;
  border-top: 15px solid #dce4ee;
  transition: transform 0.2s ease;
}

.fold-arrow.open {
  transform: rotate(180deg);
}

.stock-detail table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
}

.stock-detail th {
  height: 42px;
  background: #f8fbfe;
  color: #7586a0;
  font-size: 12px;
  font-weight: 500;
  text-align: left;
}

.stock-detail td {
  height: 44px;
  border-top: 1px solid #e8eef5;
  color: #1b2a3a;
  font-size: 12px;
}

.stock-detail th,
.stock-detail td {
  padding: 0 14px;
}

.stock-name {
  display: flex;
  gap: 10px;
  color: #0f4070;
}

.stock-name strong {
  font-weight: 900;
}

.time-badge {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 12px;
  border-radius: 8px;
  background: #eaf2ff;
  color: #2e70c6;
}

.limit-badge {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 14px;
  border-radius: 5px;
  background: #ff741d;
  color: #fff;
  font-weight: 900;
}

.rise {
  color: #f01836;
}

.rotation-panel {
  padding-bottom: 10px;
}

.rotation-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  height: 52px;
  padding: 0 22px;
  border-bottom: 1px solid #e8eef5;
}

.rotation-list {
  display: flex;
  flex-direction: column;
}

.day-row {
  display: grid;
  grid-template-columns: 176px 1fr 70px;
  align-items: start;
  gap: 18px;
  min-height: 100px;
  padding: 18px 22px;
  border-bottom: 1px solid #edf1f6;
}

.day-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #164272;
  white-space: nowrap;
}

.day-meta .el-icon {
  color: #078ee9;
  font-size: 18px;
}

.day-meta strong {
  font-size: 16px;
  font-weight: 500;
}

.day-meta span {
  font-size: 13px;
}

.day-meta em {
  flex: 0 0 auto;
  min-width: 48px;
  height: 20px;
  padding: 0 12px;
  border-radius: 4px;
  background: #e00022;
  color: #fff;
  font-size: 12px;
  font-style: normal;
  line-height: 20px;
}

.rotation-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.rotation-tag {
  min-width: 162px;
  height: 36px;
  border: 1px solid transparent;
  border-radius: 10px;
  background: #f0f5fb;
  color: #203247;
  cursor: pointer;
  transition: all 0.16s ease;
}

.rotation-tag .tag-name {
  margin-right: 14px;
  font-weight: 900;
}

.rotation-tag .tag-money {
  font-size: 11px;
}

.rotation-tag.inflow .tag-money {
  color: #e52338;
}

.rotation-tag.outflow .tag-money {
  color: #16875f;
}

.rotation-tag.active {
  border-color: #ff741d;
  background: #fff1e7;
  box-shadow: 0 0 0 1px rgba(255, 116, 29, 0.12);
}

.rotation-tag.active .tag-name,
.rotation-tag.active .tag-money {
  color: #b95500;
  font-weight: 900;
}

.day-total {
  color: #58749b;
  font-size: 12px;
  text-align: right;
}

@media (max-width: 1400px) {
  .stats-strip {
    gap: 18px;
    padding: 20px;
  }

  .sector-summary {
    grid-template-columns: 1fr;
  }

  .sector-metrics {
    grid-template-columns: repeat(3, minmax(110px, 1fr));
  }
}

@media (max-width: 900px) {
  .top-board,
  .stats-strip,
  .day-row {
    grid-template-columns: 1fr;
  }

  .rotation-head {
    height: auto;
    align-items: flex-start;
    flex-direction: column;
    padding: 16px 22px;
  }

  .day-total {
    text-align: left;
  }
}
</style>
