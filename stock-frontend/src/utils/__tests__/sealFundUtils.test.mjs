import test from 'node:test'
import assert from 'node:assert/strict'
import {
  isMetaRotationBoard,
  calcSealRatio,
  formatSealTime,
  formatSealMoneyYuan,
  formatYiValue,
  deduplicateLimitStocks,
  matchesQuickFilter,
  matchesStockSearch,
  matchesLinkedTheme,
  sortSealStocks,
} from '../sealFundUtils.js'

test('isMetaRotationBoard identifies yesterday board tracking labels', () => {
  assert.equal(isMetaRotationBoard('昨日打二板以上表现'), true)
  assert.equal(isMetaRotationBoard('昨日连板_含一字'), true)
  assert.equal(isMetaRotationBoard('减速器'), false)
  assert.equal(isMetaRotationBoard('人形机器人'), false)
})

test('calcSealRatio computes percentage and rejects missing or zero amount', () => {
  assert.ok(Math.abs(calcSealRatio({ sealAmount: 190381680, amount: 220197681 }) - 86.4594) < 0.01)
  assert.equal(calcSealRatio({ sealAmount: 1000, amount: 0 }), null)
  assert.equal(calcSealRatio({ sealAmount: null, amount: 1000 }), 0)
  assert.equal(calcSealRatio(null), null)
})

test('formatSealTime and money formatters preserve precision and mark missing as --', () => {
  assert.equal(formatSealTime('093909'), '09:39:09')
  assert.equal(formatSealTime('93333'), '09:33:33')
  assert.equal(formatSealTime(''), '--')

  assert.equal(formatSealMoneyYuan(77378308), '7738万')
  assert.equal(formatSealMoneyYuan(190381680, true), '+1.90亿')
  assert.equal(formatSealMoneyYuan(-117015248, true), '-1.17亿')
  assert.equal(formatSealMoneyYuan(null, true), '--')
  assert.equal(formatSealMoneyYuan(0, true), '0元')

  assert.equal(formatYiValue(44.9), '+44.90亿')
  assert.equal(formatYiValue(-3.2), '-3.20亿')
  assert.equal(formatYiValue(undefined), '--')
})

test('deduplicateLimitStocks merges themes without duplicating stocks', () => {
  const groups = [
    {
      id: '2026-12-24-减速器',
      name: '减速器',
      stocks: [
        { code: '000573', name: '粤宏远Ａ', boardCount: 6 },
        { code: '837', name: '秦川机床', boardCount: 1 },
      ],
    },
    {
      id: '2026-12-24-人形机器人',
      name: '人形机器人',
      stocks: [
        { code: '000837', name: '秦川机床', boardCount: 1 },
      ],
    },
  ]
  const dedup = deduplicateLimitStocks(groups)
  assert.equal(dedup.length, 2)
  assert.deepEqual(dedup[1].themes, ['减速器', '人形机器人'])
})

test('matchesQuickFilter, search, linkedTheme, and sortSealStocks filter & sort accurately', () => {
  const solidEarly = {
    code: '002903',
    name: '宇环数控',
    firstTime: '093333',
    openTimes: 0,
    bombed: false,
    boardCount: 1,
    sealAmount: 190381680,
    amount: 220197681,
    reason: '通用设备 + 减速器',
  }
  const highBombed = {
    code: '000573',
    name: '粤宏远Ａ',
    firstTime: '093909',
    openTimes: 12,
    bombed: true,
    boardCount: 6,
    sealAmount: 77378308,
    amount: 1281435552,
    reason: '广东板块 + 减速器',
  }

  assert.equal(matchesQuickFilter(solidEarly, 'early_solid'), true)
  assert.equal(matchesQuickFilter(highBombed, 'early_solid'), false)
  assert.equal(matchesQuickFilter(highBombed, 'bombed'), true)
  assert.equal(matchesQuickFilter(highBombed, 'multi'), true)
  assert.equal(matchesQuickFilter(solidEarly, 'high_ratio'), true)
  assert.equal(matchesQuickFilter(highBombed, 'high_ratio'), false)

  assert.equal(matchesStockSearch(highBombed, '粤宏远'), true)
  assert.equal(matchesLinkedTheme(highBombed, '减速器', '减速器'), true)
  assert.equal(matchesLinkedTheme(highBombed, '其他', '广东板块'), true)
  assert.equal(matchesLinkedTheme(solidEarly, '其他', '广东板块'), false)

  const byRatio = sortSealStocks([highBombed, solidEarly], 'sealRatio_desc')
  assert.equal(byRatio[0].code, '002903')
  const byBoard = sortSealStocks([solidEarly, highBombed], 'boardCount_desc')
  assert.equal(byBoard[0].code, '000573')
  const byTime = sortSealStocks([highBombed, solidEarly], 'firstTime_asc')
  assert.equal(byTime[0].code, '002903')
})
