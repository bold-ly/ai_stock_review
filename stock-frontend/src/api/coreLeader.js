import request from '@/utils/request'

/**
 * 获取核心龙头分析数据
 * @param {Object} params - 查询参数
 * @param {string} params.trade_date - 日期 (YYYY-MM-DD)，不指定则用今日
 * @param {number} params.retry_count - 重试次数
 * @returns {Promise}
 */
export function getCoreLeaderAnalysis(params = {}) {
  return request({
    url: '/api/v1/core-leader/analysis',
    method: 'get',
    params,
    timeout: 120000
  })
}
