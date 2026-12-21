import test from 'node:test'
import assert from 'node:assert/strict'
import {
  formatYuanAmount,
  formatPct,
  formatPrice,
  formatInt,
  getDirectionColorClass,
  getProbColorClass,
  getMarketLabel,
} from '../lhbFormatters.js'

test('lhbFormatters: 严格区分 0 与 null/undefined', () => {
  assert.equal(formatYuanAmount(null), '—')
  assert.equal(formatYuanAmount(undefined), '—')
  assert.equal(formatYuanAmount(''), '—')
  assert.equal(formatYuanAmount(0), '0.00万')

  assert.equal(formatPct(null), '—')
  assert.equal(formatPct(0), '0.00%')
  assert.equal(formatPct(9.986), '+9.99%')
  assert.equal(formatPct(-3.5), '-3.50%')

  assert.equal(formatPrice(null), '—')
  assert.equal(formatPrice(0), '0.00')
  assert.equal(formatInt(null), '—')
  assert.equal(formatInt(0), '0')
})

test('lhbFormatters: 人民币元转万/亿与正负符号', () => {
  assert.equal(formatYuanAmount(258028874.45, { showPlus: true }), '+2.58亿')
  assert.equal(formatYuanAmount(-58445030.2, { showPlus: true }), '-5844.50万')
  assert.equal(formatYuanAmount(80040581, { unitMode: 'yi' }), '0.80亿')
})

test('lhbFormatters: 方向配色与市场标签', () => {
  assert.equal(getDirectionColorClass(100), 'text-rise')
  assert.equal(getDirectionColorClass(-1), 'text-fall')
  assert.equal(getDirectionColorClass(0), '')
  assert.equal(getDirectionColorClass(null), '')
  assert.equal(getProbColorClass(50), 'prob-high')
  assert.equal(getProbColorClass(68.5), 'prob-high')
  assert.equal(getProbColorClass(49.9), 'prob-low')
  assert.equal(getProbColorClass(null), '')
  assert.equal(getProbColorClass(''), '')
  assert.equal(getMarketLabel('BJ'), '北交所')
  assert.equal(getMarketLabel('CYB'), '创业板')
})
