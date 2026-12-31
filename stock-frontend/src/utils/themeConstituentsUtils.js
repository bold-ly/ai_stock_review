/**
 * 「题材成分股」工作台纯工具函数（数据口径归一化、检索排序、概览计算、请求作用域状态判定）
 */

export function toFiniteNumber(val) {
  if (val === null || val === undefined || val === '' || typeof val === 'boolean') return null
  const num = Number(val)
  return Number.isFinite(num) ? num : null
}

export function fmtFixed(val, digits = 2) {
  const num = toFiniteNumber(val)
  return num === null ? '—' : num.toFixed(digits)
}

export function fmtSignedPct(val, digits = 2) {
  const num = toFiniteNumber(val)
  if (num === null) return '—'
  const sign = num > 0 ? '+' : ''
  return `${sign}${num.toFixed(digits)}%`
}

export function fmtYi(val, digits = 2, signed = false) {
  const num = toFiniteNumber(val)
  if (num === null) return '—'
  const sign = signed && num > 0 ? '+' : ''
  return `${sign}${num.toFixed(digits)}`
}

export function valueToneClass(val) {
  const num = toFiniteNumber(val)
  if (num === null || num === 0) return 'neutral'
  return num > 0 ? 'rise' : 'fall'
}

/**
 * 归一化单条概念板块目录项（复用 /api/v1/hot-sectors/realtime 返回项）
 * 说明：部分交易日 concept_board_daily.stock_count 为 0，缺省时按 upCount + downCount 计算板块口径家数。
 */
export function normalizeTopicCatalogItem(raw = {}) {
  const sectorCode = String(raw.sectorCode || raw.boardCode || '').trim().toUpperCase()
  const sectorName = String(raw.sectorName || raw.boardName || sectorCode).trim()
  const changePct = toFiniteNumber(raw.changePct)
  const limitUpCount = toFiniteNumber(raw.limitUpCount)
  const rawStockCount = toFiniteNumber(raw.stockCount)
  const upCount = toFiniteNumber(raw.upCount)
  const downCount = toFiniteNumber(raw.downCount)

  let resolvedStockCount = 0
  let stockCountSource = 'none'
  if (rawStockCount !== null && rawStockCount > 0) {
    resolvedStockCount = rawStockCount
    stockCountSource = 'board'
  } else if (upCount !== null || downCount !== null) {
    resolvedStockCount = (upCount ?? 0) + (downCount ?? 0)
    stockCountSource = 'upDownSum'
  }

  const flatCount = Math.max(0, resolvedStockCount - (upCount ?? 0) - (downCount ?? 0))
  const netFlowYuan = toFiniteNumber(raw.netMoneyFlow)
  const netMoneyFlowYi = netFlowYuan === null ? null : Number((netFlowYuan / 1e8).toFixed(2))

  const leaderStocks = Array.isArray(raw.leaderStocks) ? raw.leaderStocks : []
  const laggardStocks = Array.isArray(raw.laggardStocks) ? raw.laggardStocks : []

  return {
    sectorCode,
    sectorName,
    rank: toFiniteNumber(raw.rank),
    changePct,
    limitUpCount,
    stockCount: rawStockCount,
    resolvedStockCount,
    stockCountSource,
    upCount,
    downCount,
    flatCount,
    netMoneyFlow: netFlowYuan,
    netMoneyFlowYi,
    turnover: toFiniteNumber(raw.turnover),
    fiveDayChange: toFiniteNumber(raw.fiveDayChange),
    tenDayChange: toFiniteNumber(raw.tenDayChange),
    leaderStocks,
    laggardStocks,
    tradeDate: String(raw.tradeDate || '').slice(0, 10),
  }
}

function matchStockList(stocks, q) {
  if (!Array.isArray(stocks)) return false
  return stocks.some((st) => {
    const name = String(st?.name || st?.stockName || '').toLowerCase()
    const code = String(st?.code || st?.stockCode || '').toLowerCase()
    return name.includes(q) || code.includes(q)
  })
}

function sortMetric(item, sortBy) {
  if (sortBy === 'pct') return item.changePct
  if (sortBy === 'count') return item.resolvedStockCount > 0 ? item.resolvedStockCount : null
  if (sortBy === 'money') return item.netMoneyFlowYi
  return item.limitUpCount
}

/**
 * 过滤并排序左侧题材清单（缺失值始终沉底）。
 */
export function filterAndSortTopics(topics = [], { query = '', sortBy = 'limit' } = {}) {
  const q = String(query || '').trim().toLowerCase()
  const filtered = q
    ? topics.filter(
        (t) =>
          t.sectorName.toLowerCase().includes(q) ||
          t.sectorCode.toLowerCase().includes(q) ||
          matchStockList(t.leaderStocks, q) ||
          matchStockList(t.laggardStocks, q),
      )
    : [...topics]

  filtered.sort((a, b) => {
    const va = sortMetric(a, sortBy)
    const vb = sortMetric(b, sortBy)
    const aMissing = va === null || va === undefined || !Number.isFinite(va)
    const bMissing = vb === null || vb === undefined || !Number.isFinite(vb)
    if (aMissing !== bMissing) return aMissing ? 1 : -1
    if (!aMissing && vb !== va) return vb - va

    const pa = a.changePct ?? -Infinity
    const pb = b.changePct ?? -Infinity
    if (pb !== pa) return pb - pa
    return a.sectorName.localeCompare(b.sectorName, 'zh')
  })

  return filtered
}

/**
 * 解析初始选中题材代码（优先匹配 URL query，不命中则回退首项）。
 */
export function resolveInitialTopicCode(topics = [], preferredCode = '') {
  if (!Array.isArray(topics) || topics.length === 0) return ''
  const target = String(preferredCode || '').trim().toUpperCase()
  if (target) {
    const matched = topics.find((t) => String(t.sectorCode || '').toUpperCase() === target)
    if (matched) return matched.sectorCode
  }
  return topics[0]?.sectorCode || ''
}

/**
 * 组装右侧行情概览卡统计指标（兼顾板块归档口径与成分股接口元信息）。
 */
export function computeTopicOverview(topic, constituentsMeta = null) {
  if (!topic) return null
  const up = topic.upCount ?? 0
  const down = topic.downCount ?? 0
  const totalCount = topic.resolvedStockCount || (up + down)
  const flat = topic.flatCount ?? Math.max(0, totalCount - up - down)
  const upRatioPct = totalCount > 0 ? Number(((up / totalCount) * 100).toFixed(1)) : null

  const loadedCount = toFiniteNumber(constituentsMeta?.total)
  const expectedTotal = toFiniteNumber(constituentsMeta?.expectedTotal)
  const partial = Boolean(constituentsMeta?.partial)

  return {
    sectorCode: topic.sectorCode,
    sectorName: topic.sectorName,
    tradeDate: topic.tradeDate,
    changePct: topic.changePct,
    limitUpCount: topic.limitUpCount,
    totalCount,
    stockCountSource: topic.stockCountSource,
    netMoneyFlowYi: topic.netMoneyFlowYi,
    upCount: topic.upCount,
    downCount: topic.downCount,
    flatCount: flat,
    upRatioPct,
    loadedCount,
    expectedTotal,
    partial,
    cachedAt: constituentsMeta?.cachedAt || '',
    degraded: Boolean(constituentsMeta?.degraded),
    notice: constituentsMeta?.notice || null,
    limitUpAvailable: constituentsMeta?.limitUpAvailable ?? null,
    constituentLimitUpCount: toFiniteNumber(constituentsMeta?.limitUpCount),
  }
}

export function buildScopeKey(boardCode, tradeDate = '') {
  return `${String(boardCode || '').trim().toUpperCase()}|${String(tradeDate || '').trim()}`
}

/**
 * 按查询归属键判定成分股请求失败后的状态动作：
 * - 跨题材切换失败：清空旧数据并展示阻塞错误态
 * - 同题材刷新失败且已有归属匹配的成功数据：保留旧数据并展示刷新失败告警
 */
export function resolveConstituentsFailureState({
  currentScopeKey,
  failedScopeKey,
  hasExistingData,
  loadedScopeKey,
}) {
  const effectiveLoaded = loadedScopeKey ?? currentScopeKey
  if (
    hasExistingData &&
    currentScopeKey === failedScopeKey &&
    effectiveLoaded === failedScopeKey
  ) {
    return { clearData: false, showBlockingError: false, retainStale: true }
  }
  return { clearData: true, showBlockingError: true, retainStale: false }
}

export const UNKNOWN_INDUSTRY = '行业未提供'

/**
 * 归一化单只成分股记录，严格保留 0 与 null 的语义差异。
 */
export function normalizeConstituentItem(raw = {}) {
  const stockCode = String(raw.stockCode || raw.code || '').trim()
  const stockName = String(raw.stockName || raw.name || stockCode).trim()
  const rawIndustry = String(raw.industry || '').trim()
  const industry = rawIndustry && rawIndustry !== '-' && rawIndustry !== '--' ? rawIndustry : UNKNOWN_INDUSTRY
  const isLimitUp = raw.isLimitUp === true ? true : raw.isLimitUp === false ? false : null

  return {
    stockCode,
    stockName,
    industry,
    region: String(raw.region || '').trim(),
    latestPrice: toFiniteNumber(raw.latestPrice),
    changePct: toFiniteNumber(raw.changePct),
    turnoverRate: toFiniteNumber(raw.turnoverRate),
    floatMarketCap: toFiniteNumber(raw.floatMarketCap),
    totalMarketCap: toFiniteNumber(raw.totalMarketCap),
    isLimitUp,
  }
}

/**
 * 生成所属行业筛选芯片列表（按数量降序、名称字典序，「行业未提供」置末）。
 */
export function buildIndustryChips(stocks = []) {
  const counts = new Map()
  for (const s of stocks) {
    const ind = s?.industry || UNKNOWN_INDUSTRY
    counts.set(ind, (counts.get(ind) || 0) + 1)
  }
  return [...counts.entries()]
    .sort((a, b) => {
      const aUnknown = a[0] === UNKNOWN_INDUSTRY ? 1 : 0
      const bUnknown = b[0] === UNKNOWN_INDUSTRY ? 1 : 0
      if (aUnknown !== bUnknown) return aUnknown - bUnknown
      if (b[1] !== a[1]) return b[1] - a[1]
      return a[0].localeCompare(b[0], 'zh')
    })
    .map(([name, count]) => ({ name, count }))
}

/**
 * 对成分股做关键字、行业、涨跌/涨停筛选与指标排序（缺失值始终沉底）。
 */
export function filterAndSortConstituents(
  stocks = [],
  { query = '', industry = 'all', status = 'all', sortBy = 'pct', isFavorite = null } = {},
) {
  const q = String(query || '').trim().toLowerCase()
  const filtered = stocks.filter((s) => {
    if (q) {
      const hit =
        s.stockName.toLowerCase().includes(q) ||
        s.stockCode.toLowerCase().includes(q) ||
        s.industry.toLowerCase().includes(q)
      if (!hit) return false
    }
    if (industry && industry !== 'all' && s.industry !== industry) {
      return false
    }
    if (status === 'limit') return s.isLimitUp === true
    if (status === 'up') return s.changePct !== null && s.changePct > 0
    if (status === 'down') return s.changePct !== null && s.changePct < 0
    if (status === 'fav') return typeof isFavorite === 'function' ? Boolean(isFavorite(s.stockCode)) : false
    return true
  })

  if (sortBy === 'code') {
    filtered.sort((a, b) => a.stockCode.localeCompare(b.stockCode))
    return filtered
  }

  const fieldMap = {
    pct: ['changePct', -1],
    pctAsc: ['changePct', 1],
    turnover: ['turnoverRate', -1],
    floatCap: ['floatMarketCap', -1],
    totalCap: ['totalMarketCap', -1],
  }
  const [field, dir] = fieldMap[sortBy] || fieldMap.pct

  filtered.sort((a, b) => {
    const va = a[field]
    const vb = b[field]
    const aMissing = va === null || va === undefined || !Number.isFinite(va)
    const bMissing = vb === null || vb === undefined || !Number.isFinite(vb)
    if (aMissing !== bMissing) return aMissing ? 1 : -1
    if (!aMissing && va !== vb) return (va - vb) * dir
    return a.stockCode.localeCompare(b.stockCode)
  })

  return filtered
}

/**
 * 将已筛选/排序后的成分股按所属行业分组并统计组内均涨、涨停与涨跌家数。
 */
export function groupConstituentsByIndustry(stocks = [], { limitUpAvailable = true } = {}) {
  const buckets = new Map()
  for (const s of stocks) {
    const ind = s.industry || UNKNOWN_INDUSTRY
    if (!buckets.has(ind)) buckets.set(ind, [])
    buckets.get(ind).push(s)
  }

  return [...buckets.entries()]
    .sort((a, b) => {
      const aUnknown = a[0] === UNKNOWN_INDUSTRY ? 1 : 0
      const bUnknown = b[0] === UNKNOWN_INDUSTRY ? 1 : 0
      if (aUnknown !== bUnknown) return aUnknown - bUnknown
      if (b[1].length !== a[1].length) return b[1].length - a[1].length
      return a[0].localeCompare(b[0], 'zh')
    })
    .map(([groupName, items]) => {
      let upCount = 0
      let downCount = 0
      let flatCount = 0
      let limitUpCount = 0
      let pctSum = 0
      let pctCount = 0

      for (const st of items) {
        if (st.changePct !== null && Number.isFinite(st.changePct)) {
          pctSum += st.changePct
          pctCount += 1
          if (st.changePct > 0) upCount += 1
          else if (st.changePct < 0) downCount += 1
          else flatCount += 1
        }
        if (st.isLimitUp === true) limitUpCount += 1
      }

      return {
        groupName,
        count: items.length,
        upCount,
        downCount,
        flatCount,
        limitUpCount: limitUpAvailable ? limitUpCount : null,
        avgChangePct: pctCount > 0 ? Number((pctSum / pctCount).toFixed(2)) : null,
        stocks: items,
      }
    })
}

/**
 * 成分股列表分页切片并自动钳制越界页码。
 */
export function paginateConstituents(items = [], page = 1, pageSize = 18) {
  const size = Math.max(1, Number(pageSize) || 18)
  const totalPages = Math.max(1, Math.ceil(items.length / size))
  const safePage = Math.min(Math.max(1, Number(page) || 1), totalPages)
  const start = (safePage - 1) * size
  return {
    page: safePage,
    pageSize: size,
    totalPages,
    rows: items.slice(start, start + size),
  }
}

/**
 * 计算迷你日 K 线 Canvas 绘制几何坐标（无外部依赖，便于单测验证）。
 */
export function computeMiniKlineGeometry(
  bars,
  { width = 90, height = 30, padding = 3 } = {},
) {
  if (!Array.isArray(bars) || bars.length === 0) return null
  const valid = bars.filter(
    (b) =>
      b &&
      Number.isFinite(Number(b.open)) &&
      Number.isFinite(Number(b.high)) &&
      Number.isFinite(Number(b.low)) &&
      Number.isFinite(Number(b.close)),
  )
  if (!valid.length) return null

  let min = Math.min(...valid.map((b) => Number(b.low)))
  let max = Math.max(...valid.map((b) => Number(b.high)))
  const span = max - min
  const padVal = span > 0 ? span * 0.1 : Math.max(Math.abs(max) * 0.02, 0.05)
  min -= padVal
  max += padVal
  const totalRange = max - min || 1

  const pw = Math.max(1, width - padding * 2)
  const ph = Math.max(1, height - padding * 2)
  const toY = (v) => padding + ((max - v) / totalRange) * ph
  const bodyW = Math.max(2, Math.min(12, (pw / valid.length) * 0.58))

  const candles = valid.map((b, idx) => {
    const o = Number(b.open)
    const h = Number(b.high)
    const l = Number(b.low)
    const c = Number(b.close)
    const cx = padding + ((idx + 0.5) * pw) / valid.length
    const yOpen = toY(o)
    const yClose = toY(c)
    const bodyTop = Math.min(yOpen, yClose)
    const bodyH = Math.max(1.3, Math.abs(yOpen - yClose))
    return {
      date: String(b.date || ''),
      isUp: c >= o,
      wickX: cx,
      wickTop: toY(h),
      wickBottom: toY(l),
      bodyX: cx - bodyW / 2,
      bodyY: bodyTop,
      bodyW,
      bodyH,
    }
  })

  return { candles, min, max }
}

/**
 * 提取当前页尚未请求过迷你日 K 线的 6 位股票代码（去重保序）。
 */
export function getMissingMiniKlineCodes(visibleRows = [], cacheMap = new Map()) {
  const out = []
  const seen = new Set()
  for (const row of visibleRows) {
    const code = String(row?.stockCode || row?.code || '').trim()
    if (!/^\d{6}$/.test(code) || seen.has(code) || cacheMap.has(code)) continue
    seen.add(code)
    out.push(code)
  }
  return out
}

/**
 * 将本次批量查询结果并入受容量限制的会话级 Map 缓存（含空命中记录，防重复查空）。
 */
export function mergeMiniKlineCache(
  cacheMap = new Map(),
  requestedCodes = [],
  fetchedItems = {},
  maxEntries = 500,
) {
  const next = new Map(cacheMap)
  for (const code of requestedCodes) {
    if (!/^\d{6}$/.test(code)) continue
    const bars = Array.isArray(fetchedItems?.[code]) ? fetchedItems[code] : []
    if (next.has(code)) next.delete(code)
    next.set(code, bars)
  }
  while (next.size > maxEntries) {
    const oldestKey = next.keys().next().value
    if (oldestKey === undefined) break
    next.delete(oldestKey)
  }
  return next
}

const NEWS_SOURCE_LABELS = {
  em: '东方财富',
  eastmoney: '东方财富',
  cls: '财联社',
  ths: '同花顺',
  wscn: '华尔街见闻',
  wallstreetcn: '华尔街见闻',
  sina: '新浪财经',
  stcn: '证券时报',
  caixin: '财新',
}

export function formatNewsSourceLabel(source) {
  const key = String(source || '').trim().toLowerCase()
  return NEWS_SOURCE_LABELS[key] || (String(source || '').trim() || '资讯')
}

/**
 * 格式化新闻与快照短时间，如 "2026-12-30 11:20:33" -> "12-30 11:20"。
 */
export function formatNewsShortTime(rawTime) {
  const clean = String(rawTime || '').trim()
  const match = clean.match(/^\d{4}-(\d{2}-\d{2})\s+(\d{2}:\d{2})/)
  if (match) return `${match[1]} ${match[2]}`
  return clean
}

/**
 * 按页签筛选题材相关新闻（all / theme / constituent）。
 */
export function filterThemeNews(items = [], tab = 'all') {
  if (!Array.isArray(items) || !items.length) return []
  if (tab === 'theme') return items.filter((it) => it?.matchType === 'theme')
  if (tab === 'constituent') return items.filter((it) => it?.matchType === 'constituent')
  return items
}

/**
 * 生成概览区蓝色竖线事实摘要：优先真实相关新闻，其次成分/行业实况，绝不使用模板百科充数。
 */
export function buildThemeFactBrief(overview = null, constituentsData = null, newsData = null) {
  const totalCount = toFiniteNumber(overview?.totalCount)
  const countText = totalCount !== null && totalCount > 0 ? `${totalCount} 只成分股` : '— 只成分股'
  const rawUpdate = overview?.cachedAt || constituentsData?.cachedAt || overview?.tradeDate || ''
  const shortUpdate = formatNewsShortTime(rawUpdate)
  const footerParts = [countText]
  if (shortUpdate) footerParts.push(`更新 ${shortUpdate}`)
  if (overview?.limitUpTradeDate) footerParts.push(`涨停池 ${overview.limitUpTradeDate}`)
  const footer = footerParts.join(' · ')

  const newsItems = Array.isArray(newsData?.items) ? newsData.items : []
  if (newsItems.length > 0) {
    const primary = newsItems.find((it) => it?.matchType === 'theme') || newsItems[0]
    const srcLabel = formatNewsSourceLabel(primary?.source)
    const kindLabel = primary?.matchType === 'theme' ? '最新催化' : (primary?.matchLabel || '成分关联')
    const title = String(primary?.title || '').trim()
    let summary = String(primary?.summary || '').trim()
    const cleanForCmp = (s) => s.replace(/^[【\[]/, '')
    let body = `[${kindLabel} · ${srcLabel}] ${title}`
    if (summary && !cleanForCmp(summary).startsWith(cleanForCmp(title)) && body.length < 95) {
      body = `${body} — ${summary}`
    }
    if (body.length > 160) {
      body = `${body.slice(0, 159).trimEnd()}…`
    }
    return { tone: 'news', text: body, footer }
  }

  const groups = Array.isArray(constituentsData?.stockGroups) ? constituentsData.stockGroups : []
  const stocks = Array.isArray(constituentsData?.stocks) ? constituentsData.stocks : []
  const pieces = []
  if (groups.length > 0) {
    const topGroups = groups.slice(0, 3).map((g) => `${g.groupName} ${g.count} 只`)
    pieces.push(`成分集中于 ${topGroups.join('、')}`)
  }
  if (stocks.length > 0) {
    const leaders = [...stocks]
      .filter((s) => toFiniteNumber(s?.changePct) !== null)
      .sort((a, b) => {
        const la = a.isLimitUp === true ? 1 : 0
        const lb = b.isLimitUp === true ? 1 : 0
        if (la !== lb) return lb - la
        return Number(b.changePct) - Number(a.changePct)
      })
      .slice(0, 2)
      .map((s) => `${s.stockName || s.stockCode} ${fmtSignedPct(s.changePct)}`)
    if (leaders.length > 0) {
      pieces.push(`前排个股 ${leaders.join('、')}`)
    }
  } else if (Array.isArray(overview?.leaderStocks) && overview.leaderStocks.length > 0) {
    const leaders = overview.leaderStocks
      .slice(0, 2)
      .map((s) => `${s.name || s.stockName || s.code} ${fmtSignedPct(s.changePct)}`)
    if (leaders.length > 0) {
      pieces.push(`领涨个股 ${leaders.join('、')}`)
    }
  }

  if (pieces.length > 0) {
    return {
      tone: 'stats',
      text: `${pieces.join('；')}（近 14 日本地资讯暂未命中该题材直接快讯）。`,
      footer,
    }
  }

  return {
    tone: 'empty',
    text: '近 14 日暂无直接相关新闻或官方百科简介，当前展示板块归档与成分分布实况。',
    footer,
  }
}

/**
 * 依据实测芯片宽度计算单行可完整容纳的标签数量，防止右侧半字裁切。
 */
export function pickFittingChipCount(chipWidths = [], availableWidth = 0, gap = 6) {
  if (!Array.isArray(chipWidths) || !chipWidths.length) return 0
  const maxW = Math.max(0, Number(availableWidth) || 0)
  let used = 0
  let count = 0
  for (let i = 0; i < chipWidths.length; i += 1) {
    const w = Math.max(0, Number(chipWidths[i]) || 0)
    const nextUsed = used + (count > 0 ? gap : 0) + w
    if (count > 0 && nextUsed > maxW) break
    used = nextUsed
    count += 1
  }
  return count
}

/**
 * 生成单行收起态的行业芯片切片（若当前选中行业位于溢出区，替换末尾槽位使其可见）。
 */
export function computeCollapsedChipSlice(chips = [], visibleCount = 0, activeIndustry = 'all') {
  if (!Array.isArray(chips) || !chips.length) {
    return { visibleChips: [], hiddenCount: 0 }
  }
  const safeCount = Math.min(chips.length, Math.max(1, Number(visibleCount) || chips.length))
  if (safeCount >= chips.length) {
    return { visibleChips: chips, hiddenCount: 0 }
  }
  const slice = chips.slice(0, safeCount)
  if (activeIndustry && activeIndustry !== 'all' && !slice.some((c) => c.name === activeIndustry)) {
    const activeChip = chips.find((c) => c.name === activeIndustry)
    if (activeChip) {
      slice[slice.length - 1] = activeChip
    }
  }
  return {
    visibleChips: slice,
    hiddenCount: Math.max(0, chips.length - slice.length),
  }
}
