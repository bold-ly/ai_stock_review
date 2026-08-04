import request from '@/utils/request'

/**
 * 获取涨停板统计数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getLimitBoardData(params = {}) {
  return request({
    url: '/api/v1/limit-board/statistics',
    method: 'get',
    params,
    _silent: true,
    timeout: 60000 // 涨停板数据可能需要更长时间
  })
}

/**
 * 从数据库获取历史涨停板统计数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getLimitBoardDataFromDB(params = {}) {
  return request({
    url: '/api/v1/limit-board/from-db',
    method: 'get',
    params,
    _silent: true,
    timeout: 30000
  })
}

/**
 * 获取涨停板摘要数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getLimitBoardSummary(params = {}) {
  return request({
    url: '/api/v1/limit-board/summary',
    method: 'get',
    params
  })
}

/**
 * 获取连板梯队分析
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getBoardLadder(params = {}) {
  return request({
    url: '/api/v1/limit-board/ladder',
    method: 'get',
    params
  })
}

/**
 * 获取炸板率分析
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getBombRateAnalysis(params = {}) {
  return request({
    url: '/api/v1/limit-board/bomb-rate',
    method: 'get',
    params
  })
}

/**
 * 获取打板效应数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getLimitBoardEffectData(params = {}) {
  return request({
    url: '/api/v1/limit-board/effect',
    method: 'get',
    params,
    _silent: true,
    timeout: 60000 // 打板效应数据可能需要更长时间
  })
}

/**
 * 从数据库获取历史打板效应数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getLimitBoardEffectDataFromDB(params = {}) {
  return request({
    url: '/api/v1/limit-board/effect/from-db',
    method: 'get',
    params,
    _silent: true,
    timeout: 30000
  })
}

/**
 * 获取打板效应摘要
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getLimitBoardEffectSummary(params = {}) {
  return request({
    url: '/api/v1/limit-board/effect/summary',
    method: 'get',
    params
  })
}

/**
 * 测试涨停板数据字段映射 - 验证前后端字段对应关系
 * @returns {Promise}
 */
export function testLimitBoardDataMapping() {
  return request({
    url: '/api/v1/limit-board/test-data-mapping',
    method: 'get',
    timeout: 30000
  })
}

/**
 * 测试打板效应数据字段映射 - 验证前后端字段对应关系
 * @returns {Promise}
 */
export function testLimitBoardEffectDataMapping() {
  return request({
    url: '/api/v1/limit-board/test-effect-data-mapping',
    method: 'get',
    timeout: 30000
  })
}

/**
 * 从数据库获取历史涨停板数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getLimitBoardFromDB(params = {}) {
  return request({
    url: '/api/v1/limit-board/from-db',
    method: 'get',
    params,
    _silent: true,
    timeout: 30000
  })
}

/**
 * 获取开盘收益分布分析
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getOpeningDistribution(params = {}) {
  return request({
    url: '/api/v1/limit-board/effect/distribution',
    method: 'get',
    params
  })
}

/**
 * 获取短线交易情绪历史数据
 * @param {Object} params - 查询参数 (days, end_date)
 * @returns {Promise}
 */
export function getShortTermSentiment(params = {}) {
  return request({
    url: '/api/v1/limit-board/sentiment/short-term',
    method: 'get',
    params
  })
}