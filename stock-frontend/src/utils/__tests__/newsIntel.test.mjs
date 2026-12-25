import test from 'node:test'
import assert from 'node:assert/strict'
import {
  formatLimitTime,
  formatSealAmount,
  formatFlowYi,
  changeDirection,
  normalizeNewsList,
  normalizePotential,
  normalizeLimitGroups,
  filterAndSortNews,
  filterAndSortLimitGroups,
  highlightParts,
} from '../newsIntel.js'

test('formatLimitTime 兼容 6 位时间与原样字符串', () => {
  assert.equal(formatLimitTime('093103'), '09:31:03')
  assert.equal(formatLimitTime('09:31:03'), '09:31:03')
  assert.equal(formatLimitTime('--'), '--')
})

test('formatSealAmount 按亿/万格式化并保留已格式化值', () => {
  assert.equal(formatSealAmount(169189725), '1.69亿')
  assert.equal(formatSealAmount(33368592), '3337万')
  assert.equal(formatSealAmount('1.69亿'), '1.69亿')
  assert.equal(formatSealAmount(0), '--')
})

test('formatFlowYi 与 changeDirection 遵循红涨绿跌方向', () => {
  assert.equal(formatFlowYi(24.2), '+24.20亿')
  assert.equal(formatFlowYi(-3.5), '-3.50亿')
  assert.equal(formatFlowYi(null), '--')
  assert.equal(changeDirection('+10.00%'), 'rise')
  assert.equal(changeDirection('-7.67%'), 'fall')
  assert.equal(changeDirection('0.00%'), 'flat')
})

test('normalizeNewsList 保留真实字段并拆分正文段落', () => {
  const rows = normalizeNewsList([
    { title: 'A', content: '第一段\n\n第二段', source: '东方财富', publishTime: '2026-12-24 15:12:08', url: 'https://a.test', sentiment: 'positive' },
    { title: '', content: '无标题应过滤' },
  ], '2026-12-24')
  assert.equal(rows.length, 1)
  assert.equal(rows[0].date, '2026-12-24')
  assert.equal(rows[0].time, '15:12')
  assert.deepEqual(rows[0].content, ['第一段', '第二段'])
  assert.equal(rows[0].url, 'https://a.test')
})

test('normalizePotential 为关联个股补充涨跌方向与匹配依据', () => {
  const rows = normalizePotential([{
    id: 'p1', title: '新闻', date: '2026-12-24', tag: '人工智能',
    stocks: [
      { name: '甲', code: '000001', change: '+10.00%', matchReason: '涨停先锋' },
      { name: '乙', code: '000002', change: '-3.20%', matchReason: '新闻提及' },
      { name: '丙', code: '000003', change: '', matchReason: '题材核心' },
    ],
  }])
  assert.equal(rows[0].stocks[0].direction, 'rise')
  assert.equal(rows[0].stocks[0].matchReason, '涨停先锋')
  assert.equal(rows[0].stocks[1].direction, 'fall')
  assert.equal(rows[0].stocks[2].direction, 'flat')
  assert.equal(rows[0].stocks[2].change, '')
})

test('normalizeLimitGroups 保留客观事实字段并格式化', () => {
  const groups = normalizeLimitGroups({
    tradeDate: '2026-12-24',
    groups: [{
      name: '新能源车', netMoneyFlow: 24.2,
      stocks: [{
        name: '广东鸿图', code: '002101', firstTime: '093103', latestPrice: 9.69,
        sealAmount: 169189725, turnover: '5.82%', boardCount: 3, openTimes: 1,
        mainNetInflow: -29116604, logic: '3连板龙头，09:31早盘封板',
      }],
    }],
  })
  const stock = groups[0].stocks[0]
  assert.equal(stock.firstTime, '09:31:03')
  assert.equal(stock.latestPrice, '9.69')
  assert.equal(stock.sealAmount, '1.69亿')
  assert.equal(stock.record, '3板')
  assert.equal(stock.bombed, true)
  assert.equal(stock.mainNetInflow, -29116604)
  assert.equal(groups[0].netMoneyFlow, 24.2)
})

test('filterAndSortNews 支持关键词、来源、情绪与分页', () => {
  const list = normalizeNewsList([
    { title: '机器人发布', source: '东方财富', publishTime: '2026-12-24 10:00:00', sentiment: 'positive' },
    { title: '机器人产业链', source: '同花顺', publishTime: '2026-12-24 11:00:00', sentiment: 'negative' },
    { title: '地产政策', source: '东方财富', publishTime: '2026-12-24 12:00:00', sentiment: 'neutral' },
  ])
  const all = filterAndSortNews(list, { sort: 'desc', pageSize: 2, page: 1 })
  assert.equal(all.total, 3)
  assert.equal(all.totalPages, 2)
  assert.equal(all.rows[0].title, '地产政策')
  const filtered = filterAndSortNews(list, { keyword: '机器人', source: '东方财富', sentiment: 'positive' })
  assert.equal(filtered.total, 1)
  assert.equal(filtered.rows[0].title, '机器人发布')
})

test('filterAndSortLimitGroups 按个股数/资金排序并过滤组内个股', () => {
  const groups = normalizeLimitGroups({
    groups: [
      { name: '新能源车', netMoneyFlow: 24.2, stocks: [{ name: '广东鸿图', code: '002101' }] },
      { name: '减速器', netMoneyFlow: 34.87, stocks: [{ name: '宇环数控', code: '002903' }, { name: '双环传动', code: '002472' }] },
    ],
  })
  assert.equal(filterAndSortLimitGroups(groups, { sort: 'stocks' })[0].name, '减速器')
  assert.equal(filterAndSortLimitGroups(groups, { sort: 'flow' })[0].name, '减速器')
  const searched = filterAndSortLimitGroups(groups, { keyword: '002101' })
  assert.equal(searched.length, 1)
  assert.equal(searched[0].stocks.length, 1)
})

test('highlightParts 安全拆分命中片段', () => {
  const parts = highlightParts('机器人与AI机器人', '机器人')
  assert.deepEqual(parts, [
    { text: '机器人', hit: true },
    { text: '与AI', hit: false },
    { text: '机器人', hit: true },
  ])
  assert.deepEqual(highlightParts('测试', ''), [{ text: '测试', hit: false }])
})
