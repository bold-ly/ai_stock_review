import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { runInNewContext } from 'node:vm'
import { createPinia, defineStore } from 'pinia'
import { computed, createRenderer, h, KeepAlive, nextTick, onActivated, onDeactivated, onMounted, onUnmounted, ref } from 'vue'
import { parse } from 'vue/compiler-sfc'
import { getTradingStatusInfo, isAsharesTradingTime } from '../../utils/tradingTime.js'

const component = readFileSync(new URL('../CapitalDarkPool.vue', import.meta.url), 'utf8')
const setup = parse(component).descriptor.scriptSetup.content
const storeSource = readFileSync(new URL('../../stores/refresh.js', import.meta.url), 'utf8')
const tick = () => new Promise(resolve => setImmediate(resolve))

// Run the page's lifecycle and refresh functions with Vue and Pinia, without a DOM or network.
function section(start, end) {
  const from = setup.indexOf(start)
  const to = setup.indexOf(end, from + start.length)
  assert.ok(from >= 0 && to > from, `Missing source section ${start}`)
  return setup.slice(from, to)
}

function deferred() {
  let resolve, reject
  const promise = new Promise((yes, no) => { resolve = yes; reject = no })
  return { promise, resolve, reject }
}

function createFixture() {
  let now = 1000
  class TestDate extends Date { static now() { return now } }
  const useStore = runInNewContext(
    storeSource.replace(/^import[^\n]*\n/gm, '').replace('export const', 'const') + '\nuseRefreshStore',
    {
      computed, defineStore, ref, getTradingStatusInfo, isAsharesTradingTime,
      Date: TestDate, document: { hidden: false }, localStorage: { getItem: () => null },
    },
  )
  const store = useStore(createPinia())
  const dateRequests = []
  const panelRequests = []
  const visible = ref(true)
  let holdPanels = false

  function fetchPanel(panel) {
    const request = { panel, ...deferred() }
    panelRequests.push(request)
    if (!holdPanels) request.resolve({ ok: true })
    return request.promise
  }

  const lifecycle = {
    AbortController, clearTimeout, nextTick, onActivated, onDeactivated, onMounted, onUnmounted,
    searchTimer: null, datesCtrl: null, datesSeq: 0, refreshSeq: 0,
    overviewCtrl: null, rankingCtrl: null, intradayCtrl: null, detailCtrl: null,
    intradayChart: null, scatterChart: null, historyChart: null,
    availableDates: ref([]), selectedDate: ref(''), refreshing: ref(false),
    attachListeners: () => {}, detachListeners: () => {},
    isRequestCanceled: err => err.name === 'AbortError',
    getDarkPoolDates({ signal }) {
      const request = { signal, ...deferred() }
      dateRequests.push(request)
      signal.addEventListener('abort', () => request.reject(signal.reason), { once: true })
      return request.promise
    },
    fetchOverview: () => fetchPanel('overview'),
    fetchRanking: () => fetchPanel('ranking'),
    fetchIntraday: () => fetchPanel('intraday'),
    useAutoRefresh: (name, handler) => store.registerPage(name, handler),
  }

  const view = {
    name: 'DarkPoolFixture',
    setup() {
      const pageState = setup.match(/^let (?:isPageActive|hasMountedOnce|stopHistoryObserver) = .*$/gm).join('\n')
      runInNewContext([
        pageState,
        section('async function loadDates(', 'async function fetchOverview('),
        section('async function loadAll(', 'async function handleManualRefresh('),
        setup.slice(setup.indexOf('function cancelAllPending(')),
      ].join('\n'), lifecycle)
      return () => h('div')
    },
  }

  function remove(node) {
    const siblings = node.parent?.children
    if (siblings?.includes(node)) siblings.splice(siblings.indexOf(node), 1)
  }
  const createNode = () => ({ children: [] })
  const renderer = createRenderer({
    createElement: createNode, createText: createNode, createComment: createNode,
    patchProp: () => {}, setText: () => {}, setElementText: () => {}, remove,
    parentNode: node => node.parent,
    nextSibling: node => node.parent?.children[node.parent.children.indexOf(node) + 1],
    insert(node, parent, anchor) {
      remove(node)
      node.parent = parent
      const index = anchor ? parent.children.indexOf(anchor) : parent.children.length
      parent.children.splice(index, 0, node)
    },
  })
  const app = renderer.createApp({ render: () => h(KeepAlive, null, () => visible.value ? h(view) : h('span')) })
  app.mount(createNode())

  return {
    app, store, visible, dateRequests, panelRequests,
    holdPanels() { holdPanels = true },
    setTime(value) { now = value },
    resolveDates() {
      dateRequests.at(-1).resolve({ success: true, data: { dates: ['2026-12-29'], latestDate: '2026-12-29' } })
    },
  }
}

test('DP-12: KeepAlive 首次进入只加载一次日期，重新激活复用日期', async (t) => {
  const f = createFixture()
  t.after(() => f.app.unmount())
  await tick()
  assert.deepEqual(f.dateRequests.map(request => request.signal.aborted), [false])
  assert.equal(f.panelRequests.length, 0)
  f.resolveDates()
  await tick()
  assert.equal(f.panelRequests.length, 3)

  f.visible.value = false
  await nextTick()
  f.visible.value = true
  await tick()
  assert.equal(f.dateRequests.length, 1)
  assert.equal(f.panelRequests.length, 6)
})

test('DP-12: 首次日期加载失活取消后，重新激活仅重试一次', async (t) => {
  const f = createFixture()
  t.after(() => f.app.unmount())
  f.visible.value = false
  await tick()
  assert.deepEqual(f.dateRequests.map(request => request.signal.aborted), [true])
  assert.equal(f.panelRequests.length, 0)

  f.visible.value = true
  await tick()
  assert.deepEqual(f.dateRequests.map(request => request.signal.aborted), [true, false])
  f.resolveDates()
  await tick()
  assert.equal(f.panelRequests.length, 3)
})

for (const [outcome, lastPanel] of [['成功', { ok: true }], ['取消', { ok: false, canceled: true }]]) {
  test(`DP-12: 自动刷新等待最后一个请求${outcome}后才释放锁`, async (t) => {
    const f = createFixture()
    t.after(() => f.app.unmount())
    f.resolveDates()
    await tick()
    f.panelRequests.length = 0
    f.holdPanels()

    f.setTime(2000)
    const pending = f.store.executeRefresh()
    await tick()
    assert.equal(f.store.isRefreshing, true)
    assert.equal(f.store.lastRefreshedAt, 1000)
    await f.store.executeRefresh()
    assert.deepEqual(f.panelRequests.map(request => request.panel), ['overview', 'ranking', 'intraday'])

    f.panelRequests[0].resolve({ ok: true })
    f.panelRequests[1].resolve({ ok: false })
    await tick()
    assert.equal(f.store.isRefreshing, true)
    assert.equal(f.store.lastRefreshedAt, 1000)

    f.setTime(3000)
    f.panelRequests[2].resolve(lastPanel)
    await pending
    assert.equal(f.store.isRefreshing, false)
    assert.equal(f.store.lastRefreshedAt, 3000)
  })
}
