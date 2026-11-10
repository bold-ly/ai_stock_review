import request from '@/utils/request'

/**
 * 快讯要闻六列看板，只读后端缓存，不触发爬取
 */
export function getFlashNewsBoard() {
  return request({
    url: '/api/v1/flash-news/board',
    method: 'get',
    _silent: true,
  })
}
