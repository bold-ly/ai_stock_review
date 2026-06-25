import request from '@/utils/request'

/**
 * 获取市场成交额数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getVolumeData(params = {}) {
  return request({
    url: '/api/v1/volume/market',
    method: 'get',
    params,
    _silent: true,
    timeout: 900000 // 成交额数据可能需要更长时间
  })
}

/**
 * 从数据库获取历史成交额数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getVolumeDataFromDB(params = {}) {
  return request({
    url: '/api/v1/volume/from-db',
    method: 'get',
    params,
    _silent: true,
    timeout: 30000
  })
}

/**
 * 获取成交额趋势数据
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getVolumeTrend(params = {}) {
  return request({
    url: '/api/v1/volume/trend',
    method: 'get',
    params
  })
}

/**
 * 获取北向资金数据
 * @returns {Promise}
 */
export function getNorthboundFunds() {
  return request({
    url: '/api/v1/volume/funds',
    method: 'get'
  })
}

/**
 * 获取主力资金数据
 * @returns {Promise}
 */
export function getMainFunds() {
  return request({
    url: '/api/v1/volume/main-funds',
    method: 'get'
  })
}

/**
 * 测试成交额数据字段映射 - 验证前后端字段对应关系
 * @returns {Promise}
 */
export function testVolumeDataMapping() {
  return request({
    url: '/api/v1/volume/test-data-mapping',
    method: 'get',
    timeout: 30000
  })
}