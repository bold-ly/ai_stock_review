<template>
  <div class="seal-fund-page">
    <header class="page-header">
      <div class="page-header-inner">
        <div class="header-left">
          <h1 class="page-title">封板资金</h1>
          <span class="page-subtitle">热点封单 · 题材轮动 · 个股明细</span>
        </div>
        <div class="header-right">
          <span class="ctrl-label">查询日期</span>
          <el-date-picker
            v-model="selectedDate"
            type="date"
            value-format="YYYY-MM-DD"
            format="YYYY-MM-DD"
            size="small"
            :clearable="false"
            class="seal-date-picker"
            placeholder="选择日期"
          />
          <button
            class="header-refresh"
            :class="{ loading: summaryLoading }"
            :disabled="summaryLoading"
            aria-label="刷新数据"
            @click="refreshMockData"
          >
            <el-icon><Refresh /></el-icon>
          </button>
        </div>
      </div>
    </header>

    <div class="overview-panel">
      <div class="summary-grid">
        <div
          v-for="card in summaryCards"
          :key="card.label"
          class="summary-cell"
        >
          <div class="card-decor" :class="card.decor"></div>
          <div class="summary-content">
            <div class="summary-label">{{ card.label }}</div>
            <div class="summary-value">{{ card.value }}</div>
          </div>
        </div>
      </div>
    </div>

    <section class="content-panel hot-panel">
      <div class="panel-header">
        <div class="panel-heading">
          <span class="panel-title">热点题材 · 封板资金</span>
          <span class="panel-hint">点击板块展开个股明细</span>
        </div>
      </div>

      <div v-if="hotSectors.length" class="theme-list">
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
            <div class="stock-detail-box">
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
                    <a :href="getEastMoneyUrl(stock.code)" target="_blank" class="stock-link" @click.stop style="text-decoration: none; color: inherit; display: flex; flex-direction: column; gap: 3px;">
                      <span class="stock-name">{{ stock.name }}</span>
                      <span>{{ stock.code }}</span>
                    </a>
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
          </div>
        </article>
      </div>
      <div v-else class="empty-band">当前日期暂无封板资金数据</div>
    </section>

    <section class="content-panel rotation-panel">
      <div class="panel-header rotation-head">
        <div class="panel-heading">
          <span class="panel-title">10日题材资金轮动</span>
          <span class="panel-hint">单击高亮板块 · 双击查看个股 · 红入绿出（亿元）</span>
        </div>
      </div>

      <div v-if="rotationDays.length" class="rotation-list">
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
      <div v-else class="empty-band">暂无轮动数据</div>
    </section>
  </div>
</template>

<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useAutoRefresh } from '@/composables/useAutoRefresh'
import { ElMessage } from 'element-plus'
import { getLimitBoardData } from '@/api/limitBoard'
import { getHotSectors, getSectorDates } from '@/api/hotSectors'
import { getNewsLimitStocks } from '@/api/newsIntel'
import { getAllPopularityRank } from '@/api/popularity'
import {
  Calendar,
  Refresh,
} from '@element-plus/icons-vue'

import { getLatestDate } from '@/utils/dateDefaults'
import { getEastMoneyUrl } from '@/utils/stockUtils'

const selectedDate = ref(getLatestDate())
const expandedSector = ref('pc')
const selectedTheme = ref('')

const summaryLoading = ref(false)
const sectorCount = ref(0)
const limitUpCount = ref(0)
const sealTotal = ref(0)
const mainNetTotal = ref(0)

const summaryCards = computed(() => [
  { label: '板块数', value: summaryLoading.value ? '--' : String(sectorCount.value), decor: 'bg-purple' },
  { label: '涨停股数', value: summaryLoading.value ? '--' : String(limitUpCount.value), decor: 'bg-coral' },
  { label: '封板资金总额', value: summaryLoading.value ? '--' : `${sealTotal.value.toFixed(2)}亿`, decor: 'bg-pink' },
  { label: '主力净额总计', value: summaryLoading.value ? '--' : `${mainNetTotal.value.toFixed(2)}亿`, decor: 'bg-blue' },
])

const hotSectors = ref([])

function formatSealAmount(yuan) {
  if (!yuan) return '--'
  const yi = yuan / 1e8
  if (yi >= 0.01) return `${yi.toFixed(2)}亿`
  const wan = yuan / 1e4
  return `${wan.toFixed(0)}万`
}

async function loadAllData(date, force = false, silent = false) {
  if (!silent) summaryLoading.value = true
  const tradeDate = date || selectedDate.value
  try {
    const [limitRes, sectorsRes, limitStocksRes, popularityRes] = await Promise.all([
      getLimitBoardData({ trade_date: tradeDate, force_refresh: force }),
      getHotSectors({ trade_date: tradeDate, limit: 600, refresh: force }),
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
    if (!silent) ElMessage.warning('获取数据失败')
  } finally {
    if (!silent) summaryLoading.value = false
  }
}

async function loadRotationData() {
  try {
    const datesRes = await getSectorDates()
    const dates = Array.isArray(datesRes?.data) ? datesRes.data : []
    if (!dates.length) { rotationDays.value = []; return }

    const targetDates = dates.slice(0, 10)

    const results = await Promise.allSettled(
      targetDates.map(d => getHotSectors({ trade_date: d, limit: 600 }))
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
  await loadAllData(null, true, false)
  ElMessage.success('已从本地数据库刷新数据')
}

// 接入全局自动刷新调度器 (受顶栏心跳纳管，切走自动注销)
useAutoRefresh('CapitalSealFund', (silent = true) => loadAllData(null, false, silent))
</script>

<style scoped lang="scss">
.seal-fund-page {
  min-height: 100%;
  padding: 24px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
}

/* ====== 页面头部 / 汇总 / 内容 — 最大单位蓝色外框 ====== */
.page-header,
.overview-panel,
.content-panel {
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow:
    0 0 0 1px rgba(59, 113, 255, 0.12),
    0 2px 14px rgba(59, 113, 255, 0.1);
}

.page-header {
  margin-bottom: 20px;
}

.page-header-inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  flex-wrap: wrap;
  gap: 12px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
}

.page-title {
  margin: 0;
  font-size: var(--dash-card-title);
  font-weight: 700;
  color: var(--text-color-primary);
  letter-spacing: 0.5px;
}

.page-subtitle {
  font-size: var(--dash-content);
  color: var(--dash-text-sub);
  padding-left: 12px;
  border-left: 2px solid var(--dash-grid-divider);
}

.header-right {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 10px;
  flex-wrap: wrap;
  margin-left: auto;
}

.ctrl-label {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  white-space: nowrap;
}

.seal-date-picker {
  width: 168px;
}

.seal-date-picker :deep(.el-input__wrapper) {
  background-color: var(--dash-box-bg);
  box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
}

.seal-date-picker :deep(.el-input__inner),
.seal-date-picker :deep(input) {
  color: var(--dash-text-label) !important;
  font-size: var(--dash-content);
  font-weight: 600;
}

.seal-date-picker :deep(.el-input__prefix),
.seal-date-picker :deep(.el-input__suffix) {
  color: var(--dash-link);
}

.header-refresh {
  display: inline-grid;
  place-items: center;
  width: 32px;
  height: 32px;
  border-radius: 50%;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  color: var(--dash-link);
  cursor: pointer;
  transition: transform 0.3s;
}

.header-refresh:disabled {
  cursor: not-allowed;
  opacity: 0.7;
}

.header-refresh.loading .el-icon {
  animation: spin-refresh 0.8s linear infinite;
}

@keyframes spin-refresh {
  to { transform: rotate(360deg); }
}

/* ====== 顶部汇总看板 ====== */
.overview-panel {
  margin-bottom: 20px;
}

.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.summary-cell {
  position: relative;
  min-height: 120px;
  padding: 18px 22px;
  overflow: hidden;
}

.summary-cell:not(:last-child)::after {
  content: '';
  position: absolute;
  top: 12px;
  right: 0;
  bottom: 12px;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
  z-index: 2;
}

.card-decor {
  position: absolute;
  top: 0;
  right: 0;
  width: 120px;
  height: 32px;
  clip-path: polygon(0 0, 100% 0, 100% 100%, 24px 100%);

  &.bg-purple { background: linear-gradient(90deg, #a78bfa 0%, #806af5 100%); }
  &.bg-coral { background: linear-gradient(90deg, #ffc286 0%, #fb837e 100%); }
  &.bg-pink { background: linear-gradient(90deg, #ff86a2 0%, #ef6cc0 100%); }
  &.bg-blue { background: linear-gradient(90deg, #9ec3fb 0%, #6396e6 100%); }
}

.summary-content {
  display: flex;
  flex-direction: column;
  justify-content: center;
  height: 100%;
  position: relative;
  z-index: 1;
}

.summary-label {
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  margin-bottom: 10px;
}

.summary-value {
  color: var(--dash-number);
  font-size: var(--dash-number-stat);
  font-weight: 800;
  line-height: 1;
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
}

/* ====== 内容面板 ====== */
.content-panel {
  margin-bottom: 20px;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  padding: 14px 20px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.panel-heading {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  min-width: 0;
}

.panel-title {
  font-size: var(--dash-card-title);
  font-weight: 600;
  color: var(--text-color-primary);
}

.panel-hint {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-sub);
  padding-left: 10px;
  border-left: 2px solid var(--dash-grid-border);
}

.empty-band {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 120px;
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
}

/* ====== 热点题材列表（板块间渐变分割线） ====== */
.theme-list {
  display: flex;
  flex-direction: column;
}

.sector-block {
  background: transparent;

  &:not(:last-child) {
    border-bottom: 3px solid transparent;
    border-image: var(--dash-grid-h-line) 1;
  }
}

.sector-block.expanded .sector-summary {
  background: var(--dash-box-hover);
  border-bottom: 3px solid transparent;
  border-image: var(--dash-grid-h-line) 1;
}

.sector-summary {
  display: grid;
  grid-template-columns: minmax(280px, 1fr) auto 28px;
  gap: 16px;
  align-items: center;
  min-height: 64px;
  padding: 12px 20px 12px 24px;
  cursor: pointer;
  transition: background 0.15s ease;

  &:hover {
    background: var(--dash-box-hover);
  }
}

.sector-name-line {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.sector-name-line strong {
  font-size: var(--dash-content);
  font-weight: 700;
  color: var(--dash-text-label);
}

.sector-name-line span {
  height: 22px;
  padding: 0 10px;
  border-radius: 11px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
  line-height: 20px;
}

.sector-info p {
  margin: 6px 0 0;
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
  line-height: 1.4;
  word-break: keep-all;
  overflow-wrap: anywhere;
}

.sector-metrics {
  position: relative;
  display: grid;
  grid-template-columns: repeat(3, 112px);
  gap: 8px;
  padding-left: 16px;
}

.sector-metrics::before {
  content: '';
  position: absolute;
  left: 0;
  top: 4px;
  bottom: 4px;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
}

.sector-metrics div {
  height: 48px;
  border-radius: 8px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
}

.sector-metrics span {
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
}

.sector-metrics strong {
  color: var(--dash-link);
  font-size: var(--dash-content-sm);
  font-weight: 700;
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
}

.fold-arrow {
  width: 0;
  height: 0;
  border-left: 9px solid transparent;
  border-right: 9px solid transparent;
  border-top: 12px solid var(--dash-text-sub);
  transition: transform 0.2s ease;
  justify-self: end;
}

.fold-arrow.open {
  transform: rotate(180deg);
}

.stock-detail {
  padding: 12px 20px 16px 24px;
  background: var(--dash-box-bg);
  border-top: 3px solid transparent;
  border-image: var(--dash-grid-h-line) 1;
}

.stock-detail-box {
  border: 1px solid var(--dash-grid-border);
  border-radius: 6px;
  overflow: hidden;
  background: var(--card-bg-color);
}

.stock-detail table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
}

.stock-detail th {
  height: 42px;
  background: var(--dash-box-bg);
  color: var(--dash-text-label);
  font-size: var(--dash-content);
  font-weight: 700;
  text-align: left;
  border-bottom: 2px solid var(--dash-grid-border-accent);
}

.stock-detail td {
  height: 44px;
  border-top: 1px solid var(--dash-grid-border);
  color: var(--dash-text-label);
  font-size: var(--dash-content);
}

.stock-detail th,
.stock-detail td {
  padding: 0 12px;
}

.stock-name {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.stock-name strong {
  font-weight: 700;
  font-size: var(--dash-content);
  color: var(--dash-text-label);
}

.stock-name span {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-code);
}

.time-badge {
  display: inline-flex;
  align-items: center;
  height: 26px;
  padding: 0 12px;
  border-radius: 6px;
  background: var(--dash-box-bg);
  border: 1px solid var(--dash-grid-border);
  color: var(--dash-link);
  font-size: var(--dash-content-sm);
}

.limit-badge {
  display: inline-flex;
  align-items: center;
  height: 26px;
  padding: 0 12px;
  border-radius: 4px;
  background: #ff741d;
  color: #fff;
  font-size: var(--dash-content-sm);
  font-weight: 700;
}

.rise {
  color: #f01836;
}

/* ====== 10日轮动（日行之间渐变分割线） ====== */
.rotation-list {
  display: flex;
  flex-direction: column;
}

.day-row {
  display: grid;
  grid-template-columns: 168px 1fr 72px;
  align-items: start;
  gap: 16px;
  min-height: 0;
  padding: 16px 20px;
  background: transparent;

  &:not(:last-child) {
    border-bottom: 3px solid transparent;
    border-image: var(--dash-grid-h-line) 1;
  }
}

.day-meta {
  position: relative;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  padding-right: 16px;
  color: var(--dash-link);
}

.day-meta::after {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
}

.day-meta .el-icon {
  color: var(--dash-link);
  font-size: 18px;
}

.day-meta strong {
  font-size: var(--dash-content);
  font-weight: 700;
  color: var(--dash-text-label);
}

.day-meta span {
  font-size: var(--dash-content);
  color: var(--dash-text-sub);
}

.day-meta em {
  flex: 0 0 auto;
  min-width: 48px;
  height: 24px;
  padding: 0 10px;
  border-radius: 4px;
  background: #e00022;
  color: #fff;
  font-size: var(--dash-content-sm);
  font-style: normal;
  line-height: 24px;
  text-align: center;
}

.rotation-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.rotation-tag {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  min-width: 0;
  max-width: 100%;
  min-height: 40px;
  padding: 8px 12px;
  border: 1px solid var(--dash-grid-border);
  border-radius: 8px;
  background: var(--dash-box-bg);
  color: var(--dash-text-label);
  cursor: pointer;
  transition: all 0.16s ease;
}

.rotation-tag .tag-name {
  font-weight: 700;
  font-size: var(--dash-content);
  white-space: normal;
  word-break: keep-all;
}

.rotation-tag .tag-money {
  font-size: var(--dash-content);
  white-space: nowrap;
  font-family: 'DIN', 'Helvetica Neue', Arial, sans-serif;
}

.rotation-tag.inflow .tag-money {
  color: #e52338;
}

.rotation-tag.outflow .tag-money {
  color: #16875f;
}

.rotation-tag.active {
  border-color: #ff741d;
  background: rgba(255, 116, 29, 0.12);
  box-shadow: 0 0 0 1px rgba(255, 116, 29, 0.15);
}

.rotation-tag.active .tag-name,
.rotation-tag.active .tag-money {
  color: #b95500;
}

.day-total {
  color: var(--dash-text-sub);
  font-size: var(--dash-content);
  text-align: right;
  padding-top: 4px;
  font-weight: 600;
}

@media (max-width: 1400px) {
  .summary-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .summary-cell:nth-child(2)::after {
    display: none;
  }

  .sector-summary {
    grid-template-columns: 1fr 28px;
  }

  .sector-metrics {
    grid-column: 1 / -1;
    grid-template-columns: repeat(3, minmax(100px, 1fr));
    padding-left: 0;
  }

  .sector-metrics::before {
    display: none;
  }
}

@media (max-width: 900px) {
  .seal-fund-page {
    padding: 12px;
  }

  .summary-grid {
    grid-template-columns: 1fr;
  }

  .summary-cell::after {
    display: none;
  }

  .sector-summary {
    grid-template-columns: 1fr 24px;
    padding: 12px 16px;
  }

  .theme-list,
  .rotation-list {
    padding: 0;
  }

  .day-row {
    grid-template-columns: 1fr;
    gap: 12px;
  }

  .day-meta::after {
    display: none;
  }

  .day-meta {
    padding-right: 0;
    padding-bottom: 10px;
    border-bottom: 3px solid transparent;
    border-image: var(--dash-grid-h-line) 1;
  }

  .day-total {
    text-align: left;
  }

  .panel-heading {
    flex-direction: column;
    align-items: flex-start;
  }

  .panel-hint {
    padding-left: 0;
    border-left: none;
  }
}
</style>

