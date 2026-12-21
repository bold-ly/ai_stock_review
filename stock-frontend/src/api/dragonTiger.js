import request from '@/utils/request'

/**
 * 获取龙虎榜最新有效交易日元数据
 */
export function getLhbLatestMeta(signal) {
  return request({
    url: '/api/v1/lhb/meta/latest-date',
    method: 'get',
    signal,
  })
}

/**
 * 获取龙虎榜统计数据（兼容单日字符串入参或完整筛选对象）
 * @param {string|Object} dateOrParams
 */
export function getDragonTigerStats(dateOrParams, signal, { silent = false } = {}) {
  const params = typeof dateOrParams === 'string' ? { date: dateOrParams } : (dateOrParams || {})
  return request({
    url: '/api/v1/lhb/stats',
    method: 'get',
    params,
    signal,
    _silent: silent,
  })
}

/**
 * 获取龙虎榜列表数据
 */
export function getDragonTigerList(params, signal, { silent = false } = {}) {
  return request({
    url: '/api/v1/lhb/list',
    method: 'get',
    params,
    signal,
    _silent: silent,
  })
}

/**
 * 懒加载个股龙虎榜历史日期与买卖前五席位明细
 */
export function getLhbStockHistory(code, date, signal, { silent = false } = {}) {
  return request({
    url: `/api/v1/lhb/stock/${code}/history`,
    method: 'get',
    params: date ? { date } : {},
    signal,
    _silent: silent,
  })
}

// ── Tab 2: 龙虎榜个股 5 模块 ─────────────────────────────────

export function getLhbStockStatistic(params, signal, { silent = false } = {}) {
  return request({
    url: '/api/v1/lhb/stocks/statistic',
    method: 'get',
    params,
    signal,
    _silent: silent,
  })
}

export function getLhbOrgTrades(params, signal, { silent = false } = {}) {
  return request({
    url: '/api/v1/lhb/stocks/org-trades',
    method: 'get',
    params,
    signal,
    _silent: silent,
  })
}

export function getLhbOrgSeatTracking(params, signal, { silent = false } = {}) {
  return request({
    url: '/api/v1/lhb/stocks/org-seats',
    method: 'get',
    params,
    signal,
    _silent: silent,
  })
}

export function getLhbActiveYyb(params, signal, { silent = false } = {}) {
  return request({
    url: '/api/v1/lhb/yyb/active',
    method: 'get',
    params,
    signal,
    _silent: silent,
  })
}

export function getLhbYybReturnRanking(params, signal, { silent = false } = {}) {
  return request({
    url: '/api/v1/lhb/yyb/return-ranking',
    method: 'get',
    params,
    signal,
    _silent: silent,
  })
}

// ── Tab 3: 活跃分析 ──────────────────────────────────────────

export function getLhbAnalyticsOverview(params, signal, { silent = false } = {}) {
  return request({
    url: '/api/v1/lhb/analytics/overview',
    method: 'get',
    params,
    signal,
    _silent: silent,
  })
}

export function getLhbAnalyticsYyb(params, signal, { silent = false } = {}) {
  return request({
    url: '/api/v1/lhb/analytics/yyb',
    method: 'get',
    params,
    signal,
    _silent: silent,
  })
}
