<template>
  <div class="news-intel-page">
    <header class="ni-header">
      <div class="ni-title-group">
        <h1>新闻情报站</h1>
        <div class="ni-subtitle">潜伏新闻 · 每日新闻概念 · 每日新闻涨停个股</div>
      </div>
      <div class="ni-header-right">
        <span class="ni-date-flag num">数据日期 {{ searchDate || '--' }}</span>
        <el-date-picker
          v-model="searchDate"
          type="date"
          format="YYYY-MM-DD"
          value-format="YYYY-MM-DD"
          placeholder="选择日期"
          size="small"
          :clearable="false"
          class="ni-date-picker"
          @change="handleSearchDateChange"
        />
        <button
          type="button"
          class="ni-icon-btn"
          :class="{ loading: isRefreshing }"
          :disabled="isRefreshing"
          title="刷新全部数据"
          aria-label="刷新全部数据"
          @click="refreshAll(true)"
        >↻</button>
      </div>
    </header>

    <section class="ni-kpi-row">
      <div class="ni-kpi">
        <div class="ni-kpi-label">当日新闻概念</div>
        <div class="ni-kpi-val num">{{ newsList.length }}<small>条真实新闻 · {{ sourceOptions.length }} 个来源</small></div>
      </div>
      <div class="ni-kpi">
        <div class="ni-kpi-label">潜伏新闻</div>
        <div class="ni-kpi-val num">{{ potentialNews.length }}<small>条 · {{ potentialStockCount }} 只关联个股</small></div>
      </div>
      <div class="ni-kpi">
        <div class="ni-kpi-label">涨停个股</div>
        <div class="ni-kpi-val num">{{ limitStockCount }}<small>只 · {{ limitGroups.length }} 个题材</small></div>
      </div>
      <div class="ni-kpi">
        <div class="ni-kpi-label">题材资金合计</div>
        <div class="ni-kpi-val num">{{ mainNetText }}<small>独立个股去重汇总</small></div>
      </div>
    </section>

    <div class="ni-status-bar">
      <span class="ni-status-dot" :class="{ error: hasError }"></span>
      <span>{{ statusMessage }}</span>
      <span class="ni-sep">|</span>
      <span>A 股语义：红涨 / 绿跌</span>
      <span class="ni-sep">|</span>
      <span>仅作新闻信息归纳与功能展示，不提供任何股票推荐、配置建议或买卖依据</span>
    </div>

    <main class="ni-main-grid">
      <div class="ni-col">
        <section class="ni-panel">
          <div class="ni-panel-head">
            <div class="ni-panel-heading">
              <span class="ni-panel-title">潜伏新闻</span>
              <span class="ni-panel-hint">共 {{ potentialNews.length }} 条</span>
            </div>
            <div class="ni-panel-tools">
              <button
                type="button"
                class="ni-btn"
                :disabled="loading.potential"
                @click="refreshPotentialData"
              >{{ loading.potential ? '加载中' : '刷新' }}</button>
            </div>
          </div>
          <div v-if="potentialNews.length" class="ni-potential-grid">
            <article v-for="item in potentialNews" :key="item.id" class="ni-potential-card">
              <div class="ni-pc-meta">
                <div class="ni-pc-meta-left">
                  <span class="ni-tag link">{{ item.tag }}</span>
                  <span class="ni-tag" :class="sentimentClass(item.sentiment)">{{ sentimentLabel(item.sentiment) }}</span>
                  <span class="num">{{ item.date }}</span>
                </div>
                <span>{{ item.source || '--' }}</span>
              </div>
              <h2 class="ni-pc-title" :title="item.title">{{ item.title }}</h2>
              <div class="ni-pc-sub">
                <span class="num">{{ item.publishTime || '--' }}</span>
                <span class="num">情绪分值 {{ Number(item.sentimentScore || 0).toFixed(2) }}</span>
              </div>
              <div class="ni-pc-stocks-label">关联个股（点击打开个股诊断）</div>
              <div v-if="item.stocks.length" class="ni-stock-chips">
                <button
                  v-for="stock in item.stocks"
                  :key="`${item.id}-${stock.code}`"
                  type="button"
                  class="ni-stock-chip"
                  @click="openStockDiagnosis?.(stock.code, stock.name)"
                >
                  <span class="ni-chip-top">
                    <span class="ni-chip-name">{{ stock.name }}</span>
                    <span class="ni-chip-change num" :class="stock.direction">{{ stock.change || '--' }}</span>
                  </span>
                  <span class="ni-chip-bottom">
                    <small class="num ni-chip-code">{{ stock.code }}</small>
                    <em v-if="stock.matchReason" class="ni-chip-reason">{{ stock.matchReason }}</em>
                  </span>
                </button>
              </div>
              <div v-else class="ni-pc-stocks-empty">该新闻未匹配到关联个股</div>
            </article>
          </div>
          <div v-else class="ni-empty">{{ loading.potential ? '正在加载潜伏新闻...' : '暂无潜伏新闻数据' }}</div>
        </section>

        <section class="ni-panel">
          <div class="ni-panel-head">
            <div class="ni-panel-heading">
              <span class="ni-panel-title">每日新闻概念</span>
              <span class="ni-panel-hint">筛选后 {{ newsFiltered.total }} 条 · 第 {{ newsFiltered.page }}/{{ newsFiltered.totalPages }} 页 · 点击标题查看全文</span>
            </div>
            <div class="ni-panel-tools">
              <button
                type="button"
                class="ni-btn"
                :disabled="loading.news"
                @click="refreshNewsData"
              >{{ loading.news ? '加载中' : '刷新' }}</button>
            </div>
          </div>
          <div class="ni-news-toolbar">
            <el-input
              v-model="newsKeyword"
              size="small"
              clearable
              placeholder="搜索标题 / 正文 / 来源"
              class="ni-input"
            />
            <el-select v-model="newsSource" size="small" class="ni-select" placeholder="全部来源">
              <el-option label="全部来源" value="" />
              <el-option v-for="src in sourceOptions" :key="src" :label="src" :value="src" />
            </el-select>
            <el-select v-model="newsSentiment" size="small" class="ni-select" placeholder="全部情绪">
              <el-option label="全部情绪" value="" />
              <el-option label="积极" value="positive" />
              <el-option label="中性" value="neutral" />
              <el-option label="消极" value="negative" />
            </el-select>
            <div class="ni-segmented">
              <button type="button" :class="{ active: newsSort === 'desc' }" @click="newsSort = 'desc'; newsPage = 1">最新优先</button>
              <button type="button" :class="{ active: newsSort === 'asc' }" @click="newsSort = 'asc'; newsPage = 1">最早优先</button>
            </div>
            <span class="ni-tag link num">带原文链接 {{ newsWithUrlCount }} 条</span>
          </div>
          <div v-if="newsFiltered.rows.length" class="ni-news-list">
            <article
              v-for="(news, idx) in newsFiltered.rows"
              :key="news.id"
              class="ni-news-row"
              tabindex="0"
              @click="openNewsModal(news)"
              @keydown.enter="openNewsModal(news)"
            >
              <div class="ni-news-idx num">{{ (newsFiltered.page - 1) * PAGE_SIZE + idx + 1 }}</div>
              <div class="ni-news-main">
                <div class="ni-news-title">
                  <template v-for="(part, pIdx) in highlightParts(news.title, newsKeyword)" :key="pIdx">
                    <mark v-if="part.hit">{{ part.text }}</mark><template v-else>{{ part.text }}</template>
                  </template>
                </div>
                <div class="ni-news-meta">
                  <span class="ni-tag" :class="sentimentClass(news.sentiment)">{{ sentimentLabel(news.sentiment) }}</span>
                  <span class="ni-tag">{{ news.source || '未知来源' }}</span>
                  <span v-if="news.url" class="ni-link-text">原文 ↗</span>
                  <span v-else>无原文链接</span>
                </div>
                <p class="ni-news-summary">
                  <template v-for="(part, pIdx) in highlightParts(news.summary, newsKeyword)" :key="pIdx">
                    <mark v-if="part.hit">{{ part.text }}</mark><template v-else>{{ part.text }}</template>
                  </template>
                </p>
              </div>
              <div class="ni-news-right"><span class="num">{{ news.publishTime || '--' }}</span></div>
            </article>
          </div>
          <div v-else class="ni-empty">{{ loading.news ? '正在加载新闻数据...' : '无匹配新闻，请调整筛选条件' }}</div>
          <div class="ni-pager">
            <span>共 {{ newsFiltered.total }} 条，每页 {{ PAGE_SIZE }} 条</span>
            <span>
              <button type="button" class="ni-btn" :disabled="newsFiltered.page <= 1" @click="newsPage = newsFiltered.page - 1">上一页</button>
              <button type="button" class="ni-btn" :disabled="newsFiltered.page >= newsFiltered.totalPages" @click="newsPage = newsFiltered.page + 1">下一页</button>
            </span>
          </div>
        </section>
      </div>

      <div class="ni-col">
        <section class="ni-panel">
          <div class="ni-panel-head">
            <div class="ni-panel-heading">
              <span class="ni-panel-title">每日新闻涨停个股</span>
              <span class="ni-panel-hint">共 {{ limitStockCount }} 只 · {{ limitGroups.length }} 个题材板块 · 盘中开板 {{ bombCount }} 只</span>
            </div>
            <div class="ni-panel-tools">
              <button
                type="button"
                class="ni-btn"
                :disabled="loading.limit"
                @click="refreshLimitData"
              >{{ loading.limit ? '加载中' : '刷新' }}</button>
            </div>
          </div>
          <div class="ni-limit-toolbar">
            <el-input v-model="limitKeyword" size="small" clearable placeholder="搜索题材 / 个股 / 代码" class="ni-input" />
            <el-select v-model="limitSort" size="small" class="ni-select">
              <el-option label="按个股数" value="stocks" />
              <el-option label="按题材资金" value="flow" />
              <el-option label="按题材名称" value="name" />
            </el-select>
            <button type="button" class="ni-btn" @click="toggleExpandAll">{{ allExpanded ? '全部收起' : '全部展开' }}</button>
            <span class="ni-tag warn num">盘中开板 {{ bombCount }} 只</span>
          </div>
          <div v-if="limitFiltered.length" class="ni-limit-groups">
            <article v-for="group in limitFiltered" :key="group.id" class="ni-limit-group">
              <button type="button" class="ni-group-head" @click="toggleGroup(group.id)">
                <span class="ni-group-arrow">{{ expandedGroups.includes(group.id) ? '▼' : '▶' }}</span>
                <span class="ni-group-name">
                  <template v-for="(part, pIdx) in highlightParts(group.name, limitKeyword)" :key="pIdx">
                    <mark v-if="part.hit">{{ part.text }}</mark><template v-else>{{ part.text }}</template>
                  </template>
                </span>
                <span class="ni-group-count num">{{ group.stocks.length }}只</span>
                <span class="ni-group-flow num" :class="flowDirection(group.netMoneyFlow)">
                  {{ group.netMoneyFlow ? formatFlowYi(group.netMoneyFlow) : '资金 --' }}
                </span>
              </button>
              <div v-if="expandedGroups.includes(group.id)" class="ni-limit-table-wrap">
                <table class="ni-limit-table">
                  <thead>
                    <tr>
                      <th>股票</th>
                      <th>最新价</th>
                      <th>首板时间</th>
                      <th>连板</th>
                      <th>封单资金</th>
                      <th>换手率</th>
                      <th>主力净额</th>
                      <th>涨停逻辑</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="stock in group.stocks" :key="`${group.id}-${stock.code}`">
                      <td>
                        <button type="button" class="ni-stock-cell" @click="openStockDiagnosis?.(stock.code, stock.name)">
                          <span class="ni-stock-name">
                            <template v-for="(part, pIdx) in highlightParts(stock.name, limitKeyword)" :key="pIdx">
                              <mark v-if="part.hit">{{ part.text }}</mark><template v-else>{{ part.text }}</template>
                            </template>
                          </span>
                          <small class="num">{{ stock.code }}</small>
                          <span v-if="stock.bombed" class="ni-bomb-tag" :title="`盘中开板 ${stock.openTimes} 次`">炸{{ stock.openTimes || '' }}</span>
                        </button>
                      </td>
                      <td class="num cell-rise">{{ stock.latestPrice }}</td>
                      <td class="num">{{ stock.firstTime }}</td>
                      <td><span class="ni-tag" :class="{ rise: stock.boardCount >= 2 }">{{ stock.record }}</span></td>
                      <td class="num">{{ stock.sealAmount }}</td>
                      <td class="num">{{ stock.turnover }}</td>
                      <td class="num" :class="mainNetClass(stock.mainNetInflow)">{{ stock.mainNetInflow ? formatFlowYi(stock.mainNetInflow / 1e8) : '--' }}</td>
                      <td>
                        <button type="button" class="ni-logic-btn" :title="stock.logic" @click="openLogicModal(group, stock)">
                          {{ stock.logic }}
                        </button>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </article>
          </div>
          <div v-else class="ni-empty">{{ loading.limit ? '正在加载涨停个股...' : '暂无真实涨停个股数据' }}</div>
        </section>
      </div>
    </main>

    <!-- 新闻全文详情 -->
    <el-dialog
      v-model="newsModalVisible"
      width="680px"
      append-to-body
      :show-close="false"
      class="ni-dialog"
      @closed="activeNews = null; modalFontSize = 13"
    >
      <template #header>
        <div class="ni-modal-head">
          <span>新闻全文</span>
          <button type="button" class="ni-icon-btn" aria-label="关闭" @click="newsModalVisible = false">×</button>
        </div>
      </template>
      <div v-if="activeNews" class="ni-modal-body">
        <div class="ni-modal-title">{{ activeNews.title }}</div>
        <div class="ni-modal-meta">
          <span class="ni-tag" :class="sentimentClass(activeNews.sentiment)">{{ sentimentLabel(activeNews.sentiment) }}</span>
          <span class="ni-tag">{{ activeNews.source || '未知来源' }}</span>
          <span class="num">{{ activeNews.publishTime || '--' }}</span>
        </div>
        <div class="ni-modal-content" :style="{ fontSize: `${modalFontSize}px` }">
          <p v-for="(paragraph, pIdx) in activeNews.content" :key="pIdx">{{ paragraph }}</p>
        </div>
      </div>
      <template #footer>
        <div class="ni-modal-foot">
          <span v-if="activeNews?.url" class="ni-detail-url">
            来源原文：<a :href="activeNews.url" target="_blank" rel="noopener noreferrer">{{ activeNews.url }}</a>
          </span>
          <span v-else>该来源未提供原文链接，以上为系统收录的完整信息</span>
          <span class="ni-modal-actions">
            <button type="button" class="ni-btn" @click="modalFontSize = Math.max(12, modalFontSize - 1)">A-</button>
            <button type="button" class="ni-btn" @click="modalFontSize = Math.min(19, modalFontSize + 1)">A+</button>
            <a
              v-if="activeNews?.url"
              class="ni-btn primary"
              :href="activeNews.url"
              target="_blank"
              rel="noopener noreferrer"
            >打开原文 ↗</a>
          </span>
        </div>
      </template>
    </el-dialog>

    <!-- 涨停逻辑（接口原始事实字段） -->
    <el-dialog
      v-model="logicModalVisible"
      width="560px"
      append-to-body
      :show-close="false"
      class="ni-dialog"
      @closed="activeLogic = null"
    >
      <template #header>
        <div class="ni-modal-head">
          <span>涨停逻辑</span>
          <button type="button" class="ni-icon-btn" aria-label="关闭" @click="logicModalVisible = false">×</button>
        </div>
      </template>
      <div v-if="activeLogic" class="ni-modal-body">
        <div class="ni-modal-title">{{ activeLogic.stock.name }} {{ activeLogic.stock.code }} · {{ activeLogic.group.name }}</div>
        <div class="ni-modal-meta num">{{ activeLogic.stock.date || '--' }}</div>
        <p class="ni-logic-text">{{ activeLogic.stock.logic }}</p>
        <div class="ni-logic-facts num">
          封板时间 {{ activeLogic.stock.firstTime }} · 连板 {{ activeLogic.stock.record }} · 封单 {{ activeLogic.stock.sealAmount }} · 换手率 {{ activeLogic.stock.turnover }} · 盘中开板 {{ activeLogic.stock.openTimes }} 次 · 主力净额 {{ activeLogic.stock.mainNetInflow ? formatFlowYi(activeLogic.stock.mainNetInflow / 1e8) : '--' }}
        </div>
      </div>
      <template #footer>
        <div class="ni-modal-foot">涨停逻辑为接口原始事实字段（连板、封板时间、封单资金、开板次数），不构成任何操作建议</div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, inject, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { getNewsIntelList, getNewsLimitStocks, getNewsPotential } from '@/api/newsIntel'
import { getLatestDate } from '@/utils/dateDefaults'
import {
  filterAndSortLimitGroups,
  filterAndSortNews,
  formatFlowYi,
  highlightParts,
  normalizeLimitGroups,
  normalizeNewsList,
  normalizePotential,
} from '@/utils/newsIntel'

const PAGE_SIZE = 20
const openStockDiagnosis = inject('openStockDiagnosis', null)

const searchDate = ref(getLatestDate())
const loading = reactive({ potential: false, news: false, limit: false })
const errors = reactive({ potential: '', news: '', limit: '' })
const lastUpdated = ref('')

const potentialNews = ref([])
const newsList = ref([])
const limitGroups = ref([])
const mainNetTotal = ref(null)

const newsKeyword = ref('')
const newsSource = ref('')
const newsSentiment = ref('')
const newsSort = ref('desc')
const newsPage = ref(1)

const limitKeyword = ref('')
const limitSort = ref('stocks')
const expandedGroups = ref([])

const activeNews = ref(null)
const newsModalVisible = ref(false)
const modalFontSize = ref(13)
const activeLogic = ref(null)
const logicModalVisible = ref(false)

const sourceOptions = computed(() => [...new Set(newsList.value.map(item => item.source).filter(Boolean))])
const newsWithUrlCount = computed(() => newsList.value.filter(item => item.url).length)
const potentialStockCount = computed(() => potentialNews.value.reduce((sum, item) => sum + item.stocks.length, 0))
const limitStockCount = computed(() => limitGroups.value.reduce((sum, group) => sum + group.stocks.length, 0))
const bombCount = computed(() => limitGroups.value.reduce(
  (sum, group) => sum + group.stocks.filter(stock => stock.bombed).length, 0
))
const mainNetText = computed(() => mainNetTotal.value ? formatFlowYi(mainNetTotal.value) : '--')
const isRefreshing = computed(() => loading.potential || loading.news || loading.limit)
const hasError = computed(() => Boolean(errors.potential || errors.news || errors.limit))
const statusMessage = computed(() => {
  if (hasError.value) return [errors.potential, errors.news, errors.limit].filter(Boolean).join('；')
  if (isRefreshing.value) return '正在同步真实数据...'
  return lastUpdated.value ? `数据已同步 · ${lastUpdated.value}` : '数据加载中...'
})

const newsFiltered = computed(() => filterAndSortNews(newsList.value, {
  keyword: newsKeyword.value,
  source: newsSource.value,
  sentiment: newsSentiment.value,
  sort: newsSort.value,
  page: newsPage.value,
  pageSize: PAGE_SIZE,
}))
const limitFiltered = computed(() => filterAndSortLimitGroups(limitGroups.value, {
  keyword: limitKeyword.value,
  sort: limitSort.value,
}))
const allExpanded = computed(() => {
  const ids = limitFiltered.value.map(group => group.id)
  return ids.length > 0 && ids.every(id => expandedGroups.value.includes(id))
})

watch([newsKeyword, newsSource, newsSentiment, newsSort], () => { newsPage.value = 1 })
watch(newsFiltered, result => { newsPage.value = result.page })
watch(limitKeyword, kw => {
  if (kw.trim()) expandedGroups.value = limitFiltered.value.map(group => group.id)
})

function sentimentLabel(value) {
  return { positive: '积极', neutral: '中性', negative: '消极' }[value] || '中性'
}
function sentimentClass(value) {
  return { positive: 'rise', neutral: '', negative: 'fall' }[value] || ''
}
function flowDirection(val) {
  const n = Number(val || 0)
  return n > 0 ? 'rise' : (n < 0 ? 'fall' : 'flat')
}
function mainNetClass(val) {
  const n = Number(val || 0)
  return n > 0 ? 'cell-rise' : (n < 0 ? 'cell-fall' : 'cell-muted')
}
function syncUpdated() {
  const now = new Date()
  lastUpdated.value = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')} ${String(now.getHours()).padStart(2, '0')}:${String(now.getMinutes()).padStart(2, '0')}:${String(now.getSeconds()).padStart(2, '0')}`
}

async function loadPotentialData() {
  if (loading.potential) return false
  loading.potential = true
  errors.potential = ''
  try {
    const params = { limit: 4, stocks_per_news: 3 }
    if (searchDate.value) params.trade_date = searchDate.value
    const payload = await getNewsPotential(params)
    potentialNews.value = normalizePotential(payload, searchDate.value)
    syncUpdated()
    return potentialNews.value.length > 0
  } catch (error) {
    errors.potential = `潜伏新闻加载失败：${error?.message || '请求异常'}`
    potentialNews.value = []
    return false
  } finally {
    loading.potential = false
  }
}

async function loadNewsData() {
  if (loading.news) return false
  loading.news = true
  errors.news = ''
  try {
    const params = {}
    if (searchDate.value) params.trade_date = searchDate.value
    const payload = await getNewsIntelList(params)
    newsList.value = normalizeNewsList(payload, searchDate.value)
    syncUpdated()
    if (newsList.value[0]?.date) searchDate.value = newsList.value[0].date
    return newsList.value.length > 0
  } catch (error) {
    errors.news = `新闻概念加载失败：${error?.message || '请求异常'}`
    newsList.value = []
    return false
  } finally {
    loading.news = false
  }
}

async function loadLimitData(forceRefresh = false) {
  if (loading.limit) return false
  loading.limit = true
  errors.limit = ''
  try {
    const params = { group_limit: 8, stock_limit: 50, refresh: forceRefresh }
    if (searchDate.value) params.trade_date = searchDate.value
    const payload = await getNewsLimitStocks(params)
    limitGroups.value = normalizeLimitGroups(payload, searchDate.value)
    mainNetTotal.value = payload?.mainNetTotal ?? null
    expandedGroups.value = limitGroups.value.length ? [limitGroups.value[0].id] : []
    syncUpdated()
    return limitGroups.value.length > 0
  } catch (error) {
    errors.limit = `涨停个股加载失败：${error?.message || '请求异常'}`
    limitGroups.value = []
    mainNetTotal.value = null
    expandedGroups.value = []
    return false
  } finally {
    loading.limit = false
  }
}

async function refreshAll(forceLimit = false) {
  newsPage.value = 1
  await Promise.all([
    loadPotentialData(),
    loadNewsData(),
    loadLimitData(forceLimit),
  ])
}

function handleSearchDateChange() {
  refreshAll(false)
}

async function refreshNewsData() {
  const ok = await loadNewsData()
  ElMessage[ok ? 'success' : 'warning'](ok ? `真实新闻数据已刷新，共 ${newsList.value.length} 条` : (errors.news || '暂无真实新闻数据'))
}
async function refreshPotentialData() {
  const ok = await loadPotentialData()
  ElMessage[ok ? 'success' : 'warning'](ok ? `潜伏新闻已刷新，共 ${potentialNews.value.length} 条` : (errors.potential || '暂无潜伏新闻数据'))
}
async function refreshLimitData() {
  const ok = await loadLimitData(true)
  ElMessage[ok ? 'success' : 'warning'](ok ? `真实涨停个股数据已刷新，共 ${limitStockCount.value} 只` : (errors.limit || '暂无真实涨停个股数据'))
}

function openNewsModal(news) {
  activeNews.value = news
  modalFontSize.value = 13
  newsModalVisible.value = true
}
function openLogicModal(group, stock) {
  activeLogic.value = { group, stock }
  logicModalVisible.value = true
}
function toggleGroup(id) {
  expandedGroups.value = expandedGroups.value.includes(id)
    ? expandedGroups.value.filter(item => item !== id)
    : [...expandedGroups.value, id]
}
function toggleExpandAll() {
  const ids = limitFiltered.value.map(group => group.id)
  expandedGroups.value = allExpanded.value ? [] : ids
}
function onNewsRefresh() {
  refreshAll(false)
}

onMounted(() => {
  refreshAll(false)
  window.addEventListener('news-refresh', onNewsRefresh)
})
onUnmounted(() => {
  window.removeEventListener('news-refresh', onNewsRefresh)
})
</script>

<style scoped>
.news-intel-page {
  min-height: 100%;
  padding: 16px 20px 20px;
  background: var(--ni-bg);
  color: var(--ni-text);
  font-family: var(--font-family-sans);
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.num { font-variant-numeric: tabular-nums; }
.link-text { color: var(--ni-link); }
.cell-rise { color: var(--ni-rise) !important; font-weight: 600; }
.cell-fall { color: var(--ni-fall) !important; font-weight: 600; }
.cell-muted { color: var(--ni-sub); }
mark { background: var(--ni-mark); color: var(--ni-text); border-radius: 2px; padding: 0 1px; }

/* 页头 */
.ni-header { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
.ni-title-group h1 { margin: 0; font-size: 20px; font-weight: 600; letter-spacing: .3px; color: var(--ni-text); }
.ni-subtitle { font-size: 12px; color: var(--ni-muted); margin-top: 2px; }
.ni-header-right { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.ni-date-flag { font-size: 12px; color: var(--ni-muted); border: 1px solid var(--ni-border); border-radius: 4px; padding: 4px 9px; background: var(--ni-panel); }
.ni-date-picker { width: 156px; }
.ni-date-picker :deep(.el-input__wrapper) { background-color: var(--ni-panel); box-shadow: 0 0 0 1px var(--ni-border) inset; }
.ni-date-picker :deep(.el-input__inner) { color: var(--ni-text) !important; font-size: 12px; }
.ni-icon-btn {
  width: 30px; height: 30px; display: inline-grid; place-items: center;
  border: 1px solid var(--ni-border); border-radius: 4px; background: var(--ni-panel);
  color: var(--ni-muted); font-size: 15px; cursor: pointer; flex: 0 0 auto;
}
.ni-icon-btn:hover { color: var(--ni-link); background: var(--ni-hover); }
.ni-icon-btn:disabled { opacity: .65; cursor: not-allowed; }
.ni-icon-btn.loading { color: var(--ni-link); }

/* 通用控件 */
.ni-btn {
  height: 28px; padding: 0 10px; border: 1px solid var(--ni-border); border-radius: 4px;
  background: var(--ni-panel); color: var(--ni-text); font-size: 12px; cursor: pointer;
  display: inline-flex; align-items: center; justify-content: center; text-decoration: none; white-space: nowrap;
}
.ni-btn:hover:not(:disabled) { background: var(--ni-hover); }
.ni-btn:disabled { opacity: .55; cursor: not-allowed; }
.ni-btn.primary { background: var(--ni-link-bg); border-color: var(--ni-link); color: var(--ni-link); font-weight: 600; }
.ni-input { width: 158px; }
.ni-select { width: 124px; }
.ni-input :deep(.el-input__wrapper), .ni-select :deep(.el-select__wrapper) {
  background-color: var(--ni-panel-2); box-shadow: 0 0 0 1px var(--ni-border) inset;
}
.ni-segmented { display: inline-flex; border: 1px solid var(--ni-border); border-radius: 4px; overflow: hidden; }
.ni-segmented button {
  height: 26px; padding: 0 8px; border: none; border-right: 1px solid var(--ni-border);
  background: var(--ni-panel-2); color: var(--ni-muted); font-size: 12px; cursor: pointer;
}
.ni-segmented button:last-child { border-right: none; }
.ni-segmented button.active { background: var(--ni-link-bg); color: var(--ni-link); font-weight: 600; }
.ni-tag {
  display: inline-flex; align-items: center; height: 20px; padding: 0 7px;
  border: 1px solid var(--ni-border); border-radius: 3px; background: var(--ni-panel-2);
  color: var(--ni-muted); font-size: 12px; white-space: nowrap;
}
.ni-tag.link { color: var(--ni-link); background: var(--ni-link-bg); border-color: var(--ni-link); }
.ni-tag.rise { color: var(--ni-rise); background: var(--ni-rise-bg); border-color: var(--ni-rise); }
.ni-tag.fall { color: var(--ni-fall); background: var(--ni-fall-bg); border-color: var(--ni-fall); }
.ni-tag.warn { color: var(--ni-warn); background: var(--ni-warn-bg); border-color: var(--ni-warn); }

/* KPI 与状态条 */
.ni-kpi-row { display: grid; grid-template-columns: 1.25fr repeat(3, 1fr); gap: 10px; }
.ni-kpi { border: 1px solid var(--ni-border); border-radius: 6px; background: var(--ni-panel); padding: 10px 14px; }
.ni-kpi-label { font-size: 12px; color: var(--ni-muted); }
.ni-kpi-val { font-size: 20px; font-weight: 600; margin-top: 2px; color: var(--ni-text); }
.ni-kpi-val small { font-size: 12px; font-weight: 400; color: var(--ni-muted); margin-left: 6px; }
.ni-status-bar { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 12px; color: var(--ni-sub); }
.ni-status-dot { width: 6px; height: 6px; border-radius: 50%; background: var(--ni-fall); flex: 0 0 auto; }
.ni-status-dot.error { background: var(--ni-rise); }
.ni-sep { color: var(--ni-border); }

/* 主布局 */
.ni-main-grid { display: grid; grid-template-columns: 1.04fr .96fr; gap: 12px; align-items: start; }
.ni-col { display: flex; flex-direction: column; gap: 12px; min-width: 0; }
.ni-panel { border: 1px solid var(--ni-border); border-radius: 6px; background: var(--ni-panel); overflow: hidden; }
.ni-panel-head {
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  padding: 10px 14px; border-bottom: 1px solid var(--ni-border-soft); flex-wrap: wrap;
}
.ni-panel-heading { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; min-width: 0; }
.ni-panel-title { font-size: 14px; font-weight: 600; color: var(--ni-text); }
.ni-panel-hint { font-size: 12px; color: var(--ni-muted); }
.ni-panel-tools { display: flex; align-items: center; gap: 6px; }
.ni-empty { padding: 28px 14px; text-align: center; color: var(--ni-muted); font-size: 12px; }

/* 潜伏新闻 */
.ni-potential-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; padding: 12px 14px; }
.ni-potential-card {
  border: 1px solid var(--ni-border); border-radius: 6px; background: var(--ni-panel-2);
  padding: 12px 14px; display: flex; flex-direction: column; gap: 8px; min-width: 0;
}
.ni-pc-meta { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 12px; color: var(--ni-sub); flex-wrap: wrap; }
.ni-pc-meta-left { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.ni-pc-title {
  margin: 0; font-size: 13px; font-weight: 600; line-height: 1.5; color: var(--ni-text);
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.ni-pc-sub { font-size: 12px; color: var(--ni-muted); display: flex; gap: 8px; flex-wrap: wrap; }
.ni-pc-stocks-label { font-size: 12px; color: var(--ni-muted); display: flex; align-items: center; gap: 5px; margin-top: auto; }
.ni-pc-stocks-label::before { content: ''; width: 5px; height: 5px; border-radius: 50%; background: var(--ni-link); }
.ni-stock-chips { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; }
.ni-stock-chip {
  display: flex; flex-direction: column; gap: 5px; min-width: 0;
  padding: 7px 8px; border: 1px solid var(--ni-border); border-radius: 4px;
  background: var(--ni-panel); color: var(--ni-text); cursor: pointer; text-align: left;
}
.ni-stock-chip:hover { background: var(--ni-hover); }
.ni-chip-top { display: flex; align-items: baseline; justify-content: space-between; gap: 4px; min-width: 0; width: 100%; }
.ni-chip-name { font-size: 12px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0; }
.ni-chip-bottom { display: flex; align-items: center; justify-content: space-between; gap: 4px; min-width: 0; width: 100%; flex-wrap: nowrap; }
.ni-chip-code { font-size: 12px; color: var(--ni-sub); white-space: nowrap; flex: 0 0 auto; }
.ni-chip-reason {
  font-style: normal; font-size: 12px; line-height: 1.2; padding: 1px 5px;
  border-radius: 3px; background: var(--ni-panel-2); color: var(--ni-link); border: 1px solid var(--ni-border-soft);
  white-space: nowrap; flex-shrink: 0;
}
.ni-chip-change { font-size: 12px; font-weight: 600; white-space: nowrap; flex: 0 0 auto; }
.ni-chip-change.rise { color: var(--ni-rise); }
.ni-chip-change.fall { color: var(--ni-fall); }
.ni-chip-change.flat { color: var(--ni-sub); }
.ni-pc-stocks-empty { font-size: 12px; color: var(--ni-sub); padding: 6px 0; }

/* 新闻概念 */
.ni-news-toolbar, .ni-limit-toolbar {
  display: flex; align-items: center; gap: 6px; padding: 9px 14px;
  border-bottom: 1px solid var(--ni-border-soft); flex-wrap: wrap;
}
.ni-news-list { max-height: 620px; overflow-y: auto; }
.ni-news-row {
  display: grid; grid-template-columns: 28px minmax(0, 1fr) auto; gap: 10px; align-items: start;
  padding: 10px 14px; border-bottom: 1px solid var(--ni-border-soft); cursor: pointer;
}
.ni-news-row:hover, .ni-news-row:focus-visible { background: var(--ni-hover); outline: none; }
.ni-news-idx { font-size: 12px; color: var(--ni-sub); text-align: center; padding-top: 2px; }
.ni-news-title { font-size: 13px; font-weight: 600; line-height: 1.45; color: var(--ni-text); }
.ni-news-meta { display: flex; align-items: center; gap: 6px; margin-top: 5px; flex-wrap: wrap; font-size: 12px; color: var(--ni-sub); }
.ni-news-summary {
  margin: 5px 0 0; font-size: 12px; color: var(--ni-muted); line-height: 1.55;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.ni-news-right { font-size: 12px; color: var(--ni-sub); white-space: nowrap; }
.ni-pager {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  padding: 9px 14px; border-top: 1px solid var(--ni-border-soft); font-size: 12px; color: var(--ni-muted); flex-wrap: wrap;
}

/* 涨停个股 */
.ni-limit-groups { max-height: 780px; overflow-y: auto; }
.ni-limit-group { border-bottom: 1px solid var(--ni-border-soft); }
.ni-group-head {
  width: 100%; display: flex; align-items: center; gap: 8px; padding: 9px 14px;
  border: none; background: transparent; color: var(--ni-text); cursor: pointer; text-align: left;
}
.ni-group-head:hover { background: var(--ni-hover); }
.ni-group-arrow { font-size: 12px; color: var(--ni-sub); width: 10px; flex: 0 0 auto; }
.ni-group-name { font-size: 13px; font-weight: 600; }
.ni-group-count { font-size: 12px; color: var(--ni-muted); }
.ni-group-flow { margin-left: auto; font-size: 12px; font-weight: 600; }
.ni-group-flow.rise { color: var(--ni-rise); }
.ni-group-flow.fall { color: var(--ni-fall); }
.ni-group-flow.flat { color: var(--ni-sub); }
.ni-limit-table-wrap { overflow-x: auto; padding: 0 8px 6px; }
.ni-limit-table { width: 100%; border-collapse: collapse; table-layout: fixed; }
.ni-limit-table th, .ni-limit-table td {
  padding: 7px 8px; border-top: 1px solid var(--ni-border-soft);
  font-size: 12px; text-align: center; vertical-align: middle; line-height: 1.45; color: var(--ni-text);
}
.ni-limit-table th { background: var(--ni-panel-2); color: var(--ni-muted); font-weight: 600; }
.ni-limit-table td:first-child, .ni-limit-table th:first-child { text-align: left; width: 20%; }
.ni-limit-table td:nth-child(2), .ni-limit-table th:nth-child(2) { width: 9%; }
.ni-limit-table td:nth-child(3), .ni-limit-table th:nth-child(3) { width: 11%; }
.ni-limit-table td:nth-child(4), .ni-limit-table th:nth-child(4) { width: 8%; }
.ni-limit-table td:nth-child(5), .ni-limit-table th:nth-child(5) { width: 11%; }
.ni-limit-table td:nth-child(6), .ni-limit-table th:nth-child(6) { width: 8%; }
.ni-limit-table td:nth-child(7), .ni-limit-table th:nth-child(7) { width: 10%; }
.ni-limit-table td:nth-child(8), .ni-limit-table th:nth-child(8) { width: 23%; }
.ni-stock-cell {
  display: flex; align-items: center; gap: 5px; min-width: 0; width: 100%;
  padding: 0; border: none; background: transparent; color: var(--ni-text); cursor: pointer;
}
.ni-stock-name { font-size: 12px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ni-stock-cell:hover .ni-stock-name { color: var(--ni-link); }
.ni-stock-cell small { font-size: 12px; color: var(--ni-sub); flex: 0 0 auto; }
.ni-bomb-tag {
  flex: 0 0 auto; display: inline-flex; align-items: center; justify-content: center; min-width: 22px;
  white-space: nowrap; font-size: 12px; color: var(--ni-warn); border: 1px solid var(--ni-warn);
  border-radius: 3px; padding: 0 3px; line-height: 15px;
}
.ni-logic-btn {
  width: 100%; padding: 0; border: none; background: transparent; color: var(--ni-muted);
  font-size: 12px; line-height: 1.45; text-align: left; cursor: pointer;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
  word-break: break-word; overflow-wrap: anywhere;
}
.ni-logic-btn:hover { color: var(--ni-link); }

/* 弹窗 */
.ni-dialog :deep(.el-dialog) {
  background: var(--ni-panel); border: 1px solid var(--ni-border);
  color: var(--ni-text); border-radius: 6px; box-shadow: none;
}
.ni-dialog :deep(.el-dialog__header) { padding: 0; margin-right: 0; border-bottom: 1px solid var(--ni-border-soft); }
.ni-dialog :deep(.el-dialog__body) { padding: 14px 18px; max-height: 64vh; overflow-y: auto; }
.ni-dialog :deep(.el-dialog__footer) { padding: 10px 18px; border-top: 1px solid var(--ni-border-soft); }
.ni-modal-head {
  display: flex; align-items: center; justify-content: space-between;
  padding: 10px 18px; font-size: 14px; font-weight: 600; color: var(--ni-text);
}
.ni-modal-title { font-size: 15px; font-weight: 600; line-height: 1.5; color: var(--ni-text); margin-bottom: 8px; }
.ni-modal-meta { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 12px; color: var(--ni-sub); margin-bottom: 12px; }
.ni-modal-content { color: var(--ni-text); line-height: 1.8; }
.ni-modal-content p { margin: 0 0 10px; }
.ni-modal-foot {
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  font-size: 12px; color: var(--ni-muted); flex-wrap: wrap;
}
.ni-detail-url { max-width: 420px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ni-detail-url a { color: var(--ni-link); text-decoration: none; }
.ni-modal-actions { display: inline-flex; align-items: center; gap: 6px; }
.ni-logic-text { margin: 0 0 12px; line-height: 1.8; color: var(--ni-text); }
.ni-logic-facts { border-top: 1px solid var(--ni-border-soft); padding-top: 10px; font-size: 12px; color: var(--ni-muted); line-height: 1.7; }

@media (max-width: 1400px) {
  .ni-main-grid { grid-template-columns: 1fr; }
  .ni-kpi-row { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 720px) {
  .news-intel-page { padding: 14px; }
  .ni-potential-grid { grid-template-columns: 1fr; }
  .ni-stock-chips { grid-template-columns: 1fr; }
  .ni-kpi-row { grid-template-columns: 1fr; }
  .ni-limit-table { min-width: 680px; }
  .ni-limit-groups { overflow-x: auto; }
}
</style>
