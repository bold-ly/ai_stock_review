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
    timeout: 90000 // 涨停板数据可能需要更长时间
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
    timeout: 90000 // 打板效应数据可能需要更长时间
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