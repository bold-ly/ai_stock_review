import test from 'node:test'
import assert from 'node:assert/strict'
import {
  buildIndustryChips,
  buildScopeKey,
  buildThemeFactBrief,
  computeCollapsedChipSlice,
  computeMiniKlineGeometry,
  computeTopicOverview,
  filterAndSortConstituents,
  filterAndSortTopics,
  filterThemeNews,
  fmtSignedPct,
  fmtYi,
  formatNewsShortTime,
  formatNewsSourceLabel,
  getMissingMiniKlineCodes,
  groupConstituentsByIndustry,
  mergeMiniKlineCache,
  normalizeConstituentItem,
  normalizeTopicCatalogItem,
  paginateConstituents,
  pickFittingChipCount,
  resolveConstituentsFailureState,
  resolveInitialTopicCode,
} from '../themeConstituentsUtils.js'

test('normalizeTopicCatalogItem resolves stockCount=0 via upCount+downCount and preserves null vs 0', () => {
  const normalized = normalizeTopicCatalogItem({
    sectorCode: 'BK1184',
    sectorName: '人形机器人',
    changePct: 0,
    limitUpCount: 0,
    stockCount: 0,
    upCount: 29,
    downCount: 320,
    netMoneyFlow: -3954674688,
    leaderStocks: [{ code: '002048', name: '宁波华翔', changePct: 10.02 }],
    laggardStocks: [{ code: '300539', name: '横河精密', changePct: -2.56 }],
    tradeDate: '2026-12-30',
  })

  assert.equal(normalized.sectorCode, 'BK1184')
  assert.equal(normalized.changePct, 0)
  assert.equal(normalized.limitUpCount, 0)
  assert.equal(normalized.resolvedStockCount, 349)
  assert.equal(normalized.stockCountSource, 'upDownSum')
  assert.equal(normalized.flatCount, 0)
  assert.equal(normalized.netMoneyFlowYi, -39.55)

  const missing = normalizeTopicCatalogItem({
    sectorCode: 'BK9999',
    sectorName: '空缺样本',
    changePct: null,
    limitUpCount: null,
    stockCount: null,
    upCount: null,
    downCount: null,
    netMoneyFlow: null,
  })
  assert.equal(missing.changePct, null)
  assert.equal(missing.limitUpCount, null)
  assert.equal(missing.netMoneyFlowYi, null)
  assert.equal(missing.resolvedStockCount, 0)
})

test('filterAndSortTopics filters by name, code, and leader/laggard stocks and sinks missing values', () => {
  const topics = [
    normalizeTopicCatalogItem({
      sectorCode: 'BK1184', sectorName: '人形机器人', changePct: -3.35,
      limitUpCount: 0, stockCount: 0, upCount: 29, downCount: 320, netMoneyFlow: -39.5e8,
      leaderStocks: [{ code: '002048', name: '宁波华翔' }],
    }),
    normalizeTopicCatalogItem({
      sectorCode: 'BK1051', sectorName: '昨日连板_含一字', changePct: 4.12,
      limitUpCount: 2, stockCount: 20, upCount: 15, downCount: 3, netMoneyFlow: 12.4e8,
      leaderStocks: [{ code: '600105', name: '永鼎股份' }],
    }),
    normalizeTopicCatalogItem({
      sectorCode: 'BK0901', sectorName: 'AI算力', changePct: null,
      limitUpCount: null, stockCount: 100, upCount: 50, downCount: 50, netMoneyFlow: null,
    }),
  ]

  // Search by leader stock code / name / board code
  assert.deepEqual(
    filterAndSortTopics(topics, { query: '002048', sortBy: 'limit' }).map(t => t.sectorCode),
    ['BK1184'],
  )
  assert.deepEqual(
    filterAndSortTopics(topics, { query: '永鼎', sortBy: 'limit' }).map(t => t.sectorCode),
    ['BK1051'],
  )
  assert.deepEqual(
    filterAndSortTopics(topics, { query: 'bk0901', sortBy: 'limit' }).map(t => t.sectorCode),
    ['BK0901'],
  )

  // Sort by limit / pct / count / money, null always sinks to bottom
  assert.deepEqual(
    filterAndSortTopics(topics, { query: '', sortBy: 'limit' }).map(t => t.sectorCode),
    ['BK1051', 'BK1184', 'BK0901'],
  )
  assert.deepEqual(
    filterAndSortTopics(topics, { query: '', sortBy: 'pct' }).map(t => t.sectorCode),
    ['BK1051', 'BK1184', 'BK0901'],
  )
  assert.deepEqual(
    filterAndSortTopics(topics, { query: '', sortBy: 'count' }).map(t => t.sectorCode),
    ['BK1184', 'BK0901', 'BK1051'],
  )
  assert.deepEqual(
    filterAndSortTopics(topics, { query: '', sortBy: 'money' }).map(t => t.sectorCode),
    ['BK1051', 'BK1184', 'BK0901'],
  )
})

test('resolveInitialTopicCode handles preferred board param case-insensitively with fallback', () => {
  const topics = [{ sectorCode: 'BK1051' }, { sectorCode: 'BK1184' }]
  assert.equal(resolveInitialTopicCode(topics, 'bk1184'), 'BK1184')
  assert.equal(resolveInitialTopicCode(topics, 'BK9999'), 'BK1051')
  assert.equal(resolveInitialTopicCode(topics, ''), 'BK1051')
  assert.equal(resolveInitialTopicCode([], 'BK1184'), '')
})

test('computeTopicOverview and formatters distinguish zero from missing and track partial coverage', () => {
  const topic = normalizeTopicCatalogItem({
    sectorCode: 'BK1184',
    sectorName: '人形机器人',
    changePct: 0,
    limitUpCount: 3,
    stockCount: 0,
    upCount: 200,
    downCount: 150,
    netMoneyFlow: 0,
    tradeDate: '2026-12-30',
  })

  const ov = computeTopicOverview(topic, {
    total: 100,
    expectedTotal: 350,
    partial: true,
    cachedAt: '2026-12-30 10:15:00',
    degraded: false,
    limitUpAvailable: true,
    limitUpCount: 1,
  })

  assert.equal(ov.totalCount, 350)
  assert.equal(ov.upRatioPct, 57.1)
  assert.equal(ov.loadedCount, 100)
  assert.equal(ov.expectedTotal, 350)
  assert.equal(ov.partial, true)
  assert.equal(fmtSignedPct(0), '0.00%')
  assert.equal(fmtSignedPct(null), '—')
  assert.equal(fmtYi(0), '0.00')
  assert.equal(fmtYi(null), '—')
})

test('resolveConstituentsFailureState clears on cross-topic switch and retains stale on same-topic refresh', () => {
  const k1 = buildScopeKey('BK1184', '2026-12-30')
  const k2 = buildScopeKey('BK1051', '2026-12-30')

  assert.deepEqual(
    resolveConstituentsFailureState({ currentScopeKey: k2, failedScopeKey: k2, hasExistingData: false }),
    { clearData: true, showBlockingError: true, retainStale: false },
  )
  assert.deepEqual(
    resolveConstituentsFailureState({ currentScopeKey: k1, failedScopeKey: k1, hasExistingData: true }),
    { clearData: false, showBlockingError: false, retainStale: true },
  )
  // Cross-topic switch (current moved to k2 while k1 failed or k2 failed with k1 old data)
  assert.deepEqual(
    resolveConstituentsFailureState({ currentScopeKey: k2, failedScopeKey: k2, hasExistingData: true, loadedScopeKey: k1 }),
    { clearData: true, showBlockingError: true, retainStale: false },
  )
})

test('normalizeConstituentItem preserves zero vs missing, leading zero codes, and unknown industry', () => {
  const normal = normalizeConstituentItem({
    stockCode: '002048',
    stockName: '宁波华翔',
    industry: '汽车零部件',
    latestPrice: 0,
    changePct: 0,
    turnoverRate: null,
    floatMarketCap: 112.5,
    totalMarketCap: null,
    isLimitUp: false,
  })
  assert.equal(normal.stockCode, '002048')
  assert.equal(normal.latestPrice, 0)
  assert.equal(normal.changePct, 0)
  assert.equal(normal.turnoverRate, null)
  assert.equal(normal.totalMarketCap, null)
  assert.equal(normal.isLimitUp, false)

  const unknownInd = normalizeConstituentItem({
    stockCode: '000001',
    stockName: '平安银行',
    industry: '',
    isLimitUp: null,
  })
  assert.equal(unknownInd.industry, '行业未提供')
  assert.equal(unknownInd.isLimitUp, null)
})

test('buildIndustryChips and groupConstituentsByIndustry keep consistent counts and place 行业未提供 last', () => {
  const stocks = [
    normalizeConstituentItem({ stockCode: '000001', stockName: '甲', industry: '银行', changePct: 10.0, isLimitUp: true }),
    normalizeConstituentItem({ stockCode: '000002', stockName: '乙', industry: '银行', changePct: -2.0, isLimitUp: false }),
    normalizeConstituentItem({ stockCode: '000003', stockName: '丙', industry: '', changePct: null, isLimitUp: false }),
    normalizeConstituentItem({ stockCode: '000004', stockName: '丁', industry: '电气设备', changePct: 1.5, isLimitUp: false }),
    normalizeConstituentItem({ stockCode: '000005', stockName: '戊', industry: '电气设备', changePct: 0.0, isLimitUp: false }),
  ]

  const chips = buildIndustryChips(stocks)
  assert.deepEqual(
    chips.map(c => [c.name, c.count]),
    [['电气设备', 2], ['银行', 2], ['行业未提供', 1]],
  )

  const groups = groupConstituentsByIndustry(stocks, { limitUpAvailable: true })
  assert.deepEqual(groups.map(g => g.groupName), ['电气设备', '银行', '行业未提供'])
  assert.equal(groups[0].avgChangePct, 0.75)
  assert.equal(groups[0].upCount, 1)
  assert.equal(groups[0].downCount, 0)
  assert.equal(groups[0].flatCount, 1)
  assert.equal(groups[0].limitUpCount, 0)
  assert.equal(groups[1].limitUpCount, 1)
  assert.equal(groups[2].avgChangePct, null)

  // When limitUpAvailable=false, limitUpCount in groups must be null (no guessing)
  const groupsNoLimit = groupConstituentsByIndustry(stocks, { limitUpAvailable: false })
  assert.equal(groupsNoLimit[1].limitUpCount, null)
})

test('filterAndSortConstituents filters by query/industry/status and sinks missing sort values', () => {
  const stocks = [
    normalizeConstituentItem({ stockCode: '002048', stockName: '宁波华翔', industry: '汽车零部件', changePct: 10.02, turnoverRate: 6.5, floatMarketCap: 120, totalMarketCap: 130, isLimitUp: true }),
    normalizeConstituentItem({ stockCode: '000001', stockName: '平安银行', industry: '银行', changePct: -1.5, turnoverRate: 1.2, floatMarketCap: 2300, totalMarketCap: 2400, isLimitUp: false }),
    normalizeConstituentItem({ stockCode: '300001', stockName: '特锐德', industry: '电气设备', changePct: 0, turnoverRate: null, floatMarketCap: null, totalMarketCap: 180, isLimitUp: false }),
    normalizeConstituentItem({ stockCode: '688017', stockName: '绿的谐波', industry: '通用设备', changePct: null, turnoverRate: 4.1, floatMarketCap: 210, totalMarketCap: null, isLimitUp: null }),
  ]

  // Query matches code / name / industry
  assert.deepEqual(
    filterAndSortConstituents(stocks, { query: '002048' }).map(s => s.stockCode),
    ['002048'],
  )
  assert.deepEqual(
    filterAndSortConstituents(stocks, { query: '通用设备' }).map(s => s.stockCode),
    ['688017'],
  )

  // Status filters
  assert.deepEqual(filterAndSortConstituents(stocks, { status: 'limit' }).map(s => s.stockCode), ['002048'])
  assert.deepEqual(filterAndSortConstituents(stocks, { status: 'up' }).map(s => s.stockCode), ['002048'])
  assert.deepEqual(filterAndSortConstituents(stocks, { status: 'down' }).map(s => s.stockCode), ['000001'])

  // Industry filter + sort desc/asc always sinks null to bottom
  assert.deepEqual(
    filterAndSortConstituents(stocks, { sortBy: 'pct' }).map(s => s.stockCode),
    ['002048', '300001', '000001', '688017'],
  )
  assert.deepEqual(
    filterAndSortConstituents(stocks, { sortBy: 'pctAsc' }).map(s => s.stockCode),
    ['000001', '300001', '002048', '688017'],
  )
  assert.deepEqual(
    filterAndSortConstituents(stocks, { sortBy: 'turnover' }).map(s => s.stockCode),
    ['002048', '688017', '000001', '300001'],
  )
  assert.deepEqual(
    filterAndSortConstituents(stocks, { sortBy: 'floatCap' }).map(s => s.stockCode),
    ['000001', '688017', '002048', '300001'],
  )
  assert.deepEqual(
    filterAndSortConstituents(stocks, { sortBy: 'totalCap' }).map(s => s.stockCode),
    ['000001', '300001', '002048', '688017'],
  )
  assert.deepEqual(
    filterAndSortConstituents(stocks, { sortBy: 'code' }).map(s => s.stockCode),
    ['000001', '002048', '300001', '688017'],
  )
})

test('paginateConstituents clamps out-of-range page and slices accurately', () => {
  const items = Array.from({ length: 40 }, (_, i) => ({ stockCode: String(i).padStart(6, '0') }))
  const p1 = paginateConstituents(items, 1, 18)
  assert.equal(p1.page, 1)
  assert.equal(p1.totalPages, 3)
  assert.equal(p1.rows.length, 18)

  const pOverflow = paginateConstituents(items, 99, 18)
  assert.equal(pOverflow.page, 3)
  assert.equal(pOverflow.rows.length, 4)
  assert.equal(pOverflow.rows[0].stockCode, '000036')

  const pEmpty = paginateConstituents([], 3, 18)
  assert.equal(pEmpty.page, 1)
  assert.equal(pEmpty.totalPages, 1)
  assert.equal(pEmpty.rows.length, 0)
})

test('filterAndSortConstituents supports fav status via isFavorite predicate', () => {
  const stocks = [
    normalizeConstituentItem({ stockCode: '002048', stockName: '宁波华翔', changePct: 10.0 }),
    normalizeConstituentItem({ stockCode: '000001', stockName: '平安银行', changePct: -1.0 }),
  ]
  const favs = new Set(['000001'])
  assert.deepEqual(
    filterAndSortConstituents(stocks, { status: 'fav', isFavorite: code => favs.has(code) }).map(s => s.stockCode),
    ['000001'],
  )
  assert.deepEqual(filterAndSortConstituents(stocks, { status: 'fav' }), [])
})

test('computeMiniKlineGeometry handles empty, flat-price, and normal OHLC bars without NaN', () => {
  assert.equal(computeMiniKlineGeometry(null), null)
  assert.equal(computeMiniKlineGeometry([]), null)

  // Flat price bars (high === low) must not divide by zero
  const flat = computeMiniKlineGeometry([
    { date: '2026-12-28', open: 10, high: 10, low: 10, close: 10 },
    { date: '2026-12-29', open: 10, high: 10, low: 10, close: 10 },
  ], { width: 90, height: 30 })
  assert.equal(flat.candles.length, 2)
  assert.ok(Number.isFinite(flat.candles[0].bodyY))
  assert.ok(flat.candles[0].bodyH >= 1.3)
  assert.equal(flat.candles[0].isUp, true)

  const geom = computeMiniKlineGeometry([
    { date: '2026-12-28', open: 10.0, high: 11.0, low: 9.5, close: 10.8 },
    { date: '2026-12-29', open: 10.8, high: 10.9, low: 9.8, close: 10.0 },
  ], { width: 90, height: 30 })
  assert.equal(geom.candles.length, 2)
  assert.equal(geom.candles[0].isUp, true)
  assert.equal(geom.candles[1].isUp, false)
  assert.ok(geom.candles[0].wickTop < geom.candles[0].wickBottom)
  assert.ok(geom.candles[0].bodyW >= 2)
})

test('getMissingMiniKlineCodes and mergeMiniKlineCache track attempted misses and enforce LRU cap', () => {
  let cache = new Map()
  cache = mergeMiniKlineCache(cache, ['000001', '002048'], {
    '000001': [{ date: '2026-12-29', open: 10, high: 11, low: 9, close: 10.5 }],
  }, 3)

  assert.equal(cache.get('000001').length, 1)
  assert.deepEqual(cache.get('002048'), [])

  // Only 300001 is missing now (002048 already attempted)
  const missing = getMissingMiniKlineCodes(
    [{ stockCode: '000001' }, { stockCode: '002048' }, { stockCode: '300001' }, { stockCode: '300001' }],
    cache,
  )
  assert.deepEqual(missing, ['300001'])

  // Cap at 3 entries -> adding 300001 + 600519 evicts oldest ('000001')
  cache = mergeMiniKlineCache(cache, ['300001', '600519'], {}, 3)
  assert.equal(cache.size, 3)
  assert.equal(cache.has('000001'), false)
  assert.equal(cache.has('600519'), true)
})

test('buildThemeFactBrief prioritizes verified news, then structural facts, and never fabricates intro', () => {
  const overview = {
    sectorName: '网络安全',
    totalCount: 126,
    limitUpCount: 5,
    cachedAt: '2026-12-30 12:01:34',
    tradeDate: '2026-12-30',
  }
  const constituentsData = {
    stockGroups: [
      { groupName: 'IT服务Ⅱ', count: 35, avgChangePct: 1.2 },
      { groupName: '软件开发', count: 33, avgChangePct: -0.5 },
    ],
    stocks: [
      { stockCode: '002268', stockName: '电科网安', changePct: 10.01, isLimitUp: true },
    ],
  }

  // 1. 有新闻时优先展示最新题材直配快讯 + 实况元数据
  const withNews = buildThemeFactBrief(overview, constituentsData, {
    items: [
      {
        title: '电科网安涨停带动分支异动',
        source: 'ths',
        publishTime: '2026-12-30 11:30:00',
        matchType: 'constituent',
      },
      {
        title: '多部门发文推进关键信息基础设施网络安全建设',
        source: 'cls',
        publishTime: '2026-12-30 11:00:00',
        matchType: 'theme',
      },
    ],
  })
  assert.equal(withNews.tone, 'news')
  assert.match(withNews.text, /多部门发文推进关键信息基础设施网络安全建设/)
  assert.match(withNews.footer, /126 只成分股/)
  assert.match(withNews.footer, /12-30 12:01/)

  // 2. 无新闻时退回纯客观成分结构事实（无模板百科）
  const withStatsOnly = buildThemeFactBrief(overview, constituentsData, { items: [] })
  assert.equal(withStatsOnly.tone, 'stats')
  assert.match(withStatsOnly.text, /IT服务Ⅱ 35 只/)
  assert.match(withStatsOnly.text, /电科网安/)

  // 3. 二者均缺失时显式提示暂无新闻或官方简介
  const empty = buildThemeFactBrief(
    { sectorName: '冷门题材', totalCount: 0, cachedAt: '', tradeDate: '2026-12-30' },
    null,
    { items: [] },
  )
  assert.equal(empty.tone, 'empty')
  assert.match(empty.text, /近 14 日暂无直接相关新闻或官方百科简介/)
})

test('filterThemeNews and formatNewsShortTime handle tabs and timestamp formatting', () => {
  const items = [
    { title: 'a', matchType: 'theme' },
    { title: 'b', matchType: 'constituent' },
  ]
  assert.equal(filterThemeNews(items, 'all').length, 2)
  assert.deepEqual(filterThemeNews(items, 'theme').map(i => i.title), ['a'])
  assert.deepEqual(filterThemeNews(items, 'constituent').map(i => i.title), ['b'])
  assert.equal(formatNewsShortTime('2026-12-30 11:20:33'), '12-30 11:20')
  assert.equal(formatNewsShortTime('2026-12-30'), '2026-12-30')
  assert.equal(formatNewsSourceLabel('em'), '东方财富')
  assert.equal(formatNewsSourceLabel('wscn'), '华尔街见闻')
})

test('pickFittingChipCount and computeCollapsedChipSlice avoid mid-chip clipping and keep active filter visible', () => {
  // widths: [80, 90, 85, 95], gap: 6, available: 180 -> fits 80 + 6 + 90 = 176 <= 180 (count = 2)
  assert.equal(pickFittingChipCount([80, 90, 85, 95], 180, 6), 2)
  assert.equal(pickFittingChipCount([200, 90], 100, 6), 1)
  assert.equal(pickFittingChipCount([], 300, 6), 0)

  const chips = [
    { name: 'IT服务Ⅱ', count: 35 },
    { name: '软件开发', count: 33 },
    { name: '通信设备', count: 12 },
    { name: '电视广播Ⅱ', count: 2 },
  ]
  const normal = computeCollapsedChipSlice(chips, 2, 'all')
  assert.deepEqual(normal.visibleChips.map(c => c.name), ['IT服务Ⅱ', '软件开发'])
  assert.equal(normal.hiddenCount, 2)

  // Active hidden chip should replace last visible slot so it stays visible when collapsed
  const withActive = computeCollapsedChipSlice(chips, 2, '电视广播Ⅱ')
  assert.deepEqual(withActive.visibleChips.map(c => c.name), ['IT服务Ⅱ', '电视广播Ⅱ'])
  assert.equal(withActive.hiddenCount, 2)
})
