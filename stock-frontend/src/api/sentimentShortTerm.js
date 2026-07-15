import request from '@/utils/request'

/**
 * 获取短线交易情绪分析数据
 */
export function getShortTermSentimentData(params) {
  return request({
    url: '/api/v1/limit-board/sentiment/short-term',
    method: 'get',
    timeout: 60000,
    params
  })
}

/**
 * 获取板数晋级率分析数据
 */
export function getPromotionRateData(params) {
  return request({
    url: '/api/v1/limit-board/sentiment/promotion-rate',
    method: 'get',
    timeout: 60000,
    params
  })
}
