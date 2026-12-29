import request from '@/utils/request'

/**
 * 获取已落库的暗盘资金交易日列表与最新快照状态
 */
export function getDarkPoolDates(config = {}) {
  return request({
    url: '/api/v1/dark-pool/dates',
    method: 'get',
    ...config,
  })
}

/**
 * 获取暗盘资金概览（KPI、排行柱图、全量四象限计数与散点）
 * @param {Object} params - { tab, trade_date, bar_mode, scatter_scope, force_refresh }
 */
export function getDarkPoolOverview(params = {}, config = {}) {
  return request({
    url: '/api/v1/dark-pool/overview',
    method: 'get',
    params,
    ...config,
  })
}

/**
 * 获取暗盘资金榜单分页明细
 * @param {Object} params - { tab, trade_date, dir, quad, q, sort_by, sort_order, page, page_size }
 */
export function getDarkPoolRanking(params = {}, config = {}) {
  return request({
    url: '/api/v1/dark-pool/ranking',
    method: 'get',
    params,
    ...config,
  })
}

/**
 * 获取单个标的当日暗盘资金分时曲线与区间净额
 * @param {Object} params - { tab, code, trade_date }
 */
export function getDarkPoolIntraday(params = {}, config = {}) {
  return request({
    url: '/api/v1/dark-pool/intraday',
    method: 'get',
    params,
    ...config,
  })
}

/**
 * 获取单个标的暗盘资金详情及历史趋势
 * @param {string} code - 股票或板块代码
 * @param {Object} params - { tab, trade_date }
 */
export function getDarkPoolDetail(code, params = {}, config = {}) {
  return request({
    url: `/api/v1/dark-pool/detail/${encodeURIComponent(code)}`,
    method: 'get',
    params,
    ...config,
  })
}

/**
 * 导出暗盘资金 CSV（二进制 Blob）
 * @param {Object} params - { tab, trade_date, dir, quad, q, sort_by, sort_order }
 */
export function exportDarkPoolCsv(params = {}, config = {}) {
  return request({
    url: '/api/v1/dark-pool/export',
    method: 'get',
    params,
    responseType: 'blob',
    ...config,
  })
}
