<template>
  <div class="news-intel-page">
    <header class="page-head">
      <h1>潜伏新闻</h1>
      <div class="head-actions">
        <el-date-picker
          v-model="potentialDate"
          type="date"
          value-format="YYYY-MM-DD"
          size="small"
          class="intel-date-picker"
          @change="loadPotentialData()"
        />
        <button class="icon-btn" :class="{ loading: loading.potential }" :disabled="loading.potential" aria-label="刷新潜伏新闻" @click="refreshPotentialData">
          <el-icon><Refresh /></el-icon>
        </button>
      </div>
    </header>

    <section v-if="pageData.potentialNews.length" class="stealth-grid">
      <article v-for="item in pageData.potentialNews" :key="item.id" class="stealth-card">
        <div class="stealth-meta">
          <span>{{ item.date }}</span>
          <strong :class="item.theme">{{ item.tag }}</strong>
        </div>
        <h2>{{ item.title }}</h2>
        <div class="lead-line">
          <span class="dot"></span>
          <span>龙头个股</span>
        </div>
        <div class="stock-chip-row">
          <div v-for="stock in item.stocks" :key="stock.code" class="stock-chip">
            <span>{{ stock.name }}</span>
            <small>{{ stock.code }}</small>
            <b>{{ stock.change }}</b>
          </div>
        </div>
      </article>
    </section>
    <section v-else class="empty-band">
      暂无潜伏新闻数据
    </section>

    <main class="content-grid">
      <section class="panel concept-panel">
        <div class="panel-title">
          <h2>每日新闻概念</h2>
          <div class="title-hint">
            <span>按热度排序 | 双击新闻内容可展开大屏</span>
            <button class="panel-refresh" :class="{ loading: loading.news }" :disabled="loading.news" aria-label="刷新新闻概念" @click="refreshNewsData">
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
        <div v-else class="empty-panel">
          暂无真实新闻数据，请选择已有新闻日期后刷新
        </div>
      </section>

      <section class="panel limit-panel">
        <div class="panel-title">
          <div class="limit-heading">
            <h2>每日新闻涨停个股</h2>
            <span>共 {{ limitStockCount }} 只涨停个股 | 按日期+板块聚合</span>
          </div>
          <div class="title-hint">
            <el-date-picker
              v-model="limitDate"
              type="date"
              value-format="YYYY-MM-DD"
              size="small"
              class="intel-date-picker mini"
              @change="refreshLimitData()"
            />
            <button class="panel-refresh" :class="{ loading: loading.limit }" :disabled="loading.limit" aria-label="刷新涨停个股" @click="refreshLimitData">
              <el-icon><Refresh /></el-icon>
            </button>
          </div>
        </div>

        <div v-if="pageData.limitGroups.length" class="limit-groups">
          <article v-for="group in pageData.limitGroups" :key="group.id" class="limit-group">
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
                    <th>涨停日期</th>
                    <th>股票</th>
                    <th>首板时间</th>
                    <th>炸板</th>
                    <th>连板记录</th>
                    <th>换手率</th>
                    <th>涨停逻辑</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="stock in group.stocks" :key="`${group.id}-${stock.code}`">
                    <td>{{ stock.date }}</td>
                    <td>
                      <div class="stock-name-cell">
                        <strong>{{ stock.name }}</strong>
                        <small>{{ stock.code }}</small>
                      </div>
                    </td>
                    <td><span class="time-pill">{{ stock.firstTime }}</span></td>
                    <td>{{ formatOpenTimes(stock.openTimes) }}</td>
                    <td><span class="record-pill">{{ formatBoardCount(stock.boardCount) }}</span></td>
                    <td>{{ stock.turnover }}</td>
                    <td class="logic-cell">
                      <button
                        type="button"
                        class="logic-cell-button"
                        :title="stock.logic"
                        aria-label="双击查看涨停逻辑全文"
                        @dblclick.stop="openLimitLogic(stock)"
                        @keydown.enter.prevent="openLimitLogic(stock)"
                      >
                        {{ stock.logic }}
                      </button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </article>
        </div>
        <div v-else class="empty-panel">
          暂无真实涨停个股数据
        </div>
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
import { computed, onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { ArrowDown, ArrowUp, Close, Refresh } from '@element-plus/icons-vue'
import { getNewsIntelList, getNewsLimitStocks, getNewsPotential } from '@/api/newsIntel'

const potentialDate = ref(getTodayString())
const newsDate = ref(getTodayString())
const limitDate = ref(getTodayString())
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

const limitStockCount = computed(() => pageData.limitGroups.reduce((total, group) => total + group.stocks.length, 0))
const displayedConceptNews = computed(() => pageData.conceptNews.slice(0, 5))

function getTodayString() {
  const now = new Date()
  const year = now.getFullYear()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const day = String(now.getDate()).padStart(2, '0')
  return `${year}-${month}-${day}`
}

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
  return newsDate.value || ''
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
      date: item.date || potentialDate.value || '',
      tag: item.tag || '新闻',
      theme: item.theme || (index % 2 === 0 ? 'blue' : 'purple'),
      title: item.title,
      stocks: Array.isArray(item.stocks) ? item.stocks : [],
    }))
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

          return {
            date: stock.date || payload?.tradeDate || limitDate.value || '',
            name: stock.name,
            code: stock.code,
            firstTime: stock.firstTime || '--',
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
    if (potentialDate.value) params.trade_date = potentialDate.value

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
    if (newsDate.value) params.trade_date = newsDate.value

    const payload = await getNewsIntelList(params)
    const newsList = normalizeNewsListPayload(payload)

    pageData.conceptNews = newsList
    if (!newsList.length) return false

    if (newsList[0]?.date) newsDate.value = newsList[0].date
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
    if (limitDate.value) params.trade_date = limitDate.value

    const payload = await getNewsLimitStocks(params)
    const limitGroups = normalizeLimitGroupsPayload(payload)
    pageData.limitGroups = limitGroups
    expandedGroups.value = limitGroups.slice(0, 2).map(group => group.id)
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
  padding: 12px 16px 24px;
  background: var(--news-intel-page-bg);
  color: var(--text-color-primary);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
}

.page-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 34px;
  margin-bottom: 8px;
}

.page-head h1 {
  margin: 0;
  color: var(--text-color-primary);
  font-size: 18px;
  font-weight: 900;
}

.head-actions,
.title-hint {
  display: flex;
  align-items: center;
  gap: 10px;
}

.intel-date-picker {
  width: 156px;
}

.intel-date-picker.mini {
  width: 150px;
}

.icon-btn,
.panel-refresh,
.modal-close {
  display: inline-grid;
  place-items: center;
  border: none;
  background: transparent;
  color: #2f8ef3;
  cursor: pointer;
}

.icon-btn {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: #eef5ff;
  font-size: 20px;
}

.icon-btn:disabled,
.panel-refresh:disabled {
  cursor: not-allowed;
  opacity: 0.7;
}

.icon-btn.loading .el-icon,
.panel-refresh.loading .el-icon {
  animation: spin-refresh 0.8s linear infinite;
}

@keyframes spin-refresh {
  to {
    transform: rotate(360deg);
  }
}

.stealth-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(360px, 415px));
  gap: 26px;
  min-height: 172px;
  padding: 0 0 18px;
}

.empty-band,
.empty-panel {
  display: grid;
  place-items: center;
  color: var(--text-color-secondary);
  font-size: 15px;
}

.empty-band {
  min-height: 172px;
  margin-bottom: 18px;
  border-radius: 8px;
  background: var(--news-intel-panel-bg);
  box-shadow: 0 8px 22px rgba(39, 54, 84, 0.04);
  border: 1px solid var(--border-color-lighter);
}

.empty-panel {
  min-height: 480px;
  padding: 24px;
}

.stealth-card {
  min-height: 158px;
  padding: 16px 26px 18px;
  border-radius: 8px;
  background: var(--news-intel-card-bg);
  box-shadow: 0 10px 24px rgba(33, 45, 75, 0.05);
  border: 1px solid var(--border-color-lighter);
}

.stealth-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
  color: var(--text-color-regular);
  font-size: 14px;
}

.stealth-meta strong {
  min-width: 88px;
  height: 30px;
  padding: 0 14px;
  border-radius: 0 4px 4px 4px;
  color: #fff;
  line-height: 30px;
  text-align: center;
}

.stealth-meta .blue {
  background: linear-gradient(135deg, #0aa0e7, #167de7);
}

.stealth-meta .purple {
  background: linear-gradient(135deg, #8b5cf6, #646cff);
}

.stealth-card h2 {
  min-height: 48px;
  margin: 0 0 8px;
  color: var(--text-color-primary);
  font-size: 18px;
  line-height: 1.5;
}

.lead-line {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-bottom: 4px;
  color: var(--text-color-secondary);
  font-size: 13px;
}

.lead-line .dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #168ee8;
}

.stock-chip-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.stock-chip {
  height: 60px;
  display: grid;
  place-items: center;
  border-radius: 4px;
  background: var(--news-intel-chip-bg);
  color: var(--dash-link);
  font-size: 14px;
  box-shadow: 0 6px 16px rgba(16, 24, 40, 0.03);
  border: 1px solid var(--border-color-lighter);
}

.stock-chip small {
  margin-left: 5px;
  color: var(--text-color-secondary);
}

.stock-chip b {
  color: #ff2548;
  font-weight: 500;
}

.content-grid {
  display: grid;
  grid-template-columns: minmax(560px, 1fr) minmax(560px, 0.95fr);
  gap: 24px;
}

.panel {
  min-height: 540px;
  border-radius: 8px;
  background: var(--news-intel-panel-bg);
  box-shadow: 0 8px 22px rgba(39, 54, 84, 0.06);
  overflow: hidden;
  border: 1px solid var(--border-color-lighter);
}

.panel-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 50px;
  padding: 0 24px;
  border-bottom: 1px solid var(--border-color-lighter);
}

.panel-title h2 {
  margin: 0;
  color: var(--text-color-primary);
  font-size: 18px;
  font-weight: 900;
}

.title-hint {
  color: var(--text-color-secondary);
  font-size: 14px;
}

.panel-refresh {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: var(--dash-box-bg);
  color: var(--text-color-secondary);
}

.news-list {
  max-height: 492px;
  overflow-y: auto;
}

.news-row {
  display: grid;
  grid-template-columns: 24px 1fr;
  gap: 18px;
  min-height: 94px;
  padding: 15px 28px 13px 18px;
  border-bottom: 1px solid var(--border-color-lighter);
  cursor: pointer;
  transition: background 0.16s ease, box-shadow 0.16s ease;
}

.news-row:hover,
.news-row:focus-visible {
  background: var(--news-intel-row-hover);
  box-shadow: inset 3px 0 0 #2f8ef3;
  outline: none;
}

.news-index {
  align-self: center;
  color: var(--text-color-primary);
  font-weight: 900;
  text-align: center;
}

.news-row-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
}

.news-row-head strong {
  color: var(--text-color-primary);
  font-size: 17px;
}

.news-row-head time {
  flex: 0 0 auto;
  color: var(--text-color-secondary);
  font-size: 14px;
}

.tag-line {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 9px 0 8px;
}

.tag-line span {
  height: 22px;
  padding: 0 8px;
  border-radius: 3px;
  background: var(--dash-box-bg);
  color: var(--text-color-secondary);
  font-size: 13px;
  line-height: 22px;
}

.news-main p {
  margin: 0;
  color: var(--text-color-regular);
  font-size: 14px;
  line-height: 1.7;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.limit-heading {
  display: flex;
  align-items: center;
  gap: 14px;
}

.limit-heading span {
  color: #98a2b3;
  font-size: 12px;
}

.limit-groups {
  display: grid;
  gap: 16px;
  padding: 16px 24px 22px;
}

.limit-group {
  border: 1px solid var(--border-color-lighter);
  border-radius: 8px;
  background: var(--dash-box-bg);
  box-shadow: 0 5px 14px rgba(37, 50, 82, 0.04);
  overflow: visible;
}

.group-head {
  width: 100%;
  height: 36px;
  display: grid;
  grid-template-columns: auto 1fr 20px;
  align-items: center;
  gap: 12px;
  padding: 0 14px;
  border: none;
  background: var(--dash-box-bg);
  color: var(--text-color-primary);
  cursor: pointer;
  text-align: left;
}

.group-head span {
  font-size: 17px;
  font-weight: 900;
}

.group-head small {
  color: #44658e;
  font-size: 14px;
  font-weight: 500;
}

.group-head .el-icon {
  color: #8ba0bd;
}

.limit-table-wrap {
  overflow-x: auto;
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
  padding: 10px 12px;
  border-top: 1px solid var(--border-color-lighter);
  color: var(--text-color-regular);
  font-size: 14px;
  text-align: left;
  vertical-align: middle;
}

.limit-table th {
  height: 40px;
  color: var(--text-color-secondary);
  font-weight: 500;
}

.limit-table th:nth-child(1),
.limit-table td:nth-child(1) {
  width: 96px;
}

.limit-table th:nth-child(2),
.limit-table td:nth-child(2) {
  width: 122px;
}

.limit-table th:nth-child(3),
.limit-table td:nth-child(3) {
  width: 88px;
}

.limit-table th:nth-child(4),
.limit-table td:nth-child(4) {
  width: 72px;
}

.limit-table th:nth-child(5),
.limit-table td:nth-child(5) {
  width: 88px;
}

.limit-table th:nth-child(6),
.limit-table td:nth-child(6) {
  width: 82px;
}

.limit-table th:nth-child(7),
.limit-table td:nth-child(7) {
  font-size: 13px;
  line-height: 1.5;
}

.stock-name-cell {
  position: relative;
  display: inline-flex;
  align-items: baseline;
  gap: 6px;
  max-width: 116px;
  padding: 4px 7px;
  border-radius: 6px;
  white-space: nowrap;
  cursor: pointer;
  transition: background 0.16s ease, box-shadow 0.16s ease, transform 0.16s ease;
}

.stock-name-cell strong {
  color: var(--text-color-primary);
  font-size: 14px;
  font-weight: 900;
  line-height: 1;
  white-space: nowrap;
  transition: color 0.16s ease;
}

.stock-name-cell small {
  color: var(--text-color-secondary);
  font-size: 12px;
  line-height: 1;
  white-space: nowrap;
  transition: color 0.16s ease;
}

.stock-name-cell:hover strong,
.stock-name-cell:hover small {
  color: #0b83f6;
}

.stock-name-cell:hover {
  background: var(--dash-box-hover);
  box-shadow: 0 4px 12px rgba(47, 142, 243, 0.14);
  transform: translateY(-1px);
}

.time-pill {
  display: inline-flex;
  align-items: center;
  height: 20px;
  padding: 0 10px;
  border-radius: 10px;
  background: #eaf3ff;
  color: #3386df;
}

.record-pill {
  display: inline-flex;
  align-items: center;
  height: 20px;
  padding: 0 8px;
  border-radius: 10px;
  background: #fff3df;
  color: #e58a24;
}

.logic-cell {
  padding-top: 8px;
  padding-bottom: 8px;
}

.logic-cell-button {
  width: 100%;
  display: -webkit-box;
  overflow: hidden;
  padding: 0;
  border: none;
  background: transparent;
  color: var(--text-color-regular);
  font-size: 13px;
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
  color: #176fcb;
  outline: none;
}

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
  border-radius: 28px;
  background: var(--card-bg-color);
  box-shadow: 0 24px 70px rgba(15, 23, 42, 0.25);
  overflow: hidden;
  border: 1px solid var(--border-color-lighter);
}

.modal-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-height: 70px;
  padding: 0 28px 0 32px;
  border-bottom: 1px solid var(--border-color-lighter);
}

.modal-head h2 {
  margin: 0;
  color: var(--text-color-primary);
  font-size: 18px;
  font-weight: 900;
}

.modal-close {
  width: 32px;
  height: 32px;
  color: #9aa5b4;
  font-size: 24px;
}

.modal-tools {
  display: flex;
  justify-content: flex-end;
  gap: 16px;
  padding: 14px 40px 0;
}

.modal-tools button {
  min-width: 52px;
  height: 26px;
  border: none;
  border-radius: 14px;
  background: var(--dash-box-bg);
  color: var(--text-color-primary);
  font-weight: 800;
  cursor: pointer;
}

.modal-body {
  max-height: calc(100vh - 240px);
  overflow-y: auto;
  padding: 18px 44px 34px;
  color: var(--text-color-regular);
  line-height: 1.75;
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
  color: var(--text-color-secondary);
  font-size: 14px;
}

.logic-modal-body {
  max-height: calc(100vh - 180px);
  overflow-y: auto;
  padding: 24px 32px 32px;
  color: var(--text-color-regular);
}

.logic-modal-body p {
  margin: 0;
  line-height: 1.8;
  white-space: pre-wrap;
  word-break: break-word;
}

@media (max-width: 1400px) {
  .stealth-grid,
  .content-grid {
    grid-template-columns: 1fr;
  }

  .stealth-grid {
    gap: 16px;
  }
}

@media (max-width: 760px) {
  .news-intel-page {
    padding: 10px;
  }

  .page-head,
  .panel-title,
  .news-row-head,
  .limit-heading {
    align-items: flex-start;
    flex-direction: column;
  }

  .panel-title {
    gap: 10px;
    padding: 14px;
  }

  .stealth-grid,
  .stock-chip-row {
    grid-template-columns: 1fr;
  }

  .stealth-card {
    padding: 14px;
  }

  .news-row {
    grid-template-columns: 22px 1fr;
    padding: 14px;
  }

  .news-main p {
    white-space: normal;
  }

  .limit-table {
    min-width: 720px;
  }
}
</style>
