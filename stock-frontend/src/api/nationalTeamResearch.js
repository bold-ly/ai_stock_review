import request from '@/utils/request'
/**
 * 1. 获取研究基准元数据（复盘日期列表、跟踪指数、报告期）
 * 后端路由：GET /api/v1/national-team-research/meta
 */
export function getNationalTeamResearchMeta() {
  return request({
    requireLiveData: true,
    url: '/api/v1/national-team-research/meta',
    method: 'get',
  })
}

/**
 * 2. 获取「总览」Tab 完整数据（共振评级、KPI、双轴趋势、风格剪刀差、重点核查、重点 ETF）
 * 后端路由：GET /api/v1/national-team-research/overview
 */
export function getNationalTeamResearchOverview(params = {}) {
  return request({
    requireLiveData: true,
    url: '/api/v1/national-team-research/overview',
    method: 'get',
    params,
  })
}

/**
 * 3. 获取「ETF 资金」Tab 数据
 * 后端路由：GET /api/v1/national-team-research/etf
 */
export function getNationalTeamResearchEtf(params = {}) {
  const normalized = {
    ...params,
    compareCodes: Array.isArray(params.compareCodes)
      ? params.compareCodes.join(',')
      : (params.compareCodes || ''),
  }
  return request({
    requireLiveData: true,
    url: '/api/v1/national-team-research/etf',
    method: 'get',
    params: normalized,
  })
}

/**
 * 4. 获取「机构持仓 / 个股持仓」Tab 数据
 * 后端路由：GET /api/v1/national-team-research/holdings
 */
export function getNationalTeamResearchHoldings(kind = 'etf', params = {}) {
  return request({
    requireLiveData: true,
    url: '/api/v1/national-team-research/holdings',
    method: 'get',
    params: { kind, ...params },
  })
}

/**
 * 5. 获取「异常信号」Tab 数据
 * 后端路由：GET /api/v1/national-team-research/signals
 */
export function getNationalTeamResearchSignals(params = {}) {
  return request({
    requireLiveData: true,
    url: '/api/v1/national-team-research/signals',
    method: 'get',
    params,
  })
}

/**
 * 6. 获取「历史事件 / AI 复盘」Tab 数据
 * 后端路由：GET /api/v1/national-team-research/events
 */
export function getNationalTeamResearchEvents(params = {}) {
  return request({
    requireLiveData: true,
    url: '/api/v1/national-team-research/events',
    method: 'get',
    params,
  })
}

/**
 * 7. 生成动态 / AI 复盘报告
 * 后端路由：POST /api/v1/national-team-research/review
 */
export function generateNationalTeamResearchReview(payload = {}) {
  return request({
    requireLiveData: true,
    url: '/api/v1/national-team-research/review',
    method: 'post',
    data: payload,
  })
}

/**
 * 8. 获取右侧详情抽屉数据（ETF / 信号 / 持仓 / 事件 / 字典）
 * 后端路由：GET /api/v1/national-team-research/detail
 */
export function getNationalTeamResearchDetail(type, id, params = {}) {
  return request({
    requireLiveData: true,
    url: '/api/v1/national-team-research/detail',
    method: 'get',
    params: { type, id, ...params },
  })
}
