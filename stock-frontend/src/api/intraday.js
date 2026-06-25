import request from '@/utils/request'

/**
 * 获取指数分时数据
 * @param {string} indexCode - 指数代码
 * @returns {Promise}
 */
export function getIntradayData(indexCode) {
  return request({
    url: `/api/v1/intraday/${indexCode}`,
    method: 'get',
    _silent: true,
    timeout: 900000 // 分时数据可能需要更长时间
  })
}

/**
 * 从数据库获取历史指数分时数据
 * @param {string} indexCode - 指数代码
 * @param {Object} params - 查询参数
 * @returns {Promise}
 */
export function getIntradayDataFromDB(indexCode, params = {}) {
  return request({
    url: `/api/v1/intraday/${indexCode}/from-db`,
    method: 'get',
    params,
    _silent: true,
    timeout: 30000
  })
}

/**
 * 测试分时数据字段映射 - 验证前后端字段对应关系
 * @returns {Promise}
 */
export function testIntradayDataMapping() {
  return request({
    url: '/api/v1/intraday/test-data-mapping',
    method: 'get',
    timeout: 30000
  })
}

/**
 * 获取所有指数列表
 * @returns {Promise}
 */
export function getIndexList() {
  return request({
    url: '/api/v1/intraday/',
    method: 'get'
  })
}