import test from 'node:test'
import assert from 'node:assert/strict'
import { createCardRefreshController, formatRefreshClock } from '../cardRefreshState.js'

function createFakeTimers() {
  let clock = 1766372400000 // 2025-12-22T... deterministic epoch
  let nextId = 1
  const timers = new Map()

  return {
    now: () => clock,
    setTimer: (fn, ms) => {
      const id = nextId++
      timers.set(id, { fn, runAt: clock + ms })
      return id
    },
    clearTimer: (id) => {
      timers.delete(id)
    },
    advance(ms) {
      clock += ms
      const due = [...timers.entries()]
        .filter(([, item]) => item.runAt <= clock)
        .sort((a, b) => a[1].runAt - b[1].runAt)
      for (const [id, item] of due) {
        if (timers.has(id)) {
          timers.delete(id)
          item.fn()
        }
      }
    },
    pendingCount: () => timers.size,
  }
}

test('formatRefreshClock formats HH:MM:SS cleanly', () => {
  const sample = new Date(2026, 11, 22, 9, 5, 7)
  assert.equal(formatRefreshClock(sample), '09:05:07')
  assert.equal(formatRefreshClock('invalid-date'), '')
})

test('manual refresh preserves visible loading for at least minDuration even when fetch is instant', async () => {
  const fake = createFakeTimers()
  const snapshots = []
  const ctrl = createCardRefreshController({
    minDuration: 550,
    doneDuration: 2000,
    now: fake.now,
    setTimer: fake.setTimer,
    clearTimer: fake.clearTimer,
    onChange: (s) => snapshots.push(s),
  })

  const promise = ctrl.runManual(async () => ({ ok: true }))
  await Promise.resolve()

  // Immediately after fast fetch resolves, manualLoading must STILL be true
  assert.equal(ctrl.getState().manualLoading, true)
  assert.equal(ctrl.getState().status, 'refreshing')

  fake.advance(400)
  await Promise.resolve()
  assert.equal(ctrl.getState().manualLoading, true)

  fake.advance(150)
  const outcome = await promise
  assert.equal(outcome.ok, true)
  assert.equal(ctrl.getState().manualLoading, false)
  assert.equal(ctrl.getState().status, 'done')
  assert.equal(ctrl.getState().hasLoadedOnce, true)
  assert.match(ctrl.getState().updatedAt, /^\d{2}:\d{2}:\d{2}$/)

  // After doneDuration, status returns to idle while keeping updatedAt
  fake.advance(2000)
  assert.equal(ctrl.getState().status, 'idle')
  assert.match(ctrl.getState().updatedAt, /^\d{2}:\d{2}:\d{2}$/)
  assert.ok(snapshots.length >= 3)
})

test('silent refresh updates timestamp without triggering manual overlay or done banner', async () => {
  const fake = createFakeTimers()
  const ctrl = createCardRefreshController({
    now: fake.now,
    setTimer: fake.setTimer,
    clearTimer: fake.clearTimer,
  })

  const res = await ctrl.runSilent(async () => 'ok', {
    resolveTimeLabel: () => '11:08:12',
  })

  assert.equal(res.ok, true)
  assert.equal(ctrl.getState().manualLoading, false)
  assert.equal(ctrl.getState().status, 'idle')
  assert.equal(ctrl.getState().hasLoadedOnce, true)
  assert.equal(ctrl.getState().updatedAt, '11:08:12')
})

test('concurrent silent refresh during active manual refresh does not break or prematurely clear manualLoading', async () => {
  const fake = createFakeTimers()
  const ctrl = createCardRefreshController({
    minDuration: 550,
    now: fake.now,
    setTimer: fake.setTimer,
    clearTimer: fake.clearTimer,
  })

  const manualPromise = ctrl.runManual(async () => {
    fake.advance(20)
    return 'manual-ok'
  })
  await Promise.resolve()

  const silentPromise = ctrl.runSilent(async () => 'silent-ok')
  await silentPromise

  // Manual loading must still remain active until minDuration completes
  assert.equal(ctrl.getState().manualLoading, true)
  assert.equal(ctrl.getState().status, 'refreshing')

  fake.advance(550)
  await manualPromise
  assert.equal(ctrl.getState().manualLoading, false)
  assert.equal(ctrl.getState().status, 'done')
})

test('failed manual refresh exits loading cleanly and transitions to error then idle', async () => {
  const fake = createFakeTimers()
  const ctrl = createCardRefreshController({
    minDuration: 500,
    errorDuration: 3000,
    now: fake.now,
    setTimer: fake.setTimer,
    clearTimer: fake.clearTimer,
  })

  const p = ctrl.runManual(async () => {
    throw new Error('network failed')
  })
  await Promise.resolve()

  assert.equal(ctrl.getState().manualLoading, true)
  fake.advance(500)
  const outcome = await p

  assert.equal(outcome.ok, false)
  assert.equal(ctrl.getState().manualLoading, false)
  assert.equal(ctrl.getState().status, 'error')

  fake.advance(3000)
  assert.equal(ctrl.getState().status, 'idle')
})

test('duplicate click while manualLoading is skipped and dispose cleans pending timers', async () => {
  const fake = createFakeTimers()
  const ctrl = createCardRefreshController({
    minDuration: 500,
    doneDuration: 2000,
    now: fake.now,
    setTimer: fake.setTimer,
    clearTimer: fake.clearTimer,
  })

  const p1 = ctrl.runManual(async () => 'first')
  const p2 = await ctrl.runManual(async () => 'second')
  assert.equal(p2.skipped, true)

  fake.advance(500)
  await p1
  assert.equal(ctrl.getState().status, 'done')
  assert.ok(fake.pendingCount() > 0)

  ctrl.dispose()
  assert.equal(fake.pendingCount(), 0)
})
