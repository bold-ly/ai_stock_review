<template>
  <div class="news-intel-page">
    <header class="page-header">
      <div class="page-header-inner">
        <div class="header-left">
          <h1 class="page-title">新闻情报站</h1>
          <span class="page-subtitle">潜伏新闻 · 概念热点 · 涨停追踪</span>
        </div>
        <div class="header-right">
          <span class="search-date-label">搜索日期</span>
          <el-date-picker
            v-model="searchDate"
            type="date"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            placeholder="选择日期"
            size="small"
            :clearable="false"
            class="intel-date-picker"
            @change="handleSearchDateChange"
          />
          <button
            class="header-refresh"
            :class="{ loading: isRefreshing }"
            :disabled="isRefreshing"
            aria-label="刷新全部数据"
            @click="refreshAll"
          >
            <el-icon><Refresh /></el-icon>
          </button>
        </div>
      </div>
    </header>

    <main class="intel-layout-panel">
      <div class="intel-left-col">
        <section class="stealth-section">
          <div class="panel-header">
            <span class="panel-title">潜伏新闻</span>
            <div class="panel-actions">
              <button
                class="panel-refresh"
                :class="{ loading: loading.potential }"
                :disabled="loading.potential"
                aria-label="刷新潜伏新闻"
                @click="refreshPotentialData"
              >
                <el-icon><Refresh /></el-icon>
              </button>
            </div>
          </div>

          <div v-if="pageData.potentialNews.length" class="stealth-grid-inner">
            <article v-for="item in pageData.potentialNews" :key="item.id" class="stealth-card">
              <div class="stealth-meta">
                <span class="meta-date">{{ item.date }}</span>
                <strong :class="item.theme">{{ item.tag }}</strong>
              </div>
              <h2 class="stealth-title">{{ item.title }}</h2>
              <div class="lead-line">
                <span class="dot"></span>
                <span>龙头个股</span>
              </div>
              <div class="stock-chip-row">
                <a href="javascript:void(0)" v-for="stock in item.stocks" :key="stock.code" class="stock-chip stock-link" @click.prevent.stop="openStockDiagnosis?.(stock.code, stock.name)" style="text-decoration: none; cursor: pointer;">
                  <span>{{ stock.name }}</span>
                  <small>{{ stock.code }}</small>
                  <b>{{ stock.change }}</b>
                </a>
              </div>
            </article>
          </div>
          <div v-else class="empty-band">暂无潜伏新闻数据</div>
        </section>

        <section class="concept-section">
          <div class="panel-header">
            <div class="panel-heading">
              <span class="panel-title">每日新闻概念</span>
              <span class="panel-hint">共 {{ pageData.conceptNews.length }} 条 · 双击内容展开大屏</span>
            </div>
            <div class="panel-actions">
              <button
                class="panel-refresh"
                :class="{ loading: loading.news }"
                :disabled="loading.news"
                aria-label="刷新新闻概念"
                @click="refreshNewsData"
              >
                <el-icon><Refresh /></el-icon>
              </button>
            </div>
          </div>

          <div v-if="displayedConceptNews.length" class="news-list">
            <article
              v-for="(news, index) in displayedConceptNews"
              :key="news.id"
              class="news-row"
              tabindex="0"
              @dblclick="openNews(news)"
              @keydown.enter="openNews(news)"
            >
              <span class="news-index">{{ index + 1 }}</span>
              <div class="news-main">
                <div class="news-row-head">
                  <strong>{{ news.title }}</strong>
                  <time>{{ news.date }}</time>
                </div>
                <div class="tag-line">
                  <span v-for="tag in news.tags" :key="tag">#{{ tag }}</span>
                </div>
                <p>{{ news.summary }}</p>
              </div>
            </article>
          </div>
          <div v-else class="empty-panel compact">暂无真实新闻数据，请选择已有新闻日期后刷新</div>
        </section>
      </div>

      <section class="limit-section">
        <div class="panel-header">
          <div class="panel-heading">
            <span class="panel-title">每日新闻涨停个股</span>
            <span class="panel-hint">共 {{ limitStockCount }} 只 · {{ filteredLimitGroups.length }} 个题材板块</span>
          </div>
          <div class="panel-actions">
            <el-input
              v-model="groupSearchKeyword"
              placeholder="搜索板块/个股..."
              size="small"
              clearable
              :prefix-icon="Search"
              class="group-search-input"
            />
            <button
              class="panel-refresh"
              :class="{ loading: loading.limit }"
              :disabled="loading.limit"
              aria-label="刷新涨停个股"
              @click="refreshLimitData"
            >
              <el-icon><Refresh /></el-icon>
            </button>
          </div>
        </div>

        <div v-if="filteredLimitGroups.length" class="limit-groups">
          <article
            v-for="group in filteredLimitGroups"
            :key="group.id"
            class="limit-group"
            :class="{ 'is-expanded': expandedGroups.includes(group.id) }"
          >
            <button class="group-head" @click="toggleGroup(group.id)">
              <span>{{ group.name }}</span>
              <small>{{ group.stocks.length }}个股</small>
              <el-icon>
                <ArrowUp v-if="expandedGroups.includes(group.id)" />
                <ArrowDown v-else />
              </el-icon>
            </button>

            <div v-if="expandedGroups.includes(group.id)" class="limit-table-wrap">
              <table class="limit-table">
                <thead>
                  <tr>
                    <th>股票</th>
                    <th>最新价</th>
                    <th>首板时间</th>
                    <th>连板记录</th>
                    <th>封单资金</th>
                    <th>换手率</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="stock in group.stocks" :key="`${group.id}-${stock.code}`">
                    <td>
                      <a href="javascript:void(0)" class="stock-name-cell stock-link" @click.prevent.stop="openStockDiagnosis?.(stock.code, stock.name)" style="text-decoration: none; cursor: pointer;">
                        <strong>{{ stock.name }}</strong>
                        <small>{{ stock.code }}</small>
                      </a>
                    </td>
                    <td class="text-center font-price"><span class="price-val">{{ stock.latestPrice }}</span></td>
                    <td class="text-center"><span class="time-pill">{{ stock.firstTime }}</span></td>
                    <td class="text-center"><span class="record-pill">{{ formatBoardCount(stock.boardCount) }}</span></td>
                    <td class="text-center font-seal"><span class="seal-val">{{ stock.sealAmount }}</span></td>
                    <td class="text-center font-turnover">{{ stock.turnover }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </article>
        </div>
        <div v-else class="empty-panel">暂无真实涨停个股数据</div>
      </section>
    </main>

    <div v-if="activeNews" class="news-modal-mask" @click="closeNews">
      <article class="news-modal" @click.stop>
        <header class="modal-head">
          <h2>{{ activeNews.title }}</h2>
          <button class="modal-close" aria-label="关闭" @click="closeNews">
            <el-icon><Close /></el-icon>
          </button>
        </header>
        <div class="modal-tools">
          <button @click="decreaseFont">A-</button>
          <button @click="increaseFont">A+</button>
        </div>
        <div class="modal-body" :style="{ fontSize: `${modalFontSize}px` }">
          <p v-for="paragraph in activeNews.content" :key="paragraph">{{ paragraph }}</p>
        </div>
      </article>
    </div>

    <div v-if="activeLimitLogic" class="news-modal-mask" @click="closeLimitLogic">
      <article class="news-modal logic-modal" @click.stop>
        <header class="modal-head">
          <div class="logic-modal-heading">
            <h2>涨停逻辑</h2>
            <p>{{ activeLimitLogic.name }} {{ activeLimitLogic.code }}<span v-if="activeLimitLogic.date"> | {{ activeLimitLogic.date }}</span></p>
          </div>
          <button class="modal-close" aria-label="关闭" @click="closeLimitLogic">
            <el-icon><Close /></el-icon>
          </button>
        </header>
        <div class="logic-modal-body">
          <p>{{ activeLimitLogic.logic }}</p>
        </div>
      </article>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, inject } from 'vue'

const openStockDiagnosis = inject('openStockDiagnosis', null)
import { ElMessage } from 'element-plus'
import { ArrowDown, ArrowUp, Close, Refresh, Search } from '@element-plus/icons-vue'
import { getNewsIntelList, getNewsLimitStocks, getNewsPotential } from '@/api/newsIntel'

import { getLatestDate } from '@/utils/dateDefaults'

const searchDate = ref(getLatestDate())
const activeNews = ref(null)
const activeLimitLogic = ref(null)
const modalFontSize = ref(15)
const expandedGroups = ref([])
const loading = reactive({
  potential: false,
  news: false,
  limit: false,
})

const pageData = reactive({
  potentialNews: [],
  conceptNews: [],
  limitGroups: [],
})

const groupSearchKeyword = ref('')
const filteredLimitGroups = computed(() => {
  const kw = groupSearchKeyword.value.trim().toLowerCase()
  if (!kw) return pageData.limitGroups
  return pageData.limitGroups.filter(g =>
    g.name.toLowerCase().includes(kw) ||
    g.stocks.some(s => s.name.toLowerCase().includes(kw) || s.code.includes(kw))
  )
})
const limitStockCount = computed(() => pageData.limitGroups.reduce((total, group) => total + group.stocks.length, 0))
const displayedConceptNews = computed(() => pageData.conceptNews)
const isRefreshing = computed(() => loading.potential || loading.news || loading.limit)

function sentimentText(sentiment) {
  const map = {
    positive: '积极',
    neutral: '中性',
    negative: '消极',
  }
  return map[sentiment] || '中性'
}

function splitNewsContent(content, title) {
  const text = String(content || '').trim()
  if (!text) return [title || '暂无新闻正文']
  return text
    .split(/\n+/)
    .map(item => item.trim())
    .filter(Boolean)
}

function buildNewsSummary(item) {
  const text = String(item.content || item.title || '').replace(/\s+/g, ' ').trim()
  if (!text) return '暂无新闻摘要'
  return text.length > 88 ? `${text.slice(0, 88)}...` : text
}

function buildNewsTags(item) {
  const tags = []
  if (item.source) tags.push(item.source)
  if (item.sentiment) tags.push(sentimentText(item.sentiment))
  return tags.length ? tags : ['新闻']
}

function getNewsDate(item) {
  const publishTime = item.publishTime || item.publish_time || ''
  if (publishTime && publishTime.length >= 10) return publishTime.slice(0, 10)
  return searchDate.value || ''
}

function normalizeNewsListPayload(payload) {
  const list = Array.isArray(payload) ? payload : []
  return list
    .filter(item => item && item.title)
    .map((item, index) => ({
      id: `${item.publishTime || item.publish_time || 'news'}-${index}`,
      date: getNewsDate(item),
      title: item.title || '未命名新闻',
      tags: buildNewsTags(item),
      summary: buildNewsSummary(item),
      content: splitNewsContent(item.content, item.title),
      source: item.source || '',
      publishTime: item.publishTime || item.publish_time || '',
      url: item.url || '',
      sentiment: item.sentiment || 'neutral',
      sentimentScore: item.sentimentScore ?? item.sentiment_score ?? 0,
    }))
}

function normalizePotentialPayload(payload) {
  const list = Array.isArray(payload) ? payload : []
  return list
    .filter(item => item && item.title)
    .map((item, index) => ({
      id: item.id || `potential-${index}`,
      date: item.date || searchDate.value || '',
      tag: item.tag || '新闻',
      theme: item.theme || (index % 2 === 0 ? 'blue' : 'purple'),
      title: item.title,
      stocks: Array.isArray(item.stocks) ? item.stocks : [],
    }))
}

function formatLimitTime(timeStr) {
  if (!timeStr || timeStr === '--') return '--'
  const s = String(timeStr).trim()
  if (s.length === 6 && /^\d{6}$/.test(s)) {
    return `${s.slice(0, 2)}:${s.slice(2, 4)}:${s.slice(4, 6)}`
  }
  return s
}

function formatSealAmount(val) {
  const num = Number(val || 0)
  if (!num || num <= 0) return '--'
  if (num >= 1e8) {
    return (num / 1e8).toFixed(2) + '亿'
  } else if (num >= 1e4) {
    return (num / 1e4).toFixed(0) + '万'
  }
  return num.toLocaleString() + '元'
}

function formatStockPrice(price) {
  const p = Number(price || 0)
  return p > 0 ? p.toFixed(2) : '--'
}

function normalizeLimitGroupsPayload(payload) {
  const groups = Array.isArray(payload?.groups) ? payload.groups : []
  return groups
    .filter(group => group && Array.isArray(group.stocks) && group.stocks.length)
    .map((group, groupIndex) => ({
      id: group.id || `limit-group-${groupIndex}`,
      name: group.name || '涨停个股',
      stocks: group.stocks
        .filter(stock => stock && stock.name && stock.code)
        .map(stock => {
          const boardCount = Number(stock.boardCount ?? stock.board_count ?? 0) || 0
          const openTimes = Number(stock.openTimes ?? stock.open_times ?? 0) || 0
          const rawFirstTime = stock.firstTime || stock.first_limit_time || '--'
          const rawSeal = stock.sealAmount ?? stock.seal_amount ?? 0
          const rawPrice = stock.latestPrice ?? stock.latest_price ?? 0

          return {
            date: stock.date || payload?.tradeDate || searchDate.value || '',
            name: stock.name,
            code: stock.code,
            latestPrice: formatStockPrice(rawPrice),
            firstTime: formatLimitTime(rawFirstTime),
            sealAmount: formatSealAmount(rawSeal),
            bombed: openTimes > 0,
            openTimes,
            boardCount,
            record: formatBoardCount(boardCount),
            turnover: stock.turnover || '--',
            logic: normalizeLimitLogic(stock.logic),
          }
        }),
    }))
    .filter(group => group.stocks.length)
}

function normalizeLimitLogic(logic) {
  const text = String(logic || '').replace(/\s+/g, ' ').trim()
  return text || '暂无涨停逻辑'
}

async function loadPotentialData() {
  if (loading.potential) return false
  loading.potential = true
  try {
    const params = {
      limit: 2,
      stocks_per_news: 3,
    }
    if (searchDate.value) params.trade_date = searchDate.value

    const payload = await getNewsPotential(params)
    const potentialNews = normalizePotentialPayload(payload)
    pageData.potentialNews = potentialNews
    return potentialNews.length > 0
  } catch (error) {
    console.debug('[news potential fallback]', error?.message || error)
    pageData.potentialNews = []
    return false
  } finally {
    loading.potential = false
  }
}

async function loadNewsData() {
  if (loading.news) return false
  loading.news = true
  try {
    const params = {}
    if (searchDate.value) params.trade_date = searchDate.value

    const payload = await getNewsIntelList(params)
    const newsList = normalizeNewsListPayload(payload)

    pageData.conceptNews = newsList
    if (!newsList.length) return false

    if (newsList[0]?.date) searchDate.value = newsList[0].date
    return true
  } catch (error) {
    console.debug('[news intel fallback]', error?.message || error)
    return false
  } finally {
    loading.news = false
  }
}

async function loadLimitData(forceRefresh = false) {
  if (loading.limit) return false
  loading.limit = true
  try {
    const params = {
      group_limit: 8,
      stock_limit: 50,
      refresh: forceRefresh,
    }
    if (searchDate.value) params.trade_date = searchDate.value

    const payload = await getNewsLimitStocks(params)
    const limitGroups = normalizeLimitGroupsPayload(payload)
    pageData.limitGroups = limitGroups
    expandedGroups.value = []
    return limitGroups.length > 0
  } catch (error) {
    console.debug('[news limit stocks fallback]', error?.message || error)
    pageData.limitGroups = []
    expandedGroups.value = []
    return false
  } finally {
    loading.limit = false
  }
}

async function refreshAll() {
  await Promise.all([
    loadPotentialData(),
    loadNewsData(),
    loadLimitData(true),
  ])
}

function handleSearchDateChange() {
  refreshAll()
}

async function refreshNewsData() {
  const loaded = await loadNewsData()
  if (loaded) {
    ElMessage.success('真实新闻数据已刷新')
  } else {
    ElMessage.warning('暂无真实新闻数据')
  }
}

async function refreshPotentialData() {
  const loaded = await loadPotentialData()
  if (loaded) {
    ElMessage.success('潜伏新闻已刷新')
  } else {
    ElMessage.warning('暂无潜伏新闻数据')
  }
}

async function refreshLimitData() {
  const loaded = await loadLimitData(true)
  if (loaded) {
    ElMessage.success('真实涨停个股数据已刷新')
  } else {
    ElMessage.warning('暂无真实涨停个股数据')
  }
}

function openNews(news) {
  activeNews.value = news
  modalFontSize.value = 15
}

function closeNews() {
  activeNews.value = null
}

function openLimitLogic(stock) {
  activeLimitLogic.value = {
    name: stock?.name || '未知个股',
    code: stock?.code || '',
    date: stock?.date || '',
    logic: normalizeLimitLogic(stock?.logic),
  }
}

function closeLimitLogic() {
  activeLimitLogic.value = null
}

function increaseFont() {
  modalFontSize.value = Math.min(19, modalFontSize.value + 1)
}

function decreaseFont() {
  modalFontSize.value = Math.max(13, modalFontSize.value - 1)
}

function formatOpenTimes(openTimes) {
  const times = Number(openTimes || 0)
  return times > 0 ? `${times}次` : '0次'
}

function formatBoardCount(boardCount) {
  const count = Number(boardCount || 0)
  return count > 0 ? `${count}板` : '--'
}

function toggleGroup(id) {
  if (expandedGroups.value.includes(id)) {
    expandedGroups.value = expandedGroups.value.filter(item => item !== id)
  } else {
    expandedGroups.value = [...expandedGroups.value, id]
  }
}

onMounted(() => {
  loadPotentialData()
  loadNewsData()
  loadLimitData()
})
</script>

<style scoped>
.news-intel-page {
  min-height: 100%;
  padding: 24px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
}

/* ====== 页面头部 ====== */
.page-header {
  margin-bottom: 20px;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  background: var(--card-bg-color);
  box-shadow: 0 2px 12px rgba(59, 113, 255, 0.08);
  overflow: hidden;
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

.search-date-label {
  font-size: var(--dash-content-sm);
  color: var(--dash-text-label);
  white-space: nowrap;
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

/* ====== 页面自适应与左右双栏独立滚动主布局 ====== */
.news-intel-page {
  flex: 1;
  min-height: 0;
  height: 100%;
  box-sizing: border-box;
  padding: 16px 20px 20px;
  background: var(--page-bg-color);
  color: var(--text-color-primary);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.page-header {
  flex-shrink: 0;
  margin-bottom: 14px;
}

.intel-layout-panel {
  flex: 1;
  min-height: 0;
  height: 100%;
  display: grid;
  grid-template-columns: 1.05fr 0.95fr;
  gap: 0;
  align-items: stretch;
  border: 3px solid var(--dash-grid-border-accent);
  border-radius: 8px;
  overflow: hidden;
  background: var(--card-bg-color);
  box-shadow: 0 2px 12px rgba(59, 113, 255, 0.08);
}

.intel-left-col {
  position: relative;
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  height: 100%;
  overflow: hidden;
}

.intel-left-col::after {
  content: '';
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 3px;
  background: var(--dash-grid-v-line);
  border-radius: 2px;
  pointer-events: none;
  z-index: 2;
}

.stealth-section {
  flex-shrink: 0;
}

.concept-section {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  height: 100%;
  overflow: hidden;
  border-top: 3px solid transparent;
  border-image: var(--dash-grid-h-line) 1;
}

.news-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.limit-section {
  display: flex;
  flex-direction: column;
  min-width: 0;
  min-height: 0;
  height: 100%;
  overflow: hidden;
}

.limit-groups {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 0;
  padding: 4px 12px 10px;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.group-search-input {
  width: 175px;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 14px 20px;
  gap: 12px;
  flex-wrap: wrap;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.panel-heading {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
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

.panel-actions {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-shrink: 0;
}

.intel-date-picker {
  width: 168px;
}

.intel-date-picker.mini {
  width: 156px;
}

.intel-date-picker :deep(.el-input__wrapper) {
  background-color: var(--dash-box-bg);
  box-shadow: 0 0 0 1px var(--dash-grid-border) inset;
}

.intel-date-picker :deep(.el-input__inner),
.intel-date-picker :deep(input) {
  color: var(--dash-text-label) !important;
  font-size: var(--dash-content);
  font-weight: 600;
}

.intel-date-picker :deep(.el-input__inner::placeholder),
.intel-date-picker :deep(input::placeholder) {
  color: var(--dash-text-sub) !important;
  opacity: 1;
}

.intel-date-picker :deep(.el-input__prefix),
.intel-date-picker :deep(.el-input__suffix) {
  color: var(--dash-link);
}

.panel-refresh,
.header-refresh,
.modal-close {
  display: inline-grid;
  place-items: center;
  border: 1px solid var(--dash-grid-border);
  background: var(--dash-box-bg);
  color: var(--dash-link);
  cursor: pointer;
  transition: transform 0.3s;
}

.panel-refresh {
  width: 32px;
  height: 32px;
  border-radius: 50%;
}

.panel-refresh:disabled {
  cursor: not-allowed;
  opacity: 0.7;
}

.panel-refresh.loading .el-icon {
  animation: spin-refresh 0.8s linear infinite;
}

@keyframes spin-refresh {
  to { transform: rotate(360deg); }
}

.stealth-grid-inner {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 20px;
}

.stealth-card {
  position: relative;
  min-height: 158px;
  padding: 20px;
  background: var(--card-bg-color, var(--el-bg-color-overlay));
  border-radius: 8px;
  border: 1px solid var(--border-color-light, var(--el-border-color-light));
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.stealth-card:hover {
  border-color: var(--el-color-primary-light-5);
  box-shadow: var(--el-box-shadow-light);
  transform: translateY(-2px);
}

.empty-band,
.empty-panel {
  display: grid;
  place-items: center;
  color: var(--dash-text-sub);
  font-size: var(--dash-content);
}

.empty-band {
  min-height: 140px;
  padding: 24px;
}

.empty-panel {
  min-height: 280px;
  padding: 24px;
  flex: 1;
}

.empty-panel.compact {
  min-height: 200px;
}

.stealth-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
  font-size: var(--dash-content-sm);
}

.meta-date {
  color: var(--dash-text-code);
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.stealth-meta strong {
  min-width: 88px;
  height: 28px;
  padding: 0 14px;
  border-radius: 4px;
  background: var(--el-color-primary-light-9, #ecf5ff);
  color: var(--el-color-primary, #409eff);
  font-size: var(--dash-content-sm);
  line-height: 28px;
  text-align: center;
}

.stealth-meta .purple {
  background: var(--el-color-warning-light-9, #fdf6ec);
  color: var(--el-color-warning, #e6a23c);
}

.stealth-title {
  min-height: 44px;
  margin: 0 0 8px;
  color: var(--text-color-primary);
  font-size: var(--dash-label);
  font-weight: 600;
  line-height: 1.5;
}

.lead-line {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-bottom: 6px;
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
}

.lead-line .dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--dash-link);
}

.stock-chip-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
}

.stock-chip {
  padding: 12px 8px;
  display: grid;
  place-items: center;
  border-radius: 6px;
  background: var(--news-intel-chip-bg, var(--el-fill-color-light));
  color: var(--dash-link);
  font-size: var(--dash-content-sm);
  border: 1px solid var(--border-color-light, var(--el-border-color-light));
}

.stock-chip small {
  margin-left: 5px;
  color: var(--dash-text-code);
  font-size: var(--dash-content-sm);
}

.stock-chip b {
  color: #ff2548;
  font-weight: 600;
}

.news-list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
}

.news-row {
  position: relative;
  display: grid;
  grid-template-columns: 28px 1fr;
  gap: 16px;
  min-height: 94px;
  padding: 14px 20px;
  cursor: pointer;
  transition: background 0.16s ease;
}

.news-row:not(:last-child)::after {
  content: '';
  position: absolute;
  left: 16px;
  right: 16px;
  bottom: 0;
  height: 3px;
  background: var(--dash-grid-h-line);
  border-radius: 2px;
  pointer-events: none;
}

.news-row:hover,
.news-row:focus-visible {
  background: var(--news-intel-row-hover);
  outline: none;
}

.news-index {
  align-self: center;
  color: var(--dash-link);
  font-size: var(--dash-content);
  font-weight: 700;
  text-align: center;
}

.news-row-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}

.news-row-head strong {
  color: var(--text-color-primary);
  font-size: var(--dash-label);
  font-weight: 600;
}

.news-row-head time {
  flex: 0 0 auto;
  color: var(--dash-text-code);
  font-size: var(--dash-content-sm);
}

.tag-line {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 8px 0;
}

.tag-line span {
  height: 22px;
  padding: 0 8px;
  border-radius: 4px;
  background: var(--dash-box-bg);
  color: var(--dash-text-label);
  font-size: var(--dash-content-sm);
  line-height: 22px;
  border: 1px solid var(--dash-grid-border);
}

.news-main p {
  margin: 0;
  color: var(--dash-text-sub);
  font-size: var(--dash-content);
  line-height: 1.6;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  white-space: normal;
  overflow: hidden;
  text-overflow: ellipsis;
}

.limit-groups {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 0;
  padding: 4px 12px 10px;
  overflow-y: auto;
  min-height: 0;
}

.limit-group {
  position: relative;
  background: transparent;
}

.limit-group:not(:last-child)::after {
  content: '';
  position: absolute;
  left: 8px;
  right: 8px;
  bottom: 0;
  height: 3px;
  background: var(--dash-grid-h-line);
  border-radius: 2px;
  pointer-events: none;
}

.group-head {
  width: 100%;
  min-height: 40px;
  display: grid;
  grid-template-columns: auto 1fr 20px;
  align-items: center;
  gap: 10px;
  padding: 10px 12px;
  border: none;
  background: transparent;
  color: var(--text-color-primary);
  cursor: pointer;
  text-align: left;
  transition: background 0.16s ease;
}

.group-head:hover {
  background: var(--news-intel-row-hover);
}

.limit-group.is-expanded .group-head {
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.group-head span {
  font-size: var(--dash-label);
  font-weight: 600;
  line-height: 1.4;
}

.group-head small {
  color: var(--dash-text-sub);
  font-size: var(--dash-content);
  font-weight: 500;
}

.group-head .el-icon {
  color: var(--dash-link);
  font-size: 18px;
}

.limit-table-wrap {
  overflow-x: auto;
  padding: 2px 6px 6px;
}

.limit-table {
  width: 100%;
  border-collapse: collapse;
  table-layout: fixed;
}

.limit-table thead {
  background: var(--news-intel-table-head);
}

.limit-table th,
.limit-table td {
  padding: 8px 10px;
  border-top: 1px solid var(--dash-grid-border);
  color: var(--dash-text-label);
  font-size: var(--dash-content);
  text-align: left;
  vertical-align: middle;
  line-height: 1.45;
}

.limit-table th {
  height: 36px;
  color: var(--dash-text-label);
  font-weight: 600;
  font-size: var(--dash-content);
}

.limit-table th:nth-child(1),
.limit-table td:nth-child(1) { width: 22%; text-align: left; }

.limit-table th:nth-child(2),
.limit-table td:nth-child(2) { width: 14%; text-align: center; }

.limit-table th:nth-child(3),
.limit-table td:nth-child(3) { width: 18%; text-align: center; }

.limit-table th:nth-child(4),
.limit-table td:nth-child(4) { width: 14%; text-align: center; }

.limit-table th:nth-child(5),
.limit-table td:nth-child(5) { width: 16%; text-align: center; }

.limit-table th:nth-child(6),
.limit-table td:nth-child(6) { width: 16%; text-align: center; }

.limit-table .text-center {
  text-align: center !important;
}

.limit-table .font-price .price-val {
  font-weight: 700;
  color: #ff3b30;
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.limit-table .font-seal .seal-val {
  font-weight: 600;
  color: var(--el-color-primary, #3b71ff);
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.limit-table .font-turnover {
  font-family: var(--font-family-sans);
  font-variant-numeric: tabular-nums;
}

.limit-section .stock-name-cell strong {
  font-size: var(--dash-content);
}

.limit-section .stock-name-cell small {
  font-size: var(--dash-content-sm);
}

.limit-section .time-pill,
.limit-section .record-pill {
  height: 22px;
  font-size: var(--dash-content-sm);
}

.limit-section .logic-cell-button {
  font-size: var(--dash-content);
  line-height: 1.55;
}

.stock-name-cell {
  display: inline-flex;
  align-items: baseline;
  gap: 6px;
  width: 100%;
  padding: 4px 7px;
  border-radius: 6px;
  white-space: nowrap;
  cursor: pointer;
  transition: background 0.16s ease;
}

.stock-name-cell strong {
  color: var(--text-color-primary);
  font-size: var(--dash-content-sm);
  font-weight: 700;
  line-height: 1;
}

.stock-name-cell small {
  color: var(--dash-text-code);
  font-size: var(--dash-content-sm);
  line-height: 1;
}

.stock-name-cell:hover strong,
.stock-name-cell:hover small {
  color: var(--dash-link);
}

.stock-name-cell:hover {
  background: var(--dash-box-hover);
}

.time-pill {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 10px;
  border-radius: 11px;
  background: var(--el-color-primary-light-9, #ecf5ff);
  color: var(--el-color-primary, #409eff);
  font-size: var(--dash-content-sm);
}

.record-pill {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 10px;
  border-radius: 11px;
  background: var(--el-color-warning-light-9, #fdf6ec);
  color: var(--el-color-warning, #e6a23c);
  font-size: var(--dash-content-sm);
}

.logic-cell {
  padding-top: 4px;
  padding-bottom: 4px;
}

.logic-cell-button {
  width: 100%;
  display: -webkit-box;
  overflow: hidden;
  padding: 0;
  border: none;
  background: transparent;
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
  line-height: 1.55;
  text-align: left;
  white-space: normal;
  word-break: break-word;
  overflow-wrap: anywhere;
  cursor: zoom-in;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
}

.logic-cell-button:hover,
.logic-cell-button:focus-visible {
  color: var(--dash-link);
  outline: none;
}

/* ====== 弹窗 ====== */
.news-modal-mask {
  position: fixed;
  z-index: 1000;
  inset: 0;
  display: grid;
  place-items: center;
  padding: 24px;
  background: rgba(0, 0, 0, 0.36);
}

.news-modal {
  width: min(760px, calc(100vw - 48px));
  max-height: calc(100vh - 96px);
  border-radius: 12px;
  background: var(--card-bg-color);
  box-shadow: 0 24px 70px rgba(15, 23, 42, 0.25);
  overflow: hidden;
  border: 3px solid var(--dash-grid-border-accent);
}

.modal-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 60px;
  padding: 0 24px;
  border-bottom: 3px solid transparent;
  border-image: var(--dash-section-header-line) 1;
}

.modal-head h2 {
  margin: 0;
  color: var(--text-color-primary);
  font-size: var(--dash-card-title);
  font-weight: 600;
}

.modal-close {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  color: var(--dash-text-sub);
  font-size: 20px;
  border: none;
  background: transparent;
}

.modal-tools {
  display: flex;
  justify-content: flex-end;
  gap: 12px;
  padding: 12px 24px 0;
}

.modal-tools button {
  min-width: 48px;
  height: 26px;
  border: 1px solid var(--dash-grid-border);
  border-radius: 14px;
  background: var(--dash-box-bg);
  color: var(--dash-text-label);
  font-weight: 600;
  font-size: var(--dash-content-sm);
  cursor: pointer;
}

.modal-body {
  max-height: calc(100vh - 240px);
  overflow-y: auto;
  padding: 16px 28px 28px;
  color: var(--dash-text-label);
  line-height: 1.75;
  font-size: var(--dash-content);
}

.modal-body p {
  margin: 0 0 12px;
  text-indent: 2em;
}

.logic-modal {
  width: min(700px, calc(100vw - 48px));
}

.logic-modal-heading {
  display: grid;
  gap: 4px;
}

.logic-modal-heading p {
  margin: 0;
  color: var(--dash-text-sub);
  font-size: var(--dash-content-sm);
}

.logic-modal-body {
  max-height: calc(100vh - 180px);
  overflow-y: auto;
  padding: 20px 24px 28px;
  color: var(--dash-text-label);
  font-size: var(--dash-content);
}

.logic-modal-body p {
  margin: 0;
  line-height: 1.8;
  white-space: pre-wrap;
  word-break: break-word;
}

/* ====== Responsive ====== */
@media (max-width: 1400px) {
  .intel-layout-panel {
    grid-template-columns: 1fr;
  }

  .intel-left-col::after {
    top: auto;
    left: 16px;
    right: 16px;
    bottom: 0;
    width: auto;
    height: 3px;
    background: var(--dash-grid-h-line);
  }

  .stealth-grid-inner {
    grid-template-columns: 1fr;
  }

  .stealth-card:not(:last-child) {
    border-bottom: 1px solid var(--border-color-light, var(--el-border-color-light));
  }
}

@media (max-width: 768px) {
  .news-intel-page {
    padding: 16px;
  }

  .page-header-inner,
  .header-right,
  .panel-header,
  .panel-heading,
  .news-row-head {
    flex-direction: column;
    align-items: flex-start;
  }

  .header-right {
    width: 100%;
    margin-left: 0;
  }

  .page-subtitle,
  .panel-hint {
    border-left: none;
    padding-left: 0;
  }

  .stock-chip-row {
    grid-template-columns: 1fr;
  }

  .news-row {
    grid-template-columns: 24px 1fr;
    padding: 14px 16px;
  }

  .news-main p {
    white-space: normal;
  }

  .limit-table {
    min-width: 620px;
  }
}
</style>
