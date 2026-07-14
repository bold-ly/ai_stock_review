import request from '@/utils/request'

/** 多题材连板晋级分析看板 */
export function getThemePromotionDashboard(params = {}) {
  return request({
    url: '/api/v1/theme-promotion-board/dashboard',
    method: 'get',
    params: {
      date: params.date,
      days: params.days || 10,
      force_refresh: params.forceRefresh || false,
    },
    timeout: 60000,
  })
}
