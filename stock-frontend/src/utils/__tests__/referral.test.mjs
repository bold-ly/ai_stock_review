import test from 'node:test'
import assert from 'node:assert/strict'
import {
  buildInvitePayload,
  buildReferralLink,
  captureReferralFromUrl,
  clearStoredReferral,
  extractRefFromQuery,
  formatReferralDuration,
  getStoredReferral,
  isVirtualCarrierPhone,
  sanitizeReferralCode,
} from '../referral.js'
import { parseUtcTimestamp } from '../utcTime.js'

test('revocation duration preserves actual days and seconds without rounding up', () => {
  assert.equal(formatReferralDuration(604771), '6 天 23 小时 59 分 31 秒')
  assert.equal(formatReferralDuration(259200), '3 天')
  assert.equal(formatReferralDuration(0), '0 秒')
})

test('manual validation retains malformed text and URL payloads carry their source', () => {
  assert.deepEqual(buildInvitePayload(' abcd2345 ', 'auto'), { invite_code: 'ABCD2345', invite_source: 'auto' })
  assert.deepEqual(buildInvitePayload('bad!', 'auto'), { invite_code: undefined, invite_source: 'auto' })
  assert.deepEqual(buildInvitePayload('bad!', 'manual'), { invite_code: 'BAD!', invite_source: 'manual' })
})

test('trial countdown uses the same instant for legacy UTC and offset timestamps', () => {
  const expected = Date.UTC(2026, 11, 24, 12)
  assert.equal(parseUtcTimestamp('2026-12-24 12:00:00'), expected)
  assert.equal(parseUtcTimestamp('2026-12-24T12:00:00+00:00'), expected)
  assert.equal(parseUtcTimestamp('2026-12-24T20:00:00+08:00'), expected)
  assert.ok(Number.isNaN(parseUtcTimestamp('')))
})

function createMemoryStorage() {
  const map = new Map()
  return {
    getItem: (k) => (map.has(k) ? map.get(k) : null),
    setItem: (k, v) => map.set(k, String(v)),
    removeItem: (k) => map.delete(k),
  }
}

test('sanitizeReferralCode normalizes valid codes and rejects invalid inputs', () => {
  assert.equal(sanitizeReferralCode('  abcd2345 '), 'ABCD2345')
  assert.equal(sanitizeReferralCode('ab'), '')
  assert.equal(sanitizeReferralCode('bad code!'), '')
  assert.equal(sanitizeReferralCode(null), '')
})

test('extractRefFromQuery supports ref and invite_code queries', () => {
  assert.equal(extractRefFromQuery({ ref: 'xy98ab23' }), 'XY98AB23')
  assert.equal(extractRefFromQuery({ ref: ['k2m3p4q5', 'ignored'] }), 'K2M3P4Q5')
  assert.equal(extractRefFromQuery({ invite_code: 'test_123' }), 'TEST_123')
  assert.equal(extractRefFromQuery({}), '')
})

test('isVirtualCarrierPhone identifies virtual prefixes only', () => {
  for (const p of ['17012345678', '17112345678', '16212345678', '16512345678', '16712345678']) {
    assert.equal(isVirtualCarrierPhone(p), true)
  }
  assert.equal(isVirtualCarrierPhone('13800138000'), false)
  assert.equal(isVirtualCarrierPhone('19912345678'), false)
  assert.equal(isVirtualCarrierPhone('170123'), false)
})

test('captureReferralFromUrl stores with 7-day TTL and clears properly', () => {
  const storage = createMemoryStorage()
  const t0 = 1_700_000_000_000
  assert.equal(captureReferralFromUrl({ ref: 'code8888' }, storage, t0), 'CODE8888')
  assert.deepEqual(getStoredReferral(storage, t0 + 1000), { code: 'CODE8888', source: 'auto' })

  // 超过 7 天自动失效
  const expired = t0 + 7 * 24 * 60 * 60 * 1000 + 1
  assert.equal(getStoredReferral(storage, expired), null)

  captureReferralFromUrl({ ref: 'code9999' }, storage, t0)
  clearStoredReferral(storage)
  assert.equal(getStoredReferral(storage, t0), null)
})

test('buildReferralLink builds clean invite URL', () => {
  assert.equal(buildReferralLink('ab23cd45', 'https://example.com'), 'https://example.com/login?ref=AB23CD45')
  assert.equal(buildReferralLink('', 'https://example.com'), '')
})
