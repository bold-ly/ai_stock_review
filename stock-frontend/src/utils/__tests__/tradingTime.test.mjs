import test from 'node:test'
import assert from 'node:assert/strict'
import {
  getBeijingDate,
  isAsharesTradingTime,
  getTradingStatusInfo,
  isCacheExpired
} from '../tradingTime.js'

test('tradingTime: 正常交易日早盘与午盘判定', () => {
  // 构造北京时间：2026-11-04 (周三) 09:30:00 (盘中)
  // UTC 时间为 2026-11-04 01:30:00Z
  const morningTrading = new Date('2026-11-04T01:30:00Z')
  assert.equal(isAsharesTradingTime(morningTrading), true)

  // 构造北京时间：2026-11-04 (周三) 14:00:00 (午盘)
  // UTC 时间为 2026-11-04 06:00:00Z
  const afternoonTrading = new Date('2026-11-04T06:00:00Z')
  assert.equal(isAsharesTradingTime(afternoonTrading), true)
})

test('tradingTime: 正常交易日休市时段判定 (午休、夜间)', () => {
  // 构造北京时间：2026-11-04 (周三) 12:00:00 (午间休市)
  // UTC 时间为 2026-11-04 04:00:00Z
  const lunchTime = new Date('2026-11-04T04:00:00Z')
  assert.equal(isAsharesTradingTime(lunchTime), false)

  // 构造北京时间：2026-11-04 (周三) 20:00:00 (夜间)
  // UTC 时间为 2026-11-04 12:00:00Z
  const nightTime = new Date('2026-11-04T12:00:00Z')
  assert.equal(isAsharesTradingTime(nightTime), false)
})

test('tradingTime: 周末休市判定', () => {
  // 2026-11-07 为周六，即使时间是 10:00 也应为休市
  // UTC: 2026-11-07 02:00:00Z
  const saturday = new Date('2026-11-07T02:00:00Z')
  assert.equal(isAsharesTradingTime(saturday), false)

  // 2026-11-08 为周日
  const sunday = new Date('2026-11-08T02:00:00Z')
  assert.equal(isAsharesTradingTime(sunday), false)
})

test('tradingTime: 临界边界值测试 (9:15, 11:30, 13:00, 15:00)', () => {
  // 09:15:00 (开盘竞价边界 -> true)
  const openTime = new Date('2026-11-04T01:15:00Z')
  assert.equal(isAsharesTradingTime(openTime), true)

  // 09:14:59 (开盘前一秒 -> false)
  const beforeOpen = new Date('2026-11-04T01:14:59Z')
  assert.equal(isAsharesTradingTime(beforeOpen), false)

  // 11:30:00 (早盘收盘时刻 -> true)
  const morningClose = new Date('2026-11-04T03:30:00Z')
  assert.equal(isAsharesTradingTime(morningClose), true)

  // 11:30:01 (早盘收盘后一秒 -> false)
  const afterMorningClose = new Date('2026-11-04T03:30:01Z')
  assert.equal(isAsharesTradingTime(afterMorningClose), false)

  // 13:00:00 (午盘开盘时刻 -> true)
  const afternoonOpen = new Date('2026-11-04T05:00:00Z')
  assert.equal(isAsharesTradingTime(afternoonOpen), true)

  // 15:00:00 (收盘时刻 -> true)
  const closeTime = new Date('2026-11-04T07:00:00Z')
  assert.equal(isAsharesTradingTime(closeTime), true)

  // 15:00:01 (收盘后一秒 -> false)
  const afterClose = new Date('2026-11-04T07:00:01Z')
  assert.equal(isAsharesTradingTime(afterClose), false)
})

test('tradingTime: getTradingStatusInfo 状态描述与强制覆盖', () => {
  const nightTime = new Date('2026-11-04T12:00:00Z')
  const defaultStatus = getTradingStatusInfo(nightTime, false)
  assert.equal(defaultStatus.isTrading, false)
  assert.match(defaultStatus.text, /已休市/)

  // 开启强制全天模式
  const forcedStatus = getTradingStatusInfo(nightTime, true)
  assert.equal(forcedStatus.isTrading, true)
  assert.match(forcedStatus.text, /强制全天/)
})

test('tradingTime: isCacheExpired 缓存 TTL 判定', () => {
  const now = 1000000000000
  // 上次拉取是在 5 秒前，TTL 是 10 秒 -> 未过期
  assert.equal(isCacheExpired(now - 5000, 10, now), false)

  // 上次拉取是在 10 秒前，TTL 是 10 秒 -> 已过期
  assert.equal(isCacheExpired(now - 10000, 10, now), true)

  // 上次拉取是在 15 秒前，TTL 是 10 秒 -> 已过期
  assert.equal(isCacheExpired(now - 15000, 10, now), true)

  // 无效时间戳 -> 默认认为已过期
  assert.equal(isCacheExpired(0, 10, now), true)
  assert.equal(isCacheExpired(null, 10, now), true)
})
