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
export function getNewsList(params = {}, signal) {
  return request({
    url: '/api/v1/news/list',
    method: 'get',
    params,
    signal,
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
 * 触发词云情感 AI 重判
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getAiKeywordsRefine(params = {}) {
  return request({
    url: '/api/v1/news/ai-keywords-refine',
    method: 'get',
    params,
    timeout: 120000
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

/**
 * 获取AI新闻分析聚合数据（市场特征+事件链+周期定位+产业趋势）
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getAiOverview(params = {}, signal) {
  return request({
    url: '/api/v1/news/ai-overview',
    method: 'get',
    params,
    signal,
    timeout: 120000
  })
}

/**
 * 强制触发 AI 重新生成深度分析概览
 * @param {Object} params - 查询参数 (如 trade_date)
 * @returns {Promise}
 */
export function generateAiOverview(params = {}) {
  return request({
    url: '/api/v1/news/ai-overview/generate',
    method: 'post',
    params,
    timeout: 300000
  })
}
