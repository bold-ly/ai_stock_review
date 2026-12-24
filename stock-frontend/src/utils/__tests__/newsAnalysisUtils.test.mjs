import test from 'node:test'
import assert from 'node:assert/strict'
import {
  formatNewsMoneyYuan,
  getSentimentTagMeta,
  getStreamSourceTexts,
  countNewsMentions,
  createLatestNewsRequest,
  buildResonanceRows,
  buildStyleTagChips,
  filterResonanceRows,
  loadMissingStockMaterials,
  matchWatchlistNews,
  resolveAssetQuote,
} from '../newsAnalysisUtils.js'

test('formatNewsMoneyYuan and getSentimentTagMeta format values and handle missing', () => {
  assert.equal(formatNewsMoneyYuan(7720000000, true), '+77.20亿')
  assert.equal(formatNewsMoneyYuan(-38650000, true), '-3865万')
  assert.equal(formatNewsMoneyYuan(null, true), '--')
  assert.equal(getSentimentTagMeta('positive').label, '偏积极')
  assert.equal(getSentimentTagMeta('pos').label, '偏积极')
  assert.equal(getSentimentTagMeta('negative').label, '偏消极')
  assert.equal(getSentimentTagMeta('neg').label, '偏消极')
  assert.equal(getSentimentTagMeta('neutral').label, '中性')
})

test('countNewsMentions matches across title and content with >=2 char terms', () => {
  const news = [
    { title: '人形机器人量产提速', content: '执行器环节出货增加' },
    { title: '黄金期价高位震荡', content: '关注海外数据' },
  ]
  assert.equal(countNewsMentions(news, ['人形机器人', '执行器']).length, 1)
  assert.equal(countNewsMentions(news, ['A']).length, 0)
})

test('report playback reads marketProfile.riskNote from the API contract', () => {
  assert.equal(getStreamSourceTexts({ marketProfile: { riskNote: '成交缩量，波动加大' } }).riskNote, '成交缩量，波动加大')
  assert.equal(getStreamSourceTexts({ marketProfile: {} }).riskNote, '')
})

test('superseding a date or leaving the page invalidates late responses and their cleanup', async () => {
  const requests = createLatestNewsRequest()
  const first = requests.begin()
  const second = requests.begin()
  assert.equal(first.aborted, true)
  assert.equal(requests.isCurrent(first), false)
  assert.equal(requests.finish(first), false)
  assert.equal(requests.isCurrent(second), true)
  requests.cancel()
  assert.equal(second.aborted, true)
  assert.equal(requests.isCurrent(second), false)
  assert.equal(requests.finish(second), false)
  const resumed = requests.begin()
  assert.equal(requests.finish(resumed), true)
  assert.equal(resumed.aborted, false)
})

test('stock materials retry failed tabs and cache successful empty tabs', async () => {
  const failed = await loadMissingStockMaterials({}, () => Promise.reject(new Error('offline')))
  assert.deepEqual(failed, { materials: {}, failedTabs: ['notice', 'news'] })
  const partial = await loadMissingStockMaterials(failed.materials, async tab => tab === 'notice'
    ? { success: true, data: { items: [] } }
    : { success: false, data: { items: [] } })
  assert.deepEqual(partial, { materials: { notice: [] }, failedTabs: ['news'] })
  const retried = await loadMissingStockMaterials(partial.materials, async tab => {
    assert.equal(tab, 'news')
    return { success: true, data: { items: [{ title: '新闻' }] } }
  })
  assert.deepEqual(retried, { materials: { notice: [], news: [{ title: '新闻' }] }, failedTabs: [] })
})

test('buildResonanceRows preserves missing figures and true market zeroes', () => {
  const themes = ['钢铁', '银行', '黄金', '算力', '军工', '港口']
  const industries = [
    { name: '钢铁', pct: '0', flow: null, leaderPct: ' ' },
    { name: '银行', pct: ' ', flow: '0' },
    { name: '黄金', pct: -1, flow: ' ' },
    { name: '港口', pct: -1, flow: '0' },
  ]
  const concepts = [
    { sectorName: '算力', avgChange: '0', netMoneyFlow: 0, limitUpCount: '0' },
    { sectorName: '军工', avgChange: '', netMoneyFlow: undefined, limitUpCount: '' },
  ]
  const groups = [{ name: '算力', stocks: [{ code: '000001' }] }, { name: '港口', stocks: [] }]
  const overview = { industryTrends: themes.map(name => ({ name })) }
  const rows = Object.fromEntries(buildResonanceRows(overview, concepts, groups, [], industries).map(row => [row.name, row]))

  assert.equal(rows.钢铁.matchedSector.avgChange, 0)
  assert.equal(rows.钢铁.matchedSector.netMoneyFlow, null)
  assert.equal(rows.钢铁.matchedSector.leaderChange, null)
  assert.equal(rows.钢铁.limitCount, null)
  assert.equal(rows.钢铁.status.key, 'insufficient')
  assert.equal(rows.银行.matchedSector.avgChange, null)
  assert.equal(rows.银行.matchedSector.netMoneyFlow, 0)
  assert.equal(rows.黄金.matchedSector.netMoneyFlow, null)
  assert.equal(rows.黄金.status.key, 'insufficient')
  assert.equal(rows.算力.limitCount, 0)
  assert.equal(rows.算力.status.key, 'weak')
  assert.equal(rows.军工.limitCount, null)
  assert.equal(rows.军工.status.key, 'insufficient')
  assert.equal(rows.港口.limitCount, 0)
  assert.equal(formatNewsMoneyYuan(' ', true), '--')
  assert.equal(formatNewsMoneyYuan(0, true), '0元')
})

test('buildResonanceRows matches compound AI themes, industry sectors, aliases, and separates style chips', () => {
  const aiOverview = {
    hotFocus: {
      hotIndustries: [{ name: '半导体' }, { name: '钢铁' }],
      conceptThemes: [{ name: '人形机器人' }],
      styleSectors: [{ name: '回购护盘' }, { name: '题材成长' }],
    },
    industryTrends: [
      { name: 'AI算力与半导体', lifecycle: 'growth', lifecycleLabel: '成长期', phaseFeature: '需求扩张', insight: '算力需求增长叠加国产化推进', tags: ['算力', '国产芯片'] },
      { name: '黄金', lifecycle: 'sentiment', lifecycleLabel: '情绪驱动', tags: ['贵金属'] },
      { name: '钢铁', lifecycle: 'mature', lifecycleLabel: '成熟期', tags: ['回购'] },
      { name: '智能建造', lifecycle: 'mature', lifecycleLabel: '成熟期', tags: ['BIM'] },
    ],
  }
  const hotSectors = [
    { sectorName: '昨日连板', avgChange: 5.0, netMoneyFlow: 1e9, limitUpCount: 5, leaderStock: '粤宏远Ａ', leaderCode: '000573' },
    { sectorName: '回购计划', avgChange: 0.39, netMoneyFlow: 1.2e9, limitUpCount: 7, leaderStock: '震裕科技', leaderCode: '300953', leaderChange: 17.64 },
    { sectorName: '人形机器人', avgChange: 3.1, netMoneyFlow: 7.7e9, limitUpCount: 9, leaderStock: '恒工精密', leaderCode: '301261', leaderChange: 20.0 },
    { sectorName: '半导体概念', avgChange: 0.34, netMoneyFlow: 3.6e8, limitUpCount: 0, leaderStock: '绿的谐波', leaderCode: '688017', leaderChange: 10.2 },
    { sectorName: '黄金概念', avgChange: -0.58, netMoneyFlow: -3.9e7, limitUpCount: 0, leaderStock: '招金黄金', leaderCode: '000506', leaderChange: -1.2 },
    { sectorName: '装配建筑', avgChange: -0.25, netMoneyFlow: -1.1e8, limitUpCount: 0, leaderStock: '鸿路钢构', leaderCode: '002541', leaderChange: 1.8 },
  ]
  const industrySectors = [
    { id: '钢铁', name: '钢铁', pct: 0.59, flow: -1.87, leader: '重庆钢铁', leaderPct: 9.28 },
  ]
  const news = [
    { title: '人形机器人出货超预期', content: '' },
    { title: '黄金价格回调', content: '' },
    { title: '山东钢铁宣布股份回购计划', content: '' },
  ]

  const rows = buildResonanceRows(aiOverview, hotSectors, [], news, industrySectors)
  const robot = rows.find(r => r.name === '人形机器人')
  const compound = rows.find(r => r.name === 'AI算力与半导体')
  const gold = rows.find(r => r.name === '黄金')
  const steel = rows.find(r => r.name === '钢铁')
  const smartBuild = rows.find(r => r.name === '智能建造')
  const styleRow = rows.find(r => r.name === '回购护盘')

  assert.equal(robot.status.label, '同向偏强')
  assert.equal(robot.newsHits.length, 1)
  assert.equal(compound.matchedSector.sectorName, '半导体概念')
  assert.equal(compound.status.label, '温和跟进')
  assert.equal(compound.phaseFeature, '需求扩张')
  assert.equal(compound.insight, '算力需求增长叠加国产化推进')
  assert.equal(gold.status.label, '消息偏弱')
  assert.equal(steel.matchedSector.sectorName, '钢铁')
  assert.equal(steel.matchedSector.sectorType, 'industry')
  assert.equal(steel.status.label, '温和跟进')
  assert.equal(smartBuild.matchedSector.sectorName, '装配建筑')
  assert.equal(smartBuild.matchedVia, 'alias')
  assert.equal(styleRow, undefined)

  const styleChips = buildStyleTagChips(aiOverview, news)
  assert.equal(styleChips.length, 2)
  assert.equal(styleChips[0].name, '回购护盘')
  assert.equal(styleChips[0].hits.length, 1)
})

test('resonance mapping rejects substring and broad-label mismatches and filters by exact status', () => {
  const overview = { industryTrends: ['通信设备', '通信', '钢铁', '智能建造', '回购', '高股息', '银行'].map(name => ({ name })) }
  const sectors = [
    { sectorName: '通信设备零部件', avgChange: 4, netMoneyFlow: 1e10, limitUpCount: 5 },
    { sectorName: '通信', avgChange: 0.3, netMoneyFlow: 1e7, limitUpCount: 0 },
    { sectorName: '智能建造推广', avgChange: 4, netMoneyFlow: 1e10, limitUpCount: 5 },
    { sectorName: '装配建筑', avgChange: -0.3, netMoneyFlow: -1e7, limitUpCount: 0 },
    { sectorName: '回购概念', avgChange: 4, netMoneyFlow: 1e10, limitUpCount: 5 },
    { sectorName: '高股息概念', avgChange: 4, netMoneyFlow: 1e10, limitUpCount: 5 },
    { sectorName: '银行', avgChange: 2, netMoneyFlow: 1e9, limitUpCount: 0 },
  ]
  const rows = buildResonanceRows(overview, sectors, [], [], [{ name: '钢铁', pct: 0, flow: null }])
  const byName = Object.fromEntries(rows.map(row => [row.name, row]))
  assert.equal(byName.通信设备.matchedSector, null)
  assert.equal(byName.回购.matchedSector, null)
  assert.equal(byName.高股息.matchedSector, null)
  assert.equal(byName.钢铁.matchedVia, 'industry')
  assert.equal(byName.智能建造.matchedSector.sectorName, '装配建筑')
  assert.equal(byName.智能建造.matchedVia, 'alias')
  assert.deepEqual(filterResonanceRows(rows, 'resonant').map(row => row.name), ['银行'])
  assert.deepEqual(filterResonanceRows(rows, 'weak').map(row => row.name), ['智能建造'])
})

test('matchWatchlistNews and resolveAssetQuote match user watchlist and real market entities', () => {
  const watch = [{ code: '301261', name: '恒工精密' }, { code: '', name: '算力', isCustom: true }]
  const news = [
    { title: '恒工精密20cm涨停', content: '人形机器人产业链走强' },
    { title: '算力需求持续提升', content: '今日新闻' },
  ]
  const hits = matchWatchlistNews(watch, news)
  assert.equal(hits[0].hits.length, 1)
  assert.equal(hits[1].hits.length, 1)

  const quote = resolveAssetQuote(
    '恒工精密',
    [{ leaderStock: '恒工精密', leaderCode: '301261', leaderChange: 20.0 }],
    []
  )
  assert.equal(quote.code, '301261')
  assert.equal(resolveAssetQuote('机器人ETF', [], []), null)
})
