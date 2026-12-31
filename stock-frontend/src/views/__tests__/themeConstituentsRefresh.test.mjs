import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { runInNewContext } from 'node:vm'
import { createPinia, defineStore } from 'pinia'
import {
  compile,
  computed,
  createRenderer,
  h,
  KeepAlive,
  nextTick,
  onActivated,
  onDeactivated,
  onMounted,
  onUnmounted,
  ref,
} from 'vue'
import { parse } from 'vue/compiler-sfc'
import { getTradingStatusInfo, isAsharesTradingTime } from '../../utils/tradingTime.js'
import * as utils from '../../utils/themeConstituentsUtils.js'

const component = readFileSync(new URL('../ThemeConstituents.vue', import.meta.url), 'utf8')
const { scriptSetup, template } = parse(component).descriptor
const setup = scriptSetup.content
const storeSource = readFileSync(new URL('../../stores/refresh.js', import.meta.url), 'utf8')
const tick = () => new Promise((resolve) => setImmediate(resolve))

function section(start, end) {
  const from = setup.indexOf(start)
  const to = setup.indexOf(end, from + start.length)
  assert.ok(from >= 0 && to > from, `Missing source section ${start}`)
  return setup.slice(from, to)
}

function deferred() {
  let resolve, reject
  const promise = new Promise((yes, no) => {
    resolve = yes
    reject = no
  })
  return { promise, resolve, reject }
}

function templateElement(className, node = template.ast) {
  if (node.props?.some(prop =>
    prop.name === 'class' && prop.value?.content?.split(/\s+/).includes(className))) {
    return node
  }
  for (const child of node.children || []) {
    const match = templateElement(className, child)
    if (match) return match
  }
  return null
}

function findVNode(node, predicate) {
  if (predicate(node)) return node
  for (const child of Array.isArray(node?.children) ? node.children : []) {
    const match = findVNode(child, predicate)
    if (match) return match
  }
  return null
}

function vnodeText(node) {
  if (typeof node?.children === 'string') return node.children
  return Array.isArray(node?.children) ? node.children.map(vnodeText).join('') : ''
}

function createFixture() {
  let now = 1000
  class TestDate extends Date {
    static now() {
      return now
    }
  }
  const useStore = runInNewContext(
    storeSource.replace(/^import[^\n]*\n/gm, '').replace('export const', 'const') + '\nuseRefreshStore',
    {
      computed,
      defineStore,
      ref,
      getTradingStatusInfo,
      isAsharesTradingTime,
      Date: TestDate,
      document: { hidden: false },
      localStorage: { getItem: () => null },
    },
  )
  const store = useStore(createPinia())
  const realtimeRequests = []
  const datesRequests = []
  const constituentsRequests = []
  const miniKlineRequests = []
  const newsRequests = []
  const diagnosisCalls = []
  const watchlistToggles = []
  const visible = ref(true)
  const pagedTable = ref({ rows: [] })

  const ctx = {
    AbortController,
    computed,
    nextTick,
    ref,
    ResizeObserver: undefined,
    watch: () => {},
    onActivated,
    onDeactivated,
    onMounted,
    onUnmounted,
    defineOptions: () => {},
    ElMessage: { success: () => {}, warning: () => {} },
    route: { query: {} },
    router: { replace: async () => {} },
    watchlistStore: {
      ensureLoaded: async () => {},
      has: () => false,
      toggle: async (code, name) => {
        watchlistToggles.push({ code, name })
        return { success: true, inWatchlist: true }
      },
    },
    openStockDiagnosis: (code, name, contextList) => {
      diagnosisCalls.push({ code, name, contextList })
    },
    normalizeStockCode: (code) => (/^\d{6}$/.test(String(code || '').trim()) ? String(code).trim() : ''),
    topicSortOptions: [],
    topics: ref([]),
    topicQuery: ref(''),
    topicSort: ref('limit'),
    selectedBoardCode: ref(''),
    viewMode: ref('grid'),
    stockQuery: ref(''),
    statusFilter: ref('all'),
    industryFilter: ref('all'),
    stockSort: ref('pct'),
    tablePage: ref(1),
    tablePageSize: 18,
    collapsedGroups: ref(new Set()),
    resultsScrollRef: ref(null),
    tableWrapRef: ref(null),
    catalogLoading: ref(false),
    catalogError: ref(''),
    refreshing: ref(false),
    catalogMeta: ref({ tradeDate: '', requestedDate: '', cachedAt: '', isFallback: false }),
    constituentsLoading: ref(false),
    constituentsError: ref(''),
    constituentsData: ref(null),
    loadedScopeKey: ref(''),
    sameTopicRefreshFailed: ref(false),
    materialsDrawerOpen: ref(false),
    newsDrawerOpen: ref(false),
    newsTab: ref('all'),
    newsLoading: ref(false),
    newsError: ref(''),
    themeNewsData: ref(null),
    industryChipsExpanded: ref(false),
    industryStripRef: ref(null),
    industryMeasureRef: ref(null),
    collapsedChipCount: ref(0),
    selectedTopic: ref(null),
    overview: ref(null),
    industryChips: ref([]),
    miniKlineCache: ref(new Map()),
    miniKlineLoading: ref(false),
    miniKlineError: ref(''),
    pagedTable,
    filteredStocks: ref([]),
    isRequestCanceled: (err) => err?.name === 'AbortError' || err?.code === 'ERR_CANCELED',
    getSectorsRealtime(params, opts = {}) {
      const req = { params, signal: opts.signal, ...deferred() }
      realtimeRequests.push(req)
      opts.signal?.addEventListener('abort', () => {
        const e = new Error('aborted')
        e.name = 'AbortError'
        req.reject(e)
      }, { once: true })
      return req.promise
    },
    getSectorDates(params, opts = {}) {
      const req = { params, signal: opts.signal, ...deferred() }
      datesRequests.push(req)
      opts.signal?.addEventListener('abort', () => {
        const e = new Error('aborted')
        e.name = 'AbortError'
        req.reject(e)
      }, { once: true })
      return req.promise
    },
    getThemeConstituents(params, opts = {}) {
      const req = { params, signal: opts.signal, ...deferred() }
      constituentsRequests.push(req)
      opts.signal?.addEventListener('abort', () => {
        const e = new Error('aborted')
        e.name = 'AbortError'
        req.reject(e)
      }, { once: true })
      return req.promise
    },
    getThemeMiniKlines(payload, opts = {}) {
      const req = { payload, signal: opts.signal, ...deferred() }
      miniKlineRequests.push(req)
      opts.signal?.addEventListener('abort', () => {
        const e = new Error('aborted')
        e.name = 'AbortError'
        req.reject(e)
      }, { once: true })
      return req.promise
    },
    getThemeNews(params, opts = {}) {
      const req = { params, signal: opts.signal, ...deferred() }
      newsRequests.push(req)
      opts.signal?.addEventListener('abort', () => {
        const e = new Error('aborted')
        e.name = 'AbortError'
        req.reject(e)
      }, { once: true })
      return req.promise
    },
    useAutoRefresh: (name, handler) => store.registerPage(name, handler),
    ...utils,
  }

  const view = {
    name: 'ThemeConstituentsFixture',
    setup() {
      const stateLines = setup.match(/^let (?:isPageActive|catalogSeq|constituentsSeq|miniKlineSeq|newsSeq|catalogAbort|constituentsAbort|miniKlineAbort|newsAbort|industryResizeObserver) = .*$/gm).join('\n')
      const body = section('function abortCatalogRequest(', 'useAutoRefresh(')
      runInNewContext(
        [
          stateLines,
          section('const miniKlineLatestDate =', 'const hasActiveStockFilters ='),
          body,
          'onMounted(() => { isPageActive = true; loadCatalog() })',
          'onDeactivated(() => { isPageActive = false; cancelAllPending() })',
          'onUnmounted(() => { isPageActive = false; cancelAllPending() })',
          `Object.assign(globalThis, {
            __selectTopic: selectTopic,
            __handleManualRefresh: handleManualRefresh,
            __handleAutoRefresh: handleAutoRefresh,
            __switchViewMode: switchViewMode,
            __setIndustryFilter: setIndustryFilter,
            __toggleGroupCollapse: toggleGroupCollapse,
            __loadThemeNews: loadThemeNews,
            __loadMiniKlinesForRows(rows) {
              pagedTable.value = { rows }
              return loadMiniKlinesForRows(rows)
            },
            __handleOpenStock: handleOpenStock,
            __handleToggleWatchlist: handleToggleWatchlist,
            miniKlineLatestDate,
          })`,
        ].join('\n'),
        ctx,
      )
      return () => h('div')
    },
  }

  function remove(node) {
    const siblings = node.parent?.children
    if (siblings?.includes(node)) siblings.splice(siblings.indexOf(node), 1)
  }
  const createNode = () => ({ children: [] })
  const renderer = createRenderer({
    createElement: createNode,
    createText: createNode,
    createComment: createNode,
    setElementText() {},
    setText() {},
    parentNode: (node) => node.parent ?? null,
    nextSibling: (node) => {
      const siblings = node.parent?.children
      if (!siblings) return null
      return siblings[siblings.indexOf(node) + 1] ?? null
    },
    insert(child, parent, anchor = null) {
      remove(child)
      child.parent = parent
      const idx = anchor ? parent.children.indexOf(anchor) : -1
      parent.children.splice(idx >= 0 ? idx : parent.children.length, 0, child)
    },
    remove(child) {
      remove(child)
      child.parent = null
    },
    patchProp() {},
  })
  const root = createNode()
  renderer.render(h(() => (visible.value ? h(KeepAlive, null, { default: () => h(view) }) : null)), root)

  return { ctx, visible, realtimeRequests, datesRequests, constituentsRequests, miniKlineRequests, newsRequests, diagnosisCalls, watchlistToggles, renderer, root }
}

test('ThemeConstituents aborts old topic request on fast switch and clears on deactivation', async () => {
  const f = createFixture()
  await tick()

  assert.equal(f.realtimeRequests.length, 1)
  assert.equal(f.realtimeRequests[0].params.from_db, true)

  // Empty today -> fallback to dates -> archive realtime
  f.realtimeRequests[0].resolve({ data: { items: [], requestedDate: '2026-12-30' } })
  await tick()
  assert.equal(f.datesRequests.length, 1)
  f.datesRequests[0].resolve({ data: ['2026-12-29'] })
  await tick()
  assert.equal(f.realtimeRequests.length, 2)
  assert.equal(f.realtimeRequests[1].params.trade_date, '2026-12-29')

  f.realtimeRequests[1].resolve({
    data: {
      tradeDate: '2026-12-29',
      items: [
        { sectorCode: 'BK1051', sectorName: '题材A', limitUpCount: 2, changePct: 3.1, upCount: 10, downCount: 2 },
        { sectorCode: 'BK1184', sectorName: '题材B', limitUpCount: 0, changePct: -1.2, upCount: 5, downCount: 20 },
      ],
    },
  })
  await tick()
  assert.equal(f.ctx.catalogMeta.value.isFallback, true)
  assert.equal(f.ctx.selectedBoardCode.value, 'BK1051')
  assert.equal(f.constituentsRequests.length, 1)

  // Rapidly switch to BK1184 before BK1051 finishes -> BK1051 signal must abort
  f.ctx.__selectTopic('BK1184')
  await tick()
  assert.equal(f.constituentsRequests[0].signal.aborted, true)
  assert.equal(f.constituentsRequests.length, 2)
  assert.equal(f.constituentsRequests[1].params.board_code, 'BK1184')

  f.constituentsRequests[1].resolve({
    success: true,
    data: { boardCode: 'BK1184', total: 10, stockGroups: [{ groupName: '通用设备', count: 10 }] },
  })
  await tick()
  assert.equal(f.ctx.constituentsData.value.boardCode, 'BK1184')

  // Switching viewMode & filtering must NOT issue any extra /constituents request
  const callsBeforeSwitch = f.constituentsRequests.length
  f.ctx.__setIndustryFilter('通用设备')
  f.ctx.__toggleGroupCollapse('通用设备')
  f.ctx.__switchViewMode('table')
  await tick()
  assert.equal(f.constituentsRequests.length, callsBeforeSwitch)
  assert.equal(f.ctx.viewMode.value, 'table')

  // Stage 4: mini K-line batch load aborts old in-flight, caches results, and skips already-cached codes
  const mkPromise0 = f.ctx.__loadMiniKlinesForRows([{ stockCode: '002048' }, { stockCode: '300001' }])
  const mkPromise1 = f.ctx.__loadMiniKlinesForRows([{ stockCode: '002048' }, { stockCode: '300001' }])
  assert.equal(f.miniKlineRequests.length, 2)
  assert.equal(f.miniKlineRequests[0].signal.aborted, true)
  await mkPromise0
  f.miniKlineRequests[1].resolve({
    success: true,
    data: {
      latestDate: '2026-12-29',
      items: { '002048': [{ date: '2026-12-29', open: 10, high: 11, low: 9.8, close: 10.6 }] },
    },
  })
  await mkPromise1
  assert.equal(f.ctx.miniKlineLatestDate.value, '2026-12-29')
  // Re-calling with same codes hits session cache (no 3rd request)
  await f.ctx.__loadMiniKlinesForRows([{ stockCode: '002048' }, { stockCode: '300001' }])
  assert.equal(f.miniKlineRequests.length, 2)

  // Stage 4: stock diagnosis & watchlist toggle wiring
  f.ctx.filteredStocks.value = [{ stockCode: '002048', stockName: '宁波华翔' }]
  f.ctx.__handleOpenStock({ stockCode: '002048', stockName: '宁波华翔' })
  assert.equal(f.diagnosisCalls.length, 1)
  assert.deepEqual(
    JSON.parse(JSON.stringify(f.diagnosisCalls[0].contextList)),
    [{ code: '002048', name: '宁波华翔' }],
  )
  await f.ctx.__handleToggleWatchlist({ stockCode: '002048', stockName: '宁波华翔' })
  assert.equal(f.watchlistToggles.length, 1)

  // Switching to another topic resets stockQuery/industryFilter/collapsedGroups
  f.ctx.stockQuery.value = '002048'
  f.ctx.__selectTopic('BK1051')
  await tick()
  assert.equal(f.ctx.stockQuery.value, '')
  assert.equal(f.ctx.industryFilter.value, 'all')
  assert.equal(f.ctx.collapsedGroups.value.size, 0)
  f.constituentsRequests[2].resolve({
    success: true,
    data: { boardCode: 'BK1051', total: 1, stockGroups: [] },
  })
  await tick()

  // Deactivate page while manual refresh in flight -> aborts pending and resets loading flags
  f.ctx.__handleManualRefresh()
  await tick()
  f.visible.value = false
  await nextTick()
  await tick()
  assert.equal(f.ctx.catalogLoading.value, false)
  assert.equal(f.ctx.constituentsLoading.value, false)
  assert.equal(f.ctx.refreshing.value, false)

  f.renderer.render(null, f.root)
})

test('ThemeConstituents retains data on same-topic refresh failure and clears on cross-topic failure', async () => {
  const f = createFixture()
  await tick()

  f.realtimeRequests[0].resolve({
    data: {
      tradeDate: '2026-12-30',
      items: [
        { sectorCode: 'BK1051', sectorName: '题材A', limitUpCount: 2, changePct: 3.1, upCount: 10, downCount: 2 },
        { sectorCode: 'BK1184', sectorName: '题材B', limitUpCount: 0, changePct: -1.2, upCount: 5, downCount: 20 },
      ],
    },
  })
  await tick()

  f.constituentsRequests[0].resolve({
    success: true,
    data: { boardCode: 'BK1051', total: 12, stockGroups: [] },
  })
  await tick()
  assert.equal(f.ctx.constituentsData.value.total, 12)

  // Same-topic refresh fails -> retains old data + marks sameTopicRefreshFailed
  f.ctx.__handleManualRefresh()
  await tick()
  f.realtimeRequests[1].resolve({
    data: {
      tradeDate: '2026-12-30',
      items: [
        { sectorCode: 'BK1051', sectorName: '题材A', limitUpCount: 2, changePct: 3.1, upCount: 10, downCount: 2 },
        { sectorCode: 'BK1184', sectorName: '题材B', limitUpCount: 0, changePct: -1.2, upCount: 5, downCount: 20 },
      ],
    },
  })
  await tick()
  f.constituentsRequests[1].reject(new Error('503 cooling'))
  await tick()
  assert.equal(f.ctx.constituentsData.value.total, 12)
  assert.equal(f.ctx.sameTopicRefreshFailed.value, true)

  // Cross-topic switch fails -> clears old data & shows error
  f.ctx.__selectTopic('BK1184')
  await tick()
  assert.equal(f.ctx.constituentsData.value, null)
  f.constituentsRequests[2].reject(new Error('upstream down'))
  await tick()
  assert.equal(f.ctx.constituentsData.value, null)
  assert.equal(f.ctx.constituentsError.value, 'upstream down')

  f.renderer.render(null, f.root)
})

test('ThemeConstituents refreshes limit-up scope when the selected board survives a date rollover', async () => {
  const f = createFixture()
  const archive = (tradeDate) => ({
    data: { tradeDate, items: [{ sectorCode: 'BK1051', sectorName: '题材A', tradeDate }] },
  })

  try {
    await tick()
    f.realtimeRequests[0].resolve(archive('2026-12-29'))
    await tick()
    f.constituentsRequests[0].resolve({
      success: true,
      data: { boardCode: 'BK1051', limitUpTradeDate: '2026-12-29', limitUpAvailable: true, stocks: [] },
    })
    await tick()

    const refresh = f.ctx.__handleAutoRefresh()
    f.realtimeRequests[1].resolve(archive('2026-12-30'))
    await tick()

    assert.equal(f.ctx.catalogMeta.value.tradeDate, '2026-12-30')
    assert.equal(f.constituentsRequests[1]?.params.trade_date, '2026-12-30')
    assert.notEqual(f.ctx.constituentsData.value?.limitUpTradeDate, '2026-12-29')
    f.constituentsRequests[1].resolve({
      success: true,
      data: { boardCode: 'BK1051', limitUpTradeDate: '2026-12-30', limitUpAvailable: true, stocks: [] },
    })
    await refresh
    assert.equal(f.ctx.constituentsData.value?.limitUpTradeDate, '2026-12-30')
  } finally {
    f.renderer.render(null, f.root)
  }
})

test('ThemeConstituents shows the current K-line error and retry even when a date is available', () => {
  const render = compile(templateElement('tc-result-actions').loc.source)
  const retryCalls = []
  const rows = [{ stockCode: '000018' }, { stockCode: '000019' }]
  const actions = render({
    viewMode: 'table',
    tablePageSize: 18,
    pagedTable: { page: 2, totalPages: 2, rows },
    miniKlineLatestDate: '2026-12-29',
    miniKlineError: '日线读取失败',
    loadMiniKlinesForRows: visibleRows => retryCalls.push(visibleRows),
  }, [])

  assert.match(vnodeText(actions), /日线读取失败/)
  assert.doesNotMatch(vnodeText(actions), /本地日线/)
  const retry = findVNode(actions, node => node?.props?.class === 'tc-inline-retry')
  assert.ok(retry)
  retry.props.onClick({})
  assert.deepEqual(retryCalls, [rows])
})

test('ThemeConstituents cancels a pending K-line page when returning to cached rows', async () => {
  const f = createFixture()
  try {
    f.ctx.__switchViewMode('table')
    const firstPage = [{ stockCode: '000001' }]
    const secondPage = [{ stockCode: '000019' }]
    const firstLoad = f.ctx.__loadMiniKlinesForRows(firstPage)
    f.miniKlineRequests[0].resolve({
      success: true,
      data: { latestDate: '2026-12-29', items: { '000001': [{ date: '2026-12-29' }] } },
    })
    assert.equal(await firstLoad, true)
    assert.equal(f.ctx.miniKlineLatestDate.value, '2026-12-29')

    const secondLoad = f.ctx.__loadMiniKlinesForRows(secondPage)
    assert.equal(f.ctx.miniKlineLatestDate.value, '')
    assert.equal(await f.ctx.__loadMiniKlinesForRows(firstPage), true)
    assert.equal(f.miniKlineRequests[1].signal.aborted, true)
    assert.equal(await secondLoad, false)
    assert.equal(f.ctx.miniKlineLoading.value, false)
    assert.equal(f.ctx.miniKlineError.value, '')
    assert.equal(f.ctx.miniKlineLatestDate.value, '2026-12-29')
    assert.equal(f.miniKlineRequests.length, 2)
  } finally {
    f.renderer.render(null, f.root)
  }
})

test('ThemeConstituents leaves Enter and Space on star buttons to native button activation', () => {
  const s = { stockCode: '000001' }
  for (const [parentClass, buttonClass] of [['tc-stock-tile', 'tc-tile-star'], ['tc-table-row', 'tc-star-btn']]) {
    const parent = templateElement(parentClass)
    const button = templateElement(buttonClass, parent)
    const eventProps = node => node.props.filter(prop => prop.name === 'on').map(prop => prop.loc.source).join(' ')
    const renderParent = compile(`<${parent.tag} ${eventProps(parent)}></${parent.tag}>`)
    const renderButton = compile(`<button ${eventProps(button)}></button>`)
    const diagnosis = []
    const favorites = []
    const scope = { s, handleOpenStock: row => diagnosis.push(row), handleToggleWatchlist: row => favorites.push(row) }
    const vnode = renderParent(scope, [])
    const star = renderButton(scope, [])
    const rowElement = {}
    const starElement = {}
    const keydown = (key, target) => {
      let prevented = false
      const event = { key, target, currentTarget: rowElement, preventDefault: () => { prevented = true } }
      for (const handler of [vnode.props.onKeydown].flat()) handler?.(event)
      return prevented
    }

    for (const key of ['Enter', ' ']) {
      assert.equal(keydown(key, starElement), false, `${buttonClass} must retain the native ${key} action`)
      assert.equal(diagnosis.length, 0)
      star.props.onClick({ stopPropagation() {} })
    }
    assert.deepEqual(favorites, [s, s])
    assert.equal(keydown('Enter', rowElement), true)
    assert.deepEqual(diagnosis, [s])
  }
})

test('ThemeConstituents removes top heading/breadcrumb and houses news/materials/refresh in overview bar', () => {
  assert.equal(templateElement('tc-breadcrumb'), null)
  assert.equal(templateElement('tc-heading'), null)
  assert.ok(templateElement('tc-brief-callout'))
  assert.ok(templateElement('tc-subgroup-toggle'))
  assert.ok(templateElement('tc-overview-actions'))
  assert.ok(template.content.includes('相关新闻'))
  assert.equal(template.content.includes('数据口径'), false)
  assert.equal(template.content.includes('纯读系统本地资讯库近 14 日跨源去重记录'), false)
  assert.equal(template.content.includes('不包含产业链映射或虚构百科介绍'), false)
  assert.equal(template.content.includes('降级快照'), false)
})

test('ThemeConstituents hides flatCount when zero and renders it only when greater than zero', () => {
  const render = compile(templateElement('tc-breadth-metric').loc.source)
  const zeroFlat = render({ overview: { upCount: 107, downCount: 278, flatCount: 0 } }, [])
  assert.match(vnodeText(zeroFlat), /107 涨/)
  assert.match(vnodeText(zeroFlat), /278 跌/)
  assert.doesNotMatch(vnodeText(zeroFlat), /平/)

  const posFlat = render({ overview: { upCount: 10, downCount: 5, flatCount: 3 } }, [])
  assert.match(vnodeText(posFlat), /3 平/)
})

test('ThemeConstituents aborts stale theme news requests on topic switch and deactivation', async () => {
  const f = createFixture()
  try {
    await tick()
    f.realtimeRequests[0].resolve({
      data: {
        tradeDate: '2026-12-30',
        items: [
          { sectorCode: 'BK1051', sectorName: '题材A', tradeDate: '2026-12-30' },
          { sectorCode: 'BK1184', sectorName: '题材B', tradeDate: '2026-12-30' },
        ],
      },
    })
    await tick()
    f.constituentsRequests[0].resolve({
      success: true,
      data: { boardCode: 'BK1051', boardName: '题材A', stocks: [] },
    })
    await tick()

    // 成分股成功后自动触发题材相关新闻加载
    assert.equal(f.newsRequests.length, 1)
    assert.equal(f.newsRequests[0].params.board_code, 'BK1051')
    assert.equal(f.newsRequests[0].params.limit, 20)

    // 快速切到 BK1184：中止上一条新闻并清空 themeNewsData
    f.ctx.__selectTopic('BK1184')
    await tick()
    assert.equal(f.newsRequests[0].signal.aborted, true)
    assert.equal(f.ctx.themeNewsData.value, null)

    f.constituentsRequests[1].resolve({
      success: true,
      data: { boardCode: 'BK1184', boardName: '题材B', stocks: [] },
    })
    await tick()
    assert.equal(f.newsRequests.length, 2)
    assert.equal(f.newsRequests[1].params.board_code, 'BK1184')

    // 切页失活（KeepAlive onDeactivated）须中止在途新闻请求
    f.visible.value = false
    await tick()
    assert.equal(f.newsRequests[1].signal.aborted, true)
  } finally {
    f.renderer.render(null, f.root)
  }
})
