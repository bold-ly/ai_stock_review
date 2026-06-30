import request from '@/utils/request'

/**
 * 获取市场情绪数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getSentimentData(params = {}) {
  return request({
    url: '/api/v1/sentiment/market',
    method: 'get',
    params,
    _silent: true,
    timeout: 900000 // 情绪数据可能需要更长时间
  })
}

/**
 * 从数据库获取历史市场情绪数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getSentimentDataFromDB(params = {}) {
  return request({
    url: '/api/v1/sentiment/from-db',
    method: 'get',
    params,
    _silent: true,
    timeout: 30000
  })
}

/**
 * 获取市场情绪摘要
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getSentimentSummary(params = {}) {
  return request({
    url: '/api/v1/sentiment/summary',
    method: 'get',
    params
  })
}

/**
 * 获取涨停板数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getLimitUpData(params = {}) {
  return request({
    url: '/api/v1/sentiment/limit-up',
    method: 'get',
    params
  })
}

/**
 * 获取跌停板数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getLimitDownData(params = {}) {
  return request({
    url: '/api/v1/sentiment/limit-down',
    method: 'get',
    params
  })
}

/**
 * 测试市场情绪数据字段映射 - 验证前后端字段对应关系
 * @returns {Promise}
 */
export function testSentimentDataMapping() {
  return request({
    url: '/api/v1/sentiment/test-data-mapping',
    method: 'get',
    timeout: 30000
  })
}

/**
 * 从数据库获取历史情绪数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getSentimentFromDB(params = {}) {
  return request({
    url: '/api/v1/sentiment/from-db',
    method: 'get',
    params,
    _silent: true,
    timeout: 30000
  })
}

/**
 * 获取涨跌停分时数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */

/**
 * 获取情绪周期图表数据
 * @param {Object} params - 查询参数
 * @param {string} params.startDate - 开始日期
 * @param {string} params.endDate - 结束日期
 * @returns {Promise}
 */
export function getSentimentCycleData(params = {}) {
  return request({
    url: '/api/v1/sentiment/cycle',
    method: 'get',
    params,
    _silent: true,
    timeout: 30000
  })
}
export function getTimeseries(params = {}) {
  return request({
    url: '/api/v1/sentiment/timeseries',
    method: 'get',
    params
  })
}