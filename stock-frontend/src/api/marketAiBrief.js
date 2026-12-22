import request from '@/utils/request'

/**
 * 获取首页今日 30 秒 AI 盘面总结（只读缓存/DB，不触发大模型调用）
 */
export function getMarketAiBrief() {
  return request({
    url: '/api/v1/market/ai-brief',
    method: 'get',
    timeout: 10000,
    _silent: true,
  })
}

/**
 * 管理员手动重算首页今日 30 秒 AI 盘面总结（受 5 分钟冷却保护）
 * @param {string} [sessionWindow] - pre / midday / post
 */
export function generateMarketAiBrief(sessionWindow) {
  return request({
    url: '/api/v1/market/ai-brief/generate',
    method: 'post',
    params: sessionWindow ? { session_window: sessionWindow } : {},
    timeout: 40000,
  })
}
