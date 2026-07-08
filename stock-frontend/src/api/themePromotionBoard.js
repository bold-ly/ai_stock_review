import request from '@/utils/request'

const API = '/api/v1/theme-promotion-board'

function unwrap(res) {
  if (res && res.success) return { success: true, data: res.data }
  return { success: false, data: null, message: res?.message || '请求失败' }
}

/** 多题材连板晋级分析看板 */
export function getThemePromotionDashboard(params = {}) {
  const query = {
    date: params.date,
    days: params.days ?? 10
  }
  if (params.forceRefresh) {
    query.force_refresh = true
  }
  return request({
    url: `${API}/dashboard`,
    method: 'get',
    params: query,
    timeout: 120000
  }).then(unwrap)
}
