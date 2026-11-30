import request from '@/utils/request'

/**
 * 获取当前登录用户的自选股看板数据
 */
export function getWatchlist() {
  return request({
    url: '/api/v1/watchlist/list',
    method: 'get',
  })
}

/**
 * 搜索 A 股代码或名称（用于添加自选联想）
 */
export function searchWatchlistStocks(q) {
  return request({
    url: '/api/v1/watchlist/search',
    method: 'get',
    params: { q },
    _silent: true,
  })
}

/**
 * 添加自选股
 */
export function addWatchlist(data) {
  return request({
    url: '/api/v1/watchlist/add',
    method: 'post',
    data,
  })
}

/**
 * 移出自选股
 */
export function removeWatchlist(code) {
  return request({
    url: `/api/v1/watchlist/${code}`,
    method: 'delete',
  })
}

/**
 * 修改自选股分组
 */
export function updateWatchlistGroup(code, groupName) {
  return request({
    url: `/api/v1/watchlist/${code}/group`,
    method: 'put',
    data: { group_name: groupName },
  })
}

/**
 * 获取个股四段式诊断数据
 */
export function getStockDiagnosis(code) {
  return request({
    url: `/api/v1/stock/${code}/diagnosis`,
    method: 'get',
  })
}

/**
 * 触发 AI 一键大白话体检
 */
export function runStockAiDiagnosis(code) {
  return request({
    url: `/api/v1/stock/${code}/ai-diagnosis`,
    method: 'post',
  })
}
