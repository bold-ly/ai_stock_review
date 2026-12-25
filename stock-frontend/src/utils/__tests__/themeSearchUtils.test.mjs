import test from 'node:test'
import assert from 'node:assert/strict'
import {
  formatQuoteNumber,
  formatChangePct,
  getChangeTone,
  parseThemeKeywords,
  mergeSearchHistory,
  csvEscapeCell,
  buildThemeStocksCsv,
  nextSortState,
  extractBoardNames
} from '../themeSearchUtils.js'

test('formatQuoteNumber 区分真实零值与缺失值', () => {
  assert.equal(formatQuoteNumber(0, 2, '%'), '0.00%')
  assert.equal(formatQuoteNumber(12.345, 2), '12.35')
  assert.equal(formatQuoteNumber(null, 2, '%'), '—')
  assert.equal(formatQuoteNumber(undefined, 2), '—')
  assert.equal(formatQuoteNumber('', 2), '—')
  assert.equal(formatQuoteNumber(NaN, 2), '—')
})

test('formatChangePct 与 getChangeTone 正确处理正负平及缺失', () => {
  assert.equal(formatChangePct(3.5), '+3.50%')
  assert.equal(formatChangePct(-1.2), '-1.20%')
  assert.equal(formatChangePct(0), '0.00%')
  assert.equal(formatChangePct(null), '—')
  assert.equal(getChangeTone(1), 'rise')
  assert.equal(getChangeTone(-0.1), 'fall')
  assert.equal(getChangeTone(0), 'flat')
  assert.equal(getChangeTone(null), 'missing')
})

test('parseThemeKeywords 支持中英文逗号切分与去重', () => {
  assert.deepEqual(parseThemeKeywords('机器人，芯片, 机器人 , '), ['机器人', '芯片'])
  assert.deepEqual(parseThemeKeywords(''), [])
})

test('mergeSearchHistory 去重并置顶限制条数', () => {
  assert.deepEqual(mergeSearchHistory(['算力', '机器人,芯片', '半导体'], '机器人，芯片', 3), [
    '机器人,芯片',
    '算力',
    '半导体'
  ])
  assert.equal(mergeSearchHistory(['a', 'b', 'c'], 'd', 3).length, 3)
})

test('csvEscapeCell 防止公式注入并保留引号', () => {
  assert.equal(csvEscapeCell('=SUM(A1)'), '"\'=SUM(A1)"')
  assert.equal(csvEscapeCell('机器人"概念'), '"机器人""概念"')
  const csv = buildThemeStocksCsv([{ stockCode: '300001', stockName: '测试', latestPrice: 0, changePct: null, matchedBoards: ['机器人', '芯片'] }])
  assert.ok(csv.startsWith('\uFEFF'))
  assert.ok(csv.includes('"300001"'))
  assert.ok(csv.includes('"0"'))
  assert.ok(csv.includes('"机器人、芯片"'))
})

test('nextSortState 实现三态循环 desc -> asc -> 默认', () => {
  assert.deepEqual(nextSortState('', 'desc', 'changePct'), { field: 'changePct', order: 'desc' })
  assert.deepEqual(nextSortState('changePct', 'desc', 'changePct'), { field: 'changePct', order: 'asc' })
  assert.deepEqual(nextSortState('changePct', 'asc', 'changePct'), { field: '', order: 'desc' })
  assert.deepEqual(nextSortState('changePct', 'asc', 'turnoverRate'), { field: 'turnoverRate', order: 'desc' })
})

test('extractBoardNames 兼容数组与顿号字符串', () => {
  assert.deepEqual(extractBoardNames({ matchedBoards: ['人形机器人', '汽车芯片'] }), ['人形机器人', '汽车芯片'])
  assert.deepEqual(extractBoardNames({ theme: '人形机器人、汽车芯片' }), ['人形机器人', '汽车芯片'])
  assert.deepEqual(extractBoardNames({ theme: '—' }), [])
})
