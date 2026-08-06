import request from '@/utils/request'

/**
 * 获取“明天炒什么”数据列表
 * 请求后端提供的接口 /api/v1/hot/tomorrow
 */
export function getHotTomorrowList(params = {}) {
  return request({
    url: '/api/v1/hot/tomorrow',
    method: 'get',
    params
  })
}
