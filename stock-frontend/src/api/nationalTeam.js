import request from '@/utils/request'

/**
 * 获取国家队动向 KPI 概览与阶段动态摘要
 */
export function getNationalTeamOverview(period = 'all') {
  return request({
    url: '/api/v1/national-team/overview',
    method: 'get',
    params: { period },
  })
}

/**
 * 获取累计净流入与上证指数双轴趋势
 */
export function getNationalTeamTrend(period = 'all') {
  return request({
    url: '/api/v1/national-team/trend',
    method: 'get',
    params: { period },
  })
}

/**
 * 获取分宽基净流入结构与底层 ETF 明细
 */
export function getNationalTeamStructure(period = 'round2') {
  return request({
    url: '/api/v1/national-team/structure',
    method: 'get',
    params: { period },
  })
}

/**
 * 管理员触发国家队宽基 ETF 数据同步/回溯
 */
export function syncNationalTeamEtf(backfill = false) {
  return request({
    url: '/api/v1/national-team/sync',
    method: 'post',
    params: { backfill },
  })
}
