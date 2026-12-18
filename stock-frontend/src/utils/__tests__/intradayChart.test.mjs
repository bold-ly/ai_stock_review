import test from 'node:test'
import assert from 'node:assert/strict'
import { aggregateIntradayCandles, hasIntradayOhlc } from '../intradayChart.js'

test('hasIntradayOhlc detects OHLC vs close-only series', () => {
  assert.equal(hasIntradayOhlc([]), false)
  assert.equal(hasIntradayOhlc([{ time: '09:30', close: 1000, pct: 1.2 }]), false)
  assert.equal(
    hasIntradayOhlc([{ time: '09:30', open: 998, close: 1000, high: 1002, low: 995 }]),
    true,
  )
})

test('aggregateIntradayCandles builds 5-minute OHLCV candles cleanly across morning and afternoon', () => {
  const minuteBars = [
    { date: '2026-12-18', time: '09:30', open: 100, close: 101, high: 102, low: 99, amount: 10, volume: 1 },
    { date: '2026-12-18', time: '09:32', open: 101, close: 103, high: 105, low: 100, amount: 20, volume: 2 },
    { date: '2026-12-18', time: '09:35', open: 103, close: 102, high: 104, low: 98, amount: 30, volume: 3, pct: 2.0 },
    { date: '2026-12-18', time: '09:36', open: 102, close: 104, high: 106, low: 101, amount: 15, volume: 2, pct: 4.0 },
    { date: '2026-12-18', time: '13:00', open: 104, close: 105, high: 105, low: 103, amount: 12, volume: 1, pct: 5.0 },
    { date: '2026-12-18', time: '13:03', open: 105, close: 107, high: 108, low: 104, amount: 18, volume: 2, pct: 7.0 },
  ]

  const candles = aggregateIntradayCandles(minuteBars, 5)
  assert.equal(candles.length, 3)

  assert.deepEqual(candles[0], {
    date: '2026-12-18',
    time: '09:35',
    open: 100,
    close: 102,
    high: 105,
    low: 98,
    amount: 60,
    volume: 6,
    pct: 2.0,
  })
  assert.equal(candles[1].time, '09:36')
  assert.equal(candles[1].open, 102)
  assert.equal(candles[1].close, 104)
  assert.equal(candles[2].time, '13:03')
  assert.equal(candles[2].high, 108)
  assert.equal(candles[2].amount, 30)
})

test('aggregateIntradayCandles with 1-minute preserves bars without merging', () => {
  const minuteBars = [
    { date: '2026-12-18', time: '09:30', open: 100, close: 101, high: 102, low: 99, amount: 10 },
    { date: '2026-12-18', time: '09:31', open: 101, close: 102, high: 103, low: 100, amount: 15 },
  ]
  const bars = aggregateIntradayCandles(minuteBars, 1)
  assert.equal(bars.length, 2)
  assert.equal(bars[0].time, '09:30')
  assert.equal(bars[1].time, '09:31')
})
