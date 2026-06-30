import request from '@/utils/request'

/**
 * 获取连板龙头图表数据
 * @param {Object} params - { start, end } 日期区间 YYYY-MM-DD
 * @returns {Promise<{success, data}>}
 */
export function getLeaderConsecutiveChart(params = {}) {
  return request({
    url: '/api/v1/limit-board/consecutive-leader/chart',
    method: 'get',
    params: {
      startDate: params.start,
      endDate: params.end,
    },
    _silent: true,
    timeout: 120000,
  })
}

/**
 * 获取连板龙头表格详细数据
 * @param {Object} params - { start, end } 日期区间 YYYY-MM-DD
 * @returns {Promise<{success, data}>}
 */
export function getLeaderConsecutiveTable(params = {}) {
  return request({
    url: '/api/v1/limit-board/consecutive-leader/table',
    method: 'get',
    params: {
      startDate: params.start,
      endDate: params.end,
    },
    _silent: true,
    timeout: 120000,
  })
}
