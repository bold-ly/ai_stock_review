/**
 * 龙虎榜统一「最新请求接管」状态机。
 * 规则：
 * - 新请求开始时自动 abort 旧请求并递增 token。
 * - 非静默请求 (silent = false) 将 loading 置为 true；静默请求不主动打开 loading，
 *   但如果它接管了一个正在 loading 的非静默请求，loading 保持为 true 直到最新请求收尾。
 * - 只有最新 token 的请求在 finally 中关闭 loading，彻底避免「静默刷新接管后 loading 卡死」。
 */
export function createLatestRequestState(setLoading) {
  let abortCtrl = null
  let token = 0

  function begin({ silent = false } = {}) {
    if (abortCtrl) abortCtrl.abort()
    abortCtrl = new AbortController()
    const myToken = ++token
    if (!silent) {
      setLoading(true)
    }
    return { token: myToken, signal: abortCtrl.signal }
  }

  function isCurrent(req) {
    return req?.token === token
  }

  function finish(req) {
    if (req?.token === token) {
      abortCtrl = null
      setLoading(false)
    }
  }

  function abort() {
    if (abortCtrl) {
      abortCtrl.abort()
      abortCtrl = null
    }
    token += 1
    setLoading(false)
  }

  return { begin, isCurrent, finish, abort }
}
