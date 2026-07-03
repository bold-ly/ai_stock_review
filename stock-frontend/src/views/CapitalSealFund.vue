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
import { getHotSectors, getSectorDates } from '@/api/hotSectors'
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

async function loadAllData(date, force = false) {
  summaryLoading.value = true
  const tradeDate = date || selectedDate.value
  try {
    const [limitRes, sectorsRes, limitStocksRes, popularityRes] = await Promise.all([
      getLimitBoardData({ trade_date: tradeDate, force_refresh: force }),
      getHotSectors({ trade_date: tradeDate, limit: 400, refresh: force }),
      getNewsLimitStocks({ trade_date: tradeDate, group_limit: 5, stock_limit: 100, refresh: force }),
      getAllPopularityRank(),
    ])

    // ── 概览卡片 ──
    if (limitRes?.data) {
      sealTotal.value = limitRes.data.seal_amount ?? 0
    }

    // 从 limitStocksRes 准确统计包含涨停股的板块数与主力净额
    if (limitStocksRes) {
      limitUpCount.value = limitStocksRes.totalCount || 0
      sectorCount.value = (sectorsRes?.data?.length) || (limitStocksRes.sectorCount || 0)
      mainNetTotal.value = limitStocksRes.mainNetTotal || 0
    } else {
      sectorCount.value = 0
      mainNetTotal.value = 0
    }

    // 仅保留板块查找表（用于展示板块其它信息如换手率等，若有需要）
    const sectorMap = {}
    if (sectorsRes?.data && Array.isArray(sectorsRes.data)) {
      const sectors = sectorsRes.data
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

    // 10日轮动（不阻塞主数据渲染）
    loadRotationData()
  } catch {
    ElMessage.warning('获取数据失败')
  } finally {
    summaryLoading.value = false
  }
}

async function loadRotationData() {
  try {
    const datesRes = await getSectorDates()
    const dates = Array.isArray(datesRes?.data) ? datesRes.data : []
    if (!dates.length) { rotationDays.value = []; return }

    const targetDates = dates.slice(0, 10)

    const results = await Promise.allSettled(
      targetDates.map(d => getHotSectors({ trade_date: d, limit: 400 }))
    )

    const weekdays = ['周日', '周一', '周二', '周三', '周四', '周五', '周六']

    rotationDays.value = targetDates.map((dateStr, i) => {
      const res = results[i]
      const sectors = (res.status === 'fulfilled' && res.value?.data && Array.isArray(res.value.data))
        ? res.value.data.filter(s => (s.limitUpCount ?? 0) > 0)
        : []

      sectors.sort((a, b) => Math.abs(b.netMoneyFlow || 0) - Math.abs(a.netMoneyFlow || 0))

      const d = new Date(dateStr + 'T00:00:00')

      return {
        date: `${String(d.getMonth() + 1).padStart(2, '0')}/${String(d.getDate()).padStart(2, '0')}`,
        weekday: weekdays[d.getDay()],
        latest: i === 0,
        total: sectors.length,
        tags: sectors.slice(0, 8).map(s => ({
          name: s.sectorName,
          net: s.netMoneyFlow || 0,
          mainNet: 0,
          count: s.limitUpCount || 0,
        })),
      }
    })
  } catch {
    // 静默失败
  }
}

watch(selectedDate, (newDate) => {
  if (newDate) loadAllData(newDate)
})

onMounted(() => {
  loadAllData()
})

const rotationDays = ref([])

function toggleSector(id) {
  expandedSector.value = expandedSector.value === id ? '' : id
}

function selectTheme(name) {
  selectedTheme.value = selectedTheme.value === name ? '' : name
}

async function refreshMockData() {
  await loadAllData(null, false)
  ElMessage.success('已从本地数据库刷新数据')
}
</script>

<style scoped>
.seal-fund-page {
  min-height: 100%;
  padding: 16px 8px 28px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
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
  background: var(--capital-surface-bg);
  border: 1px solid var(--border-color-lighter);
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
  font-size: 16px;
  font-weight: 800;
}

.stat-content strong {
  font-size: 40px;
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
  font-size: 15px;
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
  font-size: 14px;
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
  border-bottom: 1px solid var(--border-color-lighter);
}

.panel-head h2,
.rotation-head h2 {
  margin: 0;
  color: var(--text-color-primary);
  font-size: 18px;
  font-weight: 900;
}

.panel-head span,
.rotation-head p {
  color: var(--text-color-secondary);
  font-size: 14px;
}

.sector-block {
  border-bottom: 1px solid var(--border-color-lighter);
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
  font-size: 20px;
}

.sector-name-line span {
  height: 24px;
  padding: 0 18px;
  border-radius: 12px;
  background: var(--dash-box-bg);
  color: var(--text-color-secondary);
  font-size: 14px;
  line-height: 24px;
}

.sector-info p {
  margin: 10px 0 0;
  color: var(--text-color-secondary);
  font-size: 14px;
}

.sector-metrics {
  display: grid;
  grid-template-columns: repeat(3, 138px);
  gap: 12px;
}

.sector-metrics div {
  height: 50px;
  border-radius: 12px;
  background: var(--dash-box-bg);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
}

.sector-metrics span {
  color: var(--text-color-secondary);
  font-size: 14px;
}

.sector-metrics strong {
  color: var(--dash-link);
  font-size: 16px;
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
  height: 44px;
  background: var(--dash-box-bg);
  color: var(--text-color-secondary);
  font-size: 14px;
  font-weight: 500;
  text-align: left;
}

.stock-detail td {
  height: 46px;
  border-top: 1px solid var(--border-color-lighter);
  color: var(--text-color-primary);
  font-size: 14px;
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
  font-size: 15px;
}

.time-badge {
  display: inline-flex;
  align-items: center;
  height: 26px;
  padding: 0 14px;
  border-radius: 8px;
  background: #eaf2ff;
  color: #2e70c6;
  font-size: 13px;
}

.limit-badge {
  display: inline-flex;
  align-items: center;
  height: 26px;
  padding: 0 16px;
  border-radius: 5px;
  background: #ff741d;
  color: #fff;
  font-size: 13px;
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
  border-bottom: 1px solid var(--border-color-lighter);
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
  border-bottom: 1px solid var(--border-color-lighter);
}

.day-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  color: var(--dash-link);
  white-space: nowrap;
}

.day-meta .el-icon {
  color: #078ee9;
  font-size: 18px;
}

.day-meta strong {
  font-size: 18px;
  font-weight: 500;
}

.day-meta span {
  font-size: 14px;
}

.day-meta em {
  flex: 0 0 auto;
  min-width: 52px;
  height: 22px;
  padding: 0 12px;
  border-radius: 4px;
  background: #e00022;
  color: #fff;
  font-size: 13px;
  font-style: normal;
  line-height: 22px;
}

.rotation-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.rotation-tag {
  min-width: 172px;
  height: 38px;
  border: 1px solid transparent;
  border-radius: 10px;
  background: var(--dash-box-bg);
  color: var(--text-color-primary);
  cursor: pointer;
  transition: all 0.16s ease;
}

.rotation-tag .tag-name {
  margin-right: 14px;
  font-weight: 900;
  font-size: 14px;
}

.rotation-tag .tag-money {
  font-size: 12px;
}

.rotation-tag.inflow .tag-money {
  color: #e52338;
}

.rotation-tag.outflow .tag-money {
  color: #16875f;
}

.rotation-tag.active {
  border-color: #ff741d;
  background: rgba(255, 116, 29, 0.15);
  box-shadow: 0 0 0 1px rgba(255, 116, 29, 0.12);
}

.rotation-tag.active .tag-name,
.rotation-tag.active .tag-money {
  color: #b95500;
  font-weight: 900;
}

.day-total {
  color: var(--text-color-secondary);
  font-size: 14px;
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
