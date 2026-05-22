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
        <el-button type="primary" :icon="Refresh" :loading="summaryLoading" @click="refreshMockData">刷新</el-button>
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
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { getLimitBoardData } from '@/api/limitBoard'
import { getHotSectors } from '@/api/hotSectors'
import { getNewsLimitStocks } from '@/api/newsIntel'
import { getAllPopularityRank } from '@/api/popularity'
import {
  Calendar,
  DataAnalysis,
  Grid,
  Histogram,
  House,
  Refresh,
  TrendCharts,
} from '@element-plus/icons-vue'

const today = new Date()
const selectedDate = ref(
  `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`
)
const expandedSector = ref('pc')
const selectedTheme = ref('')

const summaryLoading = ref(false)
const sectorCount = ref(0)
const limitUpCount = ref(0)
const sealTotal = ref(0)
const mainNetTotal = ref(0)

const summaryCards = computed(() => [
  { label: '板块数', value: summaryLoading.value ? '--' : String(sectorCount.value), theme: 'purple', icon: Grid },
  { label: '涨停股数', value: summaryLoading.value ? '--' : String(limitUpCount.value), theme: 'coral', icon: TrendCharts },
  { label: '封板资金总额', value: summaryLoading.value ? '--' : `${sealTotal.value.toFixed(2)}亿`, theme: 'pink', icon: Histogram },
  { label: '主力净额总计', value: summaryLoading.value ? '--' : `${mainNetTotal.value.toFixed(2)}亿`, theme: 'blue', icon: House },
])

const hotSectors = ref([])

function formatSealAmount(yuan) {
  if (!yuan) return '--'
  const yi = yuan / 1e8
  if (yi >= 0.01) return `${yi.toFixed(2)}亿`
  const wan = yuan / 1e4
  return `${wan.toFixed(0)}万`
}

async function loadAllData(date) {
  summaryLoading.value = true
  const tradeDate = date || selectedDate.value
  try {
    const [limitRes, sectorsRes, limitStocksRes, popularityRes] = await Promise.all([
      getLimitBoardData({ trade_date: tradeDate, force_refresh: true }),
      getHotSectors({ trade_date: tradeDate, limit: 400 }),
      getNewsLimitStocks({ trade_date: tradeDate, group_limit: 10, stock_limit: 100, refresh: true }),
      getAllPopularityRank(),
    ])

    // ── 概览卡片 ──
    if (limitRes?.data) {
      limitUpCount.value = limitRes.data.limit_up_count ?? 0
      sealTotal.value = limitRes.data.seal_amount ?? 0
    }

    // 板块查找表 + 板块数 / 主力净额总计
    const sectorMap = {}
    if (sectorsRes?.data && Array.isArray(sectorsRes.data)) {
      const sectors = sectorsRes.data
      sectorCount.value = sectors.filter(s => (s.limitUpCount ?? 0) > 0).length
      mainNetTotal.value = sectors.reduce((sum, s) => sum + (s.netMoneyFlow ?? 0), 0)
      for (const s of sectors) {
        sectorMap[s.sectorName] = s
      }
    }

    // 人气查找表 (按 code)
    const popMap = {}
    if (popularityRes?.data?.eastmoney) {
      for (const item of popularityRes.data.eastmoney) {
        popMap[item.code] = item
      }
    }

    // ── 热点题材 · 封板资金 ──
    if (limitStocksRes?.groups) {
      hotSectors.value = limitStocksRes.groups.map(group => {
        const stocks = (group.stocks || [])
        return {
          id: group.id,
          name: group.name,
          limitCount: stocks.length,
          reason: stocks[0]?.reason || '',
          sealAmount: (stocks.reduce((sum, s) => sum + (s.sealAmount || 0), 0) / 1e8).toFixed(2),
          mainNet: (group.netMoneyFlow || 0).toFixed(2),
          volume: (group.turnover || 0).toFixed(2),
          stocks: stocks.map(s => ({
            name: s.name,
            code: s.code,
            price: s.latestPrice,
            seal: formatSealAmount(s.sealAmount),
            firstSealTime: s.firstTime,
            popularity: popMap[s.code]?.rank ?? '--',
            mainNet: '--',
            limitStat: s.limitStat,
            reason: s.reason,
            comment: s.logic,
          })),
        }
      })
    } else {
      hotSectors.value = []
    }
  } catch {
    ElMessage.warning('获取数据失败')
  } finally {
    summaryLoading.value = false
  }
}

watch(selectedDate, (newDate) => {
  if (newDate) loadAllData(newDate)
})

onMounted(() => {
  loadAllData()
})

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

async function refreshMockData() {
  await loadAllData()
  ElMessage.success('全局数据已刷新')
}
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
