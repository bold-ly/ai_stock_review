import request from '@/utils/request'

/**
 * 获取股票异动工作台顶部状态与实时异动事件排行
 */
export function getAnomalyWorkbenchOverview(params = {}, config = {}) {
  return request({
    url: '/api/v1/anomaly/workbench/overview',
    method: 'get',
    params,
    ...config,
  })
}

/**
 * 获取指定标的的 1~6 号异动工作台联动详情
 */
export function getAnomalyWorkbenchDetail(params = {}, config = {}) {
  return request({
    url: '/api/v1/anomaly/workbench/detail',
    method: 'get',
    params,
    ...config,
  })
}

/**
 * 获取指定板块下的同板块联动个股
 */
export function getAnomalyWorkbenchSectorStocks(params = {}, config = {}) {
  return request({
    url: '/api/v1/anomaly/workbench/sector-stocks',
    method: 'get',
    params,
    ...config,
  })
}

/**
 * 按需调用大模型生成深度 AI 异动复盘
 */
export function runAnomalyWorkbenchAiReview(data = {}, config = {}) {
  return request({
    url: '/api/v1/anomaly/workbench/ai-review',
    method: 'post',
    data,
    ...config,
  })
}

/**
 * 生成并导出 AI 异动复盘报告
 */
export function exportAnomalyWorkbenchReport(data = {}, config = {}) {
  return request({
    url: '/api/v1/anomaly/workbench/report',
    method: 'post',
    data,
    ...config,
  })
}
