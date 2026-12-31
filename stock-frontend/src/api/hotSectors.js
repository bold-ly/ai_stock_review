import request from '@/utils/request'

/**
 * 获取热点板块分析数据
 * @param {Object} params - 查询参数
 * @param {string} params.trade_date - 日期 (YYYY-MM-DD)
 * @param {number} params.limit - 返回数量
 * @param {boolean} params.refresh - 是否重新获取
 * @returns {Promise}
 */
export function getHotSectors(params = {}, signal) {
  return request({
    url: '/api/v1/hot-sectors/analysis',
    method: 'get',
    params,
    signal,
    timeout: 60000
  })
}

/**
 * 获取概念板块实时行情（东方财富 push2 API）
 * @param {Object} params - 查询参数
 * @param {string} params.sort_field - 排序字段，默认 f3（涨跌幅）
 * @param {number} params.page - 页码
 * @param {number} params.page_size - 每页条数
 * @param {boolean} params.from_db - 是否从数据库读取历史快照
 * @returns {Promise}
 */
export function getSectorsRealtime(params = {}, options = {}) {
  return request({
    url: '/api/v1/hot-sectors/realtime',
    method: 'get',
    params,
    signal: options.signal,
    _silent: Boolean(options.silent),
    timeout: 60000,
  })
}

/**
 * 获取有数据的日期列表
 * @returns {Promise}
 */
export function getSectorDates(params = {}, options = {}) {
  return request({
    url: '/api/v1/hot-sectors/dates',
    method: 'get',
    params,
    signal: options.signal,
    _silent: Boolean(options.silent),
  })
}

/**
 * 获取指定板块的成分股列表
 * @param {string} boardCode - 板块代码，如 BK0890
 * @returns {Promise}
 */
export function getBoardStocks(boardCode) {
  return request({
    url: `/api/v1/hot-sectors/${boardCode}/stocks`,
    method: 'get',
  })
}

/**
 * 获取板块历史多日趋势数据
 * @param {Object} params - 查询参数
 * @param {string} params.trade_date - 日期 (YYYY-MM-DD)
 * @param {number} params.days - 获取过去几天的趋势
 * @returns {Promise}
 */
export function getHotSectorsTrend(params = {}) {
  return request({
    url: '/api/v1/hot-sectors/trend',
    method: 'get',
    params,
    timeout: 60000
  })
}
