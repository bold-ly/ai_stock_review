import request from '@/utils/request'

/**
 * 题材搜索相关 API
 */

// KPL题材库详情查询 (用于弹窗)
export function getKplThemeDetail(keyword) {
  return request({
    url: '/api/v1/theme/kpl-detail',
    method: 'get',
    params: { keyword },
    timeout: 120000
  })
}

// 题材搜索查询 (底部表格)
export function searchThemeStocks(params) {
  return request({
    url: '/api/v1/theme/search',
    method: 'get',
    params,
    timeout: 120000
  })
}
