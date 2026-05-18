import request from '@/utils/request'

/**
 * 获取新闻概览数据（情绪统计+热词+趋势+消极TOP）
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getNewsOverview(params = {}) {
  return request({
    url: '/api/v1/news/overview',
    method: 'get',
    params,
    timeout: 120000
  })
}

/**
 * 获取新闻列表
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getNewsList(params = {}) {
  return request({
    url: '/api/v1/news/list',
    method: 'get',
    params,
    timeout: 120000
  })
}

/**
 * 获取热词云图数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getNewsKeywords(params = {}) {
  return request({
    url: '/api/v1/news/keywords',
    method: 'get',
    params
  })
}

/**
 * 获取情绪趋势
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getNewsTrend(params = {}) {
  return request({
    url: '/api/v1/news/trend',
    method: 'get',
    params
  })
}

/**
 * 获取消极TOP新闻
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getTopNegativeNews(params = {}) {
  return request({
    url: '/api/v1/news/top-negative',
    method: 'get',
    params
  })
}
