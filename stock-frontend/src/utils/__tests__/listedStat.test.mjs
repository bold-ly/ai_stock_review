import test from 'node:test'
import assert from 'node:assert/strict'
import {
  calcNetTotal,
  directionClass,
  filterAndSortList,
  formatAmountWan,
  formatAmountYi,
  normalizeChartData,
  sectorOptions,
  topBarItems,
} from '../listedStat.js'

test('formatAmountWan 带符号与千分位', () => {
  assert.equal(formatAmountWan(110207.27), '+110,207.27')
  assert.equal(formatAmountWan(-73156.35), '-73,156.35')
  assert.equal(formatAmountWan(0), '0.00')
  assert.equal(formatAmountWan(null), '--')
})

test('formatAmountYi 与方向类', () => {
  assert.equal(formatAmountYi(58.22), '+58.22')
  assert.equal(formatAmountYi(-7.33), '-7.33')
  assert.equal(directionClass(1), 'rise')
  assert.equal(directionClass(-1), 'fall')
  assert.equal(directionClass(0), 'flat')
})

test('normalizeChartData 清洗空值与异常字段', () => {
  const out = normalizeChartData({
    instTotal: '138.10',
    hotTotal: null,
    instData: [{ name: 'A', value: 5 }, { name: 'B', value: '-3' }, { value: 9 }, null],
  })
  assert.equal(out.instTotal, 138.1)
  assert.equal(out.hotTotal, 0)
  assert.deepEqual(out.instData, [{ name: 'A', value: 5 }, { name: 'B', value: -3 }])
})

test('topBarItems 按绝对值降序并截断', () => {
  const items = [{ name: 'A', value: -35 }, { name: 'B', value: 12 }, { name: 'C', value: 20 }]
  assert.deepEqual(topBarItems(items, 2).map(x => x.name), ['A', 'C'])
  assert.equal(calcNetTotal(items), -3)
})

test('sectorOptions 去重排序', () => {
  assert.deepEqual(sectorOptions([{ sector: 'B' }, { sector: 'A' }, { sector: 'B' }, {}]), ['A', 'B'])
})

test('filterAndSortList 搜索、板块筛选、排序与分页', () => {
  const rows = [
    { stockCode: '002086', stockName: '东方海洋', sector: 'A', listCount: 6, lhbNetAmount: 110207.27 },
    { stockCode: '002432', stockName: '九安医疗', sector: 'B', listCount: 2, lhbNetAmount: 96387.31 },
    { stockCode: '600988', stockName: '赤峰黄金', sector: 'A', listCount: 1, lhbNetAmount: -73156.35 },
  ]
  assert.equal(filterAndSortList(rows, { keyword: '600988' }).total, 1)
  assert.equal(filterAndSortList(rows, { sector: 'A' }).total, 2)
  const sorted = filterAndSortList(rows, { sortKey: 'lhbNetAmount' })
  assert.equal(sorted.rows[0].stockCode, '002086')
  const paged = filterAndSortList(rows, { pageSize: 2, page: 2 })
  assert.equal(paged.pages, 2)
  assert.equal(paged.rows.length, 1)
  assert.equal(filterAndSortList(rows, { page: 99, pageSize: 2 }).page, 2)
})
