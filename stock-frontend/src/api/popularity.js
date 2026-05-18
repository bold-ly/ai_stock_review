import request from '@/utils/request'

/**
 * 获取双平台人气排行榜汇总
 * @param {Object} params
 * @param {boolean} params.force_refresh - 是否强制刷新
 * @returns {Promise}
 */
export function getAllPopularityRank(params = {}) {
  return request({
    url: '/api/v1/popularity/all',
    method: 'get',
    params,
  })
}

/**
 * 获取东方财富人气榜
 * @param {Object} params
 * @param {boolean} params.force_refresh - 是否强制刷新
 * @returns {Promise}
 */
export function getEastmoneyRank(params = {}) {
  return request({
    url: '/api/v1/popularity/eastmoney',
    method: 'get',
    params,
  })
}

/**
 * 获取同花顺人气榜
 * @param {Object} params
 * @param {boolean} params.force_refresh - 是否强制刷新
 * @returns {Promise}
 */
export function getTonghuashunRank(params = {}) {
  return request({
    url: '/api/v1/popularity/tonghuashun',
    method: 'get',
    params,
  })
}
