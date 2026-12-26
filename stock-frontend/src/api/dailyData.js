import request from '@/utils/request'

/**
 * 获取每日板块行业 tags 统计数据
 * @param {string} date - 查询日期 (YYYY-MM-DD)
 * @param {string} type - 板块类型 (limit-up, crack, limit-down)
 * @param {AbortSignal} [signal] - 取消信号
 * @returns {Promise}
 */
export function getDailySectorTags(date, type, signal) {
  return request({
    url: '/api/v1/daily-funds/sectors',
    method: 'get',
    params: { type, date: date || undefined },
    signal,
  })
}

/**
 * 获取某一板块/行业下的个股卡片预览
 * @param {string} sectorId - 行业标识 (format: 'type:industry')
 * @param {string} date - 查询日期 (YYYY-MM-DD)
 * @param {AbortSignal} [signal] - 取消信号
 * @returns {Promise}
 */
export function getDailySectorStocks(sectorId, date, signal) {
  return request({
    url: '/api/v1/daily-funds/sector-stocks',
    method: 'get',
    params: { sectorId, date: date || undefined },
    signal,
  })
}

/**
 * 分页获取个股资金列表数据
 * @param {Object} params - 查询参数 (date, type, page, pageSize)
 * @param {AbortSignal} [signal] - 取消信号
 * @returns {Promise}
 */
export function getDailyTableList(params, signal) {
  return request({
    url: '/api/v1/daily-funds/list',
    method: 'get',
    params,
    signal,
  })
}
