import request from '@/utils/request'

/**
 * 获取首页今日 30 秒 AI 盘面总结（只读缓存/DB，交易日盘中每 30 分钟自动更新）
 */
export function getMarketAiBrief() {
  return request({
    url: '/api/v1/market/ai-brief',
    method: 'get',
    timeout: 10000,
    _silent: true,
  })
}
