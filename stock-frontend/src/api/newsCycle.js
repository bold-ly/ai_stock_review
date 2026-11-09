import request from '@/utils/request'

/**
 * 获取新闻周期上方汇总信息
 * @param {Object} params { date: 'YYYY-MM-DD' }
 */
export function getNewsCycleSummary(params) {
  return request({
    url: '/api/v1/news-cycle/summary',
    method: 'get',
    params
  })
}

/**
 * 获取左侧题材列表
 * @param {Object} params { date: 'YYYY-MM-DD' }
 */
export function getNewsCycleList(params) {
  return request({
    url: '/api/v1/news-cycle/list',
    method: 'get',
    params
  })
}

/**
 * 获取右侧题材深度周期详情
 * @param {Object} params { name: '题材名称', date: 'YYYY-MM-DD' }
 */
export function getNewsCycleDetail(params) {
  return request({
    url: '/api/v1/news-cycle/detail',
    method: 'get',
    params
  })
}

/**
 * 获取题材板块关联的真实个股列表
 * @param {Object} params { board_name: string, date: string, news_id?: string }
 */
export function getBoardStocks(params) {
  return request({
    url: '/api/v1/news-cycle/stocks',
    method: 'get',
    params
  })
}

/**
 * 获取新闻相关个股（复用真实个股接口）
 * @param {Object} params { board_name: string, date: string, news_id: string }
 */
export function getNewsRelatedStocks(params) {
  return request({
    url: '/api/v1/news-cycle/stocks',
    method: 'get',
    params
  })
}
