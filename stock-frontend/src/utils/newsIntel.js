/**
 * 新闻情报站纯计算工具：接口数据归一化、筛选排序、安全高亮与展示格式化。
 * 不引入任何主观研判或股票建议，仅对真实接口字段做口径统一。
 */

export function formatLimitTime(timeStr) {
  if (!timeStr || timeStr === '--') return '--'
  const s = String(timeStr).trim()
  if (/^\d{6}$/.test(s)) return `${s.slice(0, 2)}:${s.slice(2, 4)}:${s.slice(4, 6)}`
  return s
}

export function formatSealAmount(val) {
  if (typeof val === 'string' && /亿|万|元/.test(val)) return val
  const num = Number(val || 0)
  if (!Number.isFinite(num) || num <= 0) return '--'
  if (num >= 1e8) return `${(num / 1e8).toFixed(2)}亿`
  if (num >= 1e4) return `${(num / 1e4).toFixed(0)}万`
  return `${num.toLocaleString()}元`
}

export function formatStockPrice(price) {
  const p = Number(price || 0)
  return Number.isFinite(p) && p > 0 ? p.toFixed(2) : '--'
}

export function formatFlowYi(val) {
  if (val === null || val === undefined || val === '') return '--'
  const n = Number(val)
  if (!Number.isFinite(n)) return '--'
  return `${n > 0 ? '+' : ''}${n.toFixed(2)}亿`
}

export function changeDirection(val) {
  const s = String(val ?? '').replace('%', '')
  const n = Number(s)
  if (!Number.isFinite(n) || n === 0) return 'flat'
  return n > 0 ? 'rise' : 'fall'
}

export function splitNewsContent(content, title) {
  const text = String(content || '').trim()
  if (!text) return [title || '暂无新闻正文']
  return text.split(/\n+/).map(item => item.trim()).filter(Boolean)
}

export function buildNewsSummary(item) {
  const text = String(item?.content || item?.title || '').replace(/\s+/g, ' ').trim()
  if (!text) return '暂无新闻摘要'
  return text.length > 110 ? `${text.slice(0, 110)}...` : text
}

export function normalizeNewsList(payload = [], fallbackDate = '') {
  const list = Array.isArray(payload) ? payload : []
  return list
    .filter(item => item && item.title)
    .map((item, index) => {
      const publishTime = item.publishTime || item.publish_time || ''
      return {
        id: `news-${publishTime}-${index}`,
        date: publishTime && publishTime.length >= 10 ? publishTime.slice(0, 10) : fallbackDate,
        time: publishTime && publishTime.length >= 16 ? publishTime.slice(11, 16) : '',
        title: item.title,
        summary: buildNewsSummary(item),
        content: splitNewsContent(item.content, item.title),
        source: item.source || '',
        publishTime,
        url: item.url || '',
        sentiment: item.sentiment || 'neutral',
        sentimentScore: item.sentimentScore ?? item.sentiment_score ?? 0,
      }
    })
}

export function normalizePotential(payload = [], fallbackDate = '') {
  const list = Array.isArray(payload) ? payload : []
  return list
    .filter(item => item && item.title)
    .map((item, index) => ({
      id: item.id || `potential-${index}`,
      date: item.date || fallbackDate,
      tag: item.tag || '新闻',
      title: item.title,
      source: item.source || '',
      publishTime: item.publishTime || item.publish_time || '',
      sentiment: item.sentiment || 'neutral',
      sentimentScore: Number(item.sentimentScore ?? item.sentiment_score ?? 0) || 0,
      stocks: (Array.isArray(item.stocks) ? item.stocks : []).map(stock => ({
        name: stock.name || '',
        code: stock.code || '',
        change: stock.change || '',
        direction: stock.change ? changeDirection(stock.change) : 'flat',
        matchReason: stock.matchReason || '',
      })),
    }))
}

export function normalizeLimitGroups(payload = {}, fallbackDate = '') {
  const groups = Array.isArray(payload?.groups) ? payload.groups : []
  return groups
    .filter(group => group && Array.isArray(group.stocks) && group.stocks.length)
    .map((group, groupIndex) => ({
      id: group.id || `limit-group-${groupIndex}`,
      name: group.name || '涨停个股',
      netMoneyFlow: Number(group.netMoneyFlow ?? 0) || 0,
      stocks: group.stocks
        .filter(stock => stock && stock.name && stock.code)
        .map(stock => {
          const boardCount = Number(stock.boardCount ?? stock.board_count ?? 0) || 0
          const openTimes = Number(stock.openTimes ?? stock.open_times ?? 0) || 0
          const rawSeal = stock.sealAmount ?? stock.seal_amount ?? 0
          const rawPrice = stock.latestPrice ?? stock.latest_price ?? 0
          return {
            date: stock.date || payload?.tradeDate || fallbackDate || '',
            name: stock.name,
            code: stock.code,
            latestPrice: formatStockPrice(rawPrice),
            firstTime: formatLimitTime(stock.firstTime || stock.first_limit_time || '--'),
            sealAmount: formatSealAmount(rawSeal),
            turnover: stock.turnover || '--',
            bombed: Boolean(stock.bombed) || openTimes > 0,
            openTimes,
            boardCount,
            record: boardCount > 0 ? `${boardCount}板` : '--',
            mainNetInflow: Number(stock.mainNetInflow ?? 0) || 0,
            logic: String(stock.logic || '').replace(/\s+/g, ' ').trim() || '暂无涨停逻辑',
          }
        }),
    }))
    .filter(group => group.stocks.length)
}

export function filterAndSortNews(list = [], options = {}) {
  const {
    keyword = '',
    source = '',
    sentiment = '',
    sort = 'desc',
    page = 1,
    pageSize = 20,
  } = options
  const kw = String(keyword).trim().toLowerCase()
  let rows = list.filter(item =>
    (!source || item.source === source) &&
    (!sentiment || item.sentiment === sentiment) &&
    (!kw || `${item.title} ${(item.content || []).join(' ')} ${item.source}`.toLowerCase().includes(kw))
  )
  rows = [...rows].sort((a, b) => sort === 'asc'
    ? String(a.publishTime || '').localeCompare(String(b.publishTime || ''))
    : String(b.publishTime || '').localeCompare(String(a.publishTime || ''))
  )
  const total = rows.length
  const totalPages = Math.max(1, Math.ceil(total / pageSize))
  const safePage = Math.min(Math.max(1, Number(page) || 1), totalPages)
  return {
    rows: rows.slice((safePage - 1) * pageSize, safePage * pageSize),
    total,
    totalPages,
    page: safePage,
  }
}

export function filterAndSortLimitGroups(groups = [], options = {}) {
  const { keyword = '', sort = 'stocks' } = options
  const kw = String(keyword).trim().toLowerCase()
  let rows = groups.filter(group =>
    !kw || group.name.toLowerCase().includes(kw) ||
    group.stocks.some(stock => stock.name.toLowerCase().includes(kw) || stock.code.includes(kw))
  )
  rows = [...rows].sort((a, b) => {
    if (sort === 'flow') return Number(b.netMoneyFlow || 0) - Number(a.netMoneyFlow || 0)
    if (sort === 'name') return String(a.name).localeCompare(String(b.name), 'zh')
    return b.stocks.length - a.stocks.length
  })
  return rows.map(group => ({
    ...group,
    stocks: kw && !group.name.toLowerCase().includes(kw)
      ? group.stocks.filter(stock => stock.name.toLowerCase().includes(kw) || stock.code.includes(kw))
      : group.stocks,
  }))
}

/** 安全高亮：返回片段数组，供模板用 <mark> 渲染，禁止使用 v-html */
export function highlightParts(text, keyword) {
  const content = String(text ?? '')
  const kw = String(keyword ?? '').trim()
  if (!kw) return [{ text: content, hit: false }]
  const lower = content.toLowerCase()
  const target = kw.toLowerCase()
  const parts = []
  let cursor = 0
  let pos
  while ((pos = lower.indexOf(target, cursor)) !== -1) {
    if (pos > cursor) parts.push({ text: content.slice(cursor, pos), hit: false })
    parts.push({ text: content.slice(pos, pos + kw.length), hit: true })
    cursor = pos + kw.length
  }
  if (cursor < content.length) parts.push({ text: content.slice(cursor), hit: false })
  return parts.length ? parts : [{ text: content, hit: false }]
}
