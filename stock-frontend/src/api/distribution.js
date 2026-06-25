import request from '@/utils/request'

/**
 * 获取市场涨跌分布数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getDistributionData(params = {}) {
  return request({
    url: '/api/v1/distribution/market',
    method: 'get',
    params,
    _silent: true,
    timeout: 900000 // 分布数据可能需要更长时间
  })
}

/**
 * 从数据库获取历史涨跌分布数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getDistributionDataFromDB(params = {}) {
  return request({
    url: '/api/v1/distribution/from-db',
    method: 'get',
    params,
    _silent: true,
    timeout: 30000
  })
}

/**
 * 从数据库获取历史分布数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getHistoryDistribution(params = {}) {
  return request({
    url: '/api/v1/distribution/from-db',
    method: 'get',
    params
  })
}

/**
 * 测试数据字段映射 - 验证前后端字段对应关系
 * @returns {Promise}
 */
export function testDataMapping() {
  return request({
    url: '/api/v1/distribution/test-data-mapping',
    method: 'get',
    timeout: 30000
  })
}