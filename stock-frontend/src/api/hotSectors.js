import request from '@/utils/request'

/**
 * 获取热点板块分析数据
 * @param {Object} params - 查询参数
 * @param {string} params.trade_date - 日期 (YYYY-MM-DD)
 * @param {number} params.limit - 返回数量
 * @param {boolean} params.refresh - 是否重新获取
 * @returns {Promise}
 */
export function getHotSectors(params = {}) {
  return request({
    url: '/api/v1/hot-sectors/analysis',
    method: 'get',
    params,
    timeout: 600000
  })
}

/**
 * 获取有数据的日期列表
 * @returns {Promise}
 */
export function getSectorDates(params = {}) {
  return request({
    url: '/api/v1/hot-sectors/dates',
    method: 'get',
    params
  })
}
