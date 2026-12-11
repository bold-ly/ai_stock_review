import test from 'node:test'
import assert from 'node:assert/strict'
import { normalizeStockCode } from '../stockUtils.js'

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
