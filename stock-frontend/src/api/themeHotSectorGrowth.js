import request from '@/utils/request'

/**
 * 获取热点板块涨幅数据（涨停股票列表）
 * @param {Object} params - 查询参数
 * @param {string} params.date - 日期 YYYY-MM-DD
 * @param {number} params.page - 当前页码
 * @param {number} params.pageSize - 每页条数
 */
export function getHotSectorGrowth(params) {
  return request({
    url: '/api/v1/hot-sector-growth',
    method: 'get',
    params,
    timeout: 120000
  })
}