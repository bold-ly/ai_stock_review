import test from 'node:test'
import assert from 'node:assert/strict'

import {
  formatBoardLabel,
  isMultiBoardItem,
  formatSealAmount,
  formatOpenTimes,
  formatLimitPct,
  formatLimitPrice,
  formatTurnoverRate,
  formatCoverageInfo,
  buildVisibleLimitUpRows,
  toggleExpandedRowKey,
} from '../limitUpHistoryUtils.js'

test('formatBoardLabel parses slash ratios, Chinese labels, and missing states cleanly', () => {
  assert.equal(formatBoardLabel({ limitStat: '1/1', boardCount: 1 }), '首板')
  assert.equal(formatBoardLabel({ limitStat: '6/6', boardCount: 6 }), '6连板')
  assert.equal(formatBoardLabel({ limitStat: '10/8', boardCount: 7 }), '10天8板')
  assert.equal(formatBoardLabel({ limitStat: '2连板', boardCount: 2 }), '2连板')
  assert.equal(formatBoardLabel({ limitStat: '', boardCount: 3 }), '3连板')
  assert.equal(formatBoardLabel({ limitStat: '', boardCount: 1 }), '首板')
  assert.equal(formatBoardLabel({ limitStat: '', boardCount: null }), '—')

  assert.equal(isMultiBoardItem({ limitStat: '1/1', boardCount: 1 }), false)
  assert.equal(isMultiBoardItem({ limitStat: '2/2', boardCount: 2 }), true)
  assert.equal(isMultiBoardItem({ limitStat: '10/8', boardCount: 1 }), true)
})

test('formatSealAmount, formatOpenTimes, price and turnover preserve zero vs null', () => {
  assert.equal(formatSealAmount(null), '—')
  assert.equal(formatSealAmount(undefined), '—')
  assert.equal(formatSealAmount(0), '0万')
  assert.equal(formatSealAmount(45094290), '4509万')
  assert.equal(formatSealAmount(152300000), '1.52亿')

  assert.equal(formatOpenTimes(null), '—')
  assert.equal(formatOpenTimes(undefined), '—')
  assert.equal(formatOpenTimes(0), '0次')
  assert.equal(formatOpenTimes(3), '3次')

  assert.equal(formatLimitPrice(null), '—')
  assert.equal(formatLimitPrice(10.95), '10.95')
  assert.equal(formatLimitPct(null), '—')
  assert.equal(formatLimitPct(10.05), '+10.05%')
  assert.equal(formatTurnoverRate(0), '0.00%')
  assert.equal(formatTurnoverRate(4.16), '4.16%')
  assert.equal(formatTurnoverRate(null), '—')
})

test('formatCoverageInfo accurately reflects local archived trading days window', () => {
  assert.deepEqual(
    formatCoverageInfo({ rangeStart: '2026-07-22', rangeEnd: '2026-12-30', archivedDays: 120 }),
    {
      rangeText: '2026-07-22 — 2026-12-30',
      noteText: '近120交易日本地收录，不代表完整历史',
    },
  )
  assert.deepEqual(
    formatCoverageInfo({ rangeStart: null, rangeEnd: null, archivedDays: 0 }),
    {
      rangeText: '',
      noteText: '暂无本地涨停归档数据',
    },
  )
})

test('buildVisibleLimitUpRows collapses beyond defaultLimit and toggleExpandedRowKey switches accordion', () => {
  const rows = Array.from({ length: 8 }, (_, idx) => ({ tradeDate: `2026-12-0${idx + 1}` }))

  const collapsed = buildVisibleLimitUpRows(rows, false, 6)
  assert.equal(collapsed.rows.length, 6)
  assert.equal(collapsed.hasMore, true)
  assert.equal(collapsed.hiddenCount, 2)

  const expanded = buildVisibleLimitUpRows(rows, true, 6)
  assert.equal(expanded.rows.length, 8)
  assert.equal(expanded.hasMore, true)
  assert.equal(expanded.hiddenCount, 0)

  assert.equal(toggleExpandedRowKey('', '2026-12-30'), '2026-12-30')
  assert.equal(toggleExpandedRowKey('2026-12-30', '2026-12-30'), '')
  assert.equal(toggleExpandedRowKey('2026-12-30', '2026-11-28'), '2026-11-28')
})
