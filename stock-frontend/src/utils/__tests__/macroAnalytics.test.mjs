import test from 'node:test'
import assert from 'node:assert/strict'
import {
  sanitizeFxValue,
  filterFxOutliers,
  computePercentileRank,
  deriveMoneySpreadChart,
  deriveErpChart,
  buildAlignedFxSeries,
  buildMacroKpiCards,
} from '../macroAnalytics.js'

test('sanitizeFxValue converts 100-based mid-rate and rejects out-of-range spikes', () => {
  assert.equal(sanitizeFxValue(714.5), 7.145)
  assert.equal(sanitizeFxValue(7.2415), 7.2415)
  assert.equal(sanitizeFxValue(3.8), null)
  assert.equal(sanitizeFxValue(null), null)
})

test('filterFxOutliers masks sudden 12%+ deviations from median', () => {
  const res = filterFxOutliers([7.1, 7.12, 7.15, 7.18, 7.2, 5.8])
  assert.deepEqual(res, [7.1, 7.12, 7.15, 7.18, 7.2, null])
})

test('computePercentileRank returns mid-rank percentile and level bands', () => {
  const series = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
  const high = computePercentileRank(series, 95)
  assert.equal(high.level, 'high')
  assert.equal(high.pct, 90)
  const low = computePercentileRank(series, 10)
  assert.equal(low.level, 'low')
  assert.equal(low.pct, 5)
  assert.equal(computePercentileRank([1, 2], 2), null)
})

test('deriveMoneySpreadChart aligns monthly M1/M2 and computes M1 - M2 spread', () => {
  const charts = {
    m1_yoy: { fullDates: ['2026-01-31', '2026-02-28'], values: [2.5, 4.0] },
    m2_yoy: { fullDates: ['2026-01-31', '2026-02-28'], values: [7.0, 7.2] },
  }
  const out = deriveMoneySpreadChart(charts)
  assert.equal(out.hasData, true)
  assert.deepEqual(out.dates, ['2026-01', '2026-02'])
  assert.deepEqual(out.spreadValues, [-4.5, -3.2])
})

test('deriveErpChart pairs monthly PE with month-end 10Y bond yield and computes stats', () => {
  const charts = {
    pe_sh: {
      fullDates: ['2026-01-31', '2026-02-28', '2026-03-31'],
      values: [12.5, 14.0, 16.0],
    },
    bond_10y: {
      fullDates: ['2026-01-15', '2026-01-30', '2026-02-27'],
      values: [1.9, 1.8, 1.7],
    },
  }
  const out = deriveErpChart(charts)
  assert.equal(out.hasData, true)
  assert.deepEqual(out.dates, ['2026-01', '2026-02', '2026-03'])
  // 2026-01: 100/12.5 - 1.8 = 6.20; 2026-02: 100/14 - 1.7 = 5.44; 2026-03 fallback bond 1.7 => 100/16 - 1.7 = 4.55
  assert.deepEqual(out.values, [6.2, 5.44, 4.55])
  assert.ok(out.stats && out.stats.count === 3 && out.stats.mean === 5.4)
})

test('buildAlignedFxSeries calculates CNH - CNY spread in bps cleanly', () => {
  const charts = {
    usd_cny: { fullDates: ['2026-02-01', '2026-02-02'], values: [7.2, 7.21] },
    usd_cnh: { fullDates: ['2026-02-01', '2026-02-02'], values: [7.22, 7.215] },
  }
  const fx = buildAlignedFxSeries(null, charts)
  assert.equal(fx.hasData, true)
  assert.deepEqual(fx.spreadBpValues, [200, 50])
})

test('buildMacroKpiCards handles missing data gracefully without fabricating facts', () => {
  const cards = buildMacroKpiCards({ charts: {} })
  assert.equal(cards.length, 4)
  cards.forEach((c) => {
    assert.equal(c.mainValue, '--')
  })
})
