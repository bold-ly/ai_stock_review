import request from '@/utils/request'

/**
 * 获取首页 5 大高频投研模块导览轻量摘要
 * 后端仅读取现有内存/DB 缓存，并按当前用户有效 VIP 等级脱敏裁剪。
 */
export function getDashboardFocusGuide() {
  return request({
    url: '/api/v1/market/focus-guide',
    method: 'get',
    timeout: 10000,
    _silent: true,
  })
}
