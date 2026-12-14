import test from 'node:test'
import assert from 'node:assert/strict'
import { getEastMoneyUrl, normalizeStockCode } from '../stockUtils.js'

test('getEastMoneyUrl maps SH/SZ/BJ prefixes including 920 BSE stocks', () => {
  assert.equal(getEastMoneyUrl('600519'), 'https://quote.eastmoney.com/sh600519.html')
  assert.equal(getEastMoneyUrl('000721'), 'https://quote.eastmoney.com/sz000721.html')
  assert.equal(getEastMoneyUrl('830799'), 'https://quote.eastmoney.com/bj830799.html')
  assert.equal(getEastMoneyUrl('430047'), 'https://quote.eastmoney.com/bj430047.html')
  assert.equal(getEastMoneyUrl('920113'), 'https://quote.eastmoney.com/bj920113.html')
})

test('normalizeStockCode accepts valid 6-digit codes and standard market prefixes/suffixes', () => {
  assert.equal(normalizeStockCode('000001'), '000001')
  assert.equal(normalizeStockCode('  600519  '), '600519')
  assert.equal(normalizeStockCode('sh600519'), '600519')
  assert.equal(normalizeStockCode('SZ000721'), '000721')
  assert.equal(normalizeStockCode('bj830799'), '830799')
  assert.equal(normalizeStockCode('600519.SH'), '600519')
  assert.equal(normalizeStockCode('000721.sz'), '000721')
  assert.equal(normalizeStockCode('830799.BJ'), '830799')
})

test('normalizeStockCode rejects malformed or partial-match inputs', () => {
  assert.equal(normalizeStockCode('bad600519abc'), '')
  assert.equal(normalizeStockCode('1234567'), '')
  assert.equal(normalizeStockCode('600519.TXT'), '')
  assert.equal(normalizeStockCode('12345'), '')
  assert.equal(normalizeStockCode('abc'), '')
  assert.equal(normalizeStockCode(''), '')
  assert.equal(normalizeStockCode(null), '')
  assert.equal(normalizeStockCode(undefined), '')
})
