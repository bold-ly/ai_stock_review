import request from '@/utils/request'

/**
 * 获取涨停龙头历史数据
 * @param {Object} params 
 * @param {string} params.date - 截止日期
 * @param {number} params.days - 天数 (默认5天)
 */
export function getLeaderLimitUpData(params = {}) {
  return request({
    url: '/api/v1/core-leader/history',
    method: 'get',
    params: {
      end_date: params.date,
      days: params.days || 5,
      force_refresh: params.force_refresh || false
    }
  })
}
