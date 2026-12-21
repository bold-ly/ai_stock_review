import test from 'node:test'
import assert from 'node:assert/strict'
import { createLatestRequestState } from '../lhbRequestState.js'

test('lhbRequestState: 静默刷新接管进行中的手动请求后必须关闭 loading', () => {
  let loading = false
  const state = createLatestRequestState((val) => { loading = val })

  const manualReq = state.begin({ silent: false })
  assert.equal(loading, true)
  assert.equal(manualReq.signal.aborted, false)

  const silentReq = state.begin({ silent: true })
  assert.equal(manualReq.signal.aborted, true)
  assert.equal(loading, true, '接管期间仍保持 loading，等待静默请求收尾')
  assert.equal(state.isCurrent(manualReq), false)
  assert.equal(state.isCurrent(silentReq), true)

  // 被取消的手动请求先结束，不得提前关闭 loading
  state.finish(manualReq)
  assert.equal(loading, true)

  // 接管的静默请求结束（无论成功或失败），必须关闭 loading
  state.finish(silentReq)
  assert.equal(loading, false)
})

test('lhbRequestState: 空闲态静默刷新不闪烁打开 loading', () => {
  const transitions = []
  const state = createLatestRequestState((val) => transitions.push(val))

  const req = state.begin({ silent: true })
  assert.deepEqual(transitions, [])
  state.finish(req)
  assert.deepEqual(transitions, [false])
})

test('lhbRequestState: 静默请求被新的手动请求接管时保持 loading 到手动结束', () => {
  let loading = false
  const state = createLatestRequestState((val) => { loading = val })

  const silentReq = state.begin({ silent: true })
  assert.equal(loading, false)

  const manualReq = state.begin({ silent: false })
  assert.equal(silentReq.signal.aborted, true)
  assert.equal(loading, true)

  state.finish(silentReq)
  assert.equal(loading, true)

  state.finish(manualReq)
  assert.equal(loading, false)
})

test('lhbRequestState: 三段链式接管 (手动 -> 静默 -> 手动) 与卸载 abort 均正确收尾', () => {
  let loading = false
  const state = createLatestRequestState((val) => { loading = val })

  const r1 = state.begin({ silent: false })
  const r2 = state.begin({ silent: true })
  const r3 = state.begin({ silent: false })
  assert.equal(r1.signal.aborted, true)
  assert.equal(r2.signal.aborted, true)
  assert.equal(loading, true)

  state.finish(r1)
  state.finish(r2)
  assert.equal(loading, true)

  state.abort()
  assert.equal(r3.signal.aborted, true)
  assert.equal(state.isCurrent(r3), false)
  assert.equal(loading, false)
})
