import request from '@/utils/request'

/**
 * 获取题材梯队统计数据
 * @param {string} date - 查询日期 (YYYY-MM-DD)
 * @returns {Promise}
 */
export function getThemeEchelonStats(date) {
  return request({
    url: '/api/v1/theme/echelon/stats',
    method: 'get',
    params: { date }
  })
}

/**
 * 获取题材梯队列表
 * @param {Object} params - 查询参数
 * @param {string} params.date - 查询日期 (YYYY-MM-DD)
 * @param {number} params.page - 页码
 * @param {number} params.pageSize - 每页大小
 * @returns {Promise}
 */
export function getThemeEchelonList(params = {}) {
  return request({
    url: '/api/v1/theme/echelon/list',
    method: 'get',
    params: {
      date: params.date,
      page: params.page,
      pageSize: params.pageSize
    }
  })
}